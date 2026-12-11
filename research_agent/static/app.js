// AURA frontend: opens an SSE stream to the backend and renders the pipeline
// live (each agent's activity) followed by the final structured report.

const $q = document.getElementById("q");
const $go = document.getElementById("go");
const $activity = document.getElementById("activity");
const $report = document.getElementById("report");

let source = null;

function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function addStage(label, activity) {
  const head = document.createElement("li");
  head.className = "stage";
  head.textContent = label;
  $activity.appendChild(head);
  for (const line of activity || []) {
    const li = document.createElement("li");
    li.className = "sub";
    li.textContent = line.replace(/^\s*→\s*/, "");
    $activity.appendChild(li);
  }
  $activity.scrollTop = $activity.scrollHeight;
}

// Sources come from model output (and, through it, from web pages), so only
// http(s) URLs become links; anything else (javascript:, data:, ...) is shown
// as plain text rather than as a clickable href.
function safeHref(s) {
  try {
    const u = new URL(String(s));
    return u.protocol === "http:" || u.protocol === "https:" ? u.href : null;
  } catch {
    return null;
  }
}

function list(items) {
  if (!items || !items.length) return "";
  return "<ul>" + items.map((i) => `<li>${esc(i)}</li>`).join("") + "</ul>";
}

function renderReport(r) {
  const pct = Math.round((r.confidence || 0) * 100);
  let html = `<p class="q-title">${esc(r.research_question)}</p>`;
  html += `<h3>Executive Summary</h3><p>${esc(r.executive_summary)}</p>`;

  if (r.key_findings?.length) html += `<h3>Key Findings</h3>${list(r.key_findings)}`;
  if (r.evidence?.length) html += `<h3>Evidence</h3>${list(r.evidence)}`;

  if (r.calculations?.length) {
    html += `<h3>Calculations</h3>`;
    for (const c of r.calculations)
      html += `<div class="calc">${esc(c.description)}: ${esc(c.expression)} = <b>${esc(c.result)}</b></div>`;
  }

  if (r.limitations?.length) html += `<h3>Limitations</h3>${list(r.limitations)}`;

  html += `<h3>Confidence</h3><div class="conf-wrap">
    <div class="conf-bar"><div class="conf-fill" style="width:${pct}%"></div></div>
    <span class="conf-num">${pct}%</span></div>`;

  if (r.sources?.length) {
    html += `<h3>Sources</h3><ul class="sources">` +
      r.sources.map((s) => {
        const href = safeHref(s);
        return href
          ? `<li><a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(s)}</a></li>`
          : `<li>${esc(s)}</li>`;
      }).join("") +
      `</ul>`;
  }
  $report.innerHTML = html;
}

function run(question) {
  if (!question || source) return;
  $activity.innerHTML = "";
  $report.innerHTML = `<p class="empty">Working<span class="spinner"></span></p>`;
  $go.disabled = true;
  $go.textContent = "Researching…";

  source = new EventSource("/api/research?q=" + encodeURIComponent(question));

  source.addEventListener("stage", (e) => {
    const d = JSON.parse(e.data);
    addStage(d.label, d.activity);
  });
  source.addEventListener("report", (e) => {
    renderReport(JSON.parse(e.data).report);
  });
  source.addEventListener("error", (e) => {
    const msg = e.data ? JSON.parse(e.data).message : "Connection lost.";
    $report.innerHTML = `<p class="error">Error: ${esc(msg)}</p>`;
  });
  source.addEventListener("done", () => finish());
}

function finish() {
  if (source) { source.close(); source = null; }
  $go.disabled = false;
  $go.textContent = "Research";
}

$go.addEventListener("click", () => run($q.value.trim()));
$q.addEventListener("keydown", (e) => { if (e.key === "Enter") run($q.value.trim()); });
document.querySelectorAll(".chip").forEach((c) =>
  c.addEventListener("click", () => { $q.value = c.textContent; run(c.textContent); }));
