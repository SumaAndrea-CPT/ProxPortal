import requests
import json
import time
import random
import string
import datetime
from urllib3.exceptions import InsecureRequestWarning
import urllib3
urllib3.disable_warnings(InsecureRequestWarning)
import http.client as http_client
import ipaddress

from config.proxmox_config import ProxmoxConfig

class ProxmoxAPI:
    def __init__(self, node='px1'):
        self.node = node
        if node == 'px1':
            self.base_url = ProxmoxConfig.PX1_HOST
            self.auth = (ProxmoxConfig.PX1_USER, ProxmoxConfig.PX1_PASSWORD)
        else:
            self.base_url = ProxmoxConfig.PX2_HOST
            self.auth = (ProxmoxConfig.PX2_USER, ProxmoxConfig.PX2_PASSWORD)
        
        self.session = requests.Session()
        self.session.verify = False
        
        self.session.headers.update({
            'Content-Type': 'application/x-www-form-urlencoded'
        })
        
        self.csrf_token = None
        self.ticket = None
        self._get_csrf_token()
    
    def _get_csrf_token(self):
        url = f"{self.base_url}/api2/json/access/ticket"
        
        username, password = self.auth
        
        if '@' in username:
            auth_data = {
                'username': username,
                'password': password
            }
        else:
            auth_data = {
                'username': f"{username}@pam",
                'password': password
            }
        
        # Debug
        print(f"Tentativo autenticazione Proxmox:")
        print(f"  URL: {url}")
        print(f"  Username: {auth_data['username']}")
        print(f"  Password: {'*' * len(password)}")
        
        response = self.session.post(url, data=auth_data, allow_redirects=False)
        
        print(f"  Status Code: {response.status_code}")
        if response.status_code != 200:
            print(f"  Response: {response.text}")
            print(f"  Cookies ricevuti: {dict(self.session.cookies)}")
            print(f"  Headers risposta: {dict(response.headers)}")
        
        if response.status_code == 200:
            response_data = response.json()
            if 'data' in response_data:
                ticket_data = response_data['data']
                self.csrf_token = ticket_data.get('CSRFPreventionToken')
                self.ticket = ticket_data.get('ticket')
                
                if not self.csrf_token or not self.ticket:
                    raise Exception(f"Token CSRF o ticket mancanti nella risposta: {ticket_data}")
                
                print(f"  CSRF Token ottenuto: {self.csrf_token[:20]}...")
                print(f"  Ticket ottenuto: {self.ticket[:20]}...")
                
                self.session.headers.update({
                    'CSRFPreventionToken': self.csrf_token
                })
                
                # Il ticket viene usato come cookie per l'autenticazione
                from urllib.parse import urlparse
                parsed_url = urlparse(self.base_url)
                
                if 'PVEAuthCookie' in self.session.cookies:
                    cookie_val = self.session.cookies.get('PVEAuthCookie')
                    if cookie_val:
                        print(f"  Cookie PVEAuthCookie già presente: {cookie_val[:20]}...")
                    else:
                        print("  Cookie PVEAuthCookie già presente ma vuoto")
                else:
                    self.session.cookies.set('PVEAuthCookie', self.ticket, domain=parsed_url.hostname, path='/')
                    print(f"  Cookie PVEAuthCookie impostato manualmente")
                
                print(f"  Cookie finali: {dict(self.session.cookies)}")
            else:
                raise Exception(f"Risposta Proxmox non valida: {response_data}")
        else:
            error_text = response.text
            try:
                error_json = response.json()
                if 'errors' in error_json:
                    error_details = ', '.join([f"{k}: {v}" for k, v in error_json['errors'].items()])
                    raise Exception(f"Errore autenticazione Proxmox: {error_details}")
                elif 'message' in error_json:
                    raise Exception(f"Errore autenticazione Proxmox: {error_json['message']}")
            except:
                pass
            raise Exception(f"Errore autenticazione Proxmox (status {response.status_code}): {error_text}")
    
    def clone_container(self, template_id, new_vmid, hostname, vm_type='base', ip_address=None):
        config = ProxmoxConfig.VM_CONFIGS.get(vm_type, ProxmoxConfig.VM_CONFIGS['base'])
        
        password = self._generate_password()
        
        params = {
            'newid': new_vmid,
            'hostname': hostname,
            'storage': 'zfs-VM',
            'target': self.node
        }
        
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{template_id}/clone"
        
        if not self.csrf_token:
            raise Exception("CSRF token non disponibile. Riautenticazione necessaria.")
        
        headers = {
            'CSRFPreventionToken': self.csrf_token
        }
        response = self.session.post(url, data=params, headers=headers)
        
        if response.status_code == 200:
            config_url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{new_vmid}/config"
            password_set = False
            password_warning = None
            try:
                for attempt in range(3):
                    try:
                        data = {'password': password}
                        if ip_address:
                            try:
                                existing_cfg = self.get_container_config(new_vmid)
                                existing_net0 = existing_cfg.get('net0') if existing_cfg else None
                            except Exception:
                                existing_net0 = None
                            data['net0'] = self._build_net0(existing_net0, ip_address)

                        config_resp = self.session.put(config_url, data=data, headers=headers)
                        if 200 <= config_resp.status_code < 300:
                            password_set = True
                            break
                        elif config_resp.status_code == 501:
                            password_warning = f"Method not implemented: {config_resp.status_code} {config_resp.text}"
                            break
                        else:
                            password_warning = f"{config_resp.status_code} {config_resp.text}"
                            time.sleep(1)
                    except Exception as e:
                        print(f"  Tentativo impostazione password o rete fallito (attempt {attempt+1}): {e}")
                        time.sleep(1)

                if not password_set:
                    if password_warning:
                        print(f"  Avviso: impossibile impostare password sul container {new_vmid}: {password_warning}")
                    else:
                        print(f"  Avviso: impossibile impostare password sul container {new_vmid}: operazione non riuscita dopo tentativi")

                    if ip_address:
                        try:
                            try:
                                existing_cfg = self.get_container_config(new_vmid)
                                existing_net0 = existing_cfg.get('net0') if existing_cfg else None
                            except Exception:
                                existing_net0 = None
                            success_net = self.set_container_config(new_vmid, {'net0': self._build_net0(existing_net0, ip_address)})
                            if success_net:
                                print(f"  net0 impostato su {new_vmid} con ip {ip_address}")
                            else:
                                print(f"  Avviso: impossibile impostare net0 su {new_vmid} con ip {ip_address}")
                        except Exception as e:
                            print(f"  Errore impostando net0 su {new_vmid}: {e}")
            except Exception as e:
                print(f"  Avviso: errore impostazione password: {e}")

            self.start_container(new_vmid)
            time.sleep(10)
            
            ip_address = self.get_container_ip(new_vmid)
            
            result = {
                'success': True,
                'vmid': new_vmid,
                'password': password,
                'password_set': password_set,
                'username': 'root',
                'ip_address': ip_address,
                'node': self.node
            }
            if not password_set and password_warning:
                result['warning'] = password_warning
            elif not password_set:
                result['warning'] = 'Impossibile impostare password via API; verifica template/ci.'

            return result
        else:
            return {
                'success': False,
                'error': response.text
            }
    
    def start_container(self, vmid):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/status/start"
        headers = {'CSRFPreventionToken': self.csrf_token} if self.csrf_token else {}
        response = self.session.post(url, headers=headers)
        return response.status_code == 200
    
    def stop_container(self, vmid):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/status/stop"
        headers = {'CSRFPreventionToken': self.csrf_token} if self.csrf_token else {}
        response = self.session.post(url, headers=headers)
        return response.status_code == 200
    
    def delete_container(self, vmid):
        try:
            self.stop_container(vmid)
            time.sleep(2)
            
            url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}"
            headers = {'CSRFPreventionToken': self.csrf_token} if self.csrf_token else {}
            response = self.session.delete(url, headers=headers)
            
            return response.status_code == 200
        except Exception as e:
            return True
    
    def get_container_ip(self, vmid, max_attempts=10):
        for attempt in range(max_attempts):
            time.sleep(5)

            url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/config"
            response = self.session.get(url)

            if response.status_code == 200:
                config = response.json()['data']

                if 'net0' in config:
                    net_config = config['net0']
                    if isinstance(net_config, dict):
                        ip_val = net_config.get('ip')
                    elif isinstance(net_config, str):
                        import re
                        m = re.search(r'ip=([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)', net_config)
                        ip_val = m.group(1) if m else None
                    else:
                        ip_val = None

                    if ip_val:
                        return ip_val.split('/')[0]

        return "IP non assegnato"

    def list_containers(self):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc"
        response = self.session.get(url)
        if response.status_code == 200:
            return [item.get('vmid') for item in response.json().get('data', [])]
        return []

    def get_container_config(self, vmid):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/config"
        response = self.session.get(url)
        if response.status_code == 200:
            return response.json().get('data', {})
        return None

    def set_container_config(self, vmid, data, max_attempts=3):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/config"
        headers = {'CSRFPreventionToken': self.csrf_token} if self.csrf_token else {}
        for attempt in range(max_attempts):
            try:
                resp = self.session.put(url, data=data, headers=headers)
                if 200 <= resp.status_code < 300:
                    return True
                else:
                    print(f"  set_container_config attempt {attempt+1} failed: {resp.status_code} {resp.text}")
                    time.sleep(1)
            except Exception as e:
                print(f"  set_container_config attempt {attempt+1} exception: {e}")
                time.sleep(1)
        return False

    def _build_net0(self, existing_net0, ip_address):
        parts = {}
        others = []
        if isinstance(existing_net0, dict):
            parts = dict(existing_net0)
        elif isinstance(existing_net0, str):
            for token in existing_net0.split(','):
                if '=' in token:
                    k, v = token.split('=', 1)
                    parts[k] = v
                else:
                    others.append(token)
        parts['name'] = 'eth0'
        parts['ip'] = f"{ip_address}/24"
        part_items = [f"{k}={v}" for k, v in parts.items()]
        return ','.join(part_items + others)

    def lxc_exists(self, vmid):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/lxc/{vmid}/config"
        try:
            response = self.session.get(url)
            return response.status_code == 200
        except Exception as e:
            print(f"  Avviso: impossibile verificare esistenza LXC {vmid} su {self.node}: {e}")
            return False
    
    def get_next_vmid(self, min_vmid: int = 3506, max_search: int = 65535):
        url = f"{self.base_url}/api2/json/cluster/nextid"
        try:
            response = self.session.get(url)
            if response.status_code == 200:
                try:
                    nxt = int(response.json().get('data', min_vmid))
                except Exception:
                    nxt = min_vmid
            else:
                nxt = min_vmid
        except Exception:
            nxt = min_vmid

        start = max(nxt, min_vmid)

        used = set()
        for node in ['px1', 'px2']:
            try:
                p = ProxmoxAPI(node)
                for vmid in p.list_containers():
                    try:
                        used.add(int(vmid))
                    except Exception:
                        pass
            except Exception as e:
                print(f"  Avviso: impossibile recuperare vmid da {node}: {e}")

        cur = start
        while cur <= max_search:
            if cur not in used:
                return cur
            cur += 1

        return random.randint(min_vmid, max_search)
    
    def _generate_password(self, length=12):
        chars = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(random.choice(chars) for _ in range(length))
    
    def check_node_status(self):
        url = f"{self.base_url}/api2/json/nodes/{self.node}/status"
        response = self.session.get(url)
        return response.status_code == 200

# Servizio per gestire le richieste VM
class VMService:
    @staticmethod
    def _find_next_ip(start_ip='192.168.56.17'):
        import re
        start = ipaddress.IPv4Address(start_ip)
        end = ipaddress.IPv4Address('192.168.56.254')
        used = set()

        for node in ['px1', 'px2']:
            try:
                p = ProxmoxAPI(node)
                for vmid in p.list_containers():
                    cfg = p.get_container_config(vmid)
                    if not cfg or 'net0' not in cfg:
                        continue
                    net0 = cfg['net0']
                    ip_val = None
                    if isinstance(net0, dict):
                        ip_val = net0.get('ip')
                    elif isinstance(net0, str):
                        m = re.search(r'ip=([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)', net0)
                        if m:
                            ip_val = m.group(1)
                    if ip_val:
                        used.add(ip_val.split('/')[0])
            except Exception as e:
                print(f"  Avviso: impossibile raccogliere IP da nodo {node}: {e}")

        from models.model import VMRequest
        try:
            rows = VMRequest.query.all()
            for r in rows:
                if getattr(r, 'ip_address', None):
                    used.add(r.ip_address)
        except Exception:
            pass

        cur = start
        while cur <= end:
            s = str(cur)
            if s not in used:
                return s
            cur = cur + 1

        raise Exception('Range esaurito')

    @staticmethod
    def create_vm_request(user_id, vm_name, vm_type):
        from models.model import VMRequest, db

        nodes = ['px1', 'px2']
        selected_node = random.choice(nodes)
        
        vm_request = VMRequest(
            user_id=user_id,
            vm_name=vm_name,
            vm_type=vm_type,
            node=selected_node,
            status='pending'
        )
        
        db.session.add(vm_request)
        db.session.commit()
        
        return vm_request
    
    @staticmethod
    def process_vm_request(request_id):
        from models.model import VMRequest, db
        
        vm_request = VMRequest.query.get(request_id)
        if not vm_request:
            return {'success': False, 'error': 'Richiesta non trovata'}
        
        try:
            vm_request.status = 'creating'
            db.session.commit()
        
            proxmox = ProxmoxAPI(vm_request.node)

            config = ProxmoxConfig.VM_CONFIGS.get(vm_request.vm_type)
            if not config:
                raise Exception(f"Tipo VM non valido: {vm_request.vm_type}")
            
            template_id = config['template_id']

            if not proxmox.lxc_exists(template_id):
                print(f"  Template {template_id} non trovato su nodo {vm_request.node}, cerco sugli altri nodi...")
                found_node = None
                for node in ['px1', 'px2']:
                    if node == vm_request.node:
                        continue
                    try:
                        p = ProxmoxAPI(node)
                        if p.lxc_exists(template_id):
                            found_node = node
                            proxmox = p
                            vm_request.node = node
                            db.session.commit()
                            print(f"  Template {template_id} trovato su nodo {node}; aggiorno la richiesta per usare quel nodo.")
                            break
                    except Exception as e:
                        print(f"  Avviso: errore verificando nodo {node}: {e}")

                if not found_node:
                    vm_request.status = 'error'
                    db.session.commit()
                    return {'success': False, 'error': f"Template {template_id} non trovato su nessun nodo"}

            new_vmid = proxmox.get_next_vmid()
            
            try:
                ip_address = VMService._find_next_ip()
            except Exception as e:
                vm_request.status = 'error'
                db.session.commit()
                return {'success': False, 'error': f'Nessun IP disponibile: {e}'}
            
            try:
                result = proxmox.clone_container(
                    template_id=template_id,
                    new_vmid=new_vmid,
                    hostname=vm_request.vm_name,
                    vm_type=vm_request.vm_type,
                    ip_address=ip_address
                )
            except Exception as e:
                err_text = str(e)
                if 'RemoteDisconnected' in repr(e) or 'Connection aborted' in err_text or isinstance(e, http_client.RemoteDisconnected):
                    try:
                        if proxmox.lxc_exists(new_vmid):
                            try:
                                if ip_address:
                                    try:
                                        existing_cfg = proxmox.get_container_config(new_vmid)
                                        existing_net0 = existing_cfg.get('net0') if existing_cfg else None
                                    except Exception:
                                        existing_net0 = None
                                    proxmox.set_container_config(new_vmid, {'net0': proxmox._build_net0(existing_net0, ip_address)})
                                    time.sleep(3)
                            except Exception as inner2:
                                print(f"  Avviso: impossibile impostare net0 dopo RemoteDisconnected: {inner2}")

                            ip = proxmox.get_container_ip(new_vmid)
                            if not ip or ip == 'IP non assegnato':
                                ip = ip_address
                            vm_request.status = 'active'
                            vm_request.vm_id = new_vmid
                            vm_request.ip_address = ip
                            vm_request.username = 'root'
                            vm_request.password = ProxmoxConfig.DEFAULT_VM_PASSWORD
                            vm_request.date_completed = datetime.datetime.utcnow()
                            db.session.commit()
                            return {
                                'success': True,
                                'vmid': new_vmid,
                                'password': vm_request.password,
                                'password_set': False,
                                'username': vm_request.username,
                                'ip_address': ip,
                                'node': vm_request.node,
                                'info': 'Connessione chiusa ma VM creata correttamente; password di default usata.'
                            }
                    except Exception as inner_e:
                        print(f"  Errore verificando VM dopo RemoteDisconnected: {inner_e}")
                raise

            if isinstance(result, dict) and not result.get('success', False):
                err_text = result.get('error', '')
                if 'RemoteDisconnected' in err_text or 'Connection aborted' in err_text:
                    try:
                        if proxmox.lxc_exists(new_vmid):
                            try:
                                if ip_address:
                                    try:
                                        existing_cfg = proxmox.get_container_config(new_vmid)
                                        existing_net0 = existing_cfg.get('net0') if existing_cfg else None
                                    except Exception:
                                        existing_net0 = None
                                    proxmox.set_container_config(new_vmid, {'net0': proxmox._build_net0(existing_net0, ip_address)})
                                    time.sleep(3)
                            except Exception as inner2:
                                print(f"  Avviso: impossibile impostare net0 dopo errore in risultato: {inner2}")

                            ip = proxmox.get_container_ip(new_vmid)
                            if not ip or ip == 'IP non assegnato':
                                ip = ip_address
                            vm_request.status = 'active'
                            vm_request.vm_id = new_vmid
                            vm_request.ip_address = ip
                            vm_request.username = 'root'
                            vm_request.password = ProxmoxConfig.DEFAULT_VM_PASSWORD
                            vm_request.date_completed = datetime.datetime.utcnow()
                            db.session.commit()
                            result = {
                                'success': True,
                                'vmid': new_vmid,
                                'password': vm_request.password,
                                'password_set': False,
                                'username': vm_request.username,
                                'ip_address': ip,
                                'node': vm_request.node,
                                'info': 'Connessione chiusa ma VM creata correttamente; password di default usata.'
                            }
                    except Exception as inner_e:
                        print(f"  Errore verificando VM dopo errore in risultato: {inner_e}")
            
            if result['success']:
                vm_request.status = 'active'
                vm_request.vm_id = new_vmid
                assigned_ip = result.get('ip_address')
                if not assigned_ip or assigned_ip == 'IP non assegnato':
                    vm_request.ip_address = ip_address
                else:
                    vm_request.ip_address = assigned_ip
                vm_request.username = result.get('username') or 'root'

                if result.get('password_set', True):
                    vm_request.password = result.get('password')
                else:
                    vm_request.password = ProxmoxConfig.DEFAULT_VM_PASSWORD
                    warning_msg = result.get('warning') or 'Password non impostata via API; usata password di default'
                    print(f"  Avviso (non mostrato all'utente): password non impostata per VM {new_vmid}: {warning_msg}")
                    result.pop('warning', None)
                    result['password'] = vm_request.password
                    result['password_set'] = False
                    result['info'] = 'Password di default usata per accesso: controlla credenziali nella dashboard.'

                vm_request.date_completed = datetime.datetime.utcnow()
            else:
                vm_request.status = 'error'
                print(f"  Errore creazione VM {new_vmid}: {result.get('error')}")
            
            db.session.commit()
            return result
            
        except Exception as e:
            try:
                if 'new_vmid' in locals() and proxmox.lxc_exists(new_vmid):
                    try:
                        if ip_address:
                            try:
                                existing_cfg = proxmox.get_container_config(new_vmid)
                                existing_net0 = existing_cfg.get('net0') if existing_cfg else None
                            except Exception:
                                existing_net0 = None
                            proxmox.set_container_config(new_vmid, {'net0': proxmox._build_net0(existing_net0, ip_address)})
                            time.sleep(3)
                    except Exception as inner2:
                        print(f"  Avviso: impossibile impostare net0 nella routine di emergenza: {inner2}")

                    ip = proxmox.get_container_ip(new_vmid)
                    if not ip or ip == 'IP non assegnato':
                        ip = ip_address
                    vm_request.status = 'active'
                    vm_request.vm_id = new_vmid
                    vm_request.ip_address = ip
                    vm_request.username = 'root'
                    vm_request.password = ProxmoxConfig.DEFAULT_VM_PASSWORD
                    vm_request.date_completed = datetime.datetime.utcnow()
                    db.session.commit()
                    print(f"  Nota: eccezione durante creazione ma VM {new_vmid} trovata sul nodo; marcata come success.")
                    return {
                        'success': True,
                        'vmid': new_vmid,
                        'password': vm_request.password,
                        'password_set': False,
                        'username': vm_request.username,
                        'ip_address': ip,
                        'node': vm_request.node,
                        'info': 'Connessione chiusa ma VM creata correttamente; password di default usata.'
                    }
            except Exception as check_e:
                print(f"  Errore durante la verifica dell'esistenza della VM dopo eccezione: {check_e}")

            vm_request.status = 'error'
            db.session.commit()
            return {'success': False, 'error': 'Errore interno durante la creazione VM'}
    
    @staticmethod
    def delete_vm(request_id):
        from models.model import VMRequest, db
        
        vm_request = VMRequest.query.get(request_id)
        if not vm_request:
            return {'success': False, 'error': 'Richiesta non trovata'}
        
        if vm_request.status not in ['active', 'completed', 'creating']:
            return {'success': False, 'error': 'VM non può essere eliminata in questo stato'}
        
        try:
            if vm_request.vm_id:
                proxmox = ProxmoxAPI(vm_request.node)
                success = proxmox.delete_container(vm_request.vm_id)
                
                if not success:
                    return {'success': False, 'error': 'Errore durante l\'eliminazione su Proxmox'}
            
            vm_request.status = 'deleted'
            db.session.commit()
            
            return {'success': True, 'message': 'VM eliminata con successo'}
            
        except Exception as e:
            vm_request.status = 'deleted'
            db.session.commit()
            return {'success': True, 'message': 'VM eliminata (con possibili errori su Proxmox)', 'warning': str(e)}