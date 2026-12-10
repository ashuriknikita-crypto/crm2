from flask import Blueprint, jsonify, request, g, current_app

from backend.api import api_bp
from backend.auth import login_required, admin_required, manager_required
from backend.extensions import db
from backend.repositories import TaskRepository, ProjectRepository, CommentRepository, UserRepository
from backend.notifications import notify_task_changed
from backend.ai.assistant import get_advice_for_tasks

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")
projects_bp = Blueprint("projects", __name__, url_prefix="/api/projects")
comments_bp = Blueprint("comments", __name__, url_prefix="/api/comments")
admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


def task_to_json(t):
    return {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "status": t.status,
        "deadline": t.deadline.isoformat() if t.deadline else None,
        "project_id": t.project_id,
        "assignee_id": t.assignee_id,
    }


def project_to_json(p):
    return {"id": p.id, "title": p.title, "description": p.description, "manager_id": p.manager_id}


def user_to_json(u):
    return {"id": u.id, "username": u.username, "email": u.email, "role": u.role}


def current_user_id():
    return g.user.id if g.user else None


def current_user_role():
    return g.user.role if g.user else None


@tasks_bp.route("", methods=["GET"])
@login_required
def list_tasks():
    task_repo = TaskRepository(db.session)
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    items, meta = task_repo.paginated(
        current_user_id=current_user_id(),
        current_user_role=current_user_role(),
        status=request.args.get("status"),
        project_id=request.args.get("project_id"),
        assignee_id=request.args.get("assignee_id"),
        page=page,
        per_page=per_page,
    )
    return jsonify({"tasks": [task_to_json(t) for t in items], "meta": meta})


@tasks_bp.route("/all", methods=["GET"])
@login_required
def list_tasks_all():
    task_repo = TaskRepository(db.session)
    items = task_repo.list_filtered(
        current_user_id=current_user_id(),
        current_user_role=current_user_role(),
        status=request.args.get("status"),
        project_id=request.args.get("project_id"),
        assignee_id=request.args.get("assignee_id"),
    )
    return jsonify({"tasks": [task_to_json(t) for t in items]})


@tasks_bp.route("/<int:task_id>", methods=["GET"])
@login_required
def get_task(task_id):
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(task_id, current_user_id(), current_user_role())
    if task is None:
        return jsonify({"error": "задача не найдена"}), 404
    return jsonify(task_to_json(task))


@tasks_bp.route("", methods=["POST"])
@manager_required
def create_task():
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title обязателен"}), 400
    task_repo = TaskRepository(db.session)
    task = task_repo.create(
        title=title,
        description=(data.get("description") or "").strip(),
        status=(data.get("status") or "todo"),
        project_id=data.get("project_id"),
        assignee_id=data.get("assignee_id"),
    )
    notify_task_changed(task, action="created")
    return jsonify(task_to_json(task)), 201


@tasks_bp.route("/<int:task_id>/status", methods=["PATCH"])
@login_required
def update_task_status(task_id):
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(task_id, current_user_id(), current_user_role())
    if task is None:
        return jsonify({"error": "задача не найдена"}), 404
    data = request.get_json() or {}
    status = data.get("status")
    if status not in ("todo", "in_progress", "done"):
        return jsonify({"error": "недопустимый статус"}), 400
    task_repo.update_status(task, status)
    notify_task_changed(task, action="status_changed")
    return jsonify(task_to_json(task))


@tasks_bp.route("/<int:task_id>", methods=["DELETE"])
@manager_required
def delete_task(task_id):
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(task_id, None, None)
    if task is None:
        return jsonify({"error": "задача не найдена"}), 404
    from backend.models import Comment, Attachment

    comment_repo = CommentRepository(db.session)
    for c in db.session.query(Comment).filter(Comment.task_id == task.id).all():
        comment_repo.delete(c)
    for a in db.session.query(Attachment).filter(Attachment.task_id == task.id).all():
        db.session.delete(a)
    current_app.logger.warning("Удалена задача id=%s title='%s' пользователем id=%s", task.id, task.title, g.user.id if g.user else None)
    task_repo.delete(task)
    return jsonify({"status": "ok"})


@projects_bp.route("", methods=["GET"])
@login_required
def list_projects():
    project_repo = ProjectRepository(db.session)
    manager_id = request.args.get("manager_id")
    worker_id = request.args.get("worker_id")
    if g.user.role == "worker":
        items = project_repo.visible_for(g.user.id, g.user.role)
    else:
        items = project_repo.list_all(manager_id=manager_id, worker_id=worker_id)
    return jsonify({"projects": [project_to_json(p) for p in items]})


@projects_bp.route("", methods=["POST"])
@manager_required
def create_project():
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title обязателен"}), 400
    project_repo = ProjectRepository(db.session)
    project = project_repo.create(title, (data.get("description") or "").strip(), g.user.id, data.get("worker_id"))
    return jsonify(project_to_json(project)), 201


@projects_bp.route("/<int:project_id>", methods=["GET"])
@login_required
def get_project(project_id):
    project_repo = ProjectRepository(db.session)
    project = project_repo.get_by_id(project_id)
    if project is None:
        return jsonify({"error": "проект не найден"}), 404
    return jsonify(project_to_json(project))


@projects_bp.route("/<int:project_id>", methods=["PATCH"])
@manager_required
def update_project(project_id):
    project_repo = ProjectRepository(db.session)
    project = project_repo.get_by_id(project_id)
    if project is None:
        return jsonify({"error": "проект не найден"}), 404
    if project.manager_id != g.user.id and g.user.role != "admin":
        return jsonify({"error": "нельзя редактировать чужой проект"}), 403
    data = request.get_json() or {}
    if "worker_id" in data:
        project_repo.update_worker(project, data.get("worker_id"))
    return jsonify(project_to_json(project))


users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.route("", methods=["GET"])
@manager_required
def list_users():
    user_repo = UserRepository(db.session)
    return jsonify({"users": [user_to_json(u) for u in user_repo.list_all()]})


api_bp.register_blueprint(users_bp, url_prefix="/users")


@projects_bp.route("/<int:project_id>/tasks", methods=["GET"])
@login_required
def project_tasks(project_id):
    task_repo = TaskRepository(db.session)
    items = task_repo.list_filtered(
        current_user_id=current_user_id(),
        current_user_role=current_user_role(),
        status=request.args.get("status"),
        project_id=project_id,
    )
    return jsonify({"tasks": [task_to_json(t) for t in items]})


@comments_bp.route("/task/<int:task_id>", methods=["GET"])
@login_required
def task_comments(task_id):
    comment_repo = CommentRepository(db.session)
    comments = comment_repo.list_by_task(task_id)
    return jsonify([{"id": c.id, "body": c.body, "author_id": c.author_id, "created_at": c.created_at.isoformat()} for c in comments])


@admin_bp.route("/users", methods=["GET"])
@admin_required
def admin_list_users():
    user_repo = UserRepository(db.session)
    return jsonify({"users": [user_to_json(u) for u in user_repo.list_all()]})


@admin_bp.route("/users", methods=["POST"])
@admin_required
def admin_create_user():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    role = data.get("role", "worker")
    if not username or not email or not password:
        return jsonify({"error": "username, email и password обязательны"}), 400
    if role not in ("admin", "manager", "worker"):
        return jsonify({"error": "недопустимая роль"}), 400
    user_repo = UserRepository(db.session)
    if user_repo.get_by_username(username):
        return jsonify({"error": "username уже занят"}), 409
    if user_repo.get_by_email(email):
        return jsonify({"error": "email уже занят"}), 409
    user = user_repo.create(username, email, password, role)
    return jsonify(user_to_json(user)), 201


@admin_bp.route("/users/<int:user_id>", methods=["DELETE"])
@admin_required
def admin_delete_user(user_id):
    user_repo = UserRepository(db.session)
    user = user_repo.get_by_id(user_id)
    if user is None:
        return jsonify({"error": "пользователь не найден"}), 404
    if user.role == "admin":
        return jsonify({"error": "нельзя удалить администратора"}), 403
    user_repo.delete(user)
    return jsonify({"status": "ok"})


@admin_bp.route("/users/<int:user_id>/role", methods=["PATCH"])
@admin_required
def admin_change_role(user_id):
    data = request.get_json() or {}
    role = data.get("role")
    if role not in ("admin", "manager", "worker"):
        return jsonify({"error": "недопустимая роль"}), 400
    user_repo = UserRepository(db.session)
    user = user_repo.get_by_id(user_id)
    if user is None:
        return jsonify({"error": "пользователь не найден"}), 404
    user_repo.update_role(user, role)
    return jsonify(user_to_json(user))


@ai_bp.route("/advice", methods=["POST"])
@login_required
def ai_advice():
    task_repo = TaskRepository(db.session)
    tasks = task_repo.list_filtered(
        current_user_id=current_user_id(),
        current_user_role=current_user_role(),
        status="in_progress",
    )
    data = request.get_json() or {}
    context = data.get("context", "")
    advice = get_advice_for_tasks(tasks, context)
    return jsonify({"advice": advice, "tasks_considered": len(tasks)})


api_bp.register_blueprint(tasks_bp, url_prefix="/tasks")
api_bp.register_blueprint(projects_bp, url_prefix="/projects")
api_bp.register_blueprint(comments_bp, url_prefix="/comments")
api_bp.register_blueprint(admin_bp, url_prefix="/admin")
api_bp.register_blueprint(ai_bp, url_prefix="/ai")