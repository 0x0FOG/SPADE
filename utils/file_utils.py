import json
import os
import yaml
import toml
import config

def load_json_file(file_path:str) -> dict:
    with open(file_path, 'r') as f:
        content = json.load(f)
        return content
    
def read_line_content(file_path:str):
    with open(file_path, 'r') as f:
        lines = [line.rstrip() for line in f.readlines()]
    return lines

def write_to_file(path, content):
    if not path.parent.exists():
        os.makedirs(path.parent)
    with open(path, 'w+') as f:
        f.write(content)

def load_yaml_file(file_path:str) -> dict:
    with open(file_path, 'r') as f:
        try:
            content = yaml.load(f, Loader=yaml.FullLoader)
            return content
        except:
            return None
        
def load_toml_file(file_path:str) -> dict:
    with open(file_path, 'r') as f:
        try:
            content = toml.load(f)
            return content
        except toml.TomlDecodeError as exc:
            return None

def flatten_dict(data):
        res = {}
        def handle_dict(data):
            for key, value in data.items():
                if isinstance(value, dict):
                    handle_dict(value)
                else:
                    res[key] = value
        handle_dict(data)
        return res