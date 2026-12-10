import os
import pytest
from flask import g
from unittest import mock
from backend import create_app


@pytest.fixture()
def app():
    os.environ["CRM_TESTING"] = "1"
    app = create_app("default")
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret"
    return app


@pytest.fixture()
def authed_manager():
    return mock.Mock(id=1, username="manager", role="manager")


@pytest.fixture()
def authed_worker():
    return mock.Mock(id=2, username="worker", role="worker")


@pytest.fixture()
def authed_admin():
    return mock.Mock(id=3, username="admin", role="admin")


def _patch_auth(monkeypatch, user):
    def fake_load():
        g.user = user

    monkeypatch.setattr("backend.auth.load_current_user", fake_load)


def test_login_success(app, monkeypatch):
    fake_user = mock.Mock(id=1, username="tester", role="worker")
    fake_user.check_password.return_value = True
    monkeypatch.setattr("backend.api.auth_routes.UserRepository", lambda session: mock.Mock(get_by_username=lambda name: fake_user))
    monkeypatch.setattr("backend.api.auth_routes.create_access_token", lambda uid: "token-abc")
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": "tester", "password": "secret"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["username"] == "tester"
    assert data["token"] == "token-abc"


def test_login_wrong_password(app, monkeypatch):
    fake_user = mock.Mock(id=1, username="tester", role="worker")
    fake_user.check_password.return_value = False
    monkeypatch.setattr("backend.api.auth_routes.UserRepository", lambda session: mock.Mock(get_by_username=lambda name: fake_user))
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": "tester", "password": "bad"})
    assert resp.status_code == 401


def test_me_requires_auth(app):
    client = app.test_client()
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_list_tasks_paginated(app, monkeypatch, authed_worker):
    _patch_auth(monkeypatch, authed_worker)
    fake_task = mock.Mock(id=1, title="Fix bug", description="desc", status="todo", deadline=None, project_id=1, assignee_id=2)
    repo = mock.Mock()
    repo.paginated.return_value = ([fake_task], {"page": 1, "per_page": 10, "total": 1, "pages": 1})
    monkeypatch.setattr("backend.api.routes.TaskRepository", lambda session: repo)
    client = app.test_client()
    resp = client.get("/api/tasks")
    assert resp.status_code == 200
    assert len(resp.get_json()["tasks"]) == 1


def test_update_status_invalid(app, monkeypatch, authed_worker):
    _patch_auth(monkeypatch, authed_worker)
    repo = mock.Mock()
    monkeypatch.setattr("backend.api.routes.TaskRepository", lambda session: repo)
    client = app.test_client()
    resp = client.patch("/api/tasks/1/status", json={"status": "unknown"})
    assert resp.status_code == 400


def test_update_status_success(app, monkeypatch, authed_worker):
    _patch_auth(monkeypatch, authed_worker)
    fake_task = mock.Mock(id=1, title="Fix", description="", status="todo", deadline=None, project_id=1, assignee_id=2)
    repo = mock.Mock(get_visible=lambda *a: fake_task, update_status=lambda t, s: setattr(t, "status", s) or t)
    monkeypatch.setattr("backend.api.routes.TaskRepository", lambda session: repo)
    client = app.test_client()
    resp = client.patch("/api/tasks/1/status", json={"status": "in_progress"})
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "in_progress"


def test_admin_create_user(app, monkeypatch, authed_admin):
    _patch_auth(monkeypatch, authed_admin)
    created = mock.Mock(id=4, username="newbie", email="n@x.ru", role="worker")
    repo = mock.Mock(get_by_username=lambda name: None, get_by_email=lambda email: None, create=lambda u, e, p, r: created)
    monkeypatch.setattr("backend.api.routes.UserRepository", lambda session: repo)
    client = app.test_client()
    resp = client.post("/api/admin/users", json={"username": "newbie", "email": "n@x.ru", "password": "pass", "role": "worker"})
    assert resp.status_code == 201
    assert resp.get_json()["id"] == 4


def test_admin_delete_user_forbidden(app):
    client = app.test_client()
    resp = client.delete("/api/admin/users/2")
    assert resp.status_code == 401


def test_ai_advice_returns_text(app, monkeypatch, authed_worker):
    _patch_auth(monkeypatch, authed_worker)
    repo = mock.Mock(list_filtered=lambda **kw: [])
    monkeypatch.setattr("backend.api.routes.TaskRepository", lambda session: repo)
    monkeypatch.setattr("backend.api.routes.get_advice_for_tasks", lambda tasks, ctx: "совет: начни с первой задачи")
    client = app.test_client()
    resp = client.post("/api/ai/advice", json={})
    assert resp.status_code == 200
    assert "совет" in resp.get_json()["advice"]


def test_logging_configured(app):
    import logging

    paths = [getattr(h, "baseFilename", "") for h in app.logger.handlers]
    assert any(p.endswith("app.log") for p in paths), "нет файлового обработчика app.log"