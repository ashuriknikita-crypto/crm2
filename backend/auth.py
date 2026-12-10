import base64
import hashlib
import hmac
import json
import time
from functools import wraps

from flask import abort, current_app, g, jsonify, request, session


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_access_token(user_id: int, expires_in: int = 86400) -> str:
    secret = current_app.config.get("SECRET_KEY", "dev-secret-key-change-me")
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = json.dumps(
        {"sub": user_id, "exp": int(time.time()) + expires_in, "iat": int(time.time())},
        separators=(",", ":"),
    )
    payload_b64 = _b64url_encode(payload.encode())
    signing_input = f"{header}.{payload_b64}".encode()
    signature = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload_b64}.{_b64url_encode(signature)}"


def verify_token(token: str):
    if not token:
        return None
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, signature_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode()
        secret = current_app.config.get("SECRET_KEY", "dev-secret-key-change-me")
        expected = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url_encode(expected), signature_b64):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def _token_from_request() -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    token = request.cookies.get("access_token", "")
    return token.strip()


def load_current_user():
    from backend.models import User

    token = _token_from_request()
    payload = verify_token(token)
    if payload is None:
        g.user = None
        return
    g.user = User.query.get(int(payload.get("sub", 0)))
    if g.user is None:
        g.user = None


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        load_current_user()
        if g.user is None:
            return jsonify({"error": "Требуется авторизация"}), 401
        return f(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            load_current_user()
            if g.user is None:
                return jsonify({"error": "Требуется авторизация"}), 401
            if g.user.role not in allowed_roles:
                return jsonify({"error": "Недостаточно прав"}), 403
            return f(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(f):
    return role_required("admin")(f)


def manager_required(f):
    return role_required("admin", "manager")(f)


def worker_required(f):
    return role_required("admin", "manager", "worker")(f)