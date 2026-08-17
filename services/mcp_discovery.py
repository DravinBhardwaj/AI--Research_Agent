from __future__ import annotations

import re
from urllib.parse import urlparse


_MCP_URL_PATTERN = re.compile(
    r"https?://(?:[^\s)]*\.)?mcp[^\s)]*"   # mcp in subdomain: https://mcp.foo.com
    r"|https?://[^\s)]+/[^\s)]*mcp[^\s)]*", # mcp in path: https://foo.com/mcp
    re.IGNORECASE,
)


def normalize_website(website: str) -> str:
    if not website:
        return ""

    website = website.strip()
    if not website:
        return ""

    if website.startswith("http://") or website.startswith("https://"):
        return website.rstrip("/")

    return f"https://{website.rstrip('/')}"


def extract_mcp_urls(markdown: str) -> list[str]:
    if not markdown:
        return []

    return list(dict.fromkeys(_MCP_URL_PATTERN.findall(markdown)))


def build_mcp_candidates(website: str) -> list[str]:
    base = normalize_website(website)
    if not base:
        return []

    parsed = urlparse(base)
    root = f"{parsed.scheme}://{parsed.netloc}"

    candidates = [
        f"{root}/mcp",
        f"{root}/.well-known/mcp",
        f"{root}/api/mcp",
        f"{root}/docs/mcp",
    ]

    return list(dict.fromkeys(candidates))
