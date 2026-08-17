import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

from graph.workflow import CompanyResearchWorkflow
from agents.analysis_agent import AnalysisAgent
from agents.analysis_agent import AnalysisAgent
from services.json_storage import JSONStorage
from services.csv_loader import CSVLoader
from services.logger import logger as workflow_logger

app = FastAPI(title="Company Research Dashboard Backend")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global states
running_companies = set()
research_lock = asyncio.Lock()

class QueueHandler(logging.Handler):
    """Custom logging handler to pipe logs into an asyncio Queue."""
    def __init__(self, queue: asyncio.Queue):
        super().__init__()
        self.queue = queue
        self.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

    def emit(self, record):
        try:
            msg = self.format(record)
            self.queue.put_nowait(msg)
        except Exception:
            self.handleError(record)

def get_companies_from_csv():
    """Load companies list from CSV."""
    loader = CSVLoader("data/companies.csv")
    try:
        return loader.load()
    except Exception as e:
        workflow_logger.error("Failed to load CSV: %s", e)
        return []

def get_results_json():
    """Load results list from JSON."""
    storage = JSONStorage("data/results.json")
    try:
        return storage.load()
    except Exception:
        return []

def get_failed_json():
    """Load failed list from JSON."""
    storage = JSONStorage("data/failed.json")
    try:
        return storage.load()
    except Exception:
        return []

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the root index.html dashboard."""
    index_path = Path("index.html")
    if not index_path.exists():
        return HTMLResponse(content="<h1>Dashboard not found</h1>", status_code=404)
    
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

@app.get("/api/companies")
async def get_companies():
    """Return all companies list from CSV with current workflow status."""
    companies = get_companies_from_csv()
    results = get_results_json()
    failed = get_failed_json()

    completed_names = {r.get("app_name") for r in results if r.get("app_name")}
    failed_names = {f.get("app_name") for f in failed if f.get("app_name")}

    company_list = []
    for i, company in enumerate(companies):
        app_name = company.get("app") or company.get("App") or company.get("name") or "Unknown"
        website = company.get("website") or company.get("Website") or company.get("website_hint") or ""

        status = "Not Started"
        if app_name in running_companies:
            status = "Running"
        elif app_name in completed_names:
            status = "Completed"
        elif app_name in failed_names:
            status = "Failed"

        company_list.append({
            "id": i + 1,
            "app_name": app_name,
            "website": website,
            "status": status
        })

    return {"companies": company_list}

@app.get("/api/results")
async def get_results():
    """Return results.json and analysis.json aggregate report."""
    results = get_results_json()
    analysis_storage = JSONStorage("data/analysis.json")
    try:
        analysis = analysis_storage.load()
    except Exception:
        analysis = {}

    return {
        "results": results,
        "analysis": analysis
    }

@app.post("/api/reset")
async def reset_data():
    """Clear all results, failed runs, and rebuild static dashboard."""
    async with research_lock:
        if running_companies:
            raise HTTPException(status_code=400, detail="Cannot reset while a company research is running.")

        # Overwrite with empty lists/JSON
        JSONStorage("data/results.json").save([])
        JSONStorage("data/failed.json").save([])
        
        default_analysis = {
            "authentication": {},
            "api_surface": {},
            "self_serve": {},
            "buildability": {},
            "common_blockers": {},
            "average_confidence": 0.0
        }
        JSONStorage("data/analysis.json").save(default_analysis)

        return {"status": "success", "message": "All data reset successfully."}

async def run_workflow_stream(company_row: dict):
    """Executes the workflow while capturing logs and yielding SSE events."""
    app_name = company_row.get("app") or company_row.get("App") or company_row.get("name") or "Unknown"
    running_companies.add(app_name)

    log_queue = asyncio.Queue()
    queue_handler = QueueHandler(log_queue)
    workflow_logger.addHandler(queue_handler)

    workflow_events = asyncio.Queue()

    # Track if the workflow actually made modifications
    async def execute_graph(workflow, state):
        try:
            workflow_events.put_nowait({
                "event": "node_start",
                "data": {"node": "skip_check"}
            })

            async for output in workflow.graph.astream(state):
                node_name = list(output.keys())[0]
                node_state = output[node_name]

                # Complete current node
                workflow_events.put_nowait({
                    "event": "node_complete",
                    "data": {
                        "node": node_name,
                        "state": {
                            "skipped": node_state.get("skipped"),
                            "retry_count": node_state.get("retry_count"),
                            "has_research": node_state.get("research") is not None
                        }
                    }
                })

                # Determine and queue next node
                if node_name == "skip_check":
                    if node_state.get("skipped"):
                        pass
                    else:
                        workflow_events.put_nowait({"event": "node_start", "data": {"node": "browser"}})
                elif node_name == "browser":
                    workflow_events.put_nowait({"event": "node_start", "data": {"node": "research"}})
                elif node_name == "research":
                    workflow_events.put_nowait({"event": "node_start", "data": {"node": "validation"}})
                elif node_name == "validation":
                    research_res = node_state.get("research")
                    from graph.router import should_retry
                    if should_retry(research_res):
                        if node_state.get("retry_count", 0) < 3:
                            workflow_events.put_nowait({"event": "node_start", "data": {"node": "browser"}})
                        else:
                            workflow_events.put_nowait({"event": "node_start", "data": {"node": "human_review"}})
                    else:
                        workflow_events.put_nowait({"event": "node_start", "data": {"node": "mcp_checker"}})
                elif node_name == "mcp_checker":
                    workflow_events.put_nowait({"event": "node_start", "data": {"node": "buildability"}})
                elif node_name == "buildability":
                    workflow_events.put_nowait({"event": "node_start", "data": {"node": "save"}})
                elif node_name == "save" or node_name == "human_review":
                    pass

                state.update(node_state)
            return state
        except Exception as e:
            workflow_logger.exception("Graph run failed for %s: %s", app_name, e)
            state["failed"] = True
            return state

    workflow = CompanyResearchWorkflow()
    state = {
        "company": company_row,
        "markdown": "",
        "research": None,
        "retry_count": 0,
        "skipped": False,
        "mcp_checked": False,
    }

    run_task = asyncio.create_task(execute_graph(workflow, state))

    try:
        # Initial yield
        yield f"event: status\ndata: {json.dumps({'company': app_name, 'status': 'running'})}\n\n"

        while not run_task.done():
            try:
                # Retrieve log message with short timeout
                log_msg = await asyncio.wait_for(log_queue.get(), timeout=0.1)
                yield f"event: log\ndata: {json.dumps({'message': log_msg})}\n\n"
            except asyncio.TimeoutError:
                # Stream any queued workflow node events
                while not workflow_events.empty():
                    evt = workflow_events.get_nowait()
                    yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"

        # Drain remaining logs
        while not log_queue.empty():
            log_msg = log_queue.get_nowait()
            yield f"event: log\ndata: {json.dumps({'message': log_msg})}\n\n"

        # Drain remaining events
        while not workflow_events.empty():
            evt = workflow_events.get_nowait()
            yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"

        # Final task result
        final_state = run_task.result()
        is_failed = final_state.get("failed", False)
        
        # Save analysis and html
        if not is_failed and not final_state.get("skipped"):
            workflow_logger.info("Recalculating pattern report and dashboard...")
            try:
                report = AnalysisAgent().generate_report()
                JSONStorage("data/analysis.json").save(report)
            except Exception as e:
                workflow_logger.error("Failed to regenerate dashboard: %s", e)

        status_str = "failed" if is_failed else ("skipped" if final_state.get("skipped") else "completed")
        research_result = None
        if final_state.get("research"):
            # Serialize research object
            research_obj = final_state["research"]
            research_result = research_obj.model_dump() if hasattr(research_obj, "model_dump") else research_obj

        yield f"event: status\ndata: {json.dumps({'company': app_name, 'status': status_str, 'result': research_result})}\n\n"

    finally:
        workflow_logger.removeHandler(queue_handler)
        running_companies.discard(app_name)

@app.get("/api/research/{app_name}")
async def start_research(app_name: str):
    """SSE streaming endpoint to run research on a company."""
    companies = get_companies_from_csv()
    target_company = None
    for c in companies:
        name = c.get("app") or c.get("App") or c.get("name")
        if name and name.lower() == app_name.lower():
            target_company = c
            break

    if not target_company:
        raise HTTPException(status_code=404, detail=f"Company '{app_name}' not found in CSV list.")

    # Prevent concurrent workflow runs
    async def get_stream():
        async with research_lock:
            async for chunk in run_workflow_stream(target_company):
                yield chunk

    return StreamingResponse(get_stream(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)
