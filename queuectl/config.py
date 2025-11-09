import json
import os

CONFIG_FILE = 'config.json'

def get_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    else:
        default = {'max_retries': 3, 'backoff_base': 2}
        save_config(default)
        return default

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)