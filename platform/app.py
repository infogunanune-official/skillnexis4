"""FastAPI backend for the AI Business Automation Platform."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from agents.multi_agent_workflow import MultiAgentWorkflow
from agents.web_research_agent import WebResearchAgent
from platform.config import settings
from platform.database import AutomationDB, utc_now_iso
from platform.models import (
    PipelineRunResult,
    ResearchQueryRequest,
    WorkflowQueryRequest,
)
from platform.services import (
    CalendarSchedulerService,
    EmailMonitorService,
    LLMClient,
    ReportGeneratorService,
    ResponseGeneratorService,
    TaskSummarizerService,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = BASE_DIR / "dashboard"

db = AutomationDB()
llm_client = LLMClient()
email_service = EmailMonitorService(db, llm_client)
response_service = ResponseGeneratorService(db, llm_client)
calendar_service = CalendarSchedulerService(db)
task_service = TaskSummarizerService(db, llm_client)
report_service = ReportGeneratorService(db, llm_client)


def execute_automation_pipeline() -> PipelineRunResult:
    """Run one full cycle: ingest emails -> extract tasks -> draft replies -> schedule meetings."""
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    started_at = utc_now_iso()
    db.add_log("Pipeline", f"Starting automation cycle {run_id}.", level="INFO")

    new_emails = email_service.fetch_new_emails()
    all_extracted: int = 0
    responses_created: int = 0
    meetings_created: int = 0

    for msg in new_emails:
        items = email_service.extract_action_items(msg)
        all_extracted += len(items)

        response_service.generate_response(msg, items)
        responses_created += 1

        for item in items:
            if item.get("requires_meeting"):
                calendar_service.schedule_meeting(
                    title=item["title"],
                    attendees=[msg["sender"]],
                    action_item_id=item["id"],
                    desired_start_time=item.get("suggested_meeting_time"),
                )
                meetings_created += 1

    if db.get_counts()["weekly_reports"] == 0 or new_emails:
        report_service.generate_weekly_report()

    finished_at = utc_now_iso()
    db.add_log(
        "Pipeline",
        (
            f"Completed {run_id}: {len(new_emails)} emails, {all_extracted} tasks, "
            f"{responses_created} replies, {meetings_created} meetings."
        ),
        level="SUCCESS",
        metadata={"run_id": run_id},
    )
    return PipelineRunResult(
        run_id=run_id,
        emails_ingested=len(new_emails),
        action_items_extracted=all_extracted,
        responses_generated=responses_created,
        meetings_scheduled=meetings_created,
        status="completed",
        started_at=started_at,
        finished_at=finished_at,
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.demo_mode and db.get_counts()["emails"] == 0:
        execute_automation_pipeline()
    yield


app = FastAPI(
    title="SkillNexis AI Business Automation Platform",
    version="1.0.0",
    description="End-to-end AI assistant for email monitoring, auto-responses, calendar scheduling, task summaries, and weekly reporting.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if DASHBOARD_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(DASHBOARD_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_dashboard() -> FileResponse:
    index_file = DASHBOARD_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Dashboard UI not found.")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "demo_mode": settings.demo_mode,
        "live_llm": llm_client.is_live_llm_available,
        "timestamp": utc_now_iso(),
    }


@app.get("/api/status")
def platform_status() -> Dict[str, Any]:
    counts = db.get_counts()
    return {
        "service": "SkillNexis AI Automation Platform",
        "status": "operational",
        "demo_mode": settings.demo_mode,
        "live_llm": llm_client.is_live_llm_available,
        "counts": counts,
        "task_summary": task_service.summarize(),
        "timestamp": utc_now_iso(),
    }


@app.post("/api/pipeline/run", response_model=PipelineRunResult)
def run_pipeline() -> PipelineRunResult:
    return execute_automation_pipeline()


@app.get("/api/emails")
def list_emails() -> Dict[str, Any]:
    return {"emails": db.get_emails(limit=50)}


@app.get("/api/tasks")
def list_tasks() -> Dict[str, Any]:
    return {
        "tasks": db.get_action_items(limit=100),
        "summary": task_service.summarize(),
    }


@app.patch("/api/tasks/{task_id}/complete")
def complete_task(task_id: str) -> Dict[str, str]:
    db.update_action_item_status(task_id, "completed")
    db.add_log("Tasks", f"Marked task {task_id} as completed.", level="INFO")
    return {"status": "completed", "task_id": task_id}


@app.get("/api/responses")
def list_responses() -> Dict[str, Any]:
    return {"responses": db.get_responses(limit=50)}


@app.get("/api/calendar")
def list_calendar_events() -> Dict[str, Any]:
    return {"events": db.get_calendar_events(limit=50)}


@app.get("/api/reports")
def list_reports() -> Dict[str, Any]:
    return {"reports": db.get_weekly_reports(limit=20)}


@app.post("/api/reports/generate")
def generate_report() -> Dict[str, Any]:
    return report_service.generate_weekly_report()


@app.get("/api/logs")
def list_logs(limit: int = 50) -> Dict[str, Any]:
    return {"logs": db.get_logs(limit=limit)}


@app.post("/api/agents/research")
def run_web_research(req: ResearchQueryRequest) -> Dict[str, Any]:
    agent = WebResearchAgent()
    result = agent.research(req.question)
    db.add_log(
        "WebResearchAgent",
        f"Answered research query: {req.question[:80]}",
        level="INFO",
        metadata={"model": result.model_used, "sources": len(result.sources)},
    )
    return result.to_dict()


@app.post("/api/agents/workflow")
def run_multi_agent_workflow(req: WorkflowQueryRequest) -> Dict[str, Any]:
    workflow = MultiAgentWorkflow()
    output = workflow.run(req.topic)
    db.add_log(
        "MultiAgentWorkflow",
        f"Completed CrewAI workflow for: {req.topic[:80]}",
        level="SUCCESS",
        metadata={"engine": output.engine},
    )
    return output.to_dict()
