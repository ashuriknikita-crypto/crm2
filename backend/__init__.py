import logging
import os
import sys

from flask import Flask, request

from backend.api import api_bp
from backend.config import config
from backend.extensions import db


def _base_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _db_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _ensure_schema(app):
    """Добавляет недостающие колонки в существующую SQLite-БД (например, base64 data вложений, worker_id проекта)."""
    with app.app_context():
        tables = db.session.execute(db.text("SELECT name FROM sqlite_master WHERE type='table'")).scalars().all()
        if "attachments" in tables:
            cols = {r[1] for r in db.session.execute(db.text("PRAGMA table_info(attachments)")).all()}
            if "data" not in cols:
                db.session.execute(db.text("ALTER TABLE attachments ADD COLUMN data TEXT DEFAULT ''"))
            if "original_name" not in cols:
                db.session.execute(db.text("ALTER TABLE attachments ADD COLUMN original_name TEXT NOT NULL DEFAULT ''"))
            db.session.commit()
        if "projects" in tables:
            cols = {r[1] for r in db.session.execute(db.text("PRAGMA table_info(projects)")).all()}
            if "worker_id" not in cols:
                db.session.execute(db.text("ALTER TABLE projects ADD COLUMN worker_id INTEGER"))
                db.session.commit()


def create_app(config_name="default"):
    app = Flask(__name__)
    app.config.from_object(config[config_name])

    app.config["BASE_DIR"] = _base_dir()
    if app.config.get("TESTING") or os.environ.get("CRM_TESTING") == "1":
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    else:
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(_db_dir(), "app.db")

    app.template_folder = os.path.join(app.config["BASE_DIR"], "templates")
    app.static_folder = os.path.join(app.config["BASE_DIR"], "static")

    file_handler = logging.FileHandler(os.path.join(app.config["BASE_DIR"], "app.log"), encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    app.logger.addHandler(file_handler)
    app.logger.addHandler(logging.StreamHandler())
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False

    db.init_app(app)

    @app.before_request
    def load_user():
        from backend.auth import load_current_user

        load_current_user()

    with app.app_context():
        from backend.models import init_models

        init_models()
        db.create_all()
        _ensure_schema(app)

    app.register_blueprint(api_bp)

    from backend.web import web_bp

    app.register_blueprint(web_bp)

    @app.context_processor
    def inject_g():
        from flask import g

        from backend.auth import load_current_user

        load_current_user()
        return {"g": g}

    @app.route("/")
    def index():
        from flask import render_template

        return render_template("index.html")

    @app.errorhandler(404)
    def not_found(e):
        app.logger.warning("404 %s", request.path)
        from flask import jsonify

        return jsonify({"error": "не найдено"}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        from flask import jsonify

        return jsonify({"error": "метод не разрешён"}), 405

    @app.errorhandler(500)
    def internal_error(e):
        from flask import jsonify

        app.logger.error("Внутренняя ошибка сервера: %s", e)
        return jsonify({"error": "внутренняя ошибка сервера"}), 500

    return app