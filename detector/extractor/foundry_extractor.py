import logging
import re
import yaml
from git import Repo, InvalidGitRepositoryError
from detector.extractor.base_extractor import BaseExtractor
from detector.dependency import Dependency
from utils import *

class FoundryExtractor(BaseExtractor):
    def __init__(self, target, framework='foundry') -> None:
        super().__init__()
        self.type = 'foundry'
        self.target = target
        self.framework = framework
        self.remapping = {}
        self.run_extractor()

    def run_extractor(self):
        self.process_foundry_config()

    def process_foundry_config(self):
        data = load_toml_file(self.target)
        if data is None:
            return
        data = flatten_dict(data)
        if 'remapping' in data and data['remapping'] is not None:
            self.update_mapping(data['remapping'])
        if 'remappings' in data and data['remappings'] is not None:
            self.update_mapping(data['remappings'])
        if 'libs' in data and data['libs'] is not None:
            self.update_libs(data['libs'])
        try:
            if 'dependencies' in data:
                for dependency, version in data['dependencies'].items():
                        dep = Dependency(dependency, version, 'soldeer')
                        dep.add_evidence(self.type, self.target, 'High')
                        dep.path = dependency
                        self.add_dependency(dep)
        except Exception as e:
            logging.error(f'Error processing foundry config: {e}')

    def update_mapping(self, maps):
        for item in maps:
            item = item.strip()
            if item == '':
                continue
            key, value = item.split('=')
            self.remapping[value] = key
    
    def update_libs(self, libs):
        for lib in libs:
            self.remapping[lib+'/'] = ''

    def get_remapping(self):
        return self.remapping