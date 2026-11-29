// Hisab Kitab's one-page dashboard. Each section talks to the FastAPI server.

const PAGE_SIZE = 20;

let expenseRows = [];
let expenseTotal = 0;
let expenseOffset = 0;
let editingExpenseID = null;
let editingIncomeID = null;

const COLORS = [
  "#4F46E5", "#06B6D4", "#F59E0B", "#EC4899", "#22C55E",
  "#A855F7", "#F97316", "#14B8A6", "#EF4444", "#84CC16", "#3B82F6",
];

// Shared helpers keep date, currency, and page updates consistent.
function todayAsText() {
  const today = new Date();
  const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60_000);
  return localDate.toISOString().slice(0, 10);
}

function money(amount, currency = "INR") {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(Number(amount || 0));
}

function escapeHTML(value) {
  const safeText = document.createElement("span");
  safeText.textContent = value ?? "";
  return safeText.innerHTML;
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, options);
  if (response.status === 204) return null;

  const contentType = response.headers.get("content-type") || "";
  const result = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail = result?.detail || result || "The request did not work.";
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join(", ") : detail);
  }

  return result;
}

function fillCategoryMenus(categories) {
  const categorySelects = [
    document.querySelector('#expense-form [name="category"]'),
    document.querySelector("#category-filter"),
  ];

  for (const select of categorySelects) {
    const previousValue = select.value;
    const firstLabel = select.id === "category-filter"
      ? "All categories"
      : "Choose a category";
    select.innerHTML = `<option value="">${firstLabel}</option>` +
      categories.map((category) =>
        `<option value="${escapeHTML(category)}">${escapeHTML(category)}</option>`,
      ).join("");
    if (categories.includes(previousValue)) select.value = previousValue;
  }
}

function showTab(tabName) {
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("hidden", panel.id !== `tab-${tabName}`);
  });
  document.querySelectorAll(".tab-button").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tabName);
  });

  if (tabName === "expenses") loadExpenses();
  if (tabName === "income") loadIncome();
}

// Overview: monthly totals and the category pie chart.
async function loadDashboard() {
  const analytics = await apiRequest("/analytics");

  document.querySelector("#overview-month").textContent = analytics.month;
  document.querySelector("#overview-spent").textContent = money(analytics.spent);
  document.querySelector("#analytic-income").textContent = money(analytics.income);
  document.querySelector("#analytic-donation").textContent = money(analytics.recommended_donation);
  document.querySelector("#analytic-savings").textContent = money(analytics.recommended_savings);
  document.querySelector("#analytic-projection").textContent = money(analytics.projected_month_end_spend);

  const change = analytics.month_over_month_change_percent;
  document.querySelector("#analytic-change").textContent =
    change === null ? "No previous-month data" : `${change > 0 ? "+" : ""}${change}%`;

  drawPieChart(analytics.category_totals);
}

function drawPieChart(categoryTotals) {
  const chart = document.querySelector("#category-chart");
  const legend = document.querySelector("#category-legend");
  const entries = Object.entries(categoryTotals)
    .filter(([, amount]) => Number(amount) > 0)
    .sort((first, second) => second[1] - first[1]);
  const total = entries.reduce((sum, [, amount]) => sum + Number(amount), 0);

  if (total === 0) {
    chart.style.background = "#26352b";
    legend.textContent = "Add expenses to see your chart.";
    return;
  }

  let angle = 0;
  const slices = [];
  legend.innerHTML = entries.map(([category, amount], index) => {
    const start = angle;
    angle += (Number(amount) / total) * 360;
    const color = COLORS[index % COLORS.length];
    slices.push(`${color} ${start}deg ${angle}deg`);
    const percent = Math.round((Number(amount) / total) * 100);

    return `<div class="legend-item">
      <span class="legend-swatch" style="background:${color}"></span>
      <span class="legend-name">${escapeHTML(category)} (${percent}%)</span>
      <span class="legend-value">${money(amount)}</span>
    </div>`;
  }).join("");

  chart.style.background = `conic-gradient(${slices.join(", ")})`;
  chart.setAttribute("aria-label", `Spending by category. Total ${money(total)}.`);
}

async function refreshDashboard() {
  try {
    await loadDashboard();
  } catch (error) {
    document.querySelector("#expense-message").textContent = error.message;
  }
}

// Expenses: filters, pages, create, edit, and delete.
function expenseFilters() {
  const query = new URLSearchParams();
  const values = {
    search: document.querySelector("#search").value.trim(),
    category: document.querySelector("#category-filter").value,
    start_date: document.querySelector("#from-date").value,
    end_date: document.querySelector("#to-date").value,
    min_amount: document.querySelector("#min-amount").value,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value) query.set(key, value);
  }
  return query;
}

async function loadExpenses() {
  const query = expenseFilters();
  query.set("limit", PAGE_SIZE);
  query.set("offset", expenseOffset);
  const result = await apiRequest(`/expenses?${query}`);
  expenseRows = result.items;
  expenseTotal = result.total;
  drawExpenseList();
}

function drawExpenseList() {
  const list = document.querySelector("#expenses");
  const currentPage = Math.floor(expenseOffset / PAGE_SIZE) + 1;
  const pageCount = Math.max(1, Math.ceil(expenseTotal / PAGE_SIZE));

  document.querySelector("#expense-message").textContent = expenseTotal
    ? `${expenseTotal} matching expenses`
    : "No expenses match these filters.";
  document.querySelector("#page-info").textContent = `Page ${currentPage} of ${pageCount}`;
  document.querySelector("#previous-page").disabled = expenseOffset === 0;
  document.querySelector("#next-page").disabled = expenseOffset + PAGE_SIZE >= expenseTotal;

  list.innerHTML = expenseRows.map((expense) => `
    <article class="expense">
      <div class="expense-top">
        <div><div class="expense-name">${escapeHTML(expense.title)}</div>
          <div class="meta">${escapeHTML(expense.category)} · ${escapeHTML(expense.date)} · ${escapeHTML(expense.payment_method || "No payment method")}</div>
        </div>
        <strong class="amount">${money(expense.amount, expense.currency || "INR")}</strong>
      </div>
      ${expense.notes ? `<div class="meta">${escapeHTML(expense.notes)}</div>` : ""}
      <div class="expense-bottom"><span></span><div class="actions">
        <button class="secondary" data-edit-expense="${expense.id}" type="button">Edit</button>
        <button class="delete" data-delete-expense="${expense.id}" type="button">Delete</button>
      </div></div>
    </article>
  `).join("");
}

async function saveExpense(event) {
  event.preventDefault();
  const form = document.querySelector("#expense-form");
  const data = new FormData(form);
  const expense = {
    title: data.get("title").trim(),
    amount: Number(data.get("amount")),
    category: data.get("category"),
    date: data.get("date"),
    payment_method: data.get("payment_method") || null,
    notes: data.get("notes").trim() || null,
  };
  const editing = editingExpenseID !== null;
  const address = editing ? `/expenses/${editingExpenseID}` : "/expenses";

  try {
    await apiRequest(address, {
      method: editing ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(expense),
    });
    resetExpenseForm();
    await loadExpenses();
    await refreshDashboard();
  } catch (error) {
    document.querySelector("#expense-error").textContent = error.message;
  }
}

function resetExpenseForm() {
  editingExpenseID = null;
  const form = document.querySelector("#expense-form");
  form.reset();
  form.elements.date.value = todayAsText();
  document.querySelector("#expense-form-heading").textContent = "Add an expense";
  document.querySelector("#save-expense").textContent = "Save expense";
  document.querySelector("#cancel-expense-edit").classList.add("hidden");
  document.querySelector("#expense-error").textContent = "";
}

function editExpense(expenseID) {
  const expense = expenseRows.find((row) => row.id === Number(expenseID));
  if (!expense) return;

  editingExpenseID = expense.id;
  const form = document.querySelector("#expense-form");
  for (const field of ["title", "amount", "category", "date", "payment_method", "notes"]) {
    form.elements[field].value = expense[field] ?? "";
  }
  document.querySelector("#expense-form-heading").textContent = "Edit an expense";
  document.querySelector("#save-expense").textContent = "Save changes";
  document.querySelector("#cancel-expense-edit").classList.remove("hidden");
  form.scrollIntoView({ behavior: "smooth" });
}

async function deleteExpense(expenseID) {
  if (!window.confirm("Delete this expense?")) return;
  await apiRequest(`/expenses/${expenseID}`, { method: "DELETE" });
  await loadExpenses();
  await refreshDashboard();
}

// Income is managed from its dashboard tab.
async function loadIncome() {
  const entries = await apiRequest("/income");
  const month = todayAsText().slice(0, 7);
  const monthEntries = entries.filter((entry) => entry.date.startsWith(month));
  const total = monthEntries.reduce((sum, entry) => sum + Number(entry.amount), 0);
  document.querySelector("#income-total").textContent = money(total);
  document.querySelector("#income-count").textContent = `${entries.length} entry/entries`;
  document.querySelector("#income-message").textContent = entries.length ? "" : "No income recorded yet.";
  document.querySelector("#income-records").innerHTML = entries.map((entry) => createRecordCard(entry, entry.source, "income")).join("");
}

async function saveIncome(event) {
  event.preventDefault();
  const form = document.querySelector("#income-form");
  const data = new FormData(form);
  const entry = {
    source: data.get("source").trim(), amount: Number(data.get("amount")),
    date: data.get("date"), notes: data.get("notes").trim() || null,
  };
  try {
    await apiRequest(editingIncomeID ? `/income/${editingIncomeID}` : "/income", {
      method: editingIncomeID ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entry),
    });
    editingIncomeID = null;
    form.reset();
    form.elements.date.value = todayAsText();
    document.querySelector("#income-form-heading").textContent = "Add income";
    document.querySelector("#cancel-income-edit").classList.add("hidden");
    await loadIncome();
    await refreshDashboard();
  } catch (error) {
    document.querySelector("#income-error").textContent = error.message;
  }
}

function createRecordCard(entry, title, type) {
  const notes = entry.notes ? `<p class="meta">${escapeHTML(entry.notes)}</p>` : "";
  return `<article class="expense">
    <div class="expense-top"><div><strong>${escapeHTML(title)}</strong><div class="meta">${escapeHTML(entry.date)}</div></div>
      <strong class="amount">${money(entry.amount, entry.currency || "INR")}</strong></div>
    ${notes}<div class="expense-bottom"><span></span><div class="actions">
      <button class="secondary" data-edit-${type}="${entry.id}" type="button">Edit</button>
      <button class="delete" data-delete-${type}="${entry.id}" type="button">Delete</button>
    </div></div></article>`;
}

async function handleIncomeRecordClick(event) {
  const editButton = event.target.closest("[data-edit-income]");
  const deleteButton = event.target.closest("[data-delete-income]");

  if (editButton) {
    const entries = await apiRequest("/income");
    const entry = entries.find((row) => row.id === Number(editButton.dataset.editIncome));
    if (!entry) return;

    editingIncomeID = entry.id;
    const form = document.querySelector("#income-form");
    for (const key of ["source", "amount", "date", "notes"]) {
      form.elements[key].value = entry[key] ?? "";
    }
    document.querySelector("#income-form-heading").textContent = "Edit income";
    document.querySelector("#cancel-income-edit").classList.remove("hidden");
    form.scrollIntoView({ behavior: "smooth" });
  }

  if (deleteButton && window.confirm("Delete this income entry?")) {
    await apiRequest(`/income/${deleteButton.dataset.deleteIncome}`, { method: "DELETE" });
    await loadIncome();
    await refreshDashboard();
  }
}

// Connect buttons and forms to the functions above.
function connectPageEvents() {
  document.querySelectorAll(".tab-button").forEach((button) => {
    button.addEventListener("click", () => showTab(button.dataset.tab));
  });

  document.querySelector("#expense-form").addEventListener("submit", saveExpense);
  document.querySelector("#cancel-expense-edit").addEventListener("click", resetExpenseForm);
  document.querySelector("#expenses").addEventListener("click", async (event) => {
    const edit = event.target.closest("[data-edit-expense]");
    const remove = event.target.closest("[data-delete-expense]");
    if (edit) editExpense(edit.dataset.editExpense);
    if (remove) await deleteExpense(remove.dataset.deleteExpense);
  });

  for (const filterID of ["search", "category-filter", "from-date", "to-date", "min-amount"]) {
    document.querySelector(`#${filterID}`).addEventListener(
      filterID === "search" ? "input" : "change",
      () => { expenseOffset = 0; loadExpenses(); },
    );
  }
  document.querySelector("#previous-page").addEventListener("click", () => {
    expenseOffset = Math.max(0, expenseOffset - PAGE_SIZE);
    loadExpenses();
  });
  document.querySelector("#next-page").addEventListener("click", () => {
    expenseOffset += PAGE_SIZE;
    loadExpenses();
  });
  document.querySelector("#clear-filters").addEventListener("click", () => {
    for (const id of ["search", "category-filter", "from-date", "to-date", "min-amount"]) {
      document.querySelector(`#${id}`).value = "";
    }
    expenseOffset = 0;
    loadExpenses();
  });
  document.querySelector("#income-form").addEventListener("submit", saveIncome);
  document.querySelector("#cancel-income-edit").addEventListener("click", resetIncomeForm);
  document.querySelector("#income-records").addEventListener("click", handleIncomeRecordClick);
}

function resetIncomeForm() {
  const form = document.querySelector("#income-form");
  form.reset();
  form.elements.date.value = todayAsText();
  editingIncomeID = null;
  document.querySelector("#income-form-heading").textContent = "Add income";
  document.querySelector("#cancel-income-edit").classList.add("hidden");
}

async function startDashboard() {
  try {
    const categories = await apiRequest("/expense-categories");
    fillCategoryMenus(categories);

    const today = todayAsText();
    for (const form of [
      document.querySelector("#expense-form"),
      document.querySelector("#income-form"),
    ]) {
      form.elements.date.value = today;
    }
    connectPageEvents();
    await loadDashboard();
    await loadExpenses();
  } catch (error) {
    document.querySelector("#expense-message").textContent = error.message;
  }
}

startDashboard();
