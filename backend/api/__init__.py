from flask import Blueprint

api_bp = Blueprint("api", __name__, url_prefix="/api")

from backend.api import routes  # noqa: E402, F401
from backend.api import auth_routes  # noqa: E402, F401
from backend.api import attachments  # noqa: E402, F401
