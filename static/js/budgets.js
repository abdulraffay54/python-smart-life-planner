import { api, escapeHtml, formatPkr, setStatus } from "./api.js";
import { loadReports } from "./reports.js";

const $ = (id) => document.getElementById(id);
let currentBudget = null;
let editingCategoryId = null;
let editingExpenseId = null;
let budgetTypes = [];

export async function initBudgets() {
  const today = new Date().toISOString().slice(0, 10);
  $("expenseDate").value = today;
  await loadBudgetTypes();
  await loadBudgets();
  $("budgetCreateForm").addEventListener("submit", handleCreateBudget);
  $("budgetSelect").addEventListener("change", (event) => loadBudget(event.target.value));
  $("confirmBudgetBtn").addEventListener("click", handleConfirmBudget);
  $("deleteBudgetBtn").addEventListener("click", handleDeleteBudget);
  $("categoryForm").addEventListener("submit", handleCategorySubmit);
  $("cancelCategoryBtn").addEventListener("click", resetCategoryForm);
  $("categoryList").addEventListener("click", handleCategoryAction);
  $("expenseForm").addEventListener("submit", handleExpenseSubmit);
  $("cancelExpenseBtn").addEventListener("click", resetExpenseForm);
  $("expenseList").addEventListener("click", handleExpenseAction);
  $("budgetReportBtn").addEventListener("click", handleBudgetReport);
}

async function loadBudgetTypes() {
  const data = await api("/api/budget-types");
  budgetTypes = data.types;
  $("budgetType").innerHTML = budgetTypes.map((type) => `<option value="${escapeHtml(type)}">${escapeHtml(type)}</option>`).join("");
}

function meterWidth(value, total) {
  const used = Number(value);
  const ceiling = Number(total);
  if (!Number.isFinite(used) || !Number.isFinite(ceiling) || ceiling <= 0) return 0;
  return Math.max(0, Math.min(100, (used / ceiling) * 100));
}

async function loadBudgets() {
  const data = await api("/api/budgets");
  const options = data.budgets.map((budget) => `<option value="${escapeHtml(budget.id)}">${escapeHtml(budget.month)} · ${escapeHtml(budget.type)} · ${escapeHtml(budget.status)}</option>`).join("");
  $("budgetSelect").innerHTML = options || "<option value=''>No budgets yet</option>";
  $("budgetHistory").classList.remove("placeholder");
  $("budgetHistory").innerHTML = data.budgets.length
    ? `<div class="table-wrap"><table><thead><tr><th>Month</th><th>Type</th><th class="num">Available</th><th>Status</th></tr></thead><tbody>${data.budgets.map((budget) => `<tr><td><strong>${escapeHtml(budget.month)}</strong></td><td>${escapeHtml(budget.type)}</td><td class="num">${formatPkr(budget.available_amount)}</td><td><span class="badge ${budget.status === "confirmed" ? "good" : ""}">${escapeHtml(budget.status)}</span></td></tr>`).join("")}</tbody></table></div>`
    : `<div class="empty-state"><p class="empty-state__title">No budgets yet</p><p class="empty-state__text">Create the first monthly budget and its default categories will be ready to plan.</p></div>`;
  if (currentBudget && data.budgets.some((item) => item.id === currentBudget.id)) {
    $("budgetSelect").value = currentBudget.id;
  } else if (data.budgets.length) {
    await loadBudget(data.budgets[0].id);
  } else {
    currentBudget = null;
    renderEmpty();
  }
}

async function loadBudget(budgetId) {
  if (!budgetId) return;
  try {
    currentBudget = await api(`/api/budgets/${encodeURIComponent(budgetId)}`);
    $("budgetSelect").value = budgetId;
    renderBudget();
    setStatus($("budgetStatus"), `Loaded budget ${currentBudget.month}. Status: ${currentBudget.status}.`);
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

function renderEmpty() {
  const noBudget = `<div class="empty-state"><p class="empty-state__title">No budget selected</p><p class="empty-state__text">Create this month's budget or choose one from the list to manage categories and expenses.</p></div>`;
  for (const id of ["categoryList", "expenseList", "budgetSummary"]) {
    $(id).classList.remove("placeholder");
    $(id).innerHTML = noBudget;
  }
  $("expenseCategory").innerHTML = "<option value=''>No categories</option>";
}

function renderBudget() {
  renderCategories();
  renderExpenseCategoryOptions();
  renderExpenses();
  renderSummary();
}

function renderCategories() {
  $("categoryList").classList.remove("placeholder");
  if (!currentBudget.categories.length) {
    $("categoryList").innerHTML = `
      <div class="empty-state">
        <p class="empty-state__title">No categories yet</p>
        <p class="empty-state__text">Add a category with a planned amount before recording expenses against it.</p>
      </div>`;
    return;
  }
  const breakdown = Object.fromEntries((currentBudget.summary.category_breakdown || []).map((row) => [row.id, row]));
  $("categoryList").innerHTML = `
    <div class="table-wrap">
      <table><thead><tr><th>Name</th><th class="num">Planned</th><th class="num">Actual</th><th class="num">Difference</th><th>Type</th><th>Actions</th></tr></thead><tbody>
      ${currentBudget.categories.map((category) => {
        const row = breakdown[category.id] || {};
        const overspent = Boolean(row.overspent);
        return `<tr>
          <td><strong>${escapeHtml(category.name)}</strong>${category.active ? "" : ' <span class="badge">archived</span>'}</td>
          <td class="num">${formatPkr(category.planned_amount)}</td>
          <td class="num">${formatPkr(row.actual || "0")}</td>
          <td class="num ${overspent ? "error" : ""}">${formatPkr(row.difference || "0")}</td>
          <td>${category.treat_as_savings ? "Savings transfer" : "Expense"}</td>
          <td class="row-actions">
            <button type="button" class="small" data-action="edit" data-id="${escapeHtml(category.id)}">Edit</button>
            <button type="button" class="small" data-action="archive" data-id="${escapeHtml(category.id)}">Archive</button>
            <button type="button" class="small danger" data-action="delete" data-id="${escapeHtml(category.id)}">Delete</button>
          </td></tr>`;
      }).join("")}</tbody></table>
    </div>`;
}

function renderExpenseCategoryOptions() {
  $("expenseCategory").innerHTML = currentBudget.categories
    .filter((category) => category.active)
    .map((category) => `<option value="${escapeHtml(category.id)}">${escapeHtml(category.name)}</option>`)
    .join("") || "<option value=''>No active categories</option>";
}

function renderExpenses() {
  $("expenseList").classList.remove("placeholder");
  if (!currentBudget.expenses.length) {
    $("expenseList").innerHTML = `
      <div class="empty-state">
        <p class="empty-state__title">No expenses recorded yet</p>
        <p class="empty-state__text">Log a purchase here and the monthly summary will compare it with the category plan.</p>
      </div>`;
    return;
  }
  const categoryNames = Object.fromEntries(currentBudget.categories.map((item) => [item.id, item.name]));
  $("expenseList").innerHTML = `
    <div class="table-wrap">
      <table><thead><tr><th>Description</th><th>Category</th><th class="num">Amount</th><th>Date</th><th>Actions</th></tr></thead><tbody>
      ${currentBudget.expenses.map((expense) => `<tr>
        <td><strong>${escapeHtml(expense.description)}</strong></td>
        <td>${escapeHtml(categoryNames[expense.category_id] || expense.category_id)}</td>
        <td class="num">${formatPkr(expense.amount)}</td>
        <td>${escapeHtml(expense.date)}</td>
        <td class="row-actions">
          <button type="button" class="small" data-action="edit" data-id="${escapeHtml(expense.id)}">Edit</button>
          <button type="button" class="small danger" data-action="delete" data-id="${escapeHtml(expense.id)}">Delete</button>
        </td></tr>`).join("")}</tbody></table>
    </div>`;
}

function renderSummary() {
  const s = currentBudget.summary;
  $("budgetSummary").classList.remove("placeholder");
  const plannedWidth = meterWidth(s.planned_total, s.available_amount);
  const actualWidth = meterWidth(s.actual_total, s.available_amount);
  const savingsWidth = meterWidth(s.savings, s.available_amount);
  const flags = [
    s.overall_overspent ? `<span class="badge over">Overall overspending</span>` : "",
    s.over_allocated ? `<span class="badge over">Over-allocated plan</span>` : "",
  ].filter(Boolean).join(" ");
  $("budgetSummary").innerHTML = `
    <div class="stat-grid stat-grid--3">
      <div class="stat"><p class="stat__label">Available</p><p class="stat__value">${formatPkr(s.available_amount)}</p></div>
      <div class="stat"><p class="stat__label">Planned</p><p class="stat__value">${formatPkr(s.planned_total)}</p></div>
      <div class="stat ${s.overall_overspent ? "stat--bad" : "stat--good"}"><p class="stat__label">Actual</p><p class="stat__value">${formatPkr(s.actual_total)}</p></div>
      <div class="stat"><p class="stat__label">Unallocated</p><p class="stat__value">${formatPkr(s.unallocated)}</p></div>
      <div class="stat ${Number(s.remaining_cash) < 0 ? "stat--bad" : ""}"><p class="stat__label">Remaining</p><p class="stat__value">${formatPkr(s.remaining_cash)}</p></div>
      <div class="stat"><p class="stat__label">Savings</p><p class="stat__value">${formatPkr(s.savings)}</p></div>
    </div>
    <div class="summary-meters">
      <div class="summary-row">
        <div class="summary-row__head"><span>Planned against available</span><span>${formatPkr(s.planned_total)} / ${formatPkr(s.available_amount)}</span></div>
        <div class="meter" aria-hidden="true"><span style="width:${plannedWidth}%"></span></div>
      </div>
      <div class="summary-row">
        <div class="summary-row__head"><span>Actual against available</span><span>${formatPkr(s.actual_total)} / ${formatPkr(s.available_amount)}</span></div>
        <div class="meter ${s.overall_overspent ? "meter--bad" : "meter--accent"}" aria-hidden="true"><span style="width:${actualWidth}%"></span></div>
      </div>
      <div class="summary-row">
        <div class="summary-row__head"><span>Savings set aside</span><span>${escapeHtml(s.savings_percentage)}%</span></div>
        <div class="meter" aria-hidden="true"><span style="width:${savingsWidth}%"></span></div>
      </div>
    </div>
    <p class="summary-note">${flags || "No overspending or over-allocation flags."} · Overspending categories: ${escapeHtml((s.category_overspending || []).join(", ") || "None")}</p>`;
}

async function handleCreateBudget(event) {
  event.preventDefault();
  try {
    const created = await api("/api/budgets", { method: "POST", body: {
      month: $("budgetMonth").value.trim(),
      type: $("budgetType").value,
      available_amount: $("budgetAmount").value,
    }});
    setStatus($("budgetStatus"), `Budget created for ${created.month}.`);
    await loadBudgets();
    $("budgetSelect").value = created.id;
    await loadBudget(created.id);
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

async function handleConfirmBudget() {
  if (!currentBudget) return;
  try {
    await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/confirm`, { method: "POST" });
    await loadBudget(currentBudget.id);
    setStatus($("budgetStatus"), "Budget confirmed for reporting.");
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

async function handleDeleteBudget() {
  if (!currentBudget || !window.confirm("Delete this budget and all its expenses?")) return;
  try {
    await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}`, { method: "DELETE" });
    currentBudget = null;
    setStatus($("budgetStatus"), "Budget deleted.");
    await loadBudgets();
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

async function handleCategorySubmit(event) {
  event.preventDefault();
  if (!currentBudget) return setStatus($("budgetStatus"), "Select a budget first.", "error");
  const payload = {
    name: $("categoryName").value.trim(),
    planned_amount: $("categoryPlanned").value || "0",
    treat_as_savings: $("categorySavings").checked,
  };
  try {
    if (editingCategoryId) {
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/categories/${encodeURIComponent(editingCategoryId)}`, { method: "PUT", body: payload });
      setStatus($("budgetStatus"), "Category updated.");
    } else {
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/categories`, { method: "POST", body: payload });
      setStatus($("budgetStatus"), "Category added.");
    }
    resetCategoryForm();
    await loadBudget(currentBudget.id);
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

function resetCategoryForm() {
  editingCategoryId = null;
  $("categoryName").value = "";
  $("categoryPlanned").value = "0";
  $("categorySavings").checked = false;
  $("categorySubmitBtn").textContent = "Add category";
  $("cancelCategoryBtn").classList.add("hidden");
}

async function handleCategoryAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || !currentBudget) return;
  const { action, id } = button.dataset;
  try {
    if (action === "edit") {
      const category = currentBudget.categories.find((item) => item.id === id);
      if (!category) return;
      editingCategoryId = id;
      $("categoryName").value = category.name;
      $("categoryPlanned").value = category.planned_amount;
      $("categorySavings").checked = category.treat_as_savings;
      $("categorySubmitBtn").textContent = "Update category";
      $("cancelCategoryBtn").classList.remove("hidden");
    } else if (action === "archive") {
      if (!window.confirm("Archive this category and keep its expense history?")) return;
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/categories/${encodeURIComponent(id)}?archive=true`, { method: "DELETE" });
      await loadBudget(currentBudget.id);
    } else if (action === "delete") {
      if (!window.confirm("Delete this category? Its expenses must be reassigned first.")) return;
      const reassignTo = window.prompt("Reassign expenses to category ID (blank if none)", "");
      const suffix = reassignTo ? `?reassign_to=${encodeURIComponent(reassignTo)}` : "";
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/categories/${encodeURIComponent(id)}${suffix}`, { method: "DELETE" });
      await loadBudget(currentBudget.id);
    }
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

async function handleExpenseSubmit(event) {
  event.preventDefault();
  if (!currentBudget) return setStatus($("budgetStatus"), "Select a budget first.", "error");
  const payload = {
    category_id: $("expenseCategory").value,
    description: $("expenseDescription").value.trim(),
    amount: $("expenseAmount").value,
    date: $("expenseDate").value,
  };
  try {
    if (editingExpenseId) {
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/expenses/${encodeURIComponent(editingExpenseId)}`, { method: "PUT", body: payload });
      setStatus($("budgetStatus"), "Expense updated.");
    } else {
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/expenses`, { method: "POST", body: payload });
      setStatus($("budgetStatus"), "Expense added.");
    }
    resetExpenseForm();
    await loadBudget(currentBudget.id);
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

function resetExpenseForm() {
  editingExpenseId = null;
  $("expenseDescription").value = "";
  $("expenseAmount").value = "";
  $("expenseSubmitBtn").textContent = "Add expense";
  $("cancelExpenseBtn").classList.add("hidden");
}

async function handleExpenseAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || !currentBudget) return;
  const { action, id } = button.dataset;
  try {
    if (action === "edit") {
      const expense = currentBudget.expenses.find((item) => item.id === id);
      if (!expense) return;
      editingExpenseId = id;
      $("expenseCategory").value = expense.category_id;
      $("expenseDescription").value = expense.description;
      $("expenseAmount").value = expense.amount;
      $("expenseDate").value = expense.date;
      $("expenseSubmitBtn").textContent = "Update expense";
      $("cancelExpenseBtn").classList.remove("hidden");
    } else if (action === "delete") {
      if (!window.confirm("Delete this expense?")) return;
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/expenses/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadBudget(currentBudget.id);
    }
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}

async function handleBudgetReport() {
  if (!currentBudget) return setStatus($("budgetStatus"), "Select a budget first.", "error");
  try {
    if (currentBudget.status !== "confirmed") {
      if (!window.confirm("This budget is not confirmed. Confirm it now and generate the PDF?")) return;
      await api(`/api/budgets/${encodeURIComponent(currentBudget.id)}/confirm`, { method: "POST" });
      await loadBudget(currentBudget.id);
    }
    const report = await api(`/api/reports/budget/${encodeURIComponent(currentBudget.id)}`, { method: "POST" });
    setStatus($("budgetStatus"), `Report generated: ${report.filename}`);
    await loadReports();
  } catch (error) {
    setStatus($("budgetStatus"), error.message, "error");
  }
}
