# Purpose: Collect OSS data from github repositories
# repo_src: store all the source code of the repositories
# version: store the version wise data of all repositories, each version has a folder, e.g. openzeppelin/contracts@3.0.0

import os
import sys
sys.path.append('.')

import pandas as pd
from pathlib import Path
from git import Repo
import json
import subprocess
from parser.parse import SolParser
from utils.normalize import *
from utils import compute_content_hash
import config
from utils.logger import logger

all_repo_names = config.ALL_REPOS
clone_path = config.CLONE_PATH

def get_todo_repos():
    all_analyzed_repo = []
    with open(all_repo_names, 'r') as f:
        repo_names = f.readlines()
        for repo_name in repo_names:
            repo_name = repo_name.strip()
            if repo_name != '':
                all_analyzed_repo.append(repo_name)
    return all_analyzed_repo

class FileInfo:
    """
    just contains file info not use the hash indexing
    """
    def __init__(self, contracts, pragma:str, version:str, path:str):
        self.contracts = contracts
        self.pragma = pragma
        self.version = version
        self.path = path

    def to_dict(self):
        return {
            'contracts': self.contracts,
            'pragma': self.pragma,
            'version': self.version,
            'path': self.path
        }


class MetadataInfo:
    """
    used for metadata level matching
    """
    def __init__(self, oss_name:str, version:str, path:str):
        self.oss_name = oss_name
        self.version = version
        self.path = path

    def to_dict(self):
        return {
            'oss': self.oss_name,
            'version': self.version,
            'path': self.path
        }


class ContractInfo:
    """
    used for contract level matching
    """
    def __init__(self, name:str, type:str, linecnt:int, version:str, path:str, functions):
        self.name = name
        self.type = type
        self.linecnt = linecnt
        self.version = version
        self.path = path
        self.functions = functions

    def to_dict(self):
        return {
            'name': self.name,
            'type': self.type,
            'linecnt': self.linecnt,
            'version': self.version,
            'path': self.path,
            'functions': self.functions
        }
    
    def to_less_info_dict(self):
        return {
            'name': self.name,
            'type': self.type,
            'linecnt': self.linecnt,
            'version': self.version,
            'path': self.path
        }


class FunctionInfo:
    """
    used for function level matching
    """
    def __init__(self, name:str, contract:str, ctype:str, imp, linecnt:int, version:str, path:str):
        self.name = name
        self.contract = contract
        self.ctype = ctype
        self.implement = imp
        self.linecnt = linecnt
        self.version = version
        self.path = path

    def to_dict(self):
        return {
            'func_name': self.name,
            'contract_name': self.contract,
            'contract_type': self.ctype,
            'implement': self.implement,
            'linecnt': self.linecnt,
            'version': self.version,
            'path': self.path
        } 


class CodeCollector:

    def __init__(self, repo_name, repopath, version) -> None:
        # config
        self.candidate_files = ".sol"
        self.possible_check_metadata = ['package.json']
        self.replaced_words = [] # not used currently
        self.repo_name = repo_name
        self.repo_path = repopath
        self.version = version

        # results
        self.file_results = {}
        self.file_results[self.version] = {}
        self.metadata_results = {}
        self.code_results = {}
        self.valuable_funcions = set()
    
    def update_version(self, version):
        self.version = version
        if version not in self.file_results:
            self.file_results[version] = {}

    def hash_index_from_path(self):
        for root, dirs, files in os.walk(self.repo_path):
            for file in files:
                # handle metadata
                self.handle_metadata(root, file)
                # handle code
                if file.endswith(self.candidate_files):
                    file_path = os.path.join(root, file)
                    # build relative path
                    store_path = file_path.replace(f'{str(self.repo_path)}/', '')
                    # record cur version file info
                    parser = self.generate_contract_parser(file_path)
                    self.handle_current_file(parser, store_path)

    def generate_contract_parser(self, file_path):
        with open(file_path, 'r') as f:
            content = f.read()
            parser = SolParser()
            parser.parse_code_as_string(content)
        return parser

    def handle_metadata(self, root, filename):
        if filename in self.possible_check_metadata:
            file_path = os.path.join(root, filename)
            with open(file_path, 'r') as f:
                data_hash = compute_content_hash(f.read())
                metadata = MetadataInfo(self.repo_name, self.version, file_path)
                self.metadata_results[data_hash] = metadata.to_dict()

    def handle_current_file(self, parser:SolParser, store_path):
        pragma = parser.get_pragma()
        # handle contracts and return all contract names        
        contracts = self.handle_contracts(parser, store_path)

        file_info = FileInfo(contracts, pragma, self.version, store_path)
        self.file_results[self.version][store_path] = file_info.to_dict()
        return contracts

    def handle_contracts(self, parser:SolParser, store_path):
        contract_captures = parser.get_all_contract_captures()
        contracts = []
        for capture in contract_captures:
            cname, ctype, ccode, linecnt = parser.get_contract_info_from_capture(capture) 
            contracts.append(cname)
            ccode = nomarlize_code(ccode)
            hashcode = compute_content_hash(ccode)
            # handle function
            functions_info = parser.get_all_function_names_from_capture(capture)
            save_functions = self.handle_functions_in_contract(functions_info, cname, ctype, store_path)
            # save contract
            contract_info = ContractInfo(cname, ctype, linecnt, self.version, store_path, save_functions)
            if self.code_results.get(hashcode) is None:
                self.code_results[hashcode] = []
            self.code_results[hashcode].append(contract_info)  
            # contract level
            # todo: could be optimized by reducing info
            self.valuable_funcions.add(hashcode)  
        return contracts

    def get_contract_hash_from_file(self, file_path):
        contract_hashs = []
        with open(file_path, 'r') as f:
            content = f.read()
            parser = SolParser()
            parser.parse_code_as_string(content)
        
        contract_captures = parser.get_all_contract_captures()
        contracts = []
        for capture in contract_captures:
            cname, ctype, ccode, linecnt = parser.get_contract_info_from_capture(capture) 
            contracts.append(cname)
            ccode = nomarlize_code(ccode)
            hashcode = compute_content_hash(ccode)
            contract_hashs.append(hashcode)
        return contract_hashs

    def handle_functions_in_contract(self, functions_info, cname, ctype, file_path):
        save_functions = {}
        for fname, fcode, implemented, linecnt in functions_info:
            fcode = nomarlize_code(fcode)
            funchash = compute_content_hash(fcode)              
            funcinfo = FunctionInfo(fname, cname, ctype, implemented, linecnt, self.version, file_path)
            save_functions[funchash] = funcinfo.to_dict()
            # add function level
            if implemented:
                if self.check_explicit_rw(fcode):
                    self.valuable_funcions.add(funchash)
            else:
                self.valuable_funcions.add(funchash)
        return save_functions
    
    def check_explicit_rw(self, fcode):
        if '=' in fcode:
            return True
        return False

            
class TPLCollector:
    # clone_path = repo_src
    def __init__(self, full_repo_name:str, clone_base_path:str=clone_path, output=False) -> None:
        # results
        # format {func_hash: [function_info, ...]}
        print(f"Initializing {full_repo_name}")
        self.project_results = {}
        self.metadata_results = {}
        self.code_results = {}
        self.version_results = {}
        self.output = output
        # repo info and params
        self.candidate_files = ".sol"
        self.version = 'main'
        self.clone_path = clone_base_path
        self.full_name = full_repo_name
        tmp_repo_name = full_repo_name.split('/')
        self.owner, self.repo_name = tmp_repo_name[0], tmp_repo_name[1]
        self.renamed_repo = f'{self.owner}@@{self.repo_name}'
        self.repo_path = Path(clone_base_path) / self.renamed_repo

        # data save path
        self.code_collector = CodeCollector(self.full_name, self.repo_path, self.version)
        self.clone_path = clone_base_path
        self.result_path = config.OSS_RES_PATH / self.renamed_repo

        # check if the repo is already cloned
        init = self.check_and_download_repo()
        if not init:
            print(f"Error initializing {self.repo_name}")
        
        # check result path 
        if not self.result_path.exists() and self.output:
            os.makedirs(self.result_path)

    def check_and_download_repo(self):
        # github url
        repo_url = "git@github.com:{}.git"
        try:
            if not self.repo_path.exists():
                print(f"Cloning {self.full_name}")
                logger.info(f"Cloning {self.full_name}")
                cmd = f"git clone {repo_url.format(self.full_name)} {self.repo_path}"
                logger.info('executing:', cmd)
                os.system(cmd)
            else:
                print(f"Repo {self.repo_name} already exists")
        except:
            print(f"Error cloning {self.repo_name}")
            return False
        return True
    
    def check_already_analyzed(self):
        # check if the repo has already been analyzed
        if (self.result_path / 'code_info.json').exists():
            return True
    
    def analyze_repo(self):
        # check if the repo has already been analyzed
        if self.check_already_analyzed():
            print(f"Repo {self.repo_name} already analyzed")
            return True
        
        repo = Repo(self.repo_path)
        # analyze all tag commits
        tags = repo.tags

        if len(tags) > 0:
            # handle tags
            self.record_all_repo_tags(tags)
            # change to the analysis folder
            for tag in tags:
                self.version = tag.name
                success, reason = self.checkout_current_tag()
                if not success:
                    print(f"do not checking out tag {self.version}, since {reason}")
                    continue
                self.code_hash_index()
                logger.debug('Finished analyzing tag: ' + self.version)
        else:
            # anyway we will use current version if no tags
            self.version = 'main'
            date_time = repo.head.commit.authored_datetime.strftime("%Y-%m-%d %H:%M:%S")
            self.version_results[self.version] = {'commit': 'main', 'date': date_time}
            self.code_hash_index()
            logger.debug('Finished analyzing tag: ' + self.version)

        # write down results
        self.load_collector_results()
        self.write_down_results()
        return True

    def code_hash_index(self):
        self.code_collector.update_version(self.version)
        self.code_collector.hash_index_from_path()

    def load_collector_results(self):
        self.file_results = self.code_collector.file_results
        self.metadata_results = self.code_collector.metadata_results
        self.code_results = self.code_collector.code_results

    def record_all_repo_tags(self, tags):
        for tag in tags:
            commit = tag.commit
            date = commit.authored_datetime.strftime("%Y-%m-%d %H:%M:%S")
            self.version_results[tag.name] = {'commit': str(commit), 'date': date}
        
    def checkout_current_tag(self):
        # change to the commit version
        if self.version != 'main':
            if '-rc' in self.version:
                return False, 'release candidate'
            tag_check_cmd = "git checkout " + self.version
            try:
                os.chdir(self.repo_path)
                subprocess.check_output(tag_check_cmd, stderr = subprocess.STDOUT, shell = True)
                print(f"Checking out tag {self.version}")
            except subprocess.CalledProcessError as e:
                print(f"Error checking out tag {self.version}")
                return False, 'error'
        return True, 'success'

    def write_down_results(self):
        # write_down_results
        # version
        with open(self.result_path / 'version.json', 'w+') as f:
            f.write(json.dumps(self.version_results, indent=4))
        # metadata
        with open(self.result_path / 'metadata_info.json', 'w+') as f:
            f.write(json.dumps(self.metadata_results, indent=4))
        # file
        with open(self.result_path / 'file_info.json', 'w+') as f:
            f.write(json.dumps(self.file_results, indent=4))
        # code most important
        with open(self.result_path / 'code_info.json', 'w+') as f:
            f.write(json.dumps(self.code_results, indent=4, default = lambda x: x.to_dict()))
    
def run():
    repos = get_todo_repos()
    logger.info(f"Analyzing {len(repos)} repositories")
    for repo in repos:
        collector = TPLCollector(repo, output=True)
        collector.analyze_repo()

def stat_tpl_results():
    repos = get_todo_repos()
    ### stat
    repos_nums = len(repos)
    repos_versions = 0
    for repo in repos:
        # get all versions
        repo = repo.replace('/', '@@')
        repo_path = config.OSS_RES_PATH / repo
        version_file = repo_path / 'version.json'
        if version_file.exists():
            with open(version_file, 'r') as f:
                versions = json.load(f)
                for version in versions:
                    if '-rc' not in version:
                        repos_versions += 1
    print(f"Total repos: {repos_nums}")
    print(f"Total versions: {repos_versions}")

if __name__ == '__main__':
    run()
    stat_tpl_results()