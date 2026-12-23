# SkillNexis AI Automation Platform (Week 4)

A complete **AI Agents, Multi-Agent Workflows, Cloud Function Deployment, and Business Automation Platform** featuring:

1. **Web Research AI Agent** (`agents/web_research_agent.py`) — Searches the web and answers research questions with citations using LangChain + DuckDuckGo/Tavily.
2. **Multi-Agent Workflow** (`agents/multi_agent_workflow.py`) — CrewAI & LangChain multi-agent pipeline (Researcher -> Analyst -> Executive Strategist) for automated competitive & market intelligence.
3. **Cloud Function Deployment** (`cloud_functions/`) — Serverless Python automation deployable to **AWS Lambda** (SAM/ZIP) and **Google Cloud Functions** (Gen2 HTTP/PubSub).
4. **AI Business Assistant Platform** (`platform/`) — End-to-end automation service that:
   - Monitors incoming emails for action items and meeting requests
   - Auto-generates context-aware AI email responses
   - Schedules meetings via Google Calendar API (with local fallback)
   - Creates prioritized task summaries
   - Generates weekly executive reports
   - Persists state & audit logs in SQLite via FastAPI
5. **Web Monitoring Dashboard** (`dashboard/`) — Real-time UI to monitor automation status, pipeline runs, action items, scheduled meetings, weekly reports, and live execution logs.
6. **Architecture & Documentation** (`docs/ARCHITECTURE.md`) — Full technical documentation with Mermaid architecture, sequence, and deployment diagrams.

---

## Project Structure

```text
skillnexis4/
├── agents/
│   ├── __init__.py
│   ├── web_research_agent.py       # Web-searching AI research agent
│   └── multi_agent_workflow.py     # CrewAI + LangChain multi-agent workflow
├── cloud_functions/
│   ├── main.py                     # Unified AWS Lambda + GCF handler
│   ├── requirements.txt            # Serverless dependencies
│   ├── template.yaml               # AWS SAM deployment template
│   └── deploy.sh                   # Deployment script for AWS Lambda & GCF
├── platform/
│   ├── __init__.py
│   ├── app.py                      # FastAPI application & REST API
│   ├── config.py                   # Environment & platform configuration
│   ├── database.py                 # SQLite persistence & log store
│   ├── models.py                   # Pydantic schemas & domain models
│   └── services/
│       ├── __init__.py
│       ├── llm_client.py           # Unified LLM client (OpenAI/Gemini + offline fallback)
│       ├── email_monitor.py        # Email ingestion & action-item extraction
│       ├── response_generator.py   # AI auto-response drafting
│       ├── calendar_scheduler.py   # Google Calendar API + conflict-free scheduling
│       ├── task_summarizer.py      # Task prioritization & summary engine
│       └── report_generator.py     # Weekly executive report generator
├── dashboard/
│   ├── index.html                  # Automation monitoring dashboard UI
│   ├── styles.css                  # Responsive dark-mode dashboard styles
│   └── app.js                      # Dashboard state, API polling & log viewer
├── docs/
│   └── ARCHITECTURE.md             # Architecture diagrams & technical docs
├── tests/
│   └── test_platform.py            # Automated unit & integration tests
├── .env.example                    # Environment variable template
├── requirements.txt                # Python dependencies
├── Dockerfile                      # Container image for Cloud Run / ECS
└── package.json                    # Optional Node.js dashboard preview server
```

---

## Quick Start

### 1. Configure Environment
```bash
cp .env.example .env
# Add OPENAI_API_KEY (or GEMINI_API_KEY), Gmail/IMAP & Google Calendar credentials if using live mode.
# Leave DEMO_MODE=true to run with realistic simulated emails and local calendar storage.
```

### 2. Install Dependencies & Run Platform
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn platform.app:app --reload --port 8000
```
Open `http://localhost:8000` in your browser to view the **AI Automation Dashboard**.

### 3. Run Standalone Agents
```bash
# Web Research Agent
python -m agents.web_research_agent "What are the latest enterprise trends in AI agent orchestration?"

# Multi-Agent CrewAI/LangChain Workflow
python -m agents.multi_agent_workflow "Analyze Q4 SaaS customer retention automation opportunities"
```

### 4. Deploy to Cloud
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and `cloud_functions/deploy.sh` for AWS Lambda, Google Cloud Functions, and Docker Cloud Run deployment instructions.
