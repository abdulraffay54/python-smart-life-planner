import { api, escapeHtml, formatPkr, setStatus } from "./api.js";
import { initTrips } from "./trips.js";
import { initBudgets } from "./budgets.js";
import { initReports, loadReports } from "./reports.js";

const VIEW_KEY = "slp:activeView";

async function loadDashboard() {
  const container = document.getElementById("dashboardCards");
  try {
    const data = await api("/api/dashboard");
    const budget = data.current_budget;
    container.innerHTML = `
      <div class="card"><div class="label">Saved trips</div><div class="value">${data.saved_trip_count}</div></div>
      <div class="card"><div class="label">Saved budgets</div><div class="value">${data.saved_budget_count}</div></div>
      <div class="card"><div class="label">Current month (${escapeHtml(data.current_month)})</div><div class="value">${budget ? formatPkr(budget.actual_total) : "—"}</div><div class="label">Actual spending</div></div>
      <div class="card"><div class="label">Remaining balance</div><div class="value">${budget ? formatPkr(budget.remaining_cash) : "—"}</div></div>
      ${budget ? "" : "<p class='muted'>No budget exists for the current month yet.</p>"}`;
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

async function loadDeveloper() {
  const container = document.getElementById("developerInfo");
  try {
    const developer = await api("/api/developer");
    container.innerHTML = `
      <table><tbody>
        <tr><th>Name</th><td>${escapeHtml(developer.developer_name)}</td></tr>
        <tr><th>GitHub</th><td>@${escapeHtml(developer.github_username)}</td></tr>
        <tr><th>Email</th><td>${escapeHtml(developer.email)}</td></tr>
      </tbody></table>`;
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

async function showView(name) {
  for (const section of document.querySelectorAll(".view")) {
    section.classList.toggle("hidden", section.id !== `view-${name}`);
  }
  for (const button of document.querySelectorAll("button[data-view]")) {
    button.classList.toggle("secondary", button.dataset.view !== name);
  }
  localStorage.setItem(VIEW_KEY, name);
  if (name === "dashboard") await loadDashboard();
  if (name === "reports") await loadReports();
  if (name === "developer") await loadDeveloper();
}

async function boot() {
  document.querySelectorAll("button[data-view]").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  initReports();
  try {
    await Promise.all([initTrips(), initBudgets()]);
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
  }
  await showView(localStorage.getItem(VIEW_KEY) || "dashboard");
}

boot();
