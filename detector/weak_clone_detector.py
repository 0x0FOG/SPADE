import os
import sys
sys.path.append('.')

import config
from detector.dependency import Dependency, ContractDep
from utils import *

SPLITTER = '__'

class OSSDB():

    def __init__(self, db_path = config.TPL_DATABASE) -> None:
        self.hash_code_index_path = os.path.join(db_path, config.DB_INDEX)
        self.oss_version_path = os.path.join(db_path, config.DB_VERSION)
        self.file_contract_path = os.path.join(db_path, config.DB_FILE_INFO)
        # Load the clone database
        self.oss_code_index = load_json_file(self.hash_code_index_path)
        self.oss_version = load_json_file(self.oss_version_path)
        self.file_contract_info = load_json_file(self.file_contract_path)
        print(f'hash index: {len(self.oss_code_index)}')
        print('LOAD TPL METADATA DB SUCCESS')


class METADATADB():

    def __init__(self, db_path = config.TPL_DATABASE) -> None:
        self.metadata_path = os.path.join(db_path, config.DB_METADATA)
        self.metadata = load_json_file(self.metadata_path)
        self.possible_check_metadata = ['package.json']
        print('LOAD TPL OSS DB SUCCESS')

    def check_download_metadata(self, repo_path, root, filename):
        if filename not in self.possible_check_metadata:
            return [], None
        all_deps = []
        new_remappings = {}
        file_path = os.path.join(root, filename)
        with open(file_path, 'r') as f:
            data_hash = compute_content_hash(f.read())
        if data_hash in self.metadata:
            deps = self.metadata[data_hash]
            for dep in deps:
                oss_name = dep['oss']
                version = dep['version']
                new_dep = Dependency(oss_name, version, 'download')
                store_path = root.replace(f'{str(repo_path)}/', '')
                new_dep.add_path(store_path)
                all_deps.append(new_dep)
                new_remappings[oss_name] = store_path
        # remove duplicate
        additional_info = []
        if len(all_deps) > 1:
            oss_names = set()
            for dep in all_deps:
                depname = dep.depname
                if depname in oss_names:
                    all_deps.remove(dep)
                    additional_info.append(dep.version)
                oss_names.add(depname)
        for dep in all_deps:
            dep.add_extra_info(','.join(additional_info))
        # return all deps
        return all_deps, new_remappings


class CloneDetector():
    """
    clone check for SCA
    Can act as a standalone tool
    """
    def __init__(self, target_project, clone_db:OSSDB) -> None:
        self.db_path = config.TPL_DATABASE
        self.tpl_db = clone_db.oss_code_index
        self.version_info = clone_db.oss_version
        self.file_contract_info = clone_db.file_contract_info
        # target
        self.target_project = target_project
        self.target_code = None
        self.valuable_hash = None

        # immediate results
        self.flattend_target_code = {} # taget code hash -> [tpl, tpl, ...]
        self.hash_to_funccount = {}  # hash -> # number of functions (1 or functions)
        self.hash_to_TPL = {}  # hash -> [tpl, tpl, ...]
        self.detected_hash = set()
        self.rest_hash = set()
        
        # results
        self.detected_deps = []

    def add_targets(self, code_collector):
        self.target_code = code_collector.code_results

    def remove_targets(self):
        self.target_code = None

    def analyze_all_contracts(self):
        for con_hash, contract_info in self.target_code.items():
            self.analyze_contract(con_hash, contract_info)
        self.infer_dependency_version()
        return self.detected_deps

    # region Clone Detection
    # classification based clone detection --> matched hashes
    # region Clone Detection
    # classification based clone detection --> matched hashes
    def analyze_contract(self, con_hash, contract_infos):
        # if find the whole contract
        checked_contract_hash = self.check_contract_hash(con_hash)
        if checked_contract_hash is not None:
            # contract matched
            contract_info0 = contract_infos[0]
            function_nums = len(contract_info0.functions)
            # if matched
            self.detected_hash.add(con_hash)
            self.hash_to_TPL[con_hash] = checked_contract_hash
            self.hash_to_funccount[con_hash] = len(contract_infos) * (function_nums + 1)
        else:
            # analyze functions
            for contract_info in contract_infos:
                self.analyze_functions(contract_info)

    def analyze_functions(self, contract_info):
        con_name = contract_info.name
        con_type = contract_info.type
        functions = contract_info.functions
        treat_as = self.check_contract_treated_types(con_type, functions)
        # classify con type
        if treat_as == 'contract':
            self.analyze_contract_functions(con_name, functions)
        else:
            self.analyze_interface_functions(con_name, functions)

    def analyze_contract_functions(self, contract, functions):
        # contract check should have implement
        for func_hash, item in functions.items():
            # return possible tpls
            if not item['implement']:
                continue
            checked_funcs = self.check_function_hash(func_hash)
            # new function
            if checked_funcs is None:
                continue
            # has deps with current function
            self.detected_hash.add(func_hash)
            self.hash_to_TPL[func_hash] = checked_funcs
            self.hash_to_funccount[func_hash] = 1

    def analyze_interface_functions(self, contract, functions):
        # must be subset, i.e. all function detected
        func_hash_indexes = []
        all_checked = True
        for func_hash, item in functions.items():
            checked_funcs = self.check_function_hash(func_hash)
            # not same name + subset
            if checked_funcs is None:
                all_checked = False
                break
            checked_func_names = [f['contract'] for f in checked_funcs]
            if item['contract_name'] not in checked_func_names:
                all_checked = False
                break       
            # only same name append
            checked_funcs = [f for f in checked_funcs if f['contract'] == item['contract_name']]
            self.hash_to_TPL[func_hash] = checked_funcs
            func_hash_indexes.append(func_hash)
        # all checked
        if all_checked:
            for fhash in func_hash_indexes:
                self.detected_hash.add(fhash)
                self.hash_to_funccount[fhash] = 1

    def check_contract_hash(self, con_hash):
        res = []
        if con_hash in self.tpl_db:
            for item in self.tpl_db[con_hash]:
                if item['tpl'] != self.target_project:
                    res.append(item)
        if len(res) > 0:
            return res
        return None
    
    def check_function_hash(self, func_hash):
        res = []
        if func_hash in self.tpl_db:
            for item in self.tpl_db[func_hash]:
                if item['tpl'] != self.target_project:
                    res.append(item)
        if len(res) > 0:
            return res
        return None
    
    def check_contract_treated_types(self, con_type, functions):
            if con_type == 'library':
                return 'contract'
            if con_type == 'interface':
                return 'interface'
            # check implemented
            has_implemented = False
            for _, item in functions.items():
                if item['implement']:
                    has_implemented = True
                    break
            if has_implemented:
                return 'contract'
            else:
                return 'interface'
            
    # region Dependency Inference
    def infer_dependency_version(self):
        tpls = []
        for hash in self.hash_to_TPL:
            related_tpls = self.hash_to_TPL[hash]
            for tpl in related_tpls:
                tpl_name = tpl['tpl']
                version = tpl['version']
                # __ is the separator
                oss = tpl_name + SPLITTER + version
                tpls.append(oss)
        tpls = list(set(tpls))
        # rebuild the version info
        deps = {}
        for tpl in tpls:   
            name, version = tpl.split(SPLITTER)
            if name not in deps:
                deps[name] = [version]
            else:
                deps[name].append(version)    
        # build the dependency object
        for name in deps:
            versions = deps[name]
            dep = Dependency(name, versions[0], 'clone')
            if len(versions) > 1:
                dep.add_extra_info(','.join(versions[1:]))
            self.detected_deps.append(dep)
    
    
if __name__ == '__main__':
    pass
    # oss_db = OSSDB()
    # test_sort_version_and_date() 