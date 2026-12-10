from backend.models import Project


class ProjectRepository:
    def __init__(self, db_session):
        self.session = db_session

    def list_all(self, manager_id=None, worker_id=None):
        query = self.session.query(Project)
        if manager_id is not None:
            query = query.filter(Project.manager_id == manager_id)
        if worker_id is not None:
            query = query.filter(Project.worker_id == worker_id)
        return query.order_by(Project.id).all()

    def visible_for(self, user_id, user_role):
        query = self.session.query(Project)
        if user_role == "worker":
            query = query.filter((Project.manager_id == user_id) | (Project.worker_id == user_id))
        return query.order_by(Project.id).all()

    def get_by_id(self, project_id):
        return self.session.get(Project, project_id)

    def create(self, title, description, manager_id, worker_id=None):
        project = Project(title=title, description=description, manager_id=manager_id, worker_id=worker_id)
        self.session.add(project)
        self.session.commit()
        return project

    def update_worker(self, project, worker_id):
        project.worker_id = worker_id
        self.session.commit()
        return project

    def count(self):
        return self.session.query(Project).count()