from typing import TypedDict

from schemas.app_schema import AppResearch


class GraphState(TypedDict):
    company: dict
    markdown: str
    research: AppResearch | None
    retry_count: int
    skipped: bool
    mcp_checked: bool