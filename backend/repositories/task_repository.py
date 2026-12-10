from backend.models import Task


class TaskRepository:
    def __init__(self, db_session):
        self.session = db_session

    def _base_query(self, current_user_id=None, current_user_role=None):
        query = self.session.query(Task)
        if current_user_role == "worker":
            query = query.filter(Task.assignee_id == current_user_id)
        return query

    def list_filtered(self, current_user_id=None, current_user_role=None, status=None, project_id=None, assignee_id=None):
        query = self._base_query(current_user_id, current_user_role)
        if status:
            query = query.filter(Task.status == status)
        if project_id is not None:
            query = query.filter(Task.project_id == project_id)
        if assignee_id is not None:
            query = query.filter(Task.assignee_id == assignee_id)
        return query.order_by(Task.id).all()

    def paginated(self, current_user_id=None, current_user_role=None, status=None, project_id=None, assignee_id=None, page=1, per_page=10):
        query = self._base_query(current_user_id, current_user_role)
        if status:
            query = query.filter(Task.status == status)
        if project_id is not None:
            query = query.filter(Task.project_id == project_id)
        if assignee_id is not None:
            query = query.filter(Task.assignee_id == assignee_id)
        total = query.order_by(None).count()
        items = query.order_by(Task.id).limit(per_page).offset((page - 1) * per_page).all()
        pages = max(1, -(-total // per_page))
        return items, {"page": page, "per_page": per_page, "total": total, "pages": pages}

    def get_visible(self, task_id, current_user_id=None, current_user_role=None):
        query = self._base_query(current_user_id, current_user_role)
        return query.filter(Task.id == task_id).first()

    def create(self, title, description, status, project_id, assignee_id, deadline=None):
        task = Task(title=title, description=description, status=status, project_id=project_id, assignee_id=assignee_id, deadline=deadline)
        self.session.add(task)
        self.session.commit()
        return task

    def update_status(self, task, status):
        task.status = status
        self.session.commit()
        return task

    def delete(self, task):
        self.session.delete(task)
        self.session.commit()

    def update(self, task, **fields):
        for key, value in fields.items():
            if hasattr(task, key):
                setattr(task, key, value)
        self.session.commit()
        return task

    def count(self):
        return self.session.query(Task).count()