from langgraph.graph import END, START, StateGraph

from agents.buildability_agent import BuildabilityAgent
from agents.mcp_agent import MCPAgent
from agents.research_agent import ResearchAgent
from agents.validation_agent import ValidationAgent
from browser import ResearchBrowser
from graph.router import should_retry
from llm.gemini_client import GeminiClient
from schemas.graph_state import GraphState
from services.human_review import HumanReviewService
from services.json_storage import JSONStorage
from services.logger import logger


class CompanyResearchWorkflow:
    def __init__(self):
        self.llm = GeminiClient()
        self.browser = ResearchBrowser(self.llm)
        self.research_agent = ResearchAgent(self.llm)
        self.validation_agent = ValidationAgent(self.llm)
        self.mcp_agent = MCPAgent()
        self.buildability_agent = BuildabilityAgent(self.llm)

        self.storage = JSONStorage("data/results.json")
        self.human_review = HumanReviewService("data/failed.json")
        self.graph = self._build_graph()

    # ----------------------------------------------------------
    # Node: Skip Already Done
    # ----------------------------------------------------------

    def skip_check_node(self, state: GraphState):
        """Check if this company already has results saved."""

        company = state["company"]
        app_name = (
            company.get("app")
            or company.get("App")
            or company.get("name", "")
        )

        if self.storage.has_company(app_name):
            logger.info("Skipping %s — already researched.", app_name)
            state["skipped"] = True
        else:
            state["skipped"] = False

        return state

    # ----------------------------------------------------------
    # Node: Browser Research
    # ----------------------------------------------------------

    async def browser_node(self, state: GraphState):
        company = state["company"]
        app_name = (
            company.get("app")
            or company.get("App")
            or company.get("name", "")
        )
        website = (
            company.get("website")
            or company.get("Website")
            or company.get("website_hint", "")
        )

        markdown = await self.browser.research(app_name, website)
        state["markdown"] = markdown
        return state

    # ----------------------------------------------------------
    # Node: Structured JSON Extraction
    # ----------------------------------------------------------

    def research_node(self, state: GraphState):
        company = state["company"]
        app_name = (
            company.get("app")
            or company.get("App")
            or company.get("name", "")
        )
        website = (
            company.get("website")
            or company.get("Website")
            or company.get("website_hint", "")
        )
        research = self.research_agent.extract(
            state["markdown"],
            company_name=app_name,
            company_website=website,
        )
        state["research"] = research
        return state

    # ----------------------------------------------------------
    # Node: Validation (pure validation, no MCP)
    # ----------------------------------------------------------

    def validation_node(self, state: GraphState):
        validated = self.validation_agent.validate(
            state["markdown"],
            state["research"],
        )
        state["research"] = validated
        return state

    # ----------------------------------------------------------
    # Node: MCP Checker (separate, dedicated node)
    # ----------------------------------------------------------

    async def mcp_checker_node(self, state: GraphState):
        """
        Dedicated MCP existence check node.

        Runs AFTER validation passes confidence threshold.
        Checks all sources (markdown URLs, Composio catalog,
        heuristic URLs) and probes endpoints via HTTP to verify
        if an MCP server actually exists for this company.
        """

        checked = await self.mcp_agent.check_mcp(
            company=state["company"],
            markdown=state["markdown"],
            research=state["research"],
        )
        state["research"] = checked
        state["mcp_checked"] = True
        return state

    # ----------------------------------------------------------
    # Node: Buildability Assessment
    # ----------------------------------------------------------

    def buildability_node(self, state: GraphState):
        assessed = self.buildability_agent.assess(state["research"])
        state["research"] = assessed
        return state

    # ----------------------------------------------------------
    # Node: Save JSON Result
    # ----------------------------------------------------------

    def save_node(self, state: GraphState):
        self.storage.append(state["research"].model_dump())
        return state

    # ----------------------------------------------------------
    # Node: Human Review (retry exhaustion)
    # ----------------------------------------------------------

    def human_review_node(self, state: GraphState):
        self.human_review.flag_for_review(
            company=state["company"],
            research=state["research"],
            retry_count=state["retry_count"],
        )
        return state

    # ----------------------------------------------------------
    # Router: Skip check
    # ----------------------------------------------------------

    def skip_router(self, state: GraphState):
        if state.get("skipped"):
            return "end"
        return "browser"

    # ----------------------------------------------------------
    # Router: Validation → retry / mcp_checker / human_review
    # ----------------------------------------------------------

    def retry_router(self, state: GraphState):
        if should_retry(state["research"]):
            state["retry_count"] += 1
            if state["retry_count"] < 3:
                return "browser"
            else:
                # Max retries exhausted → human review
                return "human_review"
        return "mcp_checker"

    # ----------------------------------------------------------
    # Build Graph
    # ----------------------------------------------------------

    def _build_graph(self):
        workflow = StateGraph(GraphState)

        # Register nodes
        workflow.add_node("skip_check", self.skip_check_node)
        workflow.add_node("browser", self.browser_node)
        workflow.add_node("research", self.research_node)
        workflow.add_node("validation", self.validation_node)
        workflow.add_node("mcp_checker", self.mcp_checker_node)
        workflow.add_node("buildability", self.buildability_node)
        workflow.add_node("save", self.save_node)
        workflow.add_node("human_review", self.human_review_node)

        # Edges: START → skip_check
        workflow.add_edge(START, "skip_check")

        workflow.add_conditional_edges(
            "skip_check",
            self.skip_router,
            {
                "end": END,
                "browser": "browser",
            },
        )

        # browser → research → validation
        workflow.add_edge("browser", "research")
        workflow.add_edge("research", "validation")

        # validation → (retry | mcp_checker | human_review)
        workflow.add_conditional_edges(
            "validation",
            self.retry_router,
            {
                "browser": "browser",
                "mcp_checker": "mcp_checker",
                "human_review": "human_review",
            },
        )

        # mcp_checker → buildability → save → END
        workflow.add_edge("mcp_checker", "buildability")
        workflow.add_edge("buildability", "save")
        workflow.add_edge("save", END)
        workflow.add_edge("human_review", END)

        return workflow.compile()

    # ----------------------------------------------------------
    # Run
    # ----------------------------------------------------------

    async def run(self, company: dict):
        state = {
            "company": company,
            "markdown": "",
            "research": None,
            "retry_count": 0,
            "skipped": False,
            "mcp_checked": False,
        }

        return await self.graph.ainvoke(state)