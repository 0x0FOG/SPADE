import logging
import re
import yaml
from git import Repo, InvalidGitRepositoryError
from detector.extractor.base_extractor import BaseExtractor
from detector.dependency import Dependency
from utils import *

class BrownieExtractor(BaseExtractor):
    def __init__(self, target, framework=None) -> None:
        super().__init__()
        self.type = 'brownie'
        self.target = target
        self.framework = framework
        self.remapping = {}
        self.run_extractor()

    def run_extractor(self):
        self.process_brownie_config()

    def process_brownie_config(self):
        content = load_yaml_file(self.target)
        if content is None:
            return
        content = flatten_dict(content)
        if 'remappings' in content:
            if content['remappings'] is not None:
                self.update_mapping(content['remappings'])
        if 'dependencies' in content and content['dependencies'] is not None:
            for dependency in content['dependencies']:
                dep_lst = dependency.split('@')
                dep_name, version = dep_lst[0], dep_lst[1]
                dep = Dependency(dep_name, version, self.type)
                dep.add_evidence(self.type, self.target, 'High')
                self.add_dependency(dep)

    def update_mapping(self, maps):
        for item in maps:
            item = item.strip()
            if item == '':
                continue
            key, value = item.split('=')
            self.remapping[value] = key
    
    def get_remapping(self):
        return self.remapping