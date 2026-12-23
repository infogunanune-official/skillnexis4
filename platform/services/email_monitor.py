"""Email monitoring and AI action-item extraction service."""

from __future__ import annotations

import email as std_email
import imaplib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from typing import Any, Dict, List

from platform.config import settings
from platform.database import AutomationDB, utc_now_iso
from platform.services.llm_client import LLMClient

logger = logging.getLogger(__name__)


def _sample_demo_emails() -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc)
    return [
        {
            "id": "demo-email-001",
            "sender": "sarah.chen@acmecorp.com",
            "sender_name": "Sarah Chen",
            "subject": "Urgent: Q4 Cloud Migration Architecture Review",
            "body": (
                "Hi team,\n\nWe need to finalize the AWS Lambda & Cloud Run failover plan "
                "before Friday. Can we schedule a 30-minute architecture review meeting "
                "tomorrow at 10:00 AM UTC? Also please send over the updated cost estimate.\n\n"
                "Best,\nSarah"
            ),
            "received_at": (now - timedelta(hours=3)).isoformat(),
            "processed": False,
        },
        {
            "id": "demo-email-002",
            "sender": "marcus.vance@northstar.io",
            "sender_name": "Marcus Vance",
            "subject": "Enterprise AI Pilot — Security & SLA Questionnaire",
            "body": (
                "Hello,\n\nOur InfoSec team reviewed your proposal and has 4 follow-up questions "
                "about SOC2 compliance and data retention. Please reply with your security "
                "whitepaper by Thursday so we can greenlight the contract.\n\nThanks,\nMarcus"
            ),
            "received_at": (now - timedelta(hours=2)).isoformat(),
            "processed": False,
        },
        {
            "id": "demo-email-003",
            "sender": "elena.rostova@vertexlabs.ai",
            "sender_name": "Elena Rostova",
            "subject": "Partnership Sync: Multi-Agent Workflow Integration",
            "body": (
                "Hi there,\n\nLoved your CrewAI demo! Let's book a 45-minute technical sync "
                "next Tuesday at 14:00 UTC to align on API schemas and webhook retries.\n\n"
                "Cheers,\nElena"
            ),
            "received_at": (now - timedelta(hours=1)).isoformat(),
            "processed": False,
        },
        {
            "id": "demo-email-004",
            "sender": "ops-alerts@skillnexis.ai",
            "sender_name": "Ops Monitoring",
            "subject": "Weekly KPI Digest & Billing Threshold Notice",
            "body": (
                "Automated notice: API usage reached 72% of monthly quota. "
                "No immediate action required, but please include this metric in the weekly report."
            ),
            "received_at": (now - timedelta(minutes=25)).isoformat(),
            "processed": False,
        },
    ]


class EmailMonitorService:
    """Fetches unread emails (IMAP or Demo) and extracts structured action items."""

    def __init__(self, db: AutomationDB, llm: LLMClient) -> None:
        self.db = db
        self.llm = llm

    def fetch_new_emails(self) -> List[Dict[str, Any]]:
        """Fetch unprocessed emails from IMAP or demo inbox."""
        if not settings.demo_mode and settings.email_password:
            try:
                return self._fetch_imap_emails()
            except Exception as exc:
                logger.error("IMAP fetch failed (%s); falling back to demo inbox.", exc)
                self.db.add_log(
                    "EmailMonitor",
                    f"IMAP fetch failed ({exc}); used demo fallback.",
                    level="WARNING",
                )

        new_emails: List[Dict[str, Any]] = []
        for msg in _sample_demo_emails():
            if not self.db.email_exists(msg["id"]):
                self.db.upsert_email(msg)
                new_emails.append(msg)
        return new_emails

    def _fetch_imap_emails(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Connect to IMAP server over SSL and read unread messages."""
        fetched: List[Dict[str, Any]] = []
        with imaplib.IMAP4_SSL(settings.email_imap_host, settings.email_imap_port) as mail:
            mail.login(settings.email_address, settings.email_password)
            mail.select("INBOX")
            _, data = mail.search(None, "UNSEEN")
            msg_ids = data[0].split()[-limit:]
            for raw_id in msg_ids:
                _, msg_data = mail.fetch(raw_id, "(RFC822)")
                raw_bytes = msg_data[0][1]
                parsed = std_email.message_from_bytes(raw_bytes)
                subject_parts = decode_header(parsed.get("Subject", "No Subject"))
                subject = "".join(
                    p.decode(enc or "utf-8") if isinstance(p, bytes) else str(p)
                    for p, enc in subject_parts
                )
                sender = parsed.get("From", "unknown@example.com")
                body = ""
                if parsed.is_multipart():
                    for part in parsed.walk():
                        if part.get_content_type() == "text/plain":
                            body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                            break
                else:
                    body = parsed.get_payload(decode=True).decode("utf-8", errors="ignore")

                email_id = f"imap-{raw_id.decode()}"
                if not self.db.email_exists(email_id):
                    record = {
                        "id": email_id,
                        "sender": sender,
                        "sender_name": sender.split("<")[0].strip() or sender,
                        "subject": subject,
                        "body": body.strip(),
                        "received_at": utc_now_iso(),
                        "processed": False,
                    }
                    self.db.upsert_email(record)
                    fetched.append(record)
        return fetched

    def extract_action_items(self, email_msg: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Use LLM (or heuristic fallback) to extract action items from an email."""
        heuristic = self._heuristic_extract(email_msg)
        system_prompt = (
            "You are an AI executive assistant. Extract concrete action items from the email. "
            "Return JSON with key 'action_items' containing a list of objects with keys: "
            "title, description, priority ('high'|'medium'|'low'), requires_meeting (bool), "
            "suggested_meeting_time (ISO-8601 string or null), due_date (ISO-8601 date or null)."
        )
        user_prompt = (
            f"From: {email_msg['sender_name']} <{email_msg['sender']}>\n"
            f"Subject: {email_msg['subject']}\n"
            f"Body:\n{email_msg['body']}"
        )
        parsed = self.llm.complete_json(system_prompt, user_prompt, fallback=heuristic)
        raw_items = parsed.get("action_items", heuristic["action_items"])

        saved_items: List[Dict[str, Any]] = []
        for raw in raw_items:
            item = {
                "id": f"task-{uuid.uuid4().hex[:8]}",
                "email_id": email_msg["id"],
                "title": raw.get("title", email_msg["subject"]),
                "description": raw.get("description", email_msg["body"][:200]),
                "priority": raw.get("priority", "medium"),
                "status": "pending",
                "requires_meeting": bool(raw.get("requires_meeting", False)),
                "suggested_meeting_time": raw.get("suggested_meeting_time"),
                "due_date": raw.get("due_date"),
                "created_at": utc_now_iso(),
            }
            self.db.save_action_item(item)
            saved_items.append(item)

        email_msg["processed"] = True
        self.db.upsert_email(email_msg)
        self.db.add_log(
            "EmailMonitor",
            f"Extracted {len(saved_items)} action item(s) from '{email_msg['subject']}'.",
            level="SUCCESS",
            metadata={"email_id": email_msg["id"], "count": len(saved_items)},
        )
        return saved_items

    @staticmethod
    def _heuristic_extract(email_msg: Dict[str, Any]) -> Dict[str, Any]:
        text = f"{email_msg['subject']} {email_msg['body']}".lower()
        priority = "high" if any(k in text for k in ("urgent", "friday", "sla", "security")) else "medium"
        if "no immediate action" in text:
            priority = "low"

        requires_meeting = any(
            k in text for k in ("schedule", "meeting", "sync", "book a", "review")
        )
        tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )
        return {
            "action_items": [
                {
                    "title": email_msg["subject"].replace("Urgent:", "").strip(),
                    "description": email_msg["body"].splitlines()[2]
                    if len(email_msg["body"].splitlines()) > 2
                    else email_msg["body"][:180],
                    "priority": priority,
                    "requires_meeting": requires_meeting,
                    "suggested_meeting_time": tomorrow.isoformat() if requires_meeting else None,
                    "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat(),
                }
            ]
        }
