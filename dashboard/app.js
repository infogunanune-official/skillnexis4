const API_BASE = "";

async function fetchJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function setupTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
}

async function loadDashboard() {
  try {
    const [status, tasksData, responsesData, calendarData, reportsData, logsData] =
      await Promise.all([
        fetchJson("/api/status"),
        fetchJson("/api/tasks"),
        fetchJson("/api/responses"),
        fetchJson("/api/calendar"),
        fetchJson("/api/reports"),
        fetchJson("/api/logs?limit=40"),
      ]);

    const badge = document.getElementById("healthBadge");
    badge.textContent = status.demo_mode ? "Operational (Demo Mode)" : "Operational (Live)";
    badge.className = "badge badge-success";

    document.getElementById("kpiEmails").textContent = status.counts.emails ?? 0;
    document.getElementById("kpiTasks").textContent = status.counts.action_items ?? 0;
    document.getElementById("kpiResponses").textContent = status.counts.responses ?? 0;
    document.getElementById("kpiMeetings").textContent = status.counts.calendar_events ?? 0;

    renderTasks(tasksData);
    renderResponses(responsesData.responses || []);
    renderCalendar(calendarData.events || []);
    renderReports(reportsData.reports || []);
    renderLogs(logsData.logs || []);
  } catch (err) {
    const badge = document.getElementById("healthBadge");
    badge.textContent = "Backend Offline";
    badge.className = "badge badge-error";
    console.error("Dashboard load error:", err);
  }
}

function renderTasks(data) {
  document.getElementById("taskSummaryText").textContent =
    data.summary?.executive_summary || "";
  const container = document.getElementById("tasksList");
  const tasks = data.tasks || [];
  if (!tasks.length) {
    container.innerHTML = `<div class="card muted">No action items yet. Click "Run Automation Pipeline".</div>`;
    return;
  }
  container.innerHTML = tasks
    .map(
      (t) => `
      <div class="card">
        <div class="card-top">
          <div>
            <h3>${escapeHtml(t.title)}</h3>
            <p class="muted">${escapeHtml(t.description)}</p>
          </div>
          <div style="display:flex; gap:0.4rem; align-items:center;">
            <span class="badge badge-${escapeHtml(t.priority)}">${escapeHtml(t.priority)}</span>
            <span class="badge badge-neutral">${escapeHtml(t.status)}</span>
            ${
              t.status !== "completed"
                ? `<button class="btn btn-secondary btn-sm" onclick="completeTask('${escapeHtml(t.id)}')">Complete</button>`
                : ""
            }
          </div>
        </div>
      </div>`
    )
    .join("");
}

function renderResponses(responses) {
  const container = document.getElementById("responsesList");
  if (!responses.length) {
    container.innerHTML = `<div class="card muted">No AI responses generated yet.</div>`;
    return;
  }
  container.innerHTML = responses
    .map(
      (r) => `
      <div class="card">
        <div class="card-top">
          <div>
            <h3>${escapeHtml(r.subject)}</h3>
            <p class="muted">To: ${escapeHtml(r.recipient)} • Confidence: ${Math.round((r.confidence || 0) * 100)}%</p>
          </div>
          <span class="badge badge-success">${escapeHtml(r.status)}</span>
        </div>
        <pre class="code-box">${escapeHtml(r.body)}</pre>
      </div>`
    )
    .join("");
}

function renderCalendar(events) {
  const container = document.getElementById("calendarList");
  if (!events.length) {
    container.innerHTML = `<div class="card muted">No meetings scheduled yet.</div>`;
    return;
  }
  container.innerHTML = events
    .map(
      (e) => `
      <div class="card">
        <div class="card-top">
          <div>
            <h3>${escapeHtml(e.title)}</h3>
            <p class="muted">${escapeHtml(e.start_time)} → ${escapeHtml(e.end_time)}</p>
            <p class="muted">Attendees: ${escapeHtml((e.attendees || []).join(", "))}</p>
          </div>
          <span class="badge badge-info">${escapeHtml(e.provider)}</span>
        </div>
        <a href="${escapeHtml(e.meeting_link)}" target="_blank" rel="noopener">Meeting Link: ${escapeHtml(e.meeting_link)}</a>
      </div>`
    )
    .join("");
}

function renderReports(reports) {
  const container = document.getElementById("reportsList");
  if (!reports.length) {
    container.innerHTML = `<div class="card muted">No weekly reports generated yet.</div>`;
    return;
  }
  container.innerHTML = reports
    .map(
      (rep) => `
      <div class="card">
        <div class="card-top">
          <div>
            <h3>Report ${escapeHtml(rep.id)} (${escapeHtml(rep.period_start)} → ${escapeHtml(rep.period_end)})</h3>
            <p class="muted">Estimated Hours Saved: <strong>${rep.estimated_hours_saved}h</strong></p>
          </div>
          <span class="badge badge-success">Generated</span>
        </div>
        <pre class="code-box">${escapeHtml(rep.markdown_report)}</pre>
      </div>`
    )
    .join("");
}

function renderLogs(logs) {
  const container = document.getElementById("logsList");
  if (!logs.length) {
    container.innerHTML = `<div class="card muted">No logs recorded yet.</div>`;
    return;
  }
  container.innerHTML = logs
    .map(
      (l) => `
      <div class="log-row">
        <span class="badge badge-${escapeHtml((l.level || "info").toLowerCase())}">${escapeHtml(l.level)}</span>
        <strong>${escapeHtml(l.component)}</strong>
        <span>${escapeHtml(l.message)}</span>
        <span class="muted">${escapeHtml(l.created_at)}</span>
      </div>`
    )
    .join("");
}

window.completeTask = async function (taskId) {
  await fetchJson(`/api/tasks/${encodeURIComponent(taskId)}/complete`, { method: "PATCH" });
  await loadDashboard();
};

document.getElementById("runPipelineBtn").addEventListener("click", async () => {
  await fetchJson("/api/pipeline/run", { method: "POST" });
  await loadDashboard();
});

document.getElementById("genReportBtn").addEventListener("click", async () => {
  await fetchJson("/api/reports/generate", { method: "POST" });
  await loadDashboard();
});

document.getElementById("refreshLogsBtn").addEventListener("click", loadDashboard);

document.getElementById("runResearchBtn").addEventListener("click", async () => {
  const out = document.getElementById("researchOutput");
  const question = document.getElementById("researchInput").value.trim();
  out.textContent = "Running Web Research Agent...";
  try {
    const res = await fetchJson("/api/agents/research", {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    out.textContent = res.answer || JSON.stringify(res, null, 2);
    await loadDashboard();
  } catch (err) {
    out.textContent = `Error: ${err.message}`;
  }
});

document.getElementById("runWorkflowBtn").addEventListener("click", async () => {
  const out = document.getElementById("workflowOutput");
  const topic = document.getElementById("workflowInput").value.trim();
  out.textContent = "Running CrewAI Multi-Agent Workflow...";
  try {
    const res = await fetchJson("/api/agents/workflow", {
      method: "POST",
      body: JSON.stringify({ topic }),
    });
    out.textContent = res.executive_brief || JSON.stringify(res, null, 2);
    await loadDashboard();
  } catch (err) {
    out.textContent = `Error: ${err.message}`;
  }
});

setupTabs();
loadDashboard();
