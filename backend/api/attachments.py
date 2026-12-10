import base64
import io
import os
from flask import Blueprint, g, jsonify, request, send_file
from werkzeug.utils import secure_filename

from backend.api import api_bp
from backend.auth import login_required
from backend.extensions import db
from backend.models import Attachment
from backend.repositories import TaskRepository

MAX_ATTACHMENT_BYTES = 2 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "avif", "pdf", "docx", "xlsx", "pptx", "md", "txt"}

ALLOWED_MIME_TYPES = {
    "image/png", "image/jpeg", "image/jpg", "image/webp", "image/avif",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/markdown", "text/plain", "application/octet-stream",
}

attachments_bp = Blueprint("attachments", __name__)


def _current_user_id():
    return g.user.id if g.user else None


def _current_user_role():
    return g.user.role if g.user else None


def _can_attach():
    return g.user is not None and g.user.role in ("admin", "manager")


def _can_edit_task(task):
    if g.user is None:
        return False
    if g.user.role in ("admin", "manager"):
        return True
    return g.user.role == "worker" and task.assignee_id == g.user.id


def _can_delete_attachment():
    return g.user is not None and g.user.role in ("admin", "manager")


def _validate_file(file):
    if file is None or file.filename is None or file.filename == "":
        return None, "файл не выбран"
    original_name = os.path.basename(file.filename)
    ext = os.path.splitext(original_name)[1].lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        return None, "недопустимый формат файла: разрешены png, jpg, jpeg, webp, avif, pdf, docx, xlsx, pptx, md, txt"
    data = file.read()
    if len(data) > MAX_ATTACHMENT_BYTES:
        return None, "файл больше 2 МБ"
    mime = file.content_type or "application/octet-stream"
    if mime not in ALLOWED_MIME_TYPES:
        return None, "недопустимый тип файла"
    return {
        "original_name": original_name,
        "filename": secure_filename(original_name) or original_name,
        "mime_type": mime or "application/octet-stream",
        "size_bytes": len(data),
        "data": base64.b64encode(data).decode("ascii"),
    }, None


def _attachment_json(a):
    return {
        "id": a.id,
        "original_name": a.original_name,
        "mime_type": a.mime_type,
        "size_bytes": a.size_bytes,
        "task_id": a.task_id,
    }


def _load_attachment(att_id):
    att = db.session.get(Attachment, att_id)
    if att is None:
        return att, "файл не найден", 404
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(att.task_id, _current_user_id(), _current_user_role())
    if task is None or not _can_edit_task(task):
        return att, "нет прав", 403
    return att, None, None


def _load_attachment_for_delete(att_id):
    att = db.session.get(Attachment, att_id)
    if att is None:
        return att, "файл не найден", 404
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(att.task_id, _current_user_id(), _current_user_role())
    if task is None or not _can_delete_attachment():
        return att, "прикреплять/удалять файлы могут только администратор и менеджер", 403
    return att, None, None


@attachments_bp.route("/tasks/<int:task_id>/attachments", methods=["POST"])
@login_required
def upload_attachment(task_id):
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(task_id, _current_user_id(), _current_user_role())
    if task is None:
        return jsonify({"error": "задача не найдена"}), 404
    if not _can_attach():
        return jsonify({"error": "прикреплять файлы могут только администратор и менеджер"}), 403
    if "file" not in request.files:
        return jsonify({"error": "поле file обязательно"}), 400
    meta, err = _validate_file(request.files["file"])
    if err:
        return jsonify({"error": err}), 400
    att = Attachment(
        filename=meta["filename"],
        original_name=meta["original_name"],
        mime_type=meta["mime_type"],
        size_bytes=meta["size_bytes"],
        data=meta["data"],
        task_id=task.id,
    )
    db.session.add(att)
    db.session.commit()
    return jsonify(_attachment_json(att)), 201


@attachments_bp.route("/tasks/<int:task_id>/attachments", methods=["GET"])
@login_required
def list_attachments(task_id):
    task_repo = TaskRepository(db.session)
    task = task_repo.get_visible(task_id, _current_user_id(), _current_user_role())
    if task is None:
        return jsonify({"error": "задача не найдена"}), 404
    items = task.attachments.order_by(Attachment.id).all()
    return jsonify([_attachment_json(a) for a in items])


def _serve_attachment(att_id, as_attachment):
    att, err_msg, err_code = _load_attachment(att_id)
    if err_msg is not None:
        return jsonify({"error": err_msg}), err_code
    try:
        raw = base64.b64decode(att.data)
    except Exception:
        return jsonify({"error": "повреждённые данные файла"}), 500
    return send_file(io.BytesIO(raw), mimetype=att.mime_type, download_name=att.original_name, as_attachment=as_attachment)


@attachments_bp.route("/attachments/<int:att_id>/view", methods=["GET"])
@login_required
def view_attachment(att_id):
    return _serve_attachment(att_id, as_attachment=False)


@attachments_bp.route("/attachments/<int:att_id>/download", methods=["GET"])
@login_required
def download_attachment(att_id):
    return _serve_attachment(att_id, as_attachment=True)


@attachments_bp.route("/attachments/<int:att_id>", methods=["DELETE"])
@login_required
def delete_attachment(att_id):
    att, err_msg, err_code = _load_attachment_for_delete(att_id)
    if err_msg is not None:
        return jsonify({"error": err_msg}), err_code
    db.session.delete(att)
    db.session.commit()
    return jsonify({"status": "ok"})


api_bp.register_blueprint(attachments_bp)