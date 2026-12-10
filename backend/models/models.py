from datetime import datetime

from backend.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="worker")  # admin | manager | worker

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    projects = db.relationship("Project", back_populates="manager", foreign_keys="Project.manager_id", lazy="dynamic")
    assigned_projects = db.relationship("Project", back_populates="assigned_worker", foreign_keys="Project.worker_id", lazy="dynamic")
    assigned_tasks = db.relationship("Task", back_populates="assignee", lazy="dynamic")
    comments = db.relationship("Comment", back_populates="author", lazy="dynamic")

    def set_password(self, password: str) -> None:
        from werkzeug.security import generate_password_hash

        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        from werkzeug.security import check_password_hash

        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text, default="")
    manager_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    worker_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    manager = db.relationship("User", back_populates="projects", foreign_keys=[manager_id])
    assigned_worker = db.relationship("User", back_populates="assigned_projects", foreign_keys=[worker_id])
    tasks = db.relationship("Task", back_populates="project", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Project {self.title}>"


class Task(db.Model):
    __tablename__ = "tasks"

    STATUS_TODO = "todo"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_DONE = "done"
    STATUS_CHOICES = (STATUS_TODO, STATUS_IN_PROGRESS, STATUS_DONE)

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(24), nullable=False, default=STATUS_TODO)
    deadline = db.Column(db.DateTime, nullable=True)

    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    assignee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = db.relationship("Project", back_populates="tasks")
    assignee = db.relationship("User", back_populates="assigned_tasks")
    comments = db.relationship("Comment", back_populates="task", lazy="dynamic")
    attachments = db.relationship("Attachment", back_populates="task", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Task {self.title} [{self.status}]>"


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.Text, nullable=False)

    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    task = db.relationship("Task", back_populates="comments")
    author = db.relationship("User", back_populates="comments")

    def __repr__(self) -> str:
        return f"<Comment by {self.author_id}>"


class Attachment(db.Model):
    __tablename__ = "attachments"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(256), nullable=False)
    original_name = db.Column(db.String(256), nullable=False)
    mime_type = db.Column(db.String(64), default="application/octet-stream")
    size_bytes = db.Column(db.Integer, nullable=False)
    data = db.Column(db.Text, default="")  # base64 содержимого файла

    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False)

    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    task = db.relationship("Task", back_populates="attachments")

    def __repr__(self) -> str:
        return f"<Attachment {self.original_name}>"
