from models.connection import db
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
from flask_login import UserMixin
from typing import Optional

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)
    
    def __init__(self, username: str = None, email: str = None, 
                 password_hash: Optional[str] = None, 
                 created_at: Optional[datetime.datetime] = None, 
                 is_admin: bool = False, **kwargs):
        super().__init__(**kwargs)
        if username is not None:
            self.username = username
        if email is not None:
            self.email = email
        if password_hash is not None:
            self.password_hash = password_hash
        if created_at is not None:
            self.created_at = created_at
        self.is_admin = is_admin

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>, {self.is_admin}'

class VMRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    vm_name = db.Column(db.String(100), nullable=False)
    vm_type = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='pending')
    date_requested = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    date_completed = db.Column(db.DateTime, nullable=True)
    node = db.Column(db.String(20), nullable=True)
    vm_id = db.Column(db.Integer, nullable=True)
    ip_address = db.Column(db.String(50), nullable=True)
    username = db.Column(db.String(100), nullable=True)
    password = db.Column(db.String(256), nullable=True)

    user = db.relationship('User', backref=db.backref('vm_requests', lazy=True))
    
    def __init__(self, user_id: Optional[int] = None, vm_name: str = None, 
                 vm_type: str = None, status: str = 'pending',
                 date_requested: Optional[datetime.datetime] = None,
                 date_completed: Optional[datetime.datetime] = None,
                 node: Optional[str] = None, vm_id: Optional[int] = None,
                 ip_address: Optional[str] = None, username: Optional[str] = None,
                 password: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        if user_id is not None:
            self.user_id = user_id
        if vm_name is not None:
            self.vm_name = vm_name
        if vm_type is not None:
            self.vm_type = vm_type
        self.status = status
        if date_requested is not None:
            self.date_requested = date_requested
        if date_completed is not None:
            self.date_completed = date_completed
        if node is not None:
            self.node = node
        if vm_id is not None:
            self.vm_id = vm_id
        if ip_address is not None:
            self.ip_address = ip_address
        if username is not None:
            self.username = username
        if password is not None:
            self.password = password