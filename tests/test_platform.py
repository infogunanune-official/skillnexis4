"""Unit and integration tests for SkillNexis AI Automation Platform."""

from __future__ import annotations

import os
import tempfile
from fastapi.testclient import TestClient

# Ensure isolated temporary SQLite database during test runs
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_PATH"] = _tmp_db.name
os.environ["DEMO_MODE"] = "true"

from agents.multi_agent_workflow import MultiAgentWorkflow
from agents.web_research_agent import WebResearchAgent
from cloud_functions.main import gcf_automation_handler, lambda_handler
from platform.app import app


def test_health_and_status_endpoints() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"

        status = client.get("/api/status")
        assert status.status_code == 200
        data = status.json()
        assert data["counts"]["emails"] >= 4
        assert data["counts"]["action_items"] >= 4
        assert data["counts"]["responses"] >= 4
        assert data["counts"]["calendar_events"] >= 2


def test_pipeline_and_task_completion() -> None:
    with TestClient(app) as client:
        run_res = client.post("/api/pipeline/run")
        assert run_res.status_code == 200
        assert run_res.json()["status"] == "completed"

        tasks_res = client.get("/api/tasks")
        assert tasks_res.status_code == 200
        tasks = tasks_res.json()["tasks"]
        assert len(tasks) > 0

        first_id = tasks[0]["id"]
        patch_res = client.patch(f"/api/tasks/{first_id}/complete")
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "completed"


def test_weekly_report_generation() -> None:
    with TestClient(app) as client:
        rep_res = client.post("/api/reports/generate")
        assert rep_res.status_code == 200
        rep = rep_res.json()
        assert "Weekly AI Automation Executive Report" in rep["markdown_report"]
        assert rep["estimated_hours_saved"] >= 0


def test_web_research_agent_and_multi_agent_workflow() -> None:
    agent = WebResearchAgent()
    research_out = agent.research("AI agent orchestration best practices")
    assert research_out.question
    assert research_out.answer

    workflow = MultiAgentWorkflow()
    wf_out = workflow.run("Automating enterprise email triage")
    assert wf_out.executive_brief
    assert len(wf_out.steps) == 3


def test_cloud_function_handlers() -> None:
    aws_res = lambda_handler({}, None)
    assert aws_res["statusCode"] == 200

    body, status_code, headers = gcf_automation_handler(None)
    assert status_code == 200
    assert headers["Content-Type"] == "application/json"
    assert "run_id" in body
