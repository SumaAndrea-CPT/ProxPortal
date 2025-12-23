from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from models.model import VMRequest, db

app = Blueprint('page', __name__)

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_admin:
        vm_requests = VMRequest.query.all()
    else:
        vm_requests = VMRequest.query.filter_by(user_id=current_user.id).all()
    
    return render_template('dashboard.html', 
                         requests=vm_requests,
                         is_admin=current_user.is_admin)

@app.route('/vm/request')
@login_required
def request_vm():
    return render_template('request_vm.html')

@app.route('/vm/manage')
@login_required
def manage_vms():
    if not current_user.is_admin:
        return "Accesso negato", 403
        
    from flask import redirect, url_for
    return redirect(url_for('page.dashboard'))