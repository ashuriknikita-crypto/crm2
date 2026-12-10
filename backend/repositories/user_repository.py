from backend.models import User


class UserRepository:
    def __init__(self, db_session):
        self.session = db_session

    def get_by_id(self, user_id):
        return self.session.get(User, user_id)

    def get_by_username(self, username):
        return self.session.query(User).filter(User.username == username).first()

    def get_by_email(self, email):
        return self.session.query(User).filter(User.email == email).first()

    def list_all(self):
        return self.session.query(User).order_by(User.id).all()

    def create(self, username, email, password, role="worker"):
        user = User(username=username, email=email, role=role)
        user.set_password(password)
        self.session.add(user)
        self.session.commit()
        return user

    def delete(self, user):
        self.session.delete(user)
        self.session.commit()

    def update_role(self, user, role):
        user.role = role
        self.session.commit()
        return user

    def count(self):
        return self.session.query(User).count()