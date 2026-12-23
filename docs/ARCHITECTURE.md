# SkillNexis AI Automation Platform — Architecture & Documentation

## 1. System Overview

The **SkillNexis AI Automation Platform** is a cloud-ready, modular AI business assistant and multi-agent orchestration system. It combines:

- **Standalone AI Agents** (`agents/`):
  - **Web Research Agent** (LangChain tool-calling + DuckDuckGo search)
  - **Multi-Agent Workflow** (CrewAI sequential crew: Researcher → Analyst → Executive Strategist)
- **Business Automation Core** (`platform/`):
  - **Email Monitor** (IMAP / Demo inbox ingestion + AI action-item extraction)
  - **AI Response Generator** (Context-aware reply drafting)
  - **Calendar Scheduler** (Google Calendar API + conflict-free local fallback)
  - **Task Summarizer** (Priority ranking & executive summary)
  - **Weekly Report Generator** (Markdown executive reports & time-saved metrics)
- **Web Monitoring Dashboard** (`dashboard/`):
  - Real-time status, KPI cards, task completion controls, AI agent runner, and execution logs.
- **Serverless & Container Deployment** (`cloud_functions/`, `Dockerfile`):
  - **AWS Lambda** (via `Mangum` ASGI adapter + EventBridge 15-minute cron)
  - **Google Cloud Functions Gen2** (`functions-framework`)
  - **Google Cloud Run** (`Dockerfile`)

---

## 2. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Clients["Clients & Triggers"]
        UI["Web Dashboard (HTML/CSS/JS)"]
        CRON["Cloud Scheduler / EventBridge (15m)"]
        CLI["CLI / API Consumers"]
    end

    subgraph API["FastAPI & Serverless Layer"]
        FAST["FastAPI App (platform/app.py)"]
        CF["Cloud Handlers (cloud_functions/main.py)"]
    end

    subgraph Services["Automation Services (platform/services/)"]
        EM["EmailMonitorService"]
        RG["ResponseGeneratorService"]
        CS["CalendarSchedulerService"]
        TS["TaskSummarizerService"]
        RP["ReportGeneratorService"]
        LLM["LLMClient (OpenAI / Fallback)"]
    end

    subgraph Agents["AI Agents (agents/)"]
        WRA["WebResearchAgent (LangChain)"]
        MAW["MultiAgentWorkflow (CrewAI)"]
    end

    subgraph Storage["Persistence & External APIs"]
        DB[("SQLite DB (automation_platform.db)")]
        IMAP["IMAP / Gmail"]
        GCAL["Google Calendar API"]
        DDG["DuckDuckGo Web Search"]
    end

    UI --> FAST
    CLI --> FAST
    CRON --> CF --> FAST

    FAST --> EM & RG & CS & TS & RP
    FAST --> WRA & MAW

    EM --> IMAP
    EM & RG & TS & RP --> LLM
    CS --> GCAL
    WRA & MAW --> DDG

    EM & RG & CS & RP --> DB
    FAST --> DB
```

---

## 3. Email-to-Calendar Automation Pipeline

```mermaid
flowchart TD
    A["Trigger: /api/pipeline/run or Cloud Cron"] --> B["EmailMonitorService.fetch_new_emails()"]
    B --> C{"New Unprocessed Emails?"}
    C -- No --> H["Return Empty Run Summary"]
    C -- Yes --> D["Extract Action Items via LLMClient"]
    D --> E["Save Action Items to SQLite"]
    E --> F["ResponseGeneratorService: Draft & Log AI Reply"]
    F --> G{"requires_meeting == true?"}
    G -- Yes --> I["CalendarSchedulerService: Find Free Slot & Book Event"]
    G -- No --> J["Mark Task Status = replied"]
    I --> K["Mark Task Status = scheduled"]
    J & K --> L["ReportGeneratorService: Update Weekly Report"]
    L --> M["Write Audit Log & Return PipelineRunResult"]
```

---

## 4. Multi-Agent CrewAI Sequence

```mermaid
sequenceDiagram
    participant User as User / Dashboard
    participant API as FastAPI (/api/agents/workflow)
    participant R as Agent 1: Market Researcher
    participant A as Agent 2: Operations Analyst
    participant S as Agent 3: Executive Strategist
    participant Web as DuckDuckGo Search

    User->>API: POST { topic }
    API->>R: Execute Research Task
    R->>Web: web_search_tool(query)
    Web-->>R: Top search snippets & URLs
    R-->>A: Research Dossier
    A->>A: Evaluate ROI, Feasibility & Risks
    A-->>S: Feasibility & Risk Matrix
    S->>S: Synthesize 30-60-90 Day Rollout Plan
    S-->>API: Executive Brief (Markdown)
    API-->>User: JSON { executive_brief, steps, engine }
```

---

## 5. Cloud Deployment Topology

### AWS Lambda (SAM)
- Defined in [template.yaml](../cloud_functions/template.yaml).
- Uses `Mangum(app)` in [main.py](../cloud_functions/main.py) to serve both the FastAPI REST API + Dashboard over HTTP API Gateway **and** run scheduled EventBridge sweeps every 15 minutes.

### Google Cloud Functions (Gen2) & Cloud Run
- **Cloud Functions Gen2**: Entrypoint `gcf_automation_handler` in [main.py](../cloud_functions/main.py) triggered via HTTP or Cloud Scheduler.
- **Cloud Run**: Containerized via [Dockerfile](../Dockerfile) running `uvicorn platform.app:app`.

---

## 6. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the Web Monitoring Dashboard |
| `GET` | `/api/health` | Health & mode check (`demo_mode`, `live_llm`) |
| `GET` | `/api/status` | Aggregate counts & executive task summary |
| `POST` | `/api/pipeline/run` | Triggers full email → reply → calendar → report cycle |
| `GET` | `/api/emails` | Lists ingested emails |
| `GET` | `/api/tasks` | Lists action items and priority summary |
| `PATCH` | `/api/tasks/{task_id}/complete` | Marks an action item as completed |
| `GET` | `/api/responses` | Lists AI-generated email responses |
| `GET` | `/api/calendar` | Lists scheduled calendar events |
| `GET` | `/api/reports` | Lists generated weekly executive reports |
| `POST` | `/api/reports/generate` | Generates a fresh weekly report |
| `GET` | `/api/logs` | Lists structured automation execution logs |
| `POST` | `/api/agents/research` | Runs the LangChain Web Research Agent |
| `POST` | `/api/agents/workflow` | Runs the CrewAI Multi-Agent Workflow |

---

## 7. Configuration & Security Notes

- **Demo Mode (`DEMO_MODE=true`)**: Uses realistic simulated business emails and a local conflict-free SQLite calendar store so the entire platform works out-of-the-box without external credentials.
- **Live Mode (`DEMO_MODE=false`)**: Set `OPENAI_API_KEY`, `EMAIL_ADDRESS` / `EMAIL_PASSWORD` (IMAP app password), and `GOOGLE_CREDENTIALS_FILE` (Service Account JSON with Calendar scope) in `.env` or cloud secret manager.
- **Never commit `.env` or `credentials.json`** to version control.
