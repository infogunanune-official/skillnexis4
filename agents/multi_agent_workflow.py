"""
Multi-Agent Workflow (CrewAI + LangChain)
-----------------------------------------
Demonstrates a coordinated 3-agent CrewAI workflow for automated
Business & Market Intelligence:
  1. Market & Web Researcher  -> gathers facts and competitive signals
  2. Operations Analyst       -> evaluates ROI, automation feasibility & risks
  3. Executive Strategist     -> produces a structured action plan
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from agents.web_research_agent import search_web_duckduckgo

logger = logging.getLogger(__name__)


@dataclass
class AgentStepLog:
    agent_role: str
    task_name: str
    output_preview: str


@dataclass
class WorkflowOutput:
    topic: str
    executive_brief: str
    steps: List[AgentStepLog] = field(default_factory=list)
    engine: str = "crewai"
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "executive_brief": self.executive_brief,
            "steps": [
                {
                    "agent_role": s.agent_role,
                    "task_name": s.task_name,
                    "output_preview": s.output_preview,
                }
                for s in self.steps
            ],
            "engine": self.engine,
            "timestamp": self.timestamp,
        }


class MultiAgentWorkflow:
    """Orchestrates a sequential CrewAI multi-agent pipeline with fallback."""

    def __init__(self, model_name: str = "gpt-4o-mini") -> None:
        self.model_name = os.getenv("OPENAI_MODEL", model_name)
        self.api_key = os.getenv("OPENAI_API_KEY", "")

    def _run_crewai(self, topic: str) -> WorkflowOutput:
        """Execute the 3-agent CrewAI workflow using LangChain tools."""
        from crewai import Agent, Crew, Process, Task
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI

        @tool("web_search_tool")
        def web_search_tool(query: str) -> str:
            """Search the web for industry benchmarks, competitors, and recent news."""
            results = search_web_duckduckgo(query, max_results=4)
            if not results:
                return "No external search results available; synthesize from domain knowledge."
            return "\n".join(f"- {r.title} ({r.url}): {r.snippet}" for r in results)

        llm = ChatOpenAI(
            model=self.model_name,
            temperature=0.3,
            api_key=self.api_key,
        )

        researcher = Agent(
            role="Market & Web Intelligence Researcher",
            goal=f"Collect accurate, up-to-date facts and benchmarks on: {topic}",
            backstory="Senior market researcher skilled at finding primary sources and industry trends.",
            tools=[web_search_tool],
            llm=llm,
            verbose=False,
        )

        analyst = Agent(
            role="AI Operations & ROI Analyst",
            goal="Evaluate automation opportunities, technical risks, and expected business impact.",
            backstory="Principal systems analyst specializing in workflow automation and cloud economics.",
            llm=llm,
            verbose=False,
        )

        strategist = Agent(
            role="Executive Strategy Writer",
            goal="Synthesize research and analysis into an actionable executive brief with next steps.",
            backstory="VP of Strategy who writes crisp, decision-ready memos for leadership.",
            llm=llm,
            verbose=False,
        )

        research_task = Task(
            description=(
                f"Research '{topic}'. Identify 3-5 key trends, tools, or market benchmarks "
                "using web_search_tool."
            ),
            expected_output="Bulleted research dossier with sources and key metrics.",
            agent=researcher,
        )

        analysis_task = Task(
            description=(
                "Using the research dossier, assess implementation feasibility, estimated ROI, "
                "integration requirements, and top 3 operational risks with mitigations."
            ),
            expected_output="Structured feasibility & risk assessment matrix.",
            agent=analyst,
            context=[research_task],
        )

        strategy_task = Task(
            description=(
                "Produce a polished Executive Brief containing: Executive Summary, "
                "Recommended Architecture, 30-60-90 Day Rollout Plan, and Success KPIs."
            ),
            expected_output="Markdown-formatted Executive Brief.",
            agent=strategist,
            context=[research_task, analysis_task],
        )

        crew = Crew(
            agents=[researcher, analyst, strategist],
            tasks=[research_task, analysis_task, strategy_task],
            process=Process.sequential,
            verbose=False,
        )

        final_result = str(crew.kickoff())

        steps = [
            AgentStepLog(
                agent_role=researcher.role,
                task_name="Market & Web Research",
                output_preview=str(research_task.output)[:300],
            ),
            AgentStepLog(
                agent_role=analyst.role,
                task_name="Feasibility & ROI Analysis",
                output_preview=str(analysis_task.output)[:300],
            ),
            AgentStepLog(
                agent_role=strategist.role,
                task_name="Executive Brief Synthesis",
                output_preview=final_result[:300],
            ),
        ]

        return WorkflowOutput(
            topic=topic,
            executive_brief=final_result,
            steps=steps,
            engine="crewai",
        )

    def _run_deterministic_fallback(self, topic: str) -> WorkflowOutput:
        """Offline/demo multi-agent simulation when CrewAI or API keys are unavailable."""
        sources = search_web_duckduckgo(topic, max_results=3)
        source_summary = (
            "\n".join(f"- {s.title}: {s.snippet}" for s in sources)
            if sources
            else "- Industry benchmark: AI workflow automation reduces manual triage time by 45-65%."
        )

        research_out = f"Collected {max(len(sources), 1)} intelligence signals for '{topic}'.\n{source_summary}"
        analysis_out = (
            "Feasibility: High. Recommended stack: FastAPI + LangChain + Serverless Cloud Functions. "
            "Key risks: API rate limits, PII handling, and calendar conflict edge cases."
        )
        brief = (
            f"# Executive Strategy Brief: {topic}\n\n"
            "## 1. Research Highlights\n"
            f"{source_summary}\n\n"
            "## 2. Feasibility & ROI Assessment\n"
            "- **Automation Potential:** High (email triage, response drafting, calendar scheduling)\n"
            "- **Estimated Time Savings:** 8–12 hours/week per knowledge worker\n"
            "- **Primary Mitigations:** Human-in-the-loop approval option, idempotent calendar booking, audit logging\n\n"
            "## 3. 30-60-90 Day Rollout\n"
            "- **Days 1–30:** Deploy email monitor + AI draft generator in shadow mode\n"
            "- **Days 31–60:** Enable Google Calendar auto-scheduling and weekly executive reports\n"
            "- **Days 61–90:** Scale to serverless cloud functions with real-time dashboard alerts\n"
        )

        return WorkflowOutput(
            topic=topic,
            executive_brief=brief,
            steps=[
                AgentStepLog("Market & Web Intelligence Researcher", "Market & Web Research", research_out[:300]),
                AgentStepLog("AI Operations & ROI Analyst", "Feasibility & ROI Analysis", analysis_out[:300]),
                AgentStepLog("Executive Strategy Writer", "Executive Brief Synthesis", brief[:300]),
            ],
            engine="deterministic-fallback",
        )

    def run(self, topic: str) -> WorkflowOutput:
        """Execute the multi-agent workflow for the given topic."""
        if self.api_key and not self.api_key.startswith("sk-your-"):
            try:
                return self._run_crewai(topic)
            except Exception as exc:
                logger.warning("CrewAI execution failed (%s); using fallback workflow.", exc)
        return self._run_deterministic_fallback(topic)


def main() -> None:
    topic = (
        " ".join(sys.argv[1:]).strip()
        or "Enterprise AI Assistant for Email Triage and Calendar Automation"
    )
    workflow = MultiAgentWorkflow()
    output = workflow.run(topic)
    print(json.dumps(output.to_dict(), indent=2))


if __name__ == "__main__":
    main()
