from flask import Blueprint
from models.model import User
from models.connection import db


app = Blueprint('api', __name__)
    
@app.route('/adduser/admin')
def add_admin_user():
    stmt = db.select(User).filter_by(username='admin')
    existing_user = db.session.execute(stmt).scalar_one_or_none()
    
    if existing_user:
        return "Utente admin già esistente"
    
    admin_user = User(username='admin', email='admin@admin.com', is_admin=True)
    admin_password = 'admin'
    admin_user.set_password(admin_password)

    db.session.add(admin_user)
    db.session.commit()

    if admin_user.check_password(admin_password):
        return "Admin Password Corretta - Utente creato con username: admin, password: admin"
    else:
        return "Admin Password Errata"


from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
import json

from models.model import VMRequest, db
from services.proxmox_service import VMService, ProxmoxAPI

app = Blueprint('api', __name__)

@app.route('/vm/request', methods=['POST'])
@login_required
def request_vm():
    data = request.json
    
    if not data:
        return jsonify({'error': 'Dati non forniti'}), 400
    
    vm_name = data.get('vm_name')
    vm_type = data.get('vm_type')
    
    if not vm_name or not vm_type:
        return jsonify({'error': 'Nome VM e tipo richiesti'}), 400
    
    vm_request = VMService.create_vm_request(
        user_id=current_user.id,
        vm_name=vm_name,
        vm_type=vm_type
    )
    
    return jsonify({
        'success': True,
        'message': 'Richiesta VM creata',
        'request_id': vm_request.id,
        'status': vm_request.status
    })

@app.route('/vm/approve/<int:request_id>', methods=['POST'])
@login_required
def approve_request(request_id):
    if not current_user.is_admin:
        return jsonify({'error': 'Accesso negato'}), 403
    
    vm_request = VMRequest.query.get(request_id)
    if not vm_request:
        return jsonify({'error': 'Richiesta non trovata'}), 404
    
    if vm_request.status != 'pending':
        return jsonify({'error': 'Richiesta già processata'}), 400
    
    vm_request.status = 'approved'
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Richiesta approvata con successo'
    })

@app.route('/vm/create/<int:request_id>', methods=['POST'])
@login_required
def create_vm(request_id):
    if not current_user.is_admin:
        return jsonify({'error': 'Accesso negato'}), 403
    
    result = VMService.process_vm_request(request_id)
    
    return jsonify(result)

@app.route('/vm/list', methods=['GET'])
@login_required
def list_vms():
    if current_user.is_admin:
        vm_requests = VMRequest.query.all()
    else:
        vm_requests = VMRequest.query.filter_by(user_id=current_user.id).all()
    
    vms = []
    for vm in vm_requests:
        vms.append({
            'id': vm.id,
            'name': vm.vm_name,
            'type': vm.vm_type,
            'status': vm.status,
            'ip_address': vm.ip_address,
            'node': vm.node,
            'date_requested': vm.date_requested.isoformat() if vm.date_requested else None,
            'username': vm.username
        })
    
    return jsonify({'vms': vms})

@app.route('/vm/credentials/<int:vm_id>', methods=['GET'])
@login_required
def get_vm_credentials(vm_id):
    vm_request = VMRequest.query.get(vm_id)
    
    if not vm_request:
        return jsonify({'error': 'VM non trovata'}), 404
    
    if not current_user.is_admin and vm_request.user_id != current_user.id:
        return jsonify({'error': 'Accesso negato'}), 403
    
    if vm_request.status != 'active':
        return jsonify({'error': 'VM non attiva'}), 400
    
    return jsonify({
        'vm_name': vm_request.vm_name,
        'ip_address': vm_request.ip_address,
        'username': vm_request.username,
        'password': vm_request.password,
        'ssh_command': f"ssh {vm_request.username}@{vm_request.ip_address}",
        'node': vm_request.node
    })

@app.route('/vm/delete/<int:request_id>', methods=['POST'])
@login_required
def delete_vm(request_id):
    vm_request = VMRequest.query.get(request_id)
    
    if not vm_request:
        return jsonify({'error': 'VM non trovata'}), 404
    
    if not current_user.is_admin and vm_request.user_id != current_user.id:
        return jsonify({'error': 'Accesso negato'}), 403
    
    result = VMService.delete_vm(request_id)
    
    if result['success']:
        return jsonify(result)
    else:
        return jsonify(result), 400

@app.route('/proxmox/status', methods=['GET'])
@login_required
def proxmox_status():
    if not current_user.is_admin:
        return jsonify({'error': 'Accesso negato'}), 403
    
    try:
        px1_status = ProxmoxAPI('px1').check_node_status()
        px2_status = ProxmoxAPI('px2').check_node_status()
        
        return jsonify({
            'px1': 'online' if px1_status else 'offline',
            'px2': 'online' if px2_status else 'offline'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500