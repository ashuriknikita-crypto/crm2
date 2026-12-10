from backend.models import Comment


class CommentRepository:
    def __init__(self, db_session):
        self.session = db_session

    def list_by_task(self, task_id):
        return self.session.query(Comment).filter(Comment.task_id == task_id).order_by(Comment.id).all()

    def create(self, body, task_id, author_id):
        comment = Comment(body=body, task_id=task_id, author_id=author_id)
        self.session.add(comment)
        self.session.commit()
        return comment

    def delete(self, comment):
        self.session.delete(comment)
        self.session.commit()