import logging
import os
import re
from git import Repo, InvalidGitRepositoryError
from detector.extractor.base_extractor import BaseExtractor
from detector.dependency import Dependency
from utils import *

logging.basicConfig()
logger = logging.getLogger(__name__)

KEYS = ['name', 'path', 'url', 'hexsha', 'branch_name', 'branch_path']

class SubmodExtractor(BaseExtractor):
    def __init__(self, repo_path:FolderPath) -> None:
        super().__init__()
        self.type = 'gitsubmod'
        self.target = repo_path
        self.submods = []
        self.run_extractor()

    def run_extractor(self):
        self.submodule_extractor()

    def submodule_extractor(self):
        processed = 0
        try:
            submodules = Repo(self.target).submodules
        except InvalidGitRepositoryError:
            # target is not a valid git repo
            self.parse_submodule_file()
            processed = 1

        if processed == 0:
            for i in submodules:
                r_item = {}
                for key in KEYS:
                    try:
                        r_item[key] = i.__getattr__(key)
                    except Exception as e:
                        continue
                # TODO add dependency
                self.submods.append(r_item)
        self.get_dep_name()

    def get_dep_name(self):
        for submod in self.submods:
            if len(submod) == 0:
                continue
            if 'url' in submod:
                dep_name = self.parse_url(submod['url'])
                if dep_name is None:
                    continue
            else:
                dep_name = submod['name'].split('.')[-1]
            
            if 'hexsha' in submod:
                version = submod['hexsha']
            else:
                version = None

            dep = Dependency(dep_name, version, self.type)
            dep.add_evidence(self.type, self.target, 'High')
            # it's the clone path
            if 'path' in submod:
                dep.add_path(submod['path'])
            self.add_dependency(dep)

    def parse_submodule_file(self):
        submodule_file = os.path.join(self.target, '.gitmodules')
        contents = read_line_content(submodule_file)
        item = {}
        flag = 0
        for line in contents:
            if line.startswith('[submodule'):
                flag = 1
                if len(line) != 0:
                    self.submods.append(item)
                    item = {}
                item["name"] = re.search(r'\"(.*)\"', line).group(1)
            else:
                if flag == 0:
                    continue
                if '=' not in line:
                    continue
                key, value = line.split('=', 1)
                item[key.strip(' \t')] = value.strip(' \t')
        if len(item) > 0:
            self.submods.append(item)
                    
    def parse_url(self, url):
        url = url.removesuffix('.git')
        github = url.split('github.com')[-1][1:]
        github = github.split('/')
        if len(github) < 2:
            return github[0]
        return f'{github[0]}@@{github[1]}'