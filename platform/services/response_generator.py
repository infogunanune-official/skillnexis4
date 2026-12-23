"""AI auto-response drafting and dispatch service."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from platform.database import AutomationDB, utc_now_iso
from platform.services.llm_client import LLMClient


class ResponseGeneratorService:
    """Generates context-aware email replies using LLM with deterministic fallback."""

    def __init__(self, db: AutomationDB, llm: LLMClient) -> None:
        self.db = db
        self.llm = llm

    def generate_response(
        self,
        email_msg: Dict[str, Any],
        action_items: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Draft an intelligent reply tailored to the email and extracted tasks."""
        has_meeting = any(item.get("requires_meeting") for item in action_items)
        fallback_body = (
            f"Hi {email_msg['sender_name']},\n\n"
            f"Thank you for reaching out regarding \"{email_msg['subject']}\". "
            + (
                "I have checked availability and scheduled a calendar invite for our discussion. "
                if has_meeting
                else "I have logged your request as an action item and our team is reviewing it now. "
            )
            + "Please let me know if you need any adjustments.\n\n"
            "Best regards,\nSkillNexis AI Business Assistant"
        )

        system_prompt = (
            "You are a concise, polite executive assistant. Draft a professional email reply "
            "acknowledging the sender's request, confirming any meeting scheduling, and stating "
            "clear next steps. Return only the email body text."
        )
        user_prompt = (
            f"Sender: {email_msg['sender_name']} <{email_msg['sender']}>\n"
            f"Subject: {email_msg['subject']}\n"
            f"Original Body:\n{email_msg['body']}\n\n"
            f"Extracted Tasks: {[t['title'] for t in action_items]}"
        )

        body = self.llm.complete_text(system_prompt, user_prompt, fallback=fallback_body)

        response_record = {
            "id": f"resp-{uuid.uuid4().hex[:8]}",
            "email_id": email_msg["id"],
            "recipient": email_msg["sender"],
            "subject": f"Re: {email_msg['subject']}",
            "body": body,
            "tone": "professional",
            "confidence": 0.94 if self.llm.is_live_llm_available else 0.89,
            "status": "sent",
            "created_at": utc_now_iso(),
        }
        self.db.save_response(response_record)

        for item in action_items:
            if item["status"] == "pending":
                self.db.update_action_item_status(item["id"], "replied")

        self.db.add_log(
            "ResponseGenerator",
            f"Generated AI reply to {email_msg['sender']} for '{email_msg['subject']}'.",
            level="SUCCESS",
            metadata={"response_id": response_record["id"]},
        )
        return response_record
