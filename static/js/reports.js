import { api, escapeHtml, formatPkr, setStatus } from "./api.js";

const statusElement = () => document.getElementById("globalStatus");

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value || "");
  return new Intl.DateTimeFormat("en-PK", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function reportFacts(report) {
  const summary = report.summary || {};
  const facts = [];
  if (summary.destination) facts.push(escapeHtml(summary.destination));
  if (summary.month) facts.push(escapeHtml(summary.month));
  if (summary.total) facts.push(formatPkr(summary.total));
  if (summary.feasibility_status) facts.push(escapeHtml(summary.feasibility_status));
  return facts;
}

export async function loadReports() {
  const container = document.getElementById("reportsList");
  container.classList.remove("placeholder");
  container.innerHTML = "<p class='muted'>Loading reports…</p>";
  try {
    const data = await api("/api/reports");
    if (!data.reports.length) {
      container.innerHTML = `
        <div class="empty-state">
          <p class="empty-state__title">No reports generated yet</p>
          <p class="empty-state__text">Confirm a trip or budget, then generate its PDF from the matching module. The file and its metadata will be listed here.</p>
        </div>`;
      return;
    }
    container.innerHTML = `
      <div class="report-list">
        ${data.reports.map((report) => {
          const summary = report.summary || {};
          const title = summary.title || (report.type === "trip" ? "Trip report" : "Budget report");
          const facts = reportFacts(report);
          return `
            <article class="report-card">
              <div class="report-card__main">
                <div class="report-card__top">
                  <span class="badge">${escapeHtml(report.type)}</span>
                  <span class="panel-note">Generated ${escapeHtml(formatDate(report.generated_at))}</span>
                </div>
                <h3>${escapeHtml(title)}</h3>
                <p>${facts.length ? facts.join(" · ") : `Source ${escapeHtml(report.source_id)}`}</p>
                <p class="report-card__file">${escapeHtml(report.filename)}</p>
              </div>
              <div class="report-card__action">
                ${report.available
                  ? `<a class="btn btn--sm" href="/api/reports/${encodeURIComponent(report.id)}/download" download>Download PDF</a>`
                  : `<span class="badge over">File missing</span>`}
              </div>
            </article>`;
        }).join("")}
      </div>`;
  } catch (error) {
    setStatus(statusElement(), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

export function initReports() {
  document.getElementById("refreshReportsBtn").addEventListener("click", () => loadReports());
}
