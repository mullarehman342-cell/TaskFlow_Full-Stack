const $ = (id) => document.getElementById(id);
const ORDER = ["todo", "doing", "done"];
let tasks = [], editingId = null, registering = false;

async function api(path, method = "GET", body) {
  const res = await fetch("/api" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: method === "GET" ? undefined : JSON.stringify(body || {}),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && path.startsWith("/tasks")) showAuth();
    throw new Error(data.error || "Something went wrong.");
  }
  return data;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  setTimeout(() => $("toast").classList.remove("show"), 2200);
}

function showAuth() {
  tasks = [];
  $("app").hidden = true;
  $("auth").hidden = false;
  if ($("dialog").open) $("dialog").close();
}

async function showApp(user) {
  $("auth").hidden = true;
  $("app").hidden = false;
  $("hello").textContent = `Hi, ${user.name} 👋`;
  $("authForm").reset();
  await refresh();
}

async function refresh() {
  tasks = await api("/tasks");
  render();
}

function today() {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 10);
}

// Elements are built with textContent, so user input can never run as HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function card(task) {
  const node = el("div", "", `task ${task.priority}`);
  node.draggable = true;
  node.ondragstart = (e) => e.dataTransfer.setData("text/plain", task.id);
  node.append(el("strong", task.title));
  if (task.description) node.append(el("p", task.description));
  const late = task.due_date && task.due_date < today() && task.status !== "done";
  const info = `${task.priority.toUpperCase()} priority` + (task.due_date ? ` · Due ${task.due_date}` : "") + (late ? " · OVERDUE" : "");
  node.append(el("small", info, late ? "late" : ""));

  const actions = el("div", "", "actions");
  const button = (label, title, onClick) => {
    const b = el("button", label);
    b.title = title;
    b.onclick = onClick;
    actions.append(b);
  };
  const index = ORDER.indexOf(task.status);
  if (index > 0) button("←", "Move back", () => move(task.id, ORDER[index - 1]));
  if (index < 2) button("→", "Move forward", () => move(task.id, ORDER[index + 1]));
  button("✏️", "Edit", () => openForm(task));
  button("🗑️", "Delete", () => remove(task.id));
  node.append(actions);
  return node;
}

function render() {
  const query = $("search").value.toLowerCase();
  const priority = $("filter").value;
  const visible = tasks.filter((t) =>
    (t.title + " " + t.description).toLowerCase().includes(query) && (!priority || t.priority === priority));
  document.querySelectorAll(".column").forEach((column) => {
    const list = column.querySelector(".list");
    const items = visible.filter((t) => t.status === column.dataset.status);
    list.replaceChildren(...items.map(card));
    if (!items.length) list.append(el("p", "Nothing here yet", "muted"));
  });
  const done = tasks.filter((t) => t.status === "done").length;
  const percent = tasks.length ? Math.round((done / tasks.length) * 100) : 0;
  $("total").textContent = tasks.length;
  $("active").textContent = tasks.filter((t) => t.status === "doing").length;
  $("done").textContent = done;
  $("overdue").textContent = tasks.filter((t) => t.due_date && t.due_date < today() && t.status !== "done").length;
  $("bar").style.width = percent + "%";
  $("percent").textContent = `${percent}% completed`;
}

async function move(id, status) {
  try {
    await api(`/tasks/${id}`, "PUT", { status });
    await refresh();
    if (status === "done") toast("🎉 Task completed!");
  } catch (err) { toast(err.message); }
}

async function remove(id) {
  if (!confirm("Delete this task?")) return;
  try {
    await api(`/tasks/${id}`, "DELETE");
    await refresh();
    toast("Task deleted");
  } catch (err) { toast(err.message); }
}

function openForm(task) {
  editingId = task ? task.id : null;
  $("taskForm").reset();
  $("formError").textContent = "";
  $("formTitle").textContent = task ? "Edit task" : "New task";
  if (task) {
    for (const key of ["title", "description", "priority", "status"]) $(key).value = task[key];
    $("due").value = task.due_date || "";
  }
  $("dialog").showModal();
}

$("taskForm").onsubmit = async (e) => {
  e.preventDefault();
  const data = {
    title: $("title").value, description: $("description").value,
    priority: $("priority").value, status: $("status").value, due_date: $("due").value,
  };
  try {
    await api(editingId ? `/tasks/${editingId}` : "/tasks", editingId ? "PUT" : "POST", data);
    $("dialog").close();
    await refresh();
    toast("Saved ✔");
  } catch (err) { $("formError").textContent = err.message; }
};

$("authForm").onsubmit = async (e) => {
  e.preventDefault();
  $("authError").textContent = "";
  try {
    const user = await api(registering ? "/register" : "/login", "POST",
      { name: $("name").value, email: $("email").value, password: $("password").value });
    await showApp(user);
  } catch (err) { $("authError").textContent = err.message; }
};

$("switchBtn").onclick = () => {
  registering = !registering;
  $("name").hidden = !registering;
  $("name").required = registering;
  $("authTitle").textContent = registering ? "Create account" : "Welcome back";
  $("authBtn").textContent = registering ? "Sign up" : "Log in";
  $("switchBtn").textContent = registering ? "Already have an account? Log in" : "New here? Create an account";
  $("authError").textContent = "";
};

$("logoutBtn").onclick = async () => { await api("/logout", "POST"); showAuth(); };
$("newBtn").onclick = () => openForm();
$("cancelBtn").onclick = () => $("dialog").close();
$("search").oninput = render;
$("filter").onchange = render;

document.querySelectorAll(".column").forEach((column) => {
  column.ondragover = (e) => { e.preventDefault(); column.classList.add("over"); };
  column.ondragleave = () => column.classList.remove("over");
  column.ondrop = (e) => {
    e.preventDefault();
    column.classList.remove("over");
    const id = Number(e.dataTransfer.getData("text/plain"));
    if (tasks.some((t) => t.id === id)) move(id, column.dataset.status);
  };
});

const applyTheme = (dark) => document.body.classList.toggle("dark", dark);
try { applyTheme(localStorage.getItem("theme") === "dark"); } catch {}
$("themeBtn").onclick = () => {
  applyTheme(!document.body.classList.contains("dark"));
  try { localStorage.setItem("theme", document.body.classList.contains("dark") ? "dark" : "light"); } catch {}
};

api("/me").then(showApp).catch(showAuth);
