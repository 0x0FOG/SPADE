# soldeer also support foundry specific extraction
# my-project~v1.0 

import logging
import re
import yaml
from git import Repo, InvalidGitRepositoryError
from detector.extractor.base_extractor import BaseExtractor
from detector.dependency import Dependency
from utils import *

class SoldeerExtractor(BaseExtractor):
    def __init__(self, target, framework=None) -> None:
        super().__init__()
        self.type = 'soldeer'
        self.possible_files = ['soldeer.toml', 'foundry.toml']
        self.target = target
        self.framework = framework
        self.run_extractor()

    def run_extractor(self):
        self.process_soldeer_config()

    def process_soldeer_config(self):
        for path in self.possible_files:
            if os.path.exists(os.path.join(self.target, path)):
                target_path = os.path.join(self.target, path)    
                content = load_yaml_file(target_path)
                if content is None:
                    return
                if 'dependencies' in content:
                    for dependency, version in content['dependencies'].items():
                            dep = Dependency(dependency, version, self.type)
                            dep.add_evidence(self.type, self.target, 'High')
                            dep.path = dependency
                            self.add_dependency(dep)