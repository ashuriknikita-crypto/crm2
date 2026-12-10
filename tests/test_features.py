import io
import os

import pytest

from backend import create_app
from backend.seed import seed


@pytest.fixture()
def app():
    os.environ["CRM_TESTING"] = "1"
    app = create_app("default")
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret"
    seed(app)
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def _token(client, user, password):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    return r.get_json()["token"]


def _h(client, user, password):
    return {"Authorization": "Bearer " + _token(client, user, password)}


def _png():
    return io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 10)


def test_manager_can_create_task(client):
    r = client.post("/api/tasks", json={"title": "Новая", "project_id": 1, "assignee_id": 3}, headers=_h(client, "manager", "manager123"))
    assert r.status_code == 201


def test_worker_cannot_create_task(client):
    r = client.post("/api/tasks", json={"title": "Нет", "project_id": 1, "assignee_id": 3}, headers=_h(client, "worker", "worker123"))
    assert r.status_code == 403


def test_admin_can_delete_task(client):
    r = client.delete("/api/tasks/1", headers=_h(client, "admin", "admin123"))
    assert r.status_code == 200


def test_worker_cannot_delete_task(client):
    r = client.delete("/api/tasks/1", headers=_h(client, "worker", "worker123"))
    assert r.status_code == 403


def test_manager_attach_valid_png(client):
    h = _h(client, "manager", "manager123")
    r = client.post("/api/tasks/1/attachments", data={"file": (_png(), "board.png")}, headers=h)
    assert r.status_code == 201
    stored = client.get("/api/tasks/1/attachments", headers=h).get_json()
    assert stored[0]["original_name"] == "board.png"
    assert client.get("/api/attachments/" + str(stored[0]["id"]) + "/view", headers=h).status_code == 200
    assert client.get("/api/attachments/" + str(stored[0]["id"]) + "/download", headers=h).status_code == 200


def test_worker_attach_forbidden(client):
    h = _h(client, "worker", "worker123")
    r = client.post("/api/tasks/3/attachments", data={"file": (_png(), "a.png")}, headers=h)
    assert r.status_code == 403


def test_attach_bad_extension_rejected(client):
    h = _h(client, "manager", "manager123")
    r = client.post("/api/tasks/1/attachments", data={"file": (io.BytesIO(b"MZ"), "bad.exe")}, headers=h)
    assert r.status_code == 400


def test_attach_too_big_rejected(client):
    h = _h(client, "manager", "manager123")
    r = client.post("/api/tasks/1/attachments", data={"file": (io.BytesIO(b"\x00" * (3 * 1024 * 1024)), "big.png")}, headers=h)
    assert r.status_code == 400


def test_admin_create_and_assign_worker_project(client):
    h = _h(client, "admin", "admin123")
    r = client.post("/api/projects", json={"title": "Web", "worker_id": 3}, headers=h)
    assert r.status_code == 201
    pid = r.get_json()["id"]
    projects = client.get("/api/projects", headers=_h(client, "worker", "worker123")).get_json()["projects"]
    assert any(p["id"] == pid for p in projects)


def test_list_users_manager(client):
    users = client.get("/api/users", headers=_h(client, "manager", "manager123")).get_json()["users"]
    assert len(users) >= 3