(function () {
    "use strict";

    const $ = (sel) => document.querySelector(sel);
    const tokenStore = window.sessionStorage;
    const TOKEN_KEY = "crm_token";

    window.__currentUserId = null;
    window.__currentUserRole = null;

    function getToken() {
        return tokenStore.getItem(TOKEN_KEY) || (document.cookie.match(/access_token=([^;]+)/) || [])[1] || "";
    }

    function setToken(token) {
        if (token) tokenStore.setItem(TOKEN_KEY, token);
        else tokenStore.removeItem(TOKEN_KEY);
    }

    function headers(json) {
        const h = { "Authorization": "Bearer " + getToken() };
        if (json !== false) h["Content-Type"] = "application/json";
        return h;
    }

    function setError(el, msg) {
        const box = document.getElementById(el);
        if (box) {
            box.textContent = msg || "";
            box.style.display = msg ? "block" : "none";
        }
    }

    async function postJSON(url, body) {
        const res = await fetch(url, { method: "POST", headers: headers(true), credentials: "same-origin", body: JSON.stringify(body) });
        const data = await res.json().catch(() => ({}));
        return { status: res.status, data };
    }

    async function patchJSON(url, body) {
        const res = await fetch(url, { method: "PATCH", headers: headers(true), credentials: "same-origin", body: JSON.stringify(body) });
        const data = await res.json().catch(() => ({}));
        return { status: res.status, data };
    }

    async function getJSON(url) {
        const res = await fetch(url, { headers: headers(true), credentials: "same-origin" });
        return { status: res.status, data: await res.json().catch(() => ({})) };
    }

    function getStatusLabel(status) {
        const map = { todo: "Todo", in_progress: "In Progress", done: "Done" };
        return map[status] || status;
    }

    function canEditTask(task) {
        const role = window.__currentUserRole;
        const uid = window.__currentUserId;
        if (!role) return false;
        if (role === "admin" || role === "manager") return true;
        return role === "worker" && task.assignee_id === uid;
    }

    function canManage() {
        const r = window.__currentUserRole;
        return r === "admin" || r === "manager";
    }

    function canAttach() {
        return canManage();
    }

    function attachmentHtml(a) {
        const dl = `<a href="/api/attachments/${a.id}/download" download="${a.original_name}">Скачать</a>`;
        let preview = "";
        if (a.mime_type && a.mime_type.startsWith("image/")) {
            preview = `<div class="attach-preview"><img src="/api/attachments/${a.id}/view" alt="${a.original_name}"></div>`;
        } else if (a.mime_type === "application/pdf") {
            preview = `<div class="attach-preview"><embed src="/api/attachments/${a.id}/view" type="application/pdf" style="width:100%;height:90px"></div>`;
        }
        return `<div class="attach-item">📎 ${a.original_name} (${a.size_bytes} байт) — ${dl}${preview}</div>`;
    }

    function renderCard(task) {
        const el = document.createElement("div");
        el.className = "task-card draggable" + (task.status === "in_progress" ? " task-in-progress" : "");
        el.setAttribute("draggable", "true");
        el.setAttribute("data-task-id", String(task.id));
        el.setAttribute("data-status", task.status);
        const title = document.createElement("strong");
        title.textContent = task.title;
        const meta = document.createElement("span");
        meta.className = "task-card-meta";
        meta.textContent = task.description ? task.description : "без описания";
        const attach = document.createElement("div");
        attach.className = "attach-row";
        const fileInput = document.createElement("input");
        fileInput.type = "file";
        fileInput.className = "attach-input";
        fileInput.style.display = "none";
        fileInput.accept = ".png,.jpg,.jpeg,.webp,.avif,.pdf,.docx,.xlsx,.pptx,.md,.txt";
        const attachBtn = document.createElement("button");
        attachBtn.type = "button";
        attachBtn.className = "attach-btn";
        attachBtn.textContent = "📎";
        if (canAttach()) {
            attachBtn.addEventListener("click", () => fileInput.click());
            fileInput.addEventListener("change", async () => {
                const file = fileInput.files[0];
                if (!file) return;
                const fd = new FormData();
                fd.append("file", file);
                setError("board-message", "");
                const res = await fetch("/api/tasks/" + task.id + "/attachments", {
                    method: "POST",
                    headers: { "Authorization": "Bearer " + getToken() },
                    credentials: "same-origin",
                    body: fd,
                });
                if (res.status === 201) {
                    renderTaskAttachments(task.id);
                } else {
                    const d = await res.json().catch(() => ({}));
                    setError("board-message", (d && d.error) || "Не удалось прикрепить файл");
                }
                fileInput.value = "";
            });
        } else {
            attachBtn.disabled = true;
            attachBtn.title = "Прикреплять файлы могут только администратор и менеджер";
        }
        const list = document.createElement("div");
        list.className = "attach-list";
        list.id = "att-" + task.id;

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "attach-btn del-btn";
        delBtn.textContent = "✕";
        delBtn.title = "Удалить задачу";
        if (canManage()) {
            delBtn.addEventListener("click", async () => {
                if (!confirm("Удалить задачу?")) return;
                const res = await fetch("/api/tasks/" + task.id, {
                    method: "DELETE",
                    headers: headers(true),
                    credentials: "same-origin",
                });
                if (res.status === 200) await loadTasks();
                else setError("board-message", "Не удалось удалить задачу");
            });
        } else {
            delBtn.style.display = "none";
        }

        attach.appendChild(attachBtn);
        attach.appendChild(fileInput);
        attach.appendChild(delBtn);
        el.appendChild(title);
        el.appendChild(meta);
        el.appendChild(attach);
        el.appendChild(list);
        if (canAttach()) {
            renderTaskAttachments(task.id);
        }
        return el;
    }

    async function renderTaskAttachments(taskId) {
        const list = document.getElementById("att-" + taskId);
        if (!list) return;
        const res = await getJSON("/api/tasks/" + taskId + "/attachments");
        if (res.status === 200) {
            list.innerHTML = (res.data || []).map(attachmentHtml).join("");
        }
    }

    let tasksSnapshot = [];
    const columnIds = { todo: "col-todo", in_progress: "col-in_progress", done: "col-done" };

    async function loadTasks() {
        const res = await getJSON("/api/tasks/all");
        if (res.status !== 200) return;
        tasksSnapshot = res.data.tasks || [];
        renderBoard(tasksSnapshot);
    }

    function renderBoard(tasks) {
        for (const key of Object.keys(columnIds)) {
            const list = document.getElementById(columnIds[key]);
            if (list) list.innerHTML = "";
            const countEl = document.getElementById("count-" + key);
            if (countEl) countEl.textContent = "0";
        }
        tasks.forEach((t) => {
            const list = document.getElementById(columnIds[t.status]);
            if (!list) return;
            list.appendChild(renderCard(t));
            const countEl = document.getElementById("count-" + t.status);
            if (countEl) countEl.textContent = String(Number(countEl.textContent) + 1);
        });
    }

    function initDragAndDrop() {
        const board = $("#kanban");
        if (!board) return;
        let draggedId = null;
        let sourceStatus = null;

        board.addEventListener("dragstart", (e) => {
            const card = e.target.closest(".task-card");
            if (!card) return;
            draggedId = card.getAttribute("data-task-id");
            sourceStatus = card.getAttribute("data-status");
            card.classList.add("dragging");
            e.dataTransfer.effectAllowed = "move";
            e.dataTransfer.setData("text/plain", draggedId);
        });

        board.addEventListener("dragend", (e) => {
            const card = e.target.closest(".task-card");
            if (card) card.classList.remove("dragging");
        });

        board.addEventListener("dragover", (e) => {
            const list = e.target.closest(".kanban-list");
            if (!list) return;
            e.preventDefault();
            e.dataTransfer.dropEffect = "move";
            list.classList.add("drag-over");
        });

        board.addEventListener("dragleave", (e) => {
            const list = e.target.closest(".kanban-list");
            if (list) list.classList.remove("drag-over");
        });

        board.addEventListener("drop", async (e) => {
            const list = e.target.closest(".kanban-list");
            const over = e.target.closest(".kanban-column");
            const targetStatus = over ? over.getAttribute("data-status") : null;
            e.preventDefault();
            if (list) list.classList.remove("drag-over");
            if (!draggedId || !targetStatus || targetStatus === sourceStatus) {
                renderBoard(tasksSnapshot);
                draggedId = null;
                sourceStatus = null;
                return;
            }
            const res = await patchJSON("/api/tasks/" + draggedId + "/status", { status: targetStatus });
            if (res.status === 200) {
                await loadTasks();
            } else {
                setError("board-message", (res.data && res.data.error) || "Не удалось переместить задачу");
                renderBoard(tasksSnapshot);
            }
            draggedId = null;
            sourceStatus = null;
        });
    }

    function initAiModal() {
        const btn = $("#ai-advice-btn");
        const modal = $("#ai-modal");
        const closeBtn = $("#ai-modal-close");
        const body = $("#ai-modal-body");
        if (!btn || !modal) return;
        btn.addEventListener("click", async () => {
            body.innerHTML = "<p class='hint'>ИИ думает…</p>";
            modal.hidden = false;
            const res = await postJSON("/api/ai/advice", {});
            if (res.status === 200) {
                body.innerHTML = "<p>" + (res.data.advice || "Нет ответа").replace(/\n/g, "<br>") + "</p>";
            } else {
                body.innerHTML = "<p class='hint'>" + ((res.data && res.data.error) || "Ошибка ИИ-ассистента") + "</p>";
            }
        });

        function closeModal() { if (modal) modal.hidden = true; }
        if (closeBtn) closeBtn.addEventListener("click", closeModal);
        modal.addEventListener("click", (e) => {
            if (e.target === modal || e.target.classList.contains("modal-backdrop")) closeModal();
        });
    }

    function initLogout() {
        const btn = $("#logout-btn");
        if (!btn) return;
        btn.addEventListener("click", async () => {
            setToken("");
            await postJSON("/api/auth/logout", {});
            window.location.href = "/";
        });
    }

    function initLoginForm() {
        const form = $("#login-form");
        if (!form) return;
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            setError("auth-error", "");
            const fd = new FormData(form);
            const { status, data } = await postJSON("/api/auth/login", {
                username: fd.get("username"),
                password: fd.get("password"),
            });
            if (status === 200) {
                setToken(data.token || "");
                window.location.href = "/";
            } else {
                setError("auth-error", (data && data.error) || "Ошибка входа");
            }
        });
    }

    function initRegisterForm() {
        const form = $("#register-form");
        if (!form) return;
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            setError("auth-error", "");
            const fd = new FormData(form);
            const { status, data } = await postJSON("/api/auth/register", {
                username: fd.get("username"),
                email: fd.get("email"),
                password: fd.get("password"),
            });
            if (status === 201) {
                setToken(data.token || "");
                window.location.href = "/";
            } else {
                setError("auth-error", (data && data.error) || "Ошибка регистрации");
            }
        });
    }

    async function initCreateForm() {
        const form = $("#create-task-form");
        if (!form) return;
        const assigneeSel = $("#create-assignee");
        const projectSel = $("#create-project");
        const workerSel = $("#assign-project-worker");
        let users = [];
        let ures = await getJSON("/api/users");
        if (ures.status === 200) users = ures.data.users || [];
        if (assigneeSel) {
            assigneeSel.innerHTML = users.map((u) => `<option value="${u.id}">${u.username} (${u.role})</option>`).join("");
        }
        if (workerSel) {
            workerSel.innerHTML = '<option value="">— не назначен —</option>' + users.filter((u) => u.role === "worker").map((u) => `<option value="${u.id}">${u.username}</option>`).join("");
        }
        if (projectSel) {
            const pres = await getJSON("/api/projects");
            if (pres.status === 200) {
                projectSel.innerHTML = '<option value="">— без проекта —</option>' + (pres.data.projects || []).map((p) => `<option value="${p.id}">${p.title}</option>`).join("");
            }
        }
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            setError("create-error", "");
            const fd = new FormData(form);
            const body = { title: fd.get("title"), description: fd.get("description") || "", status: "todo" };
            const assignee = fd.get("assignee_id");
            if (assignee) body.assignee_id = Number(assignee);
            const project = fd.get("project_id");
            if (project) body.project_id = Number(project);
            const res = await postJSON("/api/tasks", body);
            if (res.status === 201) {
                form.reset();
                await Promise.all([loadTasks(), loadProjects()]);
            } else {
                setError("create-error", (res.data && res.data.error) || "Не удалось создать задачу");
            }
        });
    }

    async function renderProjects() {
        const bodyEl = document.getElementById("projects-body");
        if (!bodyEl) return;
        const mine = !canManage();
        const pres = await getJSON(mine ? "/api/projects" : "/api/projects");
        if (pres.status !== 200) {
            setError("project-message", (pres.data && pres.data.error) || "Ошибка загрузки проектов");
            return;
        }
        const users = (window.__cachedUsers || []).length ? window.__cachedUsers : (() => { const r = []; return r; })();
        if (!window.__cachedUsers) {
            const ur = await getJSON("/api/users");
            window.__cachedUsers = ur.status === 200 ? (ur.data.users || []) : [];
        }
        bodyEl.innerHTML = "";
        (pres.data.projects || []).forEach((p) => {
            const tr = document.createElement("tr");
            if (canManage()) {
                const sel = document.createElement("select");
                sel.innerHTML = '<option value="">— не назначен —</option>' + window.__cachedUsers.filter((u) => u.role === "worker").map((u) => `<option value="${u.id}" ${p.worker_id == u.id ? "selected" : ""}>${u.username}</option>`).join("");
                sel.addEventListener("change", async () => {
                    const res = await fetch("/api/projects/" + p.id, { method: "PATCH", headers: headers(true), credentials: "same-origin", body: JSON.stringify({ worker_id: sel.value ? Number(sel.value) : null }) });
                    if (res.status === 200) renderProjects();
                    else setError("project-message", "Не удалось назначить worker");
                });
                tr.innerHTML = `<td>${p.id}</td><td>${p.title}</td><td>${p.manager_id || ""}</td><td></td>`;
                tr.children[3].appendChild(sel);
            } else {
                tr.innerHTML = `<td>${p.id}</td><td>${p.title}</td><td>${p.manager_id || ""}</td><td>${p.worker_id || "—"}</td>`;
            }
            bodyEl.appendChild(tr);
        });
    }

    async function initCreateProjectForm() {
        const form = $("#create-project-form");
        if (!form) return;
        if (!window.__cachedUsers) {
            const ur = await getJSON("/api/users");
            window.__cachedUsers = ur.status === 200 ? (ur.data.users || []) : [];
        }
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            setError("project-message", "");
            const fd = new FormData(form);
            const body = { title: fd.get("title"), description: fd.get("description") || "" };
            const w = fd.get("worker_id");
            if (w) body.worker_id = Number(w);
            const res = await postJSON("/api/projects", body);
            if (res.status === 201) {
                form.reset();
                await loadProjects();
            } else {
                setError("project-message", (res.data && res.data.error) || "Не удалось создать проект");
            }
        });
    }

    async function loadProjects() {
        window.__cachedUsers = window.__cachedUsers || [];
        if (!window.__cachedUsers.length) {
            const ur = await getJSON("/api/users");
            window.__cachedUsers = ur.status === 200 ? (ur.data.users || []) : [];
        }
        await renderProjects();
    }

    async function initDashboard() {
        const meRes = await getJSON("/api/auth/me");
        const user = meRes.status === 200 ? meRes.data : null;
        window.__currentUserId = user ? user.id : null;
        window.__currentUserRole = user ? user.role : null;
        const kanban = $("#kanban");
        if (!kanban) {
            if (!user && window.location.pathname === "/") window.location.href = "/login";
            return;
        }
        if (!user) { window.location.href = "/login"; return; }
        await Promise.all([loadTasks(), initCreateForm(), loadProjects(), initCreateProjectForm()]);
    }

    function initAdminPage() {
        const tbody = $("#admin-users-body");
        if (!tbody) return;

        async function loadUsers() {
            const res = await getJSON("/api/admin/users");
            if (res.status !== 200) { setError("admin-error", (res.data && res.data.error) || "Ошибка загрузки"); return; }
            tbody.innerHTML = "";
            (res.data.users || []).forEach((u) => {
                const tr = document.createElement("tr");
                const roleSelect = document.createElement("select");
                ["worker", "manager", "admin"].forEach((r) => {
                    const opt = document.createElement("option");
                    opt.value = r; opt.textContent = r === "worker" ? "Исполнитель" : r === "manager" ? "Менеджер" : "Администратор";
                    if (u.role === r) opt.selected = true;
                    roleSelect.appendChild(opt);
                });
                roleSelect.addEventListener("change", async () => {
                    const res = await fetch("/api/admin/users/" + u.id + "/role", { method: "PATCH", headers: headers(true), credentials: "same-origin", body: JSON.stringify({ role: roleSelect.value }) });
                    if (res.status === 200) loadUsers();
                    else setError("admin-error", "Не удалось изменить роль");
                });
                tr.innerHTML = `<td>${u.id}</td><td>${u.username}</td><td>${u.email}</td><td></td><td><button class="btn-delete" data-id="${u.id}">Удалить</button></td>`;
                tr.querySelector("td:nth-child(4)").appendChild(roleSelect);
                tbody.appendChild(tr);
            });
            tbody.querySelectorAll(".btn-delete").forEach((b) => {
                b.addEventListener("click", async () => {
                    const res = await fetch("/api/admin/users/" + b.getAttribute("data-id"), { method: "DELETE", headers: headers(true), credentials: "same-origin" });
                    if (res.status === 200) loadUsers();
                    else setError("admin-error", "Не удалось удалить пользователя");
                });
            });
        }

        const form = $("#admin-create-form");
        if (form) {
            form.addEventListener("submit", async (e) => {
                e.preventDefault();
                setError("admin-create-error", "");
                const fd = new FormData(form);
                const { status, data } = await postJSON("/api/admin/users", {
                    username: fd.get("username"),
                    email: fd.get("email"),
                    password: fd.get("password"),
                    role: fd.get("role"),
                });
                if (status === 201) { form.reset(); loadUsers(); }
                else setError("admin-create-error", (data && data.error) || "Ошибка создания");
            });
        }

        loadUsers();
    }

    document.addEventListener("DOMContentLoaded", () => {
        initLoginForm();
        initRegisterForm();
        initLogout();
        initAiModal();
        initDragAndDrop();
        initDashboard();
        initAdminPage();
        console.log("CRM: frontend module loaded.");
    });
})();