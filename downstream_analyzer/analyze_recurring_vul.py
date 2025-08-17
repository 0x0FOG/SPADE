import sys
sys.path.append('.')
import json
import os
import config
import re
import pandas as pd
from git import Repo
from refine_deps import all_TPLs, npm_mapping, DepRefiner
from utils import logger
import traceback
from collector.tpl_collector import CodeCollector

all_analysis_repo = config.FULL_ANALYSIS

def get_full_repos():
    with open(all_analysis_repo, 'r') as f:
        data = f.readlines()
    data = [line.strip('\n') for line in data]
    data = [line.split('\t')[0] for line in data]
    return data

def get_valid_repos():
    with open('downstream_analyzer/valid_repos.txt', 'r') as f:
        data = f.readlines()
    valid_repos = [line.strip('\n') for line in data]
    print(f'valid repos: {len(valid_repos)}')
    return valid_repos

# lib info
LIB_BASE_PATH = config.CLONE_PATH # where is the lib
LIB_RES_BASE_PATH = config.OSS_RES_PATH # where is the lib result
VERSION_FILE_NAME = config.REPO_VERSION # version info of the lib

# project info
PROJECT_BASE_PATH = config.TARGET_REPO_PATH
PROJ_RES_BASE_PATH = config.RESULT_PATH
# load 1-day vul with version and contract info

vul_file = 'downstream_analyzer/CVE-dataset.csv'
projects = ['OpenZeppelin@@openzeppelin-contracts', 'OpenZeppelin@@openzeppelin-contracts-upgradeable']

def read_vuls(vul_file):
    vuls = []
    all_version = read_all_version()
    df = pd.read_csv(vul_file)
    for index, row in df.iterrows():
        vulid = row['cve_id'] if pd.notna(row['cve_id']) else row['ghsa_id']
        for lib in projects:
            project = lib.replace('/', '@@')
            verisons = sorted(all_version[project])
            vul = Vulunerability(vulid, lib, row['version_range'], row['contract'], row['patched_version'], verisons, row['functions'])
            vuls.append(vul)
    return vuls

def read_all_version() -> dict:
    all_versons = {}
    for project in projects:
        project = project.replace('/', '@@')
        version_file = os.path.join(LIB_RES_BASE_PATH, project, VERSION_FILE_NAME)
        with open(version_file, 'r') as f:
            version_info = json.load(f) 
            versions = list(version_info.keys())
            all_versons[project] = versions
    return all_versons

def read_all_code():
    all_code = {}
    for project in projects:
        project = project.replace('/', '@@')
        code_file = os.path.join(LIB_RES_BASE_PATH, project, 'code_info.json')
        with open(code_file, 'r') as f:
            code_info = json.load(f)
            for chash, item in code_info.items():
                if chash not in all_code:
                    all_code[chash] = item
    return all_code

class Version():
    def __init__(self, version_str):
        self.version_str = version_str.replace(' ', '').strip()

    def get_versions(self, all_versions):
        if '>' in self.version_str or '<' in self.version_str:
            VERSION_RE_GTE = r'(>=)(\d+\.\d+\.\d+)'
            VERSION_RE_LTE = r'(<=?)(\d+\.\d+\.\d+)'
            match1 = re.search(VERSION_RE_GTE, self.version_str)
            GTE_version = 'v' + match1.group(2)
            gte_index = all_versions.index(GTE_version)
            match2 = re.search(VERSION_RE_LTE, self.version_str)
            symbol = match2.group(1)
            LT_verison = 'v' + match2.group(2)
            lte_index = all_versions.index(LT_verison) 
            if '=' in symbol:
                lte_index += 1
            return all_versions[gte_index:lte_index]
        else:
            return ['v' + self.version_str]

class Vulunerability():
    def __init__(self, vul_id, lib, version_str='', contract_str='', patched_version='', all_versions=[], functions=''):
        self.vul_id = vul_id
        self.lib = lib
        self.version = version_str.strip()
        self.contract = contract_str
        self.functions = functions
        self.patched_version = self.get_patched_version(patched_version)
        # build lib related info
        if '/' in self.lib:
            self.unique_name = self.lib.replace('/', '@@')
        else:
            self.unique_name = self.lib

        self.all_versions = all_versions
        self.covered_versions = set()
        self.covered_contracts = set()
        self.covered_functions = set()
        self.rebuild_covered_versions()
        self.rebuild_covered_contracts()
        self.rebuild_covered_functions()

    def get_patched_version(self, patched_version):
        p_versions = []
        patched_version = patched_version.strip().replace(' ', '')
        if patched_version == '':
            return []
        patched_version = patched_version.split(',')
        for version in patched_version:
            if not version.startswith('v'):
                version = 'v' + version
            p_versions.append(version)
        return p_versions

    def rebuild_covered_versions(self):
        # get all vers
        # ions that are covered by the version string
        all_possible_versions = self.version.split(',')
        for version in all_possible_versions:
            ver = Version(version)
            all_ranged_versions = ver.get_versions(self.all_versions)
            for ranged_version in all_ranged_versions:
                self.covered_versions.add(ranged_version)
        # remove the version that is patched
        for patched_version in self.patched_version:
            if patched_version in self.covered_versions:
                self.covered_versions.remove(patched_version)

    def get_all_versions_between(self, GTE_version, LT_version):
        all_versions = []
        for project_version in self.all_versions:
            if project_version >= GTE_version and project_version < LT_version:
                all_versions.append(project_version)
        return all_versions

    def rebuild_covered_contracts(self):
        # get all contracts that are covered by the contract string
        all_possible_contracts = self.contract.split(',')
        for contract in all_possible_contracts:
            contract = contract.strip()
            self.covered_contracts.add(contract)
    
    def rebuild_covered_functions(self):
        if self.functions == '' or pd.isna(self.functions) or pd.isnull(self.functions):
            return
        all_possible_functions = self.functions.split(',')
        for function in all_possible_functions:
            function = function.strip()
            self.covered_functions.add(function)

class VulReport():

    def __init__(self, project, vul, dep, path, d_version, current_contract):
        self.vul = vul
        self.project = project
        self.dep = dep
        self.path = path
        self.contract = current_contract

    def to_result(self):
        return {
            'project': self.project,
            'vul': self.vul.vul_id,
            'vul_contract': list(self.vul.covered_contracts),
            'depname': self.dep['depname'],
            'version': self.dep['version'],
            'type': self.dep['type'],
            'path': self.path,
            'vul_version': self.vul.version,
            'contract': self.contract,
        }

class VulChecker():

    def __init__(self, vuls, repos):
        self.vuls = vuls
        self.repos = repos
        self.repo = {}
        self.version_info = {}
        self.all_code = read_all_code()

        self.current_vul_lib = ''
        self.current_project = ''
        self.current_dep = None
        self.current_contract = ''
        self.current_verison = ''
        self.has_checked_names = set()
        self.load_version_info()
        self.load_raw_repo()

    def load_version_info(self):
        with open(os.path.join(config.TPL_DATABASE, 'version_info.json'), 'r') as f:
            version_info = json.load(f)
        for repo in self.repos:
            repo_version = version_info[repo]
            for v, item in repo_version.items():
                self.version_info[item['commit']] = v

    def load_raw_repo(self):
        for repo in self.repos:
            repo_path = os.path.join(config.CLONE_PATH, repo)
            self.repo[repo] = Repo(repo_path)
            logger.debug(f'load repo {repo_path} done')

    def check_target_project(self, project):
        """_summary_

        Args:
            project (_type_): SHOULD REPLACE / TO @@
        """
        report_vuls = []
        self.has_checked_names = set()
        self.current_project = project
        dep_res_file = os.path.join(PROJ_RES_BASE_PATH, project, 'results.json')
        if not os.path.exists(dep_res_file):
            return report_vuls
        with open(dep_res_file, 'r') as f:
            dep_info = json.load(f)
        dep_info = dep_info['deps']
        for dep in dep_info:
            if dep['version'] == 'latest' or dep['version'] is None:
                continue
            dep_versions = [dep['version']]
            if dep['extra_info'] != '':
                dep_versions.extend(dep['extra_info'].split(','))
            dep_type = dep['type']
            self.current_dep = dep
            contractdeps = dep['contractdeps']
            res = self.check_dep(dep, dep_type, dep_versions, contractdeps)
            # report vuls
            for res_vul, path, con in res:
                vul_report = VulReport(project, res_vul, dep, path, self.current_verison, con)
                report_vuls.append(vul_report.to_result())
        return report_vuls    

    def check_dep(self, dep, dep_type, dep_versions, contract_deps):
        depname = dep['depname'].lower()
        depname = depname.replace('/', '@@')
        refine_name = dep['refinedname']
        refine_name = refine_name.lower() if refine_name is not None else None
        detected_vuls = []
        for condep in contract_deps:
            file_path = condep['file_path']
            for vul in self.vuls:
                if self.check_name(depname, vul) or self.check_name(refine_name, vul):
                    res, con = self.check_contract(condep['contracts'], vul)
                    if res:
                        self.current_contract = con
                        if self.check_version(dep_versions, dep_type, vul):
                            detected_vuls.append((vul, file_path, con))
        return detected_vuls
    
    def check_name(self, dep_name, vul):
        if dep_name is None:
            return False
        try:
            if dep_name.lower() == vul.lib.lower():
                self.current_vul_lib = vul.lib
                return True
        except:
            print(f'error: {dep_name} {vul.lib}')
        return False

    def check_contract(self, contracts, vul):
        for contract in contracts:
            if contract in vul.covered_contracts:
                return True, contract
            if '-' in contract:
                con, function = contract.split('-', 1)
                if con in vul.covered_contracts:
                    if len(vul.covered_functions) == 0:
                        return True, contract
                    if function in vul.covered_functions:
                        return True, contract
                    if 'all' in vul.covered_functions:
                        return False, None
        return False, None

    def check_version(self, versions, dep_type, vul):
        res = False
        if dep_type == 'gitsubmod':
            res = self.special_handle_for_git(versions[0], vul)
        if res == True:
            return True
        # special check for download
        if dep_type == 'download':
            res = self.special_check_for_download(versions)
            if res == False:
                return False
        for version in versions:
            version = version.strip()
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.patched_version:
                return False
        # check in vul versions
        for version in versions:
            self.current_verison = version
            version = version.strip()
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.covered_versions:
                return True
        return False

    def is_commit_vulnerable(self, repo, commit_hash, vul_versions, patched_versions):
        vul_commits = [repo.commit(version) for version in vul_versions]
        patched_commits = [repo.commit(version) for version in patched_versions]
        target_commit = repo.commit(commit_hash)
        
        for vul_commit in vul_commits:
            for patched_commit in patched_commits:
                common_ancestors = repo.merge_base(vul_commit, patched_commit)
                if len(common_ancestors) == 0:
                    continue
                common_ancestor = common_ancestors[0]
                # vul before patched and share same ancestor
                if common_ancestor == vul_commit:
                    # check if the target commit is between vul and patched
                    if repo.is_ancestor(vul_commit, target_commit) and not repo.is_ancestor(patched_commit, target_commit):
                        return True
        return False
    
    def special_check_for_download(self, versions):
        contract = self.current_contract
        if contract in self.has_checked_names:
            return True
        dep_rel_path = self.current_dep['path']
        cur_version = self.current_dep['version']
        full_path = os.path.join(PROJECT_BASE_PATH, self.current_project, dep_rel_path)
        target_file_name = f'{self.current_contract}.sol'
        for root, dirs, files in os.walk(full_path):
            for file in files:
                if file == target_file_name:
                    has_all_map = True
                    code_parser = CodeCollector('', '', '')
                    hashes = code_parser.get_contract_hash_from_file(os.path.join(root, file))
                    for hash in hashes:
                        if hash in self.all_code:
                            related_contracts = self.all_code[hash]
                            possible_versions = []
                            for item in related_contracts:
                                possible_versions.append(item['version'])
                            if cur_version in possible_versions:
                                self.has_checked_names.add(contract)
                            else:
                                has_all_map = False
                                break
                        else:
                            has_all_map = False
                            break
                    if has_all_map:
                        return True
        # print(f'not found {self.current_project} {contract} {versions[0]}')
        return False
   
    def special_handle_for_git(self, version, vul):
        self.current_verison = version
        stable_versions = []
        if version in self.version_info:
            self.current_verison = self.version_info[version]
            stable_versions.append(self.version_info[version])
        # not a tag version 
        if len(stable_versions) == 0:
            hexsha = version
            if self.is_commit_vulnerable(self.repo[vul.lib], hexsha, vul.covered_versions, vul.patched_version):
                return True 
        else:
            # tag version
            version = stable_versions[0]
            version = version.replace(' ', '')
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.covered_versions:
                return True
        return False
    

class WeakerVulChecker():

    def __init__(self, vuls, repos):
        self.vuls = vuls
        self.repos = repos
        self.repo = {}
        self.version_info = {}
        self.all_code = read_all_code()

        self.current_vul_lib = ''
        self.current_project = ''
        self.current_dep = None
        self.current_contract = ''
        self.current_verison = ''
        self.has_checked_names = set()
        self.load_version_info()
        self.load_raw_repo()

    def load_version_info(self):
        with open(os.path.join(config.TPL_DATABASE, 'version_info.json'), 'r') as f:
            version_info = json.load(f)
        for repo in self.repos:
            repo_version = version_info[repo]
            for v, item in repo_version.items():
                self.version_info[item['commit']] = v

    def load_raw_repo(self):
        for repo in self.repos:
            repo_path = os.path.join(config.CLONE_PATH, repo)
            self.repo[repo] = Repo(repo_path)
            logger.debug(f'load repo {repo_path} done')

    def check_target_project(self, project):
        """_summary_

        Args:
            project (_type_): SHOULD REPLACE / TO @@
        """
        report_vuls = []
        self.has_checked_names = set()
        self.current_project = project
        dep_res_file = os.path.join(PROJ_RES_BASE_PATH, project, 'results.json')
        if not os.path.exists(dep_res_file):
            return report_vuls
        with open(dep_res_file, 'r') as f:
            dep_info = json.load(f)
        dep_info = dep_info['deps']
        for dep in dep_info:
            if dep['version'] == 'latest' or dep['version'] is None:
                continue
            dep_versions = [dep['version']]
            if dep['extra_info'] != '':
                dep_versions.extend(dep['extra_info'].split(','))
            dep_type = dep['type']
            self.current_dep = dep
            contractdeps = dep['contractdeps']
            res = self.check_dep(dep, dep_type, dep_versions, contractdeps)
            # report vuls
            for res_vul, path, con in res:
                vul_report = VulReport(project, res_vul, dep, path, self.current_verison, con)
                report_vuls.append(vul_report.to_result())
        return report_vuls    

    def check_dep(self, dep, dep_type, dep_versions, contract_deps):
        depname = dep['depname'].lower()
        depname = depname.replace('/', '@@')
        refine_name = dep['refinedname']
        refine_name = refine_name.lower() if refine_name is not None else None
        detected_vuls = []
        for vul in self.vuls:
            if self.check_name(depname, vul) or self.check_name(refine_name, vul):
                if self.check_version(dep_versions, dep_type, vul):
                    detected_vuls.append((vul, "no_path", []))
        return detected_vuls
    
    def check_name(self, dep_name, vul):
        if dep_name is None:
            return False
        try:
            if dep_name.lower() == vul.lib.lower():
                self.current_vul_lib = vul.lib
                return True
        except:
            print(f'error: {dep_name} {vul.lib}')
        return False

    def check_contract(self, contracts, vul):
        for contract in contracts:
            if contract in vul.covered_contracts:
                return True, contract
            if '-' in contract:
                con, function = contract.split('-', 1)
                if con in vul.covered_contracts:
                    if len(vul.covered_functions) == 0:
                        return True, contract
                    if function in vul.covered_functions:
                        return True, contract
                    if 'all' in vul.covered_functions:
                        return False, None
        return False, None

    def check_version(self, versions, dep_type, vul):
        res = False
        if dep_type == 'gitsubmod':
            try:
                res = self.special_handle_for_git(versions[0], vul)
            except:
                return False
        if res == True:
            return True
        # special check for download
        if dep_type == 'download':
            for con in vul.covered_contracts:
                self.current_contract = con
                res = self.special_check_for_download(versions)
                if res == True:
                    break
            if res == False:
                return False
        # check not patched
        for version in versions:
            version = version.strip()
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.patched_version:
                return False
        # check in vul versions
        for version in versions:
            self.current_verison = version
            version = version.strip()
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.covered_versions:
                return True
        return False

    def is_commit_vulnerable(self, repo, commit_hash, vul_versions, patched_versions):
        vul_commits = [repo.commit(version) for version in vul_versions]
        patched_commits = [repo.commit(version) for version in patched_versions]
        target_commit = repo.commit(commit_hash)
        
        for vul_commit in vul_commits:
            for patched_commit in patched_commits:
                common_ancestors = repo.merge_base(vul_commit, patched_commit)
                if len(common_ancestors) == 0:
                    continue
                common_ancestor = common_ancestors[0]
                # vul before patched and share same ancestor
                if common_ancestor == vul_commit:
                    # check if the target commit is between vul and patched
                    if repo.is_ancestor(vul_commit, target_commit) and not repo.is_ancestor(patched_commit, target_commit):
                        return True
        return False
    
    def special_check_for_download(self, versions):
        contract = self.current_contract
        if contract in self.has_checked_names:
            return True
        dep_rel_path = self.current_dep['path']
        cur_version = self.current_dep['version']
        full_path = os.path.join(PROJECT_BASE_PATH, self.current_project, dep_rel_path)
        target_file_name = f'{self.current_contract}.sol'
        for root, dirs, files in os.walk(full_path):
            for file in files:
                if file == target_file_name:
                    has_all_map = True
                    code_parser = CodeCollector('', '', '')
                    hashes = code_parser.get_contract_hash_from_file(os.path.join(root, file))
                    for hash in hashes:
                        if hash in self.all_code:
                            related_contracts = self.all_code[hash]
                            possible_versions = []
                            for item in related_contracts:
                                possible_versions.append(item['version'])
                            if cur_version in possible_versions:
                                self.has_checked_names.add(contract)
                            else:
                                has_all_map = False
                                break
                        else:
                            has_all_map = False
                            break
                    if has_all_map:
                        return True
        # print(f'not found {self.current_project} {contract} {versions[0]}')
        return False
   
    def special_handle_for_git(self, version, vul):
        self.current_verison = version
        stable_versions = []
        if version in self.version_info:
            self.current_verison = self.version_info[version]
            stable_versions.append(self.version_info[version])
        # not a tag version 
        if len(stable_versions) == 0:
            hexsha = version
            if self.is_commit_vulnerable(self.repo[vul.lib], hexsha, vul.covered_versions, vul.patched_version):
                return True 
        else:
            # tag version
            version = stable_versions[0]
            version = version.replace(' ', '')
            if not version.startswith('v'):
                version = 'v' + version
            if version in vul.covered_versions:
                return True
        return False

if __name__ == '__main__':
    vul_cnt = 0
    error_cnt = 0
    detected_res = {}
    vuls = read_vuls(vul_file)

    print(f'vul cnt: {len(vuls)}')
    for vul in vuls:
        print(f'{vul.vul_id}\n{vul.lib}\n{vul.version}\n{vul.patched_version}\n{vul.covered_contracts}\n{vul.covered_functions}')

    full_repos = get_valid_repos()
    # SEE THIS:  normal check or weaker check
    # !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
    output_file = 'downstream_analyzer/res/vul_detected_res.json'
    checker = VulChecker(vuls, projects)
    # output_file = 'downstream_analyzer/res/weak_detected_res.json'
    # checker = WeakerVulChecker(vuls, projects)
    for project in full_repos:
        uni_name = project.replace('/', '@@')
        try:
            vul = checker.check_target_project(uni_name)
            if len(vul) > 0:
                vul_cnt += 1
                # print(f'{project} has vuls: {vul}')
                detected_res[project] = vul
        except:
            error_cnt += 1
            error_info = traceback.print_exc()
            detected_res[project] = [error_info]
            break

    with open(output_file, 'w') as f:
        json.dump(detected_res, f, indent=4)

    print(f'vul cnt: {vul_cnt}')
    print(f'error cnt: {error_cnt}')