import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager

from models.model import User
from models.connection import db
from routes.default import app as default_blueprint
from routes.auth import app as auth_blueprint
from routes.page import app as page_blueprint

from routes.api import app as api_blueprint

app = Flask(__name__)
app.register_blueprint(default_blueprint)
app.register_blueprint(auth_blueprint,url_prefix='/auth')
app.register_blueprint(page_blueprint,url_prefix='/page')
app.register_blueprint(api_blueprint,url_prefix='/api')

app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('SQLALCHEMY_DATABASE_URI',"sqlite:///proxportal.db")
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY',"super secret key 123")

db.init_app(app)
migrate = Migrate(app, db)


# Blocco di inizializzazione di LoginManager con Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'  # type: ignore[assignment]

@login_manager.user_loader
def load_user_callback(user_id):
    stmt = db.select(User).filter_by(id=user_id)
    user = db.session.execute(stmt).scalar_one_or_none()
    return user


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=False)