from flask import Blueprint, g, jsonify, request, session, current_app

from backend.api import api_bp
from backend.auth import login_required, create_access_token, load_current_user
from backend.extensions import db
from backend.repositories import UserRepository

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""

    if not username or not email or not password:
        return jsonify({"error": "username, email и password обязательны"}), 400

    user_repo = UserRepository(db.session)
    if user_repo.get_by_username(username):
        return jsonify({"error": "username уже занят"}), 409
    if user_repo.get_by_email(email):
        return jsonify({"error": "email уже занят"}), 409

    allowed_roles = {"admin", "manager", "worker"}
    role = data.get("role", "worker")
    if role not in allowed_roles:
        return jsonify({"error": "недопустимая роль"}), 400

    user = user_repo.create(username, email, password, role)
    current_app.logger.info("Регистрация пользователя: %s (%s)", username, role)
    token = create_access_token(user.id)
    resp = jsonify({"id": user.id, "username": user.username, "role": user.role, "token": token})
    resp.set_cookie("access_token", token, httponly=False, samesite="Lax")
    return resp, 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    user_repo = UserRepository(db.session)
    user = user_repo.get_by_username(username)
    if user is None or not user.check_password(password):
        current_app.logger.warning("Неудачная попытка входа: %s", username)
        return jsonify({"error": "Неверный username или пароль"}), 401

    token = create_access_token(user.id)
    current_app.logger.info("Вход пользователя: %s (%s)", user.username, user.role)
    resp = jsonify({"id": user.id, "username": user.username, "role": user.role, "token": token})
    resp.set_cookie("access_token", token, httponly=False, samesite="Lax")
    return resp


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    return jsonify({"id": g.user.id, "username": g.user.username, "role": g.user.role})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    resp = jsonify({"status": "ok"})
    resp.set_cookie("access_token", "", expires=0, samesite="Lax")
    return resp


api_bp.register_blueprint(auth_bp, url_prefix="/auth")