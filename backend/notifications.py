import os
import threading
from datetime import datetime

NOTIFY_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "notifications.log")


def _write_line(message: str) -> None:
    try:
        with open(NOTIFY_LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat()} | {message}\n")
    except OSError:
        pass


def notify_task_changed(task, action: str = "status_changed") -> None:
    message = f"[{action}] task_id={task.id} title='{task.title}' status={task.status} assignee={task.assignee_id}"
    thread = threading.Thread(target=_write_line, args=(message,), daemon=True)
    thread.start()


def notify_user_event(username: str, action: str) -> None:
    message = f"[{action}] user='{username}'"
    thread = threading.Thread(target=_write_line, args=(message,), daemon=True)
    thread.start()