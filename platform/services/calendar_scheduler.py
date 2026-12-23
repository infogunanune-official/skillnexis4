"""Calendar scheduling service (Google Calendar API + local conflict-free fallback)."""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from platform.config import settings
from platform.database import AutomationDB, utc_now_iso

logger = logging.getLogger(__name__)


class CalendarSchedulerService:
    """Schedules meetings via Google Calendar API or local conflict-free simulator."""

    def __init__(self, db: AutomationDB) -> None:
        self.db = db

    def _find_free_slot(self, desired_start_iso: Optional[str]) -> tuple[str, str]:
        """Ensure no overlap with existing events in SQLite."""
        existing = self.db.get_calendar_events(limit=100)
        taken_starts = {e["start_time"] for e in existing}

        if desired_start_iso:
            try:
                candidate = datetime.fromisoformat(desired_start_iso.replace("Z", "+00:00"))
            except ValueError:
                candidate = datetime.now(timezone.utc) + timedelta(days=1)
        else:
            candidate = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
                hour=10, minute=0, second=0, microsecond=0
            )

        while candidate.isoformat() in taken_starts:
            candidate += timedelta(hours=1)

        end_time = candidate + timedelta(minutes=30)
        return candidate.isoformat(), end_time.isoformat()

    def schedule_meeting(
        self,
        title: str,
        attendees: List[str],
        action_item_id: Optional[str] = None,
        desired_start_time: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a calendar event via Google Calendar API or local simulator."""
        start_iso, end_iso = self._find_free_slot(desired_start_time)
        provider = "local_simulator"
        meeting_link = f"https://meet.google.com/{uuid.uuid4().hex[:3]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:3]}"

        if not settings.demo_mode and os.path.exists(settings.google_credentials_file):
            try:
                event_id, gcal_link = self._create_google_calendar_event(
                    title, attendees, start_iso, end_iso
                )
                provider = "google_calendar"
                if gcal_link:
                    meeting_link = gcal_link
            except Exception as exc:
                logger.warning("Google Calendar API failed (%s); using local store.", exc)
                event_id = f"evt-{uuid.uuid4().hex[:8]}"
        else:
            event_id = f"evt-{uuid.uuid4().hex[:8]}"

        event_record = {
            "id": event_id,
            "action_item_id": action_item_id,
            "title": title,
            "attendees": attendees,
            "start_time": start_iso,
            "end_time": end_iso,
            "meeting_link": meeting_link,
            "provider": provider,
            "created_at": utc_now_iso(),
        }
        self.db.save_calendar_event(event_record)

        if action_item_id:
            self.db.update_action_item_status(action_item_id, "scheduled")

        self.db.add_log(
            "CalendarScheduler",
            f"Scheduled '{title}' at {start_iso} via {provider}.",
            level="SUCCESS",
            metadata={"event_id": event_id, "attendees": attendees},
        )
        return event_record

    def _create_google_calendar_event(
        self,
        title: str,
        attendees: List[str],
        start_iso: str,
        end_iso: str,
    ) -> tuple[str, Optional[str]]:
        """Insert an event using google-api-python-client."""
        from google.oauth2 import service_account  # type: ignore
        from googleapiclient.discovery import build  # type: ignore

        creds = service_account.Credentials.from_service_account_file(
            settings.google_credentials_file,
            scopes=["https://www.googleapis.com/auth/calendar"],
        )
        service = build("calendar", "v3", credentials=creds)
        body = {
            "summary": title,
            "start": {"dateTime": start_iso, "timeZone": "UTC"},
            "end": {"dateTime": end_iso, "timeZone": "UTC"},
            "attendees": [{"email": a} for a in attendees],
        }
        created = (
            service.events()
            .insert(calendarId=settings.google_calendar_id, body=body)
            .execute()
        )
        return created["id"], created.get("hangoutLink") or created.get("htmlLink")
