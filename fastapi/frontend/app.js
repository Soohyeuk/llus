const API_BASE = "/api/todos";

const todoForm = document.getElementById("todo-form");
const todoList = document.getElementById("todo-list");
const refreshBtn = document.getElementById("refresh-btn");
const showOverdueBtn = document.getElementById("show-overdue-btn");
const deleteCompletedBtn = document.getElementById("delete-completed-btn");
const filterCompleted = document.getElementById("filter-completed");
const filterSearch = document.getElementById("filter-search");

let showingOverdue = false;

// ── Fetch helpers ────────────────────────────────────────

async function fetchTodos() {
  showingOverdue = false;
  const params = new URLSearchParams();

  const completedVal = filterCompleted.value;
  if (completedVal !== "") {
    params.set("completed", completedVal);
  }

  const searchVal = filterSearch.value.trim();
  if (searchVal) {
    params.set("search", searchVal);
  }

  const query = params.toString();
  const url = query ? `${API_BASE}?${query}` : API_BASE;

  const response = await fetch(url);
  const todos = await response.json();
  renderTodos(todos);
  fetchStats();
}

async function fetchOverdue() {
  showingOverdue = true;
  const response = await fetch(`${API_BASE}/overdue`);
  const todos = await response.json();
  renderTodos(todos);
}

async function fetchStats() {
  const response = await fetch(`${API_BASE}/stats`);
  const stats = await response.json();
  document.getElementById("stat-total").textContent = stats.total;
  document.getElementById("stat-completed").textContent = stats.completed;
  document.getElementById("stat-pending").textContent = stats.pending;
  document.getElementById("stat-overdue").textContent = stats.overdue;
}

async function deleteCompleted() {
  const response = await fetch(`${API_BASE}/completed`, { method: "DELETE" });
  const result = await response.json();
  alert(`Deleted ${result.deleted} completed todo(s).`);
  fetchTodos();
}

// ── Render ───────────────────────────────────────────────

function renderTodos(todos) {
  todoList.innerHTML = "";

  if (!todos.length) {
    const empty = document.createElement("li");
    empty.className = "empty";
    empty.textContent = showingOverdue ? "No overdue todos." : "No todos yet.";
    todoList.appendChild(empty);
    return;
  }

  const now = new Date();

  todos.forEach((todo) => {
    const li = document.createElement("li");
    const isOverdue =
      todo.due_date && new Date(todo.due_date) < now && !todo.completed;
    let classes = "todo";
    if (todo.completed) classes += " completed";
    if (isOverdue) classes += " overdue";
    li.className = classes;

    let dueDateHtml = "";
    if (todo.due_date) {
      const dateStr = new Date(todo.due_date).toLocaleString();
      const cssClass = isOverdue ? "due-date overdue-text" : "due-date";
      dueDateHtml = `<div class="${cssClass}">Due: ${escapeHtml(dateStr)}</div>`;
    }

    li.innerHTML = `
      <div class="todo-body">
        <h3>${escapeHtml(todo.title)}</h3>
        <p>${escapeHtml(todo.description || "No description")}</p>
        ${dueDateHtml}
      </div>
      <div class="actions">
        <button data-action="toggle">${todo.completed ? "Undo" : "Done"}</button>
        <button data-action="delete" class="danger">Delete</button>
      </div>
    `;

    li.querySelector('[data-action="toggle"]').addEventListener("click", async () => {
      await updateTodo(todo.id, {
        title: todo.title,
        description: todo.description,
        completed: !todo.completed,
        due_date: todo.due_date,
      });
      fetchTodos();
    });

    li.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      await deleteTodo(todo.id);
      fetchTodos();
    });

    todoList.appendChild(li);
  });
}

// ── CRUD helpers ─────────────────────────────────────────

async function createTodo(payload) {
  await fetch(API_BASE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

async function updateTodo(id, payload) {
  await fetch(`${API_BASE}/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

async function deleteTodo(id) {
  await fetch(`${API_BASE}/${id}`, { method: "DELETE" });
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

// ── Event listeners ──────────────────────────────────────

todoForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(todoForm);
  const title = (formData.get("title") || "").toString().trim();
  const description = (formData.get("description") || "").toString().trim();
  const dueDateRaw = (formData.get("due_date") || "").toString().trim();

  if (!title) {
    return;
  }

  const payload = { title, description };
  if (dueDateRaw) {
    payload.due_date = new Date(dueDateRaw).toISOString();
  }

  await createTodo(payload);
  todoForm.reset();
  fetchTodos();
});

refreshBtn.addEventListener("click", fetchTodos);
showOverdueBtn.addEventListener("click", fetchOverdue);
deleteCompletedBtn.addEventListener("click", deleteCompleted);

let searchTimeout;
filterSearch.addEventListener("input", () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(fetchTodos, 300);
});

filterCompleted.addEventListener("change", fetchTodos);

// ── Init ─────────────────────────────────────────────────

fetchTodos();
