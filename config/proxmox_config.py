import os
from dataclasses import dataclass

@dataclass
class ProxmoxConfig:
    PX1_HOST = os.getenv('PX1_HOST','https://192.168.56.15:8006')
    PX1_USER = os.getenv('PX1_USER','root')
    PX1_PASSWORD = os.getenv('PX1_PASSWORD', 'Password&1')
    PX1_NODE = 'px1'

    DEFAULT_VM_PASSWORD = os.getenv('DEFAULT_VM_PASSWORD', 'Password&1')

    PX2_HOST = os.getenv('PX2_HOST', 'https://192.168.56.16:8006')
    PX2_USER = os.getenv('PX2_USER', 'root')
    PX2_PASSWORD = os.getenv('PX2_PASSWORD', 'Password&1')
    PX2_NODE = 'px2'

    TEMPLATE_IDS = {
        'base': 3502,
        'standard': 3503,
        'premium': 3504
    }

    VM_CONFIGS = {
        'base': {
            'cores': 1,
            'memory': 1024,
            'disk': '20G',
            'template_id': TEMPLATE_IDS['base']
        },
        'standard' : {
            'cores': 2,
            'memory': 2048,
            'disk': '40G',
            'template_id': TEMPLATE_IDS['standard']
        },
        'premium': {
            'cores': 4,
            'memory': 4096,
            'disk': '80G',
            'template_id': TEMPLATE_IDS['premium']
        }
    }
