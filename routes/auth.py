from flask import Blueprint
from flask import render_template
from flask import request
from flask import url_for
from flask import redirect
from flask import flash
from flask_login import login_user, logout_user, login_required
from flask_login import current_user

from models.model import User
from models.connection import db


app = Blueprint('auth', __name__)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('Inserisci username e password', 'error')
            return render_template('auth/login.html')
        
        stmt = db.select(User).filter_by(username=username)
        user = db.session.execute(stmt).scalar_one_or_none()

        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('page.dashboard'))
        else:
            flash('Credenziali non valide', 'error')
    
    return render_template('auth/login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('default.home'))
    