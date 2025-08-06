import sys
sys.path.append('.')

import os
import logging
from detector.extractor.base_extractor import BaseExtractor
from detector.dependency import Dependency
from utils import *

logging.basicConfig()
logger = logging.getLogger(__name__)

    
class PackageExtractor(BaseExtractor):
    def __init__(self, target, framework=None) -> None:
        super().__init__()
        self.type = 'npm'
        self.target = os.path.join(target, 'package.json')
        self.locked = os.path.join(target, 'package-lock.json')
        self.has_locked = self.check_has_locked()
        self.locked_content = None
        self.framework = framework
        self.visited = set()
        self.run_extractor()

    def run_extractor(self):
        self.process_package_json()

    def check_has_locked(self):
        if os.path.exists(self.locked):
            return True

    def load_locked(self):
        if self.has_locked:
            self.locked_content = load_json_file(self.locked)
            return True
        return False

    def process_package_json(self):
        try:
            self.load_locked()
        except:
            self.has_locked = False

        content = load_json_file(self.target)
        
        if 'dependencies' in content:
            depcontent = content['dependencies']
            self.load_package_data(depcontent)
        if 'devDependencies' in content:
            depcontent = content['devDependencies']
            self.load_package_data(depcontent)

    def load_package_data(self, depcontent):
        if depcontent:
            for dependency, version in depcontent.items():
                if dependency in self.visited:
                    continue
                self.visited.add(dependency)
                if version.startswith('^'):
                    dep = Dependency(dependency, version, self.type, '^')
                else:
                    dep = Dependency(dependency, version, self.type)
                dep.add_evidence(self.type, self.target, 'High')
                # for npm it's itself
                dep.path = dependency
                if self.has_locked:
                    try:
                        if 'dependencies' in self.locked_content:
                            if dependency in self.locked_content['dependencies']:
                                locked_version = self.locked_content['dependencies'][dependency]['version']
                                dep.add_extra_info(str(locked_version))
                    except Exception as e:
                        print(e)
                        pass
                self.add_dependency(dep)
                    
