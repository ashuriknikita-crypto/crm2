from backend.models.models import User, Project, Task, Comment, Attachment
from backend.extensions import db

__all__ = ["User", "Project", "Task", "Comment", "Attachment", "init_models"]


def init_models():
    """Создаёт таблицы при первом запуске (SQLite). Возвращает db."""
    return db
