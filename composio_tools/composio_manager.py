from __future__ import annotations
from typing import Any
from services.logger import logger


class ComposioManager:
    """
    Safe wrapper around Composio MCP APIs.

    The manager is intentionally defensive:
    - If API key is missing, integration is disabled.
    - If API calls fail, callers get None instead of hard failure.
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key
        self.enabled = bool(api_key)
        self._client = None

        if not self.enabled:
            logger.info("Composio integration disabled: COMPOSIO_API_KEY not configured.")
            return

        try:
            # pyrefly: ignore [missing-import]
            from composio import Composio

            self._client = Composio(api_key=api_key)
            logger.info("Composio integration enabled.")
        except Exception as exc:
            logger.warning("Unable to initialize Composio client: %s", exc)
            self.enabled = False
            self._client = None

    def find_mcp_server(self, app_name: str) -> dict[str, Any] | None:
        """
        Search Composio MCP catalog for an app.

        Returns a normalized dict when found:
        {
            "name": str,
            "url": str | None,
            "app_key": str | None,
            "source": "composio"
        }
        """

        if not self.enabled or not self._client or not app_name:
            return None

        try:
            response = self._client.client.mcp.list(name=app_name, limit=5)
            records = self._extract_records(response)
            if not records:
                return None

            best = self._pick_best_record(records, app_name)
            if not best:
                return None

            return {
                "name": self._safe_get(best, "name") or app_name,
                "url": self._safe_get(best, "url")
                or self._safe_get(best, "endpoint")
                or self._safe_get(best, "mcp_url")
                or self._safe_get(best, "server_url"),
                "app_key": self._safe_get(best, "appKey")
                or self._safe_get(best, "app_key")
                or self._safe_get(best, "slug"),
                "source": "composio",
            }
        except Exception as exc:
            logger.warning("Composio MCP lookup failed for %s: %s", app_name, exc)
            return None

    def _extract_records(self, response: Any) -> list[dict[str, Any]]:
        if response is None:
            return []

        payload = self._to_dict(response)
        for key in ("items", "data", "results", "mcp", "servers"):
            value = payload.get(key)
            if isinstance(value, list):
                return [self._to_dict(item) for item in value]

        if isinstance(payload, list):
            return [self._to_dict(item) for item in payload]

        if payload:
            return [payload]

        return []

    def _pick_best_record(self, records: list[dict[str, Any]], app_name: str) -> dict[str, Any] | None:
        app_name_lower = app_name.lower().strip()

        for record in records:
            name = str(self._safe_get(record, "name") or "").lower().strip()
            if name == app_name_lower:
                return record

        for record in records:
            name = str(self._safe_get(record, "name") or "").lower()
            if app_name_lower and app_name_lower in name:
                return record

        return records[0] if records else None

    @staticmethod
    def _safe_get(payload: dict[str, Any], key: str) -> Any:
        if not isinstance(payload, dict):
            return None
        return payload.get(key)

    @staticmethod
    def _to_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if hasattr(value, "model_dump"):
            return value.model_dump()
        if hasattr(value, "dict"):
            return value.dict()
        if hasattr(value, "__dict__"):
            return {
                k: v
                for k, v in vars(value).items()
                if not k.startswith("_")
            }
        return {}
