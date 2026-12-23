"""Task summarization and prioritization service."""

from __future__ import annotations

from typing import Any, Dict, List

from platform.database import AutomationDB
from platform.services.llm_client import LLMClient


class TaskSummarizerService:
    """Aggregates action items and builds a prioritized executive task summary."""

    def __init__(self, db: AutomationDB, llm: LLMClient) -> None:
        self.db = db
        self.llm = llm

    def summarize(self) -> Dict[str, Any]:
        tasks = self.db.get_action_items(limit=200)
        high = [t for t in tasks if t["priority"] == "high"]
        medium = [t for t in tasks if t["priority"] == "medium"]
        low = [t for t in tasks if t["priority"] == "low"]
        pending = [t for t in tasks if t["status"] == "pending"]
        handled = [t for t in tasks if t["status"] != "pending"]

        priority_order = {"high": 0, "medium": 1, "low": 2}
        top_priorities: List[Dict[str, Any]] = sorted(
            tasks, key=lambda t: priority_order.get(t["priority"], 3)
        )[:5]

        fallback_summary = (
            f"Tracking {len(tasks)} total action items: {len(high)} high-priority, "
            f"{len(medium)} medium-priority, and {len(low)} low-priority. "
            f"{len(handled)} items have already been auto-replied or scheduled."
        )

        if tasks and self.llm.is_live_llm_available:
            titles = "\n".join(f"- [{t['priority'].upper()}] {t['title']} ({t['status']})" for t in top_priorities)
            exec_summary = self.llm.complete_text(
                "Summarize these business action items in 2-3 crisp executive sentences.",
                titles,
                fallback=fallback_summary,
            )
        else:
            exec_summary = fallback_summary

        return {
            "total_tasks": len(tasks),
            "high_priority": len(high),
            "medium_priority": len(medium),
            "low_priority": len(low),
            "pending_count": len(pending),
            "completed_or_handled_count": len(handled),
            "executive_summary": exec_summary,
            "top_priorities": top_priorities,
        }
