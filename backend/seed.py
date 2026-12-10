from backend.extensions import db
from backend.models import init_models, User, Project, Task, Comment


def seed(app):
    """Заполняет БД тестовыми данными: админ, менеджеры, исполнители, проекты, задачи, комментарии."""
    with app.app_context():
        init_models()

        if User.query.first() is not None:
            return

        admin = User(username="admin", email="admin@crm.local", role="admin")
        admin.set_password("admin123")

        manager = User(username="manager", email="manager@crm.local", role="manager")
        manager.set_password("manager123")

        worker = User(username="worker", email="worker@crm.local", role="worker")
        worker.set_password("worker123")

        db.session.add_all([admin, manager, worker])
        db.session.flush()

        project = Project(title="Запуск CRM", description="Базовый функционал: задачи, файлы, аналитика", manager_id=manager.id)
        db.session.add(project)
        db.session.flush()

        t1 = Task(title="Настроить окружение", description="Flask, SQLAlchemy, структура папок", status=Task.STATUS_DONE, project_id=project.id, assignee_id=worker.id)
        t2 = Task(title="Спроектировать БД", description="ER-диаграмма, таблицы, связи", status=Task.STATUS_IN_PROGRESS, project_id=project.id, assignee_id=worker.id)
        t3 = Task(title="Аутентификация и RBAC", description="Хэши паролей, сессии, декораторы прав", status=Task.STATUS_TODO, project_id=project.id, assignee_id=worker.id)
        db.session.add_all([t1, t2, t3])
        db.session.flush()

        c1 = Comment(body="Начал с моделей и сидера", task_id=t1.id, author_id=manager.id)
        c2 = Comment(body="Нужны скриншоты ER и данных", task_id=t2.id, author_id=manager.id)
        db.session.add_all([c1, c2])

        db.session.commit()
        print("Seed: admin/manager/worker созданы, проекты и задачи добавлены.")
