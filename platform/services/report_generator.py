"""Weekly executive report generator service."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from platform.database import AutomationDB, utc_now_iso
from platform.services.llm_client import LLMClient


class ReportGeneratorService:
    """Generates weekly operational & productivity reports in Markdown."""

    def __init__(self, db: AutomationDB, llm: LLMClient) -> None:
        self.db = db
        self.llm = llm

    def generate_weekly_report(self) -> Dict[str, Any]:
        counts = self.db.get_counts()
        tasks = self.db.get_action_items(limit=50)
        events = self.db.get_calendar_events(limit=20)

        now = datetime.now(timezone.utc)
        period_start = (now - timedelta(days=7)).date().isoformat()
        period_end = now.date().isoformat()

        emails_processed = counts["emails"]
        responses_generated = counts["responses"]
        meetings_scheduled = counts["calendar_events"]
        tasks_summarized = counts["action_items"]
        estimated_hours_saved = round(
            emails_processed * 0.15 + responses_generated * 0.25 + meetings_scheduled * 0.2,
            2,
        )

        top_tasks_md = "\n".join(
            f"- **[{t['priority'].upper()}]** {t['title']} — `{t['status']}`"
            for t in tasks[:6]
        ) or "- No tasks recorded yet."

        events_md = "\n".join(
            f"- **{e['title']}** (`{e['start_time']}`) — [Join Link]({e['meeting_link']})"
            for e in events[:5]
        ) or "- No meetings scheduled yet."

        fallback_md = (
            f"# Weekly AI Automation Executive Report\n"
            f"**Period:** {period_start} to {period_end}\n\n"
            f"## Key Metrics\n"
            f"- **Emails Processed:** {emails_processed}\n"
            f"- **AI Responses Generated:** {responses_generated}\n"
            f"- **Meetings Scheduled:** {meetings_scheduled}\n"
            f"- **Action Items Tracked:** {tasks_summarized}\n"
            f"- **Estimated Time Saved:** {estimated_hours_saved} hours\n\n"
            f"## Priority Action Items\n{top_tasks_md}\n\n"
            f"## Upcoming Scheduled Meetings\n{events_md}\n"
        )

        markdown_report = self.llm.complete_text(
            "Enhance this weekly automation executive report while preserving all exact metrics and Markdown sections.",
            fallback_md,
            fallback=fallback_md,
        )

        report = {
            "id": f"rep-{uuid.uuid4().hex[:8]}",
            "period_start": period_start,
            "period_end": period_end,
            "emails_processed": emails_processed,
            "responses_generated": responses_generated,
            "meetings_scheduled": meetings_scheduled,
            "tasks_summarized": tasks_summarized,
            "estimated_hours_saved": estimated_hours_saved,
            "markdown_report": markdown_report,
            "created_at": utc_now_iso(),
        }
        self.db.save_weekly_report(report)
        self.db.add_log(
            "ReportGenerator",
            f"Generated weekly report {report['id']} ({estimated_hours_saved}h saved).",
            level="SUCCESS",
            metadata={"report_id": report["id"]},
        )
        return report
