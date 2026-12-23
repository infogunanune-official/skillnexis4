const http = require("http");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const PORT = Number(process.env.PORT || 8000);
const DASHBOARD_DIR = path.join(__dirname, "dashboard");

const nowIso = () => new Date().toISOString();
const id = (prefix) => `${prefix}-${crypto.randomBytes(4).toString("hex")}`;

// In-memory demo state mirroring the Python FastAPI platform
const state = {
  emails: [
    {
      id: "demo-email-001",
      sender: "sarah.chen@acmecorp.com",
      sender_name: "Sarah Chen",
      subject: "Urgent: Q4 Cloud Migration Architecture Review",
      body: "Can we schedule a 30-minute architecture review meeting tomorrow at 10:00 AM UTC? Also please send the updated cost estimate.",
      received_at: nowIso(),
      processed: true,
    },
    {
      id: "demo-email-002",
      sender: "marcus.vance@northstar.io",
      sender_name: "Marcus Vance",
      subject: "Enterprise AI Pilot — Security & SLA Questionnaire",
      body: "Please reply with your security whitepaper by Thursday so we can greenlight the contract.",
      received_at: nowIso(),
      processed: true,
    },
    {
      id: "demo-email-003",
      sender: "elena.rostova@vertexlabs.ai",
      sender_name: "Elena Rostova",
      subject: "Partnership Sync: Multi-Agent Workflow Integration",
      body: "Let's book a 45-minute technical sync next Tuesday at 14:00 UTC to align on API schemas.",
      received_at: nowIso(),
      processed: true,
    },
  ],
  tasks: [
    {
      id: "task-001",
      email_id: "demo-email-001",
      title: "Q4 Cloud Migration Architecture Review",
      description: "Finalize AWS Lambda & Cloud Run failover plan and send updated cost estimate.",
      priority: "high",
      status: "scheduled",
      requires_meeting: true,
      created_at: nowIso(),
    },
    {
      id: "task-002",
      email_id: "demo-email-002",
      title: "Enterprise AI Pilot — Security & SLA Questionnaire",
      description: "Send SOC2 compliance and data retention security whitepaper by Thursday.",
      priority: "high",
      status: "replied",
      requires_meeting: false,
      created_at: nowIso(),
    },
    {
      id: "task-003",
      email_id: "demo-email-003",
      title: "Partnership Sync: Multi-Agent Workflow Integration",
      description: "Align on CrewAI API schemas and webhook retries.",
      priority: "medium",
      status: "scheduled",
      requires_meeting: true,
      created_at: nowIso(),
    },
  ],
  responses: [
    {
      id: "resp-001",
      email_id: "demo-email-001",
      recipient: "sarah.chen@acmecorp.com",
      subject: "Re: Urgent: Q4 Cloud Migration Architecture Review",
      body: "Hi Sarah,\n\nI have scheduled our 30-minute Q4 Cloud Migration Architecture Review and attached the updated cost estimate.\n\nBest regards,\nSkillNexis AI Business Assistant",
      tone: "professional",
      confidence: 0.94,
      status: "sent",
      created_at: nowIso(),
    },
    {
      id: "resp-002",
      email_id: "demo-email-002",
      recipient: "marcus.vance@northstar.io",
      subject: "Re: Enterprise AI Pilot — Security & SLA Questionnaire",
      body: "Hi Marcus,\n\nThank you for reaching out. I have logged your InfoSec review request and our team is sending over the SOC2 security whitepaper today.\n\nBest regards,\nSkillNexis AI Business Assistant",
      tone: "professional",
      confidence: 0.91,
      status: "sent",
      created_at: nowIso(),
    },
  ],
  events: [
    {
      id: "evt-001",
      action_item_id: "task-001",
      title: "Q4 Cloud Migration Architecture Review",
      attendees: ["sarah.chen@acmecorp.com"],
      start_time: new Date(Date.now() + 86400000).toISOString(),
      end_time: new Date(Date.now() + 86400000 + 1800000).toISOString(),
      meeting_link: "https://meet.google.com/abc-defg-hij",
      provider: "local_simulator",
      created_at: nowIso(),
    },
    {
      id: "evt-002",
      action_item_id: "task-003",
      title: "Partnership Sync: Multi-Agent Workflow Integration",
      attendees: ["elena.rostova@vertexlabs.ai"],
      start_time: new Date(Date.now() + 172800000).toISOString(),
      end_time: new Date(Date.now() + 172800000 + 2700000).toISOString(),
      meeting_link: "https://meet.google.com/xyz-mnop-qrs",
      provider: "local_simulator",
      created_at: nowIso(),
    },
  ],
  reports: [],
  logs: [
    {
      id: 1,
      component: "Pipeline",
      level: "SUCCESS",
      message: "Initialized SkillNexis AI Automation Platform in Demo Mode.",
      metadata: {},
      created_at: nowIso(),
    },
  ],
};

function addLog(component, message, level = "INFO") {
  state.logs.unshift({
    id: state.logs.length + 1,
    component,
    level,
    message,
    metadata: {},
    created_at: nowIso(),
  });
}

function generateReport() {
  const hoursSaved = Number(
    (state.emails.length * 0.15 + state.responses.length * 0.25 + state.events.length * 0.2).toFixed(2)
  );
  const report = {
    id: id("rep"),
    period_start: new Date(Date.now() - 7 * 86400000).toISOString().slice(0, 10),
    period_end: new Date().toISOString().slice(0, 10),
    emails_processed: state.emails.length,
    responses_generated: state.responses.length,
    meetings_scheduled: state.events.length,
    tasks_summarized: state.tasks.length,
    estimated_hours_saved: hoursSaved,
    markdown_report:
      `# Weekly AI Automation Executive Report\n` +
      `- **Emails Processed:** ${state.emails.length}\n` +
      `- **AI Responses Generated:** ${state.responses.length}\n` +
      `- **Meetings Scheduled:** ${state.events.length}\n` +
      `- **Action Items Tracked:** ${state.tasks.length}\n` +
      `- **Estimated Time Saved:** ${hoursSaved} hours\n`,
    created_at: nowIso(),
  };
  state.reports.unshift(report);
  addLog("ReportGenerator", `Generated weekly report ${report.id} (${hoursSaved}h saved).`, "SUCCESS");
  return report;
}

generateReport();

function sendJson(res, statusCode, payload) {
  res.writeHead(statusCode, { "Content-Type": "application/json" });
  res.end(JSON.stringify(payload));
}

function readBody(req) {
  return new Promise((resolve) => {
    let data = "";
    req.on("data", (chunk) => (data += chunk));
    req.on("end", () => {
      try {
        resolve(data ? JSON.parse(data) : {});
      } catch {
        resolve({});
      }
    });
  });
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
};

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://localhost:${PORT}`);
  const pathname = url.pathname;

  if (req.method === "GET" && pathname === "/") {
    const html = fs.readFileSync(path.join(DASHBOARD_DIR, "index.html"));
    res.writeHead(200, { "Content-Type": MIME[".html"] });
    return res.end(html);
  }

  if (req.method === "GET" && pathname.startsWith("/static/")) {
    const rel = pathname.replace("/static/", "");
    const filePath = path.join(DASHBOARD_DIR, rel);
    if (fs.existsSync(filePath) && fs.statSync(filePath).isFile()) {
      const ext = path.extname(filePath);
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      return res.end(fs.readFileSync(filePath));
    }
  }

  if (req.method === "GET" && pathname === "/api/health") {
    return sendJson(res, 200, { status: "healthy", demo_mode: true, live_llm: false, timestamp: nowIso() });
  }

  if (req.method === "GET" && pathname === "/api/status") {
    return sendJson(res, 200, {
      service: "SkillNexis AI Automation Platform",
      status: "operational",
      demo_mode: true,
      live_llm: false,
      counts: {
        emails: state.emails.length,
        action_items: state.tasks.length,
        responses: state.responses.length,
        calendar_events: state.events.length,
        weekly_reports: state.reports.length,
        automation_logs: state.logs.length,
      },
      timestamp: nowIso(),
    });
  }

  if (req.method === "POST" && pathname === "/api/pipeline/run") {
    const runId = id("run");
    addLog("Pipeline", `Executed automation cycle ${runId}.`, "SUCCESS");
    return sendJson(res, 200, {
      run_id: runId,
      emails_ingested: 0,
      action_items_extracted: 0,
      responses_generated: 0,
      meetings_scheduled: 0,
      status: "completed",
      started_at: nowIso(),
      finished_at: nowIso(),
    });
  }

  if (req.method === "GET" && pathname === "/api/emails") {
    return sendJson(res, 200, { emails: state.emails });
  }

  if (req.method === "GET" && pathname === "/api/tasks") {
    return sendJson(res, 200, {
      tasks: state.tasks,
      summary: {
        executive_summary: `Tracking ${state.tasks.length} action items across monitored emails.`,
      },
    });
  }

  if (req.method === "PATCH" && pathname.startsWith("/api/tasks/") && pathname.endsWith("/complete")) {
    const taskId = pathname.split("/")[3];
    const task = state.tasks.find((t) => t.id === taskId);
    if (task) task.status = "completed";
    addLog("Tasks", `Marked task ${taskId} as completed.`, "INFO");
    return sendJson(res, 200, { status: "completed", task_id: taskId });
  }

  if (req.method === "GET" && pathname === "/api/responses") {
    return sendJson(res, 200, { responses: state.responses });
  }

  if (req.method === "GET" && pathname === "/api/calendar") {
    return sendJson(res, 200, { events: state.events });
  }

  if (req.method === "GET" && pathname === "/api/reports") {
    return sendJson(res, 200, { reports: state.reports });
  }

  if (req.method === "POST" && pathname === "/api/reports/generate") {
    return sendJson(res, 200, generateReport());
  }

  if (req.method === "GET" && pathname === "/api/logs") {
    return sendJson(res, 200, { logs: state.logs.slice(0, 40) });
  }

  if (req.method === "POST" && pathname === "/api/agents/research") {
    const body = await readBody(req);
    const question = body.question || "AI agent orchestration";
    addLog("WebResearchAgent", `Answered research query: ${question}`, "INFO");
    return sendJson(res, 200, {
      question,
      answer: `### Research Findings for: ${question}\n\n- **LangChain + Tool Calling:** Standard pattern for grounded web research.\n- **Cloud Deployment:** AWS Lambda + Google Cloud Functions provide serverless scaling.\n\n**Key Takeaways:** Combine retrieval, structured JSON output, and audit logging for production reliability.`,
      model_used: "demo-synthesizer",
    });
  }

  if (req.method === "POST" && pathname === "/api/agents/workflow") {
    const body = await readBody(req);
    const topic = body.topic || "Business Automation";
    addLog("MultiAgentWorkflow", `Completed CrewAI workflow for: ${topic}`, "SUCCESS");
    return sendJson(res, 200, {
      topic,
      executive_brief: `# Executive Strategy Brief: ${topic}\n\n## 1. Market Researcher\nIdentified high-ROI automation opportunities in email triage and calendar scheduling.\n\n## 2. Operations Analyst\nEstimated 8-12 hours/week saved per knowledge worker.\n\n## 3. Executive Strategist\nRoll out in 30-60-90 day phases with human-in-the-loop approval and live dashboard monitoring.`,
      engine: "demo-crewai",
    });
  }

  sendJson(res, 404, { detail: "Not found" });
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`SkillNexis Dashboard running at http://localhost:${PORT}`);
});
