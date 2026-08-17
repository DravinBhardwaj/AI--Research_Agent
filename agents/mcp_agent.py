from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlparse

import aiohttp

from composio_tools import ComposioManager
from config.settings import settings
from schemas.app_schema import AppResearch
from services.logger import logger
from services.mcp_discovery import build_mcp_candidates, extract_mcp_urls

try:
    from mcp import Tool
except Exception:
    Tool = None


class MCPAgent:
    """
    Dedicated MCP Checker Node — runs as a separate graph step.

    Checks whether an MCP server exists for a company by:
    1) Scanning research fields for mcp_available / mcp_url
    2) Extracting MCP URLs from browser markdown
    3) Querying Composio MCP catalog
    4) Generating heuristic URL candidates
    5) **Actually probing candidate URLs** via HTTP HEAD requests
       to verify if an MCP endpoint is reachable

    Updates the research with verified mcp_available and mcp_url.
    """

    # Timeout for HTTP probe per URL (seconds)
    PROBE_TIMEOUT = 8

    def __init__(self, composio_manager: ComposioManager | None = None):
        self.composio = composio_manager or ComposioManager(settings.COMPOSIO_API_KEY)
        self.mcp_sdk_available = Tool is not None

    def build_discovery_tool_descriptor(self) -> Tool | None:
        """Build an MCP Tool descriptor for interoperability/debugging."""
        if Tool is None:
            return None

        return Tool(
            name="discover_mcp_endpoint",
            title="Discover MCP Endpoint",
            description="Discovers candidate MCP endpoint URLs for a company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "app": {"type": "string"},
                    "website": {"type": "string"},
                },
                "required": ["app", "website"],
            },
            outputSchema={
                "type": "object",
                "properties": {
                    "mcp_available": {"type": "boolean"},
                    "mcp_url": {"type": ["string", "null"]},
                },
                "required": ["mcp_available"],
            },
        )

    # ----------------------------------------------------------
    # Core: Enrich (sync, no probing — backward compat)
    # ----------------------------------------------------------

    def enrich(
        self,
        company: dict,
        markdown: str,
        research: AppResearch,
    ) -> AppResearch:
        """Enrich research with MCP availability clues (no HTTP probing)."""

        app_name = company.get("app") or company.get("App") or research.app_name
        website = (
            company.get("website")
            or company.get("Website")
            or company.get("website_hint")
            or research.website
        )

        markdown_urls = extract_mcp_urls(markdown)
        heuristic_urls = build_mcp_candidates(website)
        composio_match = self.composio.find_mcp_server(str(app_name))
        composio_url = composio_match.get("url") if composio_match else None

        candidate_urls = []
        if research.mcp_url:
            candidate_urls.append(research.mcp_url)
        candidate_urls.extend(markdown_urls)
        if composio_url:
            candidate_urls.append(composio_url)
        candidate_urls.extend(heuristic_urls)

        deduped_urls = list(dict.fromkeys([url for url in candidate_urls if url]))

        explicit_signal = bool(markdown_urls or composio_url or research.mcp_available)
        mcp_available = research.mcp_available or explicit_signal
        mcp_url = deduped_urls[0] if deduped_urls else research.mcp_url

        if composio_match:
            logger.info("Composio MCP match for %s: %s", app_name, composio_match)

        if self.mcp_sdk_available:
            logger.debug("MCP SDK is available for tool interoperability.")

        return research.model_copy(
            update={
                "mcp_available": mcp_available,
                "mcp_url": mcp_url,
            }
        )

    # ----------------------------------------------------------
    # Core: Full MCP Check (async, with HTTP probing)
    # ----------------------------------------------------------

    async def check_mcp(
        self,
        company: dict,
        markdown: str,
        research: AppResearch,
    ) -> AppResearch:
        """
        Full MCP existence check — separate graph node.

        1. Gathers candidate URLs from all sources
        2. Probes each URL via HTTP to verify reachability
        3. Updates research with verified mcp_available and mcp_url
        """

        app_name = company.get("app") or company.get("App") or research.app_name
        website = (
            company.get("website")
            or company.get("Website")
            or company.get("website_hint")
            or research.website
        )

        logger.info("MCP Checker: checking MCP for %s...", app_name)

        # ── Gather candidate URLs from all sources ──
        markdown_urls = extract_mcp_urls(markdown)
        heuristic_urls = build_mcp_candidates(website)
        composio_match = self.composio.find_mcp_server(str(app_name))
        composio_url = composio_match.get("url") if composio_match else None

        candidate_urls: list[str] = []
        if research.mcp_url:
            candidate_urls.append(research.mcp_url)
        candidate_urls.extend(markdown_urls)
        if composio_url:
            candidate_urls.append(composio_url)
        candidate_urls.extend(heuristic_urls)

        deduped_urls = list(dict.fromkeys([url for url in candidate_urls if url]))

        logger.info(
            "MCP Checker: %d candidate URLs for %s: %s",
            len(deduped_urls),
            app_name,
            deduped_urls[:5],
        )

        # ── Probe URLs to find a live MCP endpoint ──
        verified_url = None
        if deduped_urls:
            verified_url = await self._probe_urls(deduped_urls)

        # ── Determine final MCP status ──
        explicit_signal = bool(markdown_urls or composio_url or research.mcp_available)

        if verified_url:
            mcp_available = True
            mcp_url = verified_url
            logger.info(
                "MCP Checker: ✅ MCP FOUND for %s at %s",
                app_name,
                verified_url,
            )
        elif explicit_signal:
            # Evidence suggests MCP exists but couldn't probe (URL may require auth)
            mcp_available = True
            mcp_url = deduped_urls[0] if deduped_urls else research.mcp_url
            logger.info(
                "MCP Checker: ⚠️ MCP evidence found for %s but could not verify endpoint",
                app_name,
            )
        else:
            mcp_available = False
            mcp_url = None
            logger.info(
                "MCP Checker: ❌ No MCP found for %s",
                app_name,
            )

        if composio_match:
            logger.info("MCP Checker: Composio catalog match: %s", composio_match)

        return research.model_copy(
            update={
                "mcp_available": mcp_available,
                "mcp_url": mcp_url,
            }
        )

    # ----------------------------------------------------------
    # HTTP Probing
    # ----------------------------------------------------------

    async def _probe_urls(self, urls: list[str]) -> str | None:
        """
        Probe a list of candidate MCP URLs via HTTP HEAD/GET.

        Returns the first reachable URL, or None if none respond.
        """

        tasks = [self._probe_single_url(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for url, result in zip(urls, results):
            if isinstance(result, bool) and result:
                return url

        return None

    async def _probe_single_url(self, url: str) -> bool:
        """
        Check if a URL is reachable.

        Returns True if the server responds (any 2xx/3xx/4xx status).
        Returns False on connection errors, timeouts, or 5xx.
        We accept 4xx because MCP endpoints often require auth
        but the 401/403 proves the endpoint exists.
        """

        # Skip obviously invalid URLs
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False
        except Exception:
            return False

        timeout = aiohttp.ClientTimeout(total=self.PROBE_TIMEOUT)

        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                # Try HEAD first (lighter)
                try:
                    async with session.head(
                        url,
                        allow_redirects=True,
                        ssl=False,
                    ) as resp:
                        reachable = resp.status < 500
                        logger.debug(
                            "MCP probe HEAD %s → %d (reachable=%s)",
                            url,
                            resp.status,
                            reachable,
                        )
                        return reachable
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    pass

                # Fallback to GET if HEAD fails
                try:
                    async with session.get(
                        url,
                        allow_redirects=True,
                        ssl=False,
                    ) as resp:
                        reachable = resp.status < 500
                        logger.debug(
                            "MCP probe GET %s → %d (reachable=%s)",
                            url,
                            resp.status,
                            reachable,
                        )
                        return reachable
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    pass

        except Exception as exc:
            logger.debug("MCP probe failed for %s: %s", url, exc)

        return False
