import { api, escapeHtml, setStatus } from "./api.js";

const statusElement = () => document.getElementById("globalStatus");

export async function loadReports() {
  const container = document.getElementById("reportsList");
  container.innerHTML = "<p class='muted'>Loading reports…</p>";
  try {
    const data = await api("/api/reports");
    if (!data.reports.length) {
      container.innerHTML = "<p class='placeholder'>No reports generated yet.</p>";
      return;
    }
    container.innerHTML = `
      <table>
        <thead><tr><th>Type</th><th>Source</th><th>Generated</th><th>File</th></tr></thead>
        <tbody>${data.reports.map((report) => `
          <tr>
            <td>${escapeHtml(report.type)}</td>
            <td>${escapeHtml(report.source_id)}</td>
            <td>${escapeHtml(report.generated_at)}</td>
            <td>${report.available
              ? `<a href="/api/reports/${encodeURIComponent(report.id)}/download" download>${escapeHtml(report.filename)}</a>`
              : `<span class="badge over">File missing</span>`}</td>
          </tr>`).join("")}</tbody>
      </table>`;
  } catch (error) {
    setStatus(statusElement(), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

export function initReports() {
  document.getElementById("refreshReportsBtn").addEventListener("click", () => loadReports());
}
