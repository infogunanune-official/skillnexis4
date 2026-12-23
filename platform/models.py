"""Pydantic domain models for the AI Business Automation Platform."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


Priority = Literal["high", "medium", "low"]
TaskStatus = Literal["pending", "replied", "scheduled", "completed"]
LogLevel = Literal["INFO", "WARNING", "ERROR", "SUCCESS"]


class EmailMessage(BaseModel):
    id: str
    sender: str
    sender_name: str
    subject: str
    body: str
    received_at: str
    processed: bool = False


class ActionItem(BaseModel):
    id: str
    email_id: str
    title: str
    description: str
    priority: Priority = "medium"
    status: TaskStatus = "pending"
    requires_meeting: bool = False
    suggested_meeting_time: Optional[str] = None
    due_date: Optional[str] = None
    created_at: str


class AutoResponse(BaseModel):
    id: str
    email_id: str
    recipient: str
    subject: str
    body: str
    tone: str = "professional"
    confidence: float = 0.92
    status: Literal["draft", "sent"] = "sent"
    created_at: str


class CalendarEvent(BaseModel):
    id: str
    action_item_id: Optional[str] = None
    title: str
    attendees: List[str] = Field(default_factory=list)
    start_time: str
    end_time: str
    meeting_link: str
    provider: Literal["google_calendar", "local_simulator"] = "local_simulator"
    created_at: str


class TaskSummary(BaseModel):
    total_tasks: int
    high_priority: int
    medium_priority: int
    low_priority: int
    pending_count: int
    completed_or_handled_count: int
    executive_summary: str
    top_priorities: List[ActionItem]


class WeeklyReport(BaseModel):
    id: str
    period_start: str
    period_end: str
    emails_processed: int
    responses_generated: int
    meetings_scheduled: int
    tasks_summarized: int
    estimated_hours_saved: float
    markdown_report: str
    created_at: str


class AutomationLog(BaseModel):
    id: Optional[int] = None
    component: str
    level: LogLevel = "INFO"
    message: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str


class PipelineRunResult(BaseModel):
    run_id: str
    emails_ingested: int
    action_items_extracted: int
    responses_generated: int
    meetings_scheduled: int
    status: Literal["completed", "partial", "failed"]
    started_at: str
    finished_at: str


class ResearchQueryRequest(BaseModel):
    question: str = Field(..., min_length=3)


class WorkflowQueryRequest(BaseModel):
    topic: str = Field(..., min_length=3)
