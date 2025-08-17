import sys
sys.path.append('.')
import os
import config
import json
from utils import logger
import re

# The file plays a partial role in the consolidation part.

all_TPLs = config.ALL_REPOS
file_contract_info_path = os.path.join(config.TPL_DATABASE, 'file_info.json')

def get_lib_repos():
    all_analyzed_repo = []
    with open(all_TPLs, 'r') as f:
        repo_names = f.readlines()
        for repo_name in repo_names:
            repo_name = repo_name.strip()
            if repo_name != '':
                all_analyzed_repo.append(repo_name)
    return all_analyzed_repo

def get_npm_mapping():
    with open('./npm_mapping.json', 'r') as f:
        npm_mapping = json.load(f)
    return npm_mapping

def get_file_contract_mapping():
    with open(file_contract_info_path, 'r') as f:
        file_contract_info = json.load(f)
    return file_contract_info

npm_mapping = get_npm_mapping()
all_TPLs = get_lib_repos()
file_contract = get_file_contract_mapping()

def check_is_known_tpl(depname):
    if '@@' in depname:
        return depname
    if depname in npm_mapping:
        return npm_mapping[depname].replace('/', '@@')
    if depname in all_TPLs:
        return depname.replace('/', '@@')
    return None


def build_npm_mapping():
    lib_repos = get_lib_repos()
    npm_mapping = {}
    for lib_repo in lib_repos:
        uni_name = lib_repo.replace('/', '@@')
        lib_path = os.path.join(config.CLONE_PATH, uni_name)
        for root, dirs, files in os.walk(lib_path):
            for file in files:
                if file == 'package.json':
                    with open(os.path.join(root, file), 'r') as f:
                        package = json.load(f)
                        if 'name' in package:
                            npm_mapping[package['name']] = lib_repo
    with open('downstream_analyzer/npm_mapping.json', 'w') as f:
        json.dump(npm_mapping, f)
    return npm_mapping


class ResultInfo():

    def __init__(self, project):
        self.project = project
        self.basic_info = None
        self.deps = None
        self.tinydeps = None
        self.unknown_deps = None

    def update_result_info(self):
        basic_info_path = os.path.join(config.RESULT_PATH, self.project, 'basic_info.json')
        dep_info_path = os.path.join(config.RESULT_PATH, self.project, 'dependency.json')
        unknown_import_path = os.path.join(config.RESULT_PATH, self.project, 'unknown_deps.json')
        with open(basic_info_path, 'r') as f:
            self.basic_info = json.load(f)
        with open(dep_info_path, 'r') as f:
            deps = json.load(f)
            deprefine = DepRefiner(deps)
            self.deps = deprefine.refine_deps()
            self.tinydeps = deprefine.generate_tidy_dep_results()
            self.basic_info['depnum'] = len(self.tinydeps)
            self.basic_info['contractnum'] = sum([dep['contractnum'] for dep in self.tinydeps])
        with open(unknown_import_path, 'r') as f:
            unknown_deps = json.load(f)
            self.unknown_deps = unknown_deps

    def read_result_info(self):
        result_path = os.path.join(config.RESULT_PATH, self.project, 'results.json')
        with open(result_path, 'r') as f:
            results = json.load(f)
            self.basic_info = results['basic_info']
            self.deps = results['deps']
            self.unknown_deps = results['unknown_deps']

    def write_down_combine_results(self):
        result_path = os.path.join(config.RESULT_PATH, self.project, 'results.json')
        with open(result_path, 'w') as f:
            json.dump({'basic_info': self.basic_info, 'tiny':self.tinydeps, 'deps': self.deps, 'unknown_deps': self.unknown_deps}, f, indent=4)

class DepRefiner():
    """
    * refine the * in contracts
    """
    def __init__(self, deps: dict):
        self.deps = deps
    
    def refine_deps(self):
        for dep in self.deps:
            dep_type = dep['type']
            contractdeps = dep['contractdeps']
            depname = dep['depname']
            if dep_type == 'download':
                depname = depname.replace('/', '@@')
            if dep_type == 'UKN:npm':
                depname = self.get_the_npm_pkg_name(depname)
                dep['depname'] = depname
            dep['refinedname'] = check_is_known_tpl(depname)
            all_contracts = []
            for condep in contractdeps:
                contracts = condep['contracts']
                if '*' in contracts or len(contracts) == 0:
                    get_contracts = self.get_target_contract(depname, condep)
                    condep['contracts'] = get_contracts
                    all_contracts.extend(get_contracts)
                else:
                    unique_contracts = set()
                    for contract in contracts:
                        contract = contract.split('-')[0]
                        unique_contracts.add(contract)
                    all_contracts.extend(list(unique_contracts))
            dep['all_contracts'] = list(set(all_contracts))
        return self.deps
    
    def get_the_npm_pkg_name(self, depname):
        RE_VER = r'@[\d.]+'
        ver = re.search(RE_VER, depname)
        if ver is not None:
            depname = depname.replace(ver.group(), '')
        return depname
    
    def generate_tidy_dep_results(self):
        tidy_deps = {}
        for dep in self.deps:
            depname = dep['depname'].lower()
            deptype = dep['type']
            uni_name = depname + '_' + deptype
            if uni_name not in tidy_deps:
                tidy_deps[uni_name] = {}
                tidy_deps[uni_name]['depname'] = depname
                tidy_deps[uni_name]['type'] = deptype
                tidy_deps[uni_name]['uniname'] = uni_name
                tidy_deps[uni_name]['source_path'] = dep['path']
                tidy_deps[uni_name]['refinedname'] = dep['refinedname']
                tidy_deps[uni_name]['contract'] = set()
                tidy_deps[uni_name]['version'] = []
                tidy_deps[uni_name]['contractnum'] = 0
            # versions
            curver = dep['version']
            tidy_deps[uni_name]['version'].append(curver)
            extra_version = dep['extra_info']
            if extra_version != "":
                extra_versions = extra_version.split(',')
                tidy_deps[uni_name]['version'].extend(extra_versions)
            # contracts
            tidy_deps[uni_name]['contract'].update(dep['all_contracts'])
            tidy_deps[uni_name]['contractnum'] += len(dep['all_contracts'])  
        # remove duplicates
        for key in tidy_deps:
            versions = tidy_deps[key]['version']
            if len(versions) > 1:
                tidy_deps[key]['version'] = list(set(versions))
            tidy_deps[key]['contract'] = list(tidy_deps[key]['contract'])
        return [tidy_deps[key] for key in tidy_deps]

    def get_target_contract(self, depname, condep):
        valid_contracts = []
        uniname = check_is_known_tpl(depname)
        source_path = condep['source_path']
        if uniname is not None:
            if uniname in file_contract:
                names = source_path.split('/')
                basename = '/'.join(names[-2:]) if len(names) > 1 else names[0]
                if basename in file_contract[uniname]:
                    for contract in file_contract[uniname][basename]:
                        valid_contracts.append(contract)
                    if len(valid_contracts) > 0:
                        return valid_contracts
        inferrd_contract = os.path.basename(source_path)
        inferrd_contract = inferrd_contract.split('.')[0]
        valid_contracts.append(inferrd_contract)
        return valid_contracts
    
