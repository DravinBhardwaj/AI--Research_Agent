from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.logger import logger


class HumanReviewService:
    """
    Handles results that exhaust retry attempts with low confidence.

    When the validation loop cannot reach the confidence threshold
    after MAX retries, the result is saved to a separate failed.json
    file for human review rather than being silently saved as-is.
    """

    def __init__(self, filepath: str = "data/failed.json"):
        self.filepath = Path(filepath)
        self.filepath.parent.mkdir(parents=True, exist_ok=True)

        if not self.filepath.exists():
            self.filepath.write_text("[]", encoding="utf-8")

    def flag_for_review(
        self,
        company: dict[str, Any],
        research: Any,
        retry_count: int,
        reason: str = "Confidence below threshold after max retries",
    ) -> None:
        """Save a failed result for human review."""

        app_name = (
            company.get("app")
            or company.get("App")
            or company.get("name", "Unknown")
        )

        entry = {
            "app_name": app_name,
            "retry_count": retry_count,
            "reason": reason,
            "research": research.model_dump() if hasattr(research, "model_dump") else research,
        }

        data = self._load()
        data.append(entry)
        self._save(data)

        logger.warning(
            "Flagged %s for human review (retries=%d, reason=%s)",
            app_name,
            retry_count,
            reason,
        )

    def _load(self) -> list[dict]:
        with open(self.filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save(self, data: list[dict]) -> None:
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def get_pending_reviews(self) -> list[dict]:
        """Return all items pending human review."""
        return self._load()

    def clear(self) -> None:
        """Clear all pending reviews."""
        self._save([])
