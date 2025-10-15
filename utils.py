import time
import json
from datetime import datetime

def ts_now_iso():
    return datetime.utcnow().isoformat() + "Z"

def human_readable_size(num_bytes, suffix='B'):
    for unit in ['','K','M','G','T','P']:
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:3.2f}{unit}{suffix}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f}Y{suffix}"

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)
