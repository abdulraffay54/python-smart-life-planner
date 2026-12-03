import { api, escapeHtml, formatPkr, setStatus } from "./api.js";
import { initTrips } from "./trips.js";
import { initBudgets } from "./budgets.js";
import { initReports, loadReports } from "./reports.js";

const VIEW_KEY = "slp:activeView";
const SIDEBAR_KEY = "slp:sidebarCollapsed";
const VIEW_NAMES = {
  dashboard: "Dashboard",
  trips: "Trip planner",
  budgets: "Budget manager",
  reports: "Previous reports",
  developer: "Developer",
};

const shell = document.getElementById("appShell");
const sidebarControl = document.getElementById("sidebarControl");
const railScrim = document.getElementById("railScrim");
const mobileNav = window.matchMedia("(max-width: 980px)");
let desktopCollapsedPref = false;

function isMobileNav() {
  return mobileNav.matches;
}

function syncSidebarControl() {
  if (!sidebarControl || !shell) return;
  const mobile = isMobileNav();
  const navOpen = shell.classList.contains("nav-open");
  const collapsed = shell.classList.contains("sidebar-collapsed");
  sidebarControl.dataset.mode = mobile ? "mobile" : "desktop";
  sidebarControl.dataset.state = mobile ? (navOpen ? "open" : "closed") : (collapsed ? "collapsed" : "expanded");
  sidebarControl.setAttribute("aria-expanded", String(mobile && navOpen));
  if (mobile) {
    sidebarControl.setAttribute("aria-pressed", "false");
    const label = navOpen ? "Close navigation menu" : "Open navigation menu";
    sidebarControl.setAttribute("aria-label", label);
    sidebarControl.setAttribute("title", label);
  } else {
    sidebarControl.setAttribute("aria-pressed", String(collapsed));
    const label = collapsed ? "Expand sidebar" : "Collapse sidebar";
    sidebarControl.setAttribute("aria-label", label);
    sidebarControl.setAttribute("title", label);
  }
}

function setNav(open) {
  if (!shell) return;
  const shouldOpen = Boolean(open) && isMobileNav();
  shell.classList.toggle("nav-open", shouldOpen);
  document.body.classList.toggle("nav-open-body", shouldOpen);
  if (railScrim) railScrim.tabIndex = shouldOpen ? 0 : -1;
  syncSidebarControl();
}

function applySidebarCollapsed(collapsed) {
  if (!shell) return;
  desktopCollapsedPref = Boolean(collapsed);
  const isCollapsed = desktopCollapsedPref && !isMobileNav();
  shell.classList.toggle("sidebar-collapsed", isCollapsed);
  document.documentElement.classList.toggle("sidebar-collapsed-init", desktopCollapsedPref);
  syncSidebarControl();
}

function monthLabel(month) {
  const match = /^(\d{4})-(\d{2})$/.exec(String(month || ""));
  if (!match) return String(month || "This month");
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, 1));
  return new Intl.DateTimeFormat("en-PK", { month: "long", year: "numeric", timeZone: "UTC" }).format(date);
}

function percentOf(value, total) {
  const used = Number(value);
  const available = Number(total);
  if (!Number.isFinite(used) || !Number.isFinite(available) || available <= 0) return 0;
  return Math.max(0, Math.min(100, Math.round((used / available) * 100)));
}

function renderActivity(messages) {
  const container = document.getElementById("dashboardActivity");
  if (!container) return;
  if (!messages || !messages.length) {
    container.innerHTML = `
      <div class="empty-state">
        <p class="empty-state__title">Nothing changed yet</p>
        <p class="empty-state__text">Save a trip, create a budget or generate a report and the latest changes will appear here.</p>
      </div>`;
    return;
  }
  container.innerHTML = `
    <ul class="list-plain">
      ${messages.slice(0, 8).map((message) => `<li><span>${escapeHtml(message)}</span></li>`).join("")}
    </ul>`;
}

function renderDashboardFocus(data) {
  const budget = data.current_budget;
  const month = monthLabel(data.current_month);
  const title = document.getElementById("focusTitle");
  const note = document.getElementById("focusNote");
  const meter = document.getElementById("focusMeter");
  const donut = document.getElementById("dashboardDonut");
  const donutValue = document.getElementById("dashboardDonutValue");
  const donutLabel = document.getElementById("dashboardDonutLabel");
  const donutNote = document.getElementById("dashboardDonutNote");
  const facts = {
    planned: document.getElementById("focusPlanned"),
    actual: document.getElementById("focusActual"),
    remaining: document.getElementById("focusRemaining"),
    savings: document.getElementById("focusSavings"),
  };
  if (!title || !note || !meter || !donut || !donutValue || !donutLabel || !donutNote) return;

  if (!budget) {
    title.textContent = month;
    note.textContent = `No budget is recorded for ${month}. Start one in the budget manager to compare planned categories with real spending. Saved trips and earlier budgets stay available.`;
    meter.style.width = "0%";
    donut.style.setProperty("--p", "0%");
    donut.setAttribute("aria-label", `No budget exists for ${month}`);
    donutValue.textContent = "—";
    donutLabel.textContent = "no budget";
    donutNote.textContent = `Start ${month} from the budget manager.`;
    for (const value of Object.values(facts)) {
      if (value) value.textContent = "—";
    }
    return;
  }

  const spent = percentOf(budget.actual_total, budget.available_amount);
  const safe = !budget.overall_overspent;
  title.textContent = month;
  note.textContent = `${budget.type} budget · ${budget.status === "confirmed" ? "confirmed for reporting" : "still a draft"}. ${safe ? "Spending is inside the available amount." : "Spending has passed the available amount."}`;
  meter.style.width = `${spent}%`;
  donut.style.setProperty("--p", `${spent}%`);
  donut.setAttribute("aria-label", `${spent}% of the available budget spent`);
  donutValue.textContent = `${spent}%`;
  donutLabel.textContent = "of budget spent";
  donutNote.textContent = safe ? "Inside the available amount." : "Over the available amount.";
  if (facts.planned) facts.planned.textContent = formatPkr(budget.planned_total);
  if (facts.actual) facts.actual.textContent = formatPkr(budget.actual_total);
  if (facts.remaining) facts.remaining.textContent = formatPkr(budget.remaining_cash);
  if (facts.savings) facts.savings.textContent = formatPkr(budget.savings);
}

const STAT_ICONS = {
  trips: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M4 8.5A2.5 2.5 0 0 1 6.5 6h11A2.5 2.5 0 0 1 20 8.5V18H6.5A2.5 2.5 0 0 1 4 15.5v-7Z"/><path d="M9 6V4.5h6V6"/><path d="M4 11h16"/></svg>',
  budgets: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H18a2 2 0 0 1 2 2v12H6.5A2.5 2.5 0 0 1 4 16.5v-9Z"/><path d="M4 8h13"/><path d="M15.5 12.5h4.5v4h-4.5a2 2 0 0 1 0-4Z"/></svg>',
  spend: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><path d="M5 3h14v18l-3.5-2-3.5 2-3.5-2L5 21V3Z"/><path d="M9 8h6M9 12h6M9 16h3"/></svg>',
  balance: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true"><ellipse cx="12" cy="6.5" rx="7" ry="3"/><path d="M5 6.5v5c0 1.7 3.1 3 7 3s7-1.3 7-3v-5"/><path d="M5 11.5v5c0 1.7 3.1 3 7 3s7-1.3 7-3v-5"/></svg>',
};

async function loadDashboard() {
  const container = document.getElementById("dashboardCards");
  try {
    const data = await api("/api/dashboard");
    const budget = data.current_budget;
    renderDashboardFocus(data);
    const spentLabel = budget ? formatPkr(budget.actual_total) : "—";
    const remainingLabel = budget ? formatPkr(budget.remaining_cash) : "—";
    container.innerHTML = `
      <article class="stat">
        <div class="stat__top"><p class="stat__label">Saved trips</p><span class="stat__icon">${STAT_ICONS.trips}</span></div>
        <p class="stat__value">${escapeHtml(data.saved_trip_count)}</p>
        <p class="stat__meta">Confirmed in the workspace</p>
      </article>
      <article class="stat">
        <div class="stat__top"><p class="stat__label">Saved budgets</p><span class="stat__icon">${STAT_ICONS.budgets}</span></div>
        <p class="stat__value">${escapeHtml(data.saved_budget_count)}</p>
        <p class="stat__meta">Across every month</p>
      </article>
      <article class="stat ${budget && budget.overall_overspent ? "stat--bad" : "stat--good"}">
        <div class="stat__top"><p class="stat__label">Actual spending</p><span class="stat__icon">${STAT_ICONS.spend}</span></div>
        <p class="stat__value">${escapeHtml(spentLabel)}</p>
        <p class="stat__meta">${escapeHtml(monthLabel(data.current_month))}</p>
      </article>
      <article class="stat ${budget && Number(budget.remaining_cash) < 0 ? "stat--bad" : ""}">
        <div class="stat__top"><p class="stat__label">Remaining balance</p><span class="stat__icon">${STAT_ICONS.balance}</span></div>
        <p class="stat__value">${escapeHtml(remainingLabel)}</p>
        <p class="stat__meta">${budget ? "Available minus actual" : "Create this month's budget"}</p>
      </article>`;
    renderActivity(data.recent_activity);
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

function initials(name) {
  return String(name || "SL")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

async function loadDeveloper() {
  const container = document.getElementById("developerInfo");
  try {
    const developer = await api("/api/developer");
    container.innerHTML = `
      <div class="dev-profile">
        <div class="dev-profile__mark" aria-hidden="true">${escapeHtml(initials(developer.developer_name))}</div>
        <div>
          <h2 class="dev-profile__name">${escapeHtml(developer.developer_name)}</h2>
          <p class="dev-profile__meta">Developer · Smart Life Planner</p>
        </div>
      </div>
      <dl class="kv">
        <div><dt>GitHub</dt><dd><a href="https://github.com/${encodeURIComponent(developer.github_username)}" rel="noreferrer">@${escapeHtml(developer.github_username)}</a></dd></div>
        <div><dt>Email</dt><dd><a href="mailto:${escapeHtml(developer.email)}">${escapeHtml(developer.email)}</a></dd></div>
        <div><dt>Report credit</dt><dd>Shown in every generated PDF</dd></div>
      </dl>`;
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
    container.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

async function showView(name) {
  const activeName = VIEW_NAMES[name] ? name : "dashboard";
  for (const section of document.querySelectorAll(".view")) {
    section.classList.toggle("hidden", section.id !== `view-${activeName}`);
  }
  for (const button of document.querySelectorAll(".rail-link[data-view]")) {
    if (button.dataset.view === activeName) {
      button.setAttribute("aria-current", "page");
    } else {
      button.removeAttribute("aria-current");
    }
  }
  const label = document.getElementById("currentViewLabel");
  if (label) label.textContent = VIEW_NAMES[activeName];
  document.title = `${VIEW_NAMES[activeName]} · Smart Life Planner`;
  try {
    localStorage.setItem(VIEW_KEY, activeName);
  } catch (_) {
    /* storage can be unavailable in private browsing */
  }
  setNav(false);
  if (activeName === "dashboard") await loadDashboard();
  if (activeName === "reports") await loadReports();
  if (activeName === "developer") await loadDeveloper();
}

async function boot() {
  if (sidebarControl && shell) {
    sidebarControl.addEventListener("click", () => {
      if (isMobileNav()) {
        setNav(!shell.classList.contains("nav-open"));
        return;
      }
      const next = !desktopCollapsedPref;
      desktopCollapsedPref = next;
      try { localStorage.setItem(SIDEBAR_KEY, next ? "1" : "0"); } catch (_) {}
      applySidebarCollapsed(next);
    });
  }
  if (railScrim) {
    railScrim.addEventListener("click", () => setNav(false));
  }
  const handleViewportChange = () => {
    try {
      desktopCollapsedPref = localStorage.getItem(SIDEBAR_KEY) === "1";
    } catch (_) {}
    applySidebarCollapsed(desktopCollapsedPref);
    if (!isMobileNav()) setNav(false);
    syncSidebarControl();
  };
  if (typeof mobileNav.addEventListener === "function") {
    mobileNav.addEventListener("change", handleViewportChange);
  } else if (typeof mobileNav.addListener === "function") {
    mobileNav.addListener(handleViewportChange);
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && shell?.classList.contains("nav-open")) {
      setNav(false);
      sidebarControl?.focus();
    }
  });
  document.querySelectorAll("button[data-view]").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  initReports();
  try {
    await Promise.all([initTrips(), initBudgets()]);
  } catch (error) {
    setStatus(document.getElementById("globalStatus"), error.message, "error");
  }
  let savedView = "dashboard";
  try {
    savedView = localStorage.getItem(VIEW_KEY) || "dashboard";
    desktopCollapsedPref = localStorage.getItem(SIDEBAR_KEY) === "1";
  } catch (_) {
    /* storage can be unavailable in private browsing */
    desktopCollapsedPref = false;
  }
  applySidebarCollapsed(desktopCollapsedPref);
  setNav(false);
  await showView(savedView);
}

boot();
