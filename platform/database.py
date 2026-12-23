"""SQLite persistence layer for emails, tasks, responses, events, reports, and logs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

from platform.config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AutomationDB:
    """Lightweight SQLite store for automation state and audit logs."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or settings.db_path
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS emails (
                    id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    sender_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    processed INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS action_items (
                    id TEXT PRIMARY KEY,
                    email_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    requires_meeting INTEGER DEFAULT 0,
                    suggested_meeting_time TEXT,
                    due_date TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS responses (
                    id TEXT PRIMARY KEY,
                    email_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    tone TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    action_item_id TEXT,
                    title TEXT NOT NULL,
                    attendees TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    meeting_link TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS weekly_reports (
                    id TEXT PRIMARY KEY,
                    period_start TEXT NOT NULL,
                    period_end TEXT NOT NULL,
                    emails_processed INTEGER NOT NULL,
                    responses_generated INTEGER NOT NULL,
                    meetings_scheduled INTEGER NOT NULL,
                    tasks_summarized INTEGER NOT NULL,
                    estimated_hours_saved REAL NOT NULL,
                    markdown_report TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS automation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def add_log(
        self,
        component: str,
        message: str,
        level: str = "INFO",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO automation_logs (component, level, message, metadata, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (component, level, message, json.dumps(metadata or {}), utc_now_iso()),
            )

    def get_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM automation_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["metadata"] = json.loads(d["metadata"])
                result.append(d)
            return result

    def upsert_email(self, email: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO emails (id, sender, sender_name, subject, body, received_at, processed)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET processed = excluded.processed
                """,
                (
                    email["id"],
                    email["sender"],
                    email["sender_name"],
                    email["subject"],
                    email["body"],
                    email["received_at"],
                    1 if email.get("processed") else 0,
                ),
            )

    def get_emails(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM emails ORDER BY received_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [
                {**dict(r), "processed": bool(r["processed"])} for r in rows
            ]

    def email_exists(self, email_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM emails WHERE id = ?", (email_id,)
            ).fetchone()
            return row is not None

    def save_action_item(self, item: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO action_items
                (id, email_id, title, description, priority, status, requires_meeting, suggested_meeting_time, due_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"],
                    item["email_id"],
                    item["title"],
                    item["description"],
                    item["priority"],
                    item["status"],
                    1 if item.get("requires_meeting") else 0,
                    item.get("suggested_meeting_time"),
                    item.get("due_date"),
                    item["created_at"],
                ),
            )

    def get_action_items(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM action_items ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [
                {**dict(r), "requires_meeting": bool(r["requires_meeting"])} for r in rows
            ]

    def update_action_item_status(self, item_id: str, status: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE action_items SET status = ? WHERE id = ?", (status, item_id)
            )

    def save_response(self, resp: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO responses
                (id, email_id, recipient, subject, body, tone, confidence, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resp["id"],
                    resp["email_id"],
                    resp["recipient"],
                    resp["subject"],
                    resp["body"],
                    resp["tone"],
                    resp["confidence"],
                    resp["status"],
                    resp["created_at"],
                ),
            )

    def get_responses(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM responses ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_calendar_event(self, event: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO calendar_events
                (id, action_item_id, title, attendees, start_time, end_time, meeting_link, provider, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["id"],
                    event.get("action_item_id"),
                    event["title"],
                    json.dumps(event.get("attendees", [])),
                    event["start_time"],
                    event["end_time"],
                    event["meeting_link"],
                    event["provider"],
                    event["created_at"],
                ),
            )

    def get_calendar_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM calendar_events ORDER BY start_time ASC LIMIT ?", (limit,)
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["attendees"] = json.loads(d["attendees"])
                result.append(d)
            return result

    def save_weekly_report(self, report: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO weekly_reports
                (id, period_start, period_end, emails_processed, responses_generated,
                 meetings_scheduled, tasks_summarized, estimated_hours_saved, markdown_report, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report["id"],
                    report["period_start"],
                    report["period_end"],
                    report["emails_processed"],
                    report["responses_generated"],
                    report["meetings_scheduled"],
                    report["tasks_summarized"],
                    report["estimated_hours_saved"],
                    report["markdown_report"],
                    report["created_at"],
                ),
            )

    def get_weekly_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM weekly_reports ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_counts(self) -> Dict[str, int]:
        with self._conn() as conn:
            tables = [
                "emails",
                "action_items",
                "responses",
                "calendar_events",
                "weekly_reports",
                "automation_logs",
            ]
            counts: Dict[str, int] = {}
            for t in tables:
                row = conn.execute(f"SELECT COUNT(*) AS c FROM {t}").fetchone()
                counts[t] = int(row["c"]) if row else 0
            return counts
