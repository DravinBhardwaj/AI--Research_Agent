# Company Research Agent

Automates API-product research from a CSV list of companies, then stores structured outputs in JSON.

> **🌟 Interactive Case Study & Dashboard:** Open `index.html` in your browser to view the interactive architecture diagram, live analytics dashboard, and researched company data. Or run `python server.py` and navigate to `http://127.0.0.1:8001/` to serve it dynamically.

## What It Does

1. Loads companies from `data/companies.csv`.
2. Uses Browser Use + LLM to collect official documentation findings.
3. Extracts structured research into the `AppResearch` schema.
4. Validates extracted output against collected markdown.
5. Stores results in `data/results.json`.

## Project Flow

- Entry point: `main.py`
- Workflow graph: `graph/workflow.py`
- Browser step: `browser/research_browser.py`
- Extraction step: `agents/research_agent.py`
- Validation step: `agents/validation_agent.py`
- Persistence: `services/json_storage.py`

## Required Environment

Create a `.env` file with at least:

```env
HF_TOKEN=your_huggingface_token
HF_MODEL=your_model_repo_id
```

Optional:

```env
COMPOSIO_API_KEY=
LANGCHAIN_API_KEY=
LANGCHAIN_TRACING_V2=false
LANGCHAIN_PROJECT=CompanyResearchAgent
```

## Composio + MCP Integration

- `agents/mcp_agent.py` enriches MCP fields after validation.
- `composio_tools/composio_manager.py` queries Composio MCP catalog when `COMPOSIO_API_KEY` is configured.
- `services/mcp_discovery.py` extracts MCP URLs from markdown and generates fallback MCP endpoint candidates.
- Workflow integration point: `graph/workflow.py` inside `validation_node`.

If Composio is not configured or unavailable, the pipeline continues using markdown/fallback MCP discovery without failing the full run.

## Install

If your `requirements.txt` was saved in UTF-16, install dependencies using:

```powershell
Get-Content requirements.txt -Encoding Unicode | Set-Content requirements.utf8.txt -Encoding utf8
pip install -r requirements.utf8.txt
```

Or use your existing virtual environment if packages are already installed.

## Run

```powershell
python main.py
```

Process a smaller subset while testing:

```powershell
$env:MAX_COMPANIES=2
python main.py
```

## Data Contract

Current CSV columns are expected as:

- `app`
- `website_hint` (or `website`)

The workflow also tolerates legacy keys (`App`, `Website`) for compatibility.

## Notes

- The browser research step is network and model dependent.
- Results are appended to `data/results.json`.
