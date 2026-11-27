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

async function loadBudgets() {
  const data = await api("/api/budgets");
  const options = data.budgets.map((budget) => `<option value="${escapeHtml(budget.id)}">${escapeHtml(budget.month)} — ${escapeHtml(budget.type)}</option>`).join("");
  $("budgetSelect").innerHTML = options || "<option value=''>No budgets yet</option>";
  $("budgetHistory").innerHTML = data.budgets.length
    ? `<table><thead><tr><th>Month</th><th>Type</th><th>Available</th><th>Status</th></tr></thead><tbody>${data.budgets.map((budget) => `<tr><td>${escapeHtml(budget.month)}</td><td>${escapeHtml(budget.type)}</td><td>${formatPkr(budget.available_amount)}</td><td>${escapeHtml(budget.status)}</td></tr>`).join("")}</tbody></table>`
    : "<p class='placeholder'>No budgets yet.</p>";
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
  $("categoryList").innerHTML = "<p class='placeholder'>Create or select a budget to manage categories.</p>";
  $("expenseList").innerHTML = "<p class='placeholder'>No expenses yet.</p>";
  $("expenseCategory").innerHTML = "<option value=''>No categories</option>";
  $("budgetSummary").innerHTML = "<p class='placeholder'>Create or select a budget to see a summary.</p>";
}

function renderBudget() {
  renderCategories();
  renderExpenseCategoryOptions();
  renderExpenses();
  renderSummary();
}

function renderCategories() {
  if (!currentBudget.categories.length) {
    $("categoryList").innerHTML = "<p class='placeholder'>No categories yet.</p>";
    return;
  }
  $("categoryList").innerHTML = `
    <table><thead><tr><th>Name</th><th>Planned</th><th>Type</th><th>Actions</th></tr></thead><tbody>
    ${currentBudget.categories.map((category) => `<tr>
      <td>${escapeHtml(category.name)}${category.active ? "" : " (archived)"}</td>
      <td>${formatPkr(category.planned_amount)}</td>
      <td>${category.treat_as_savings ? "Savings transfer" : "Expense"}</td>
      <td class="row-actions">
        <button type="button" data-action="edit" data-id="${escapeHtml(category.id)}">Edit</button>
        <button type="button" class="danger" data-action="delete" data-id="${escapeHtml(category.id)}">Delete</button>
        <button type="button" class="secondary" data-action="archive" data-id="${escapeHtml(category.id)}">Archive</button>
      </td></tr>`).join("")}</tbody></table>`;
}

function renderExpenseCategoryOptions() {
  $("expenseCategory").innerHTML = currentBudget.categories
    .filter((category) => category.active)
    .map((category) => `<option value="${escapeHtml(category.id)}">${escapeHtml(category.name)}</option>`)
    .join("") || "<option value=''>No active categories</option>";
}

function renderExpenses() {
  if (!currentBudget.expenses.length) {
    $("expenseList").innerHTML = "<p class='placeholder'>No expenses recorded yet.</p>";
    return;
  }
  const categoryNames = Object.fromEntries(currentBudget.categories.map((item) => [item.id, item.name]));
  $("expenseList").innerHTML = `
    <table><thead><tr><th>Description</th><th>Category</th><th>Amount</th><th>Date</th><th>Actions</th></tr></thead><tbody>
    ${currentBudget.expenses.map((expense) => `<tr>
      <td>${escapeHtml(expense.description)}</td>
      <td>${escapeHtml(categoryNames[expense.category_id] || expense.category_id)}</td>
      <td>${formatPkr(expense.amount)}</td>
      <td>${escapeHtml(expense.date)}</td>
      <td class="row-actions">
        <button type="button" data-action="edit" data-id="${escapeHtml(expense.id)}">Edit</button>
        <button type="button" class="danger" data-action="delete" data-id="${escapeHtml(expense.id)}">Delete</button>
      </td></tr>`).join("")}</tbody></table>`;
}

function renderSummary() {
  const s = currentBudget.summary;
  $("budgetSummary").innerHTML = `
    <table><tbody>
      <tr><th>Available amount</th><td>${formatPkr(s.available_amount)}</td></tr>
      <tr><th>Total planned</th><td>${formatPkr(s.planned_total)}</td></tr>
      <tr><th>Total actual</th><td>${formatPkr(s.actual_total)}</td></tr>
      <tr><th>Unallocated</th><td>${formatPkr(s.unallocated)}</td></tr>
      <tr><th>Remaining balance</th><td>${formatPkr(s.remaining_cash)}</td></tr>
      <tr><th>Savings</th><td>${formatPkr(s.savings)}</td></tr>
      <tr><th>Savings percentage</th><td>${escapeHtml(s.savings_percentage)}%</td></tr>
      <tr><th>Overall overspending</th><td>${s.overall_overspent ? "<span class='badge over'>Yes</span>" : "No"}</td></tr>
      <tr><th>Over-allocated plan</th><td>${s.over_allocated ? "<span class='badge over'>Yes</span>" : "No"}</td></tr>
    </tbody></table>
    <p>Overspending categories: ${escapeHtml(s.category_overspending.join(", ") || "None")}</p>`;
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
