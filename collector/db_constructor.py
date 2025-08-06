import sys
sys.path.append('.')

import config
import os
import json
from utils import *
from collector.tpl_collector import get_todo_repos
# data path
file_result_name = 'file_results.json'
function_result_name = 'func_results.json'

class DBConstructor():

    def __init__(self, mode = 'lite') -> None:
        # config info
        self.mode = mode
        self.result_folder = config.OSS_RES_PATH
        self.db_path = config.TPL_DATABASE
        # repo result file
        self.repo_version = config.REPO_VERSION
        self.repo_code = config.REPO_CODE
        self.repo_metadata = config.REPO_METADATA
        # tmp data
        self.project = None
        # res data
        # do not consist of file info since can just search
        self.metadata = {}
        self.file_info = {}
        self.version_info = {}
        self.hash_to_info = {}

    def construct(self):
        tpl_repos = get_todo_repos()
        print(f'{len(tpl_repos)} repos to construct')
        self.combine_and_write_lib_file_info()
        for project in tpl_repos:
            project = project.replace('/', '@@')
            self.project = project
            print(f'Constructing {project}')
            oss_path = os.path.join(self.result_folder, project)
            # self.rebuild_version_to_idx(oss_path)
            self.combine_metadata_info(oss_path)
            self.combine_version_info(oss_path)
            self.combine_hash_info(oss_path)
            
    def combine_metadata_info(self, oss_path):
        metadata_file = os.path.join(oss_path, self.repo_metadata)
        metadata = load_json_file(metadata_file)
        for key, value in metadata.items():
            if key not in self.metadata:
                self.metadata[key] = []
            self.metadata[key].append({
                'oss': value['oss'],
                'version': value['version'],
                'path': value['path']
            })

    def combine_version_info(self, oss_path):
        version_info_file = os.path.join(oss_path, self.repo_version)
        version_info = load_json_file(version_info_file)
        self.version_info[self.project] = version_info

    @staticmethod
    def check_vendor_name_in_path(ipath: str):
        # according to your situation, you can add more vendor folder names
        vendors = ['node_modules/', 'vendor/', 'lib/', 'external/', 'thirdparty/', 'deps/', '.deps/', 'dependencies/']
        for vendor in vendors:
            if (ipath.startswith(vendor)) or (('/'+ vendor) in ipath):
                return True
        return False
    
    def combine_hash_info(self, oss_path):
        code_info_file = os.path.join(oss_path, self.repo_code)
        code_info = load_json_file(code_info_file)
        for con_hash, items in code_info.items():
            # contract
            # hash -> [tpl_con1, ...]
            if con_hash not in self.hash_to_info:
                self.hash_to_info[con_hash] = []
            for item in items:
                ipath = item['path']
                # skip test contract
                # 
                if ipath.startswith('test/') or ipath.startswith('tests/') or '/test/' in ipath or '/tests/' in ipath:
                    continue
                # skip vendor contract
                if self.check_vendor_name_in_path(ipath):
                    continue
                functions = item['functions']
                function_nums = len(functions)
                self.hash_to_info[con_hash].append({
                    'tpl': self.project,
                    'type': 'contract',
                    'contract': item['name'],
                    'con_type': item['type'],
                    'function_nums': function_nums,
                    'version': item['version'],
                    'path': item['path'],
                })
                # handle function
                for func_hash, func in functions.items():
                    if func_hash not in self.hash_to_info:
                        self.hash_to_info[func_hash] = []
                    self.hash_to_info[func_hash].append({
                        'tpl': self.project,
                        'type': 'function',
                        'contract': func['contract_name'],
                        'function': func['func_name'],
                        'version': func['version'],
                        'implement': func['implement'],
                        'path': func['path'],
                    })
    
    def combine_and_write_lib_file_info(self):
        all_TPLs = get_todo_repos()
        for lib_repo in all_TPLs:
            uni_name = lib_repo.replace('/', '@@')
            self.file_info[uni_name] = {}
            file_res_path = os.path.join(config.OSS_RES_PATH, uni_name, 'file_info.json')
            with open(file_res_path, 'r') as f:
                file_contract_info = json.load(f)
                for _, file_info in file_contract_info.items():
                    for name, info in file_info.items():
                        names = name.split('/')
                        basename = '/'.join(names[-2:]) if len(names) > 1 else names[0]
                        if basename not in self.file_info[uni_name]:
                            self.file_info[uni_name][basename] = []
                        for con_name in info['contracts']:
                            if con_name not in self.file_info[uni_name][basename]:
                                self.file_info[uni_name][basename].append(con_name)
        
        with open(os.path.join(self.db_path, 'file_info.json'), 'w') as f:
            json.dump(self.file_info, f, indent=4)

    def combine_oss_version(self, oss, ver):
        return f'{oss}_{ver}'

    def save(self):
        # save combined dataset all
        # save metadata
        with open(os.path.join(self.db_path, config.DB_METADATA), 'w') as f:
            json.dump(self.metadata, f, indent=4)
        # save version info
        with open(os.path.join(self.db_path, config.DB_VERSION), 'w') as f:
            json.dump(self.version_info, f, indent=4)
        # save hashed index
        with open(os.path.join(self.db_path, config.DB_INDEX), 'w') as f:
            json.dump(self.hash_to_info, f)

if __name__ == '__main__':
    db = DBConstructor()
    db.construct()
    db.save()
    logger.info('DB Constructed')