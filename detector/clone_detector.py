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
        self.valuable_hash = code_collector.valuable_funcions

    def remove_targets(self):
        self.target_code = None

    def analyze_all_contracts(self):
        for con_hash, contract_info in self.target_code.items():
            self.analyze_contract(con_hash, contract_info)
        self.rest_hash = self.detected_hash.copy()
        self.flatten_target_code()
        self.infer_dependency_version()
        return self.detected_deps
    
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
        
    # endregion Clone Detection

    # region Dependency Inference
    def infer_dependency_version(self):
        while len(self.rest_hash) > 0:
            logger.info(f'Infering the {len(self.rest_hash)} remaining hash')
            tpl_to_hashcount, tpl_to_hash_indexes = self.calculate_TPL_and_hash()
            dep = self.get_the_candidate_dep(tpl_to_hashcount, tpl_to_hash_indexes)
            if dep is not None:
                self.detected_deps.append(dep)

    def calculate_TPL_and_hash(self):
        tpl_hash_count = {}
        tpl_related_hash = {}
        for hash in self.rest_hash:
            related_tpls = self.hash_to_TPL[hash]
            for tpl in related_tpls:
                tpl_name = tpl['tpl']
                version = tpl['version']
                # __ is the separator
                oss = tpl_name + SPLITTER + version
                if oss not in tpl_hash_count:
                    tpl_hash_count[oss] = 0
                    tpl_related_hash[oss] = []
                tpl_hash_count[oss] += self.hash_to_funccount[hash]
                tpl_related_hash[oss].append(hash)
        return tpl_hash_count, tpl_related_hash

    def get_the_candidate_dep(self, tpl_to_hashcount, tpl_to_hash_indexes):        
        # frequency
        sorted_tpl = sorted(tpl_to_hashcount.items(), key=lambda x: x[1], reverse=True)
        max_count = sorted_tpl[0][1]
        # candidate
        candidate_tpls = []
        for tpl, count in sorted_tpl:
            if count == max_count:
                candidate_tpls.append(tpl)
            else:
                break
        # generate the dep
        version = ''
        versions = []
        current_coverd_hashes = set()
        dep = None
        name = ''
        if len(candidate_tpls) == 1:
            name, version = candidate_tpls[0].split(SPLITTER, 1)
            versions.append(version)
            current_coverd_hashes.update(tpl_to_hash_indexes[candidate_tpls[0]])    
        else:
        # if equal cases
            name = self.get_the_candidate_name(candidate_tpls)
            for tpl in candidate_tpls:
                if name in tpl:
                    versions.append(tpl.split(SPLITTER, 1)[1])
                    # add covered hash
                    current_coverd_hashes.update(tpl_to_hash_indexes[tpl])
            version = versions[0]
        # check if the hash is valuable
        if self.check_any_hash_valuable(current_coverd_hashes) and name != '':
            dep = Dependency(name, version, 'clone')
            if len(versions) > 1:
                dep.add_extra_info(','.join(versions))            
            # infer the contract dep
            con_deps = self.generate_contract_deps_from_hash(name, versions, current_coverd_hashes)
            dep.add_contract_deps(con_deps)
        # remove no meaningful hash
        self.remove_corverd_hash(current_coverd_hashes)
        return dep
    
    def check_any_hash_valuable(self, hashes):
        for hash in hashes:
            if hash in self.valuable_hash:
                return True
        return False
    
    def generate_contract_deps_from_hash(self, oss_name, versions, hash_indexes):
        source_path_to_contracts = {}
        source_path_to_target_path = {}
        # use_path_to_build_diff
        for hash_idx in hash_indexes:
            source_infos = self.tpl_db[hash_idx]
            target_infos = self.flattend_target_code[hash_idx]
            # for build the contract dep
            source_paths = set()
            source_contracts = set()
            for source_info in source_infos:
                source_name = source_info['tpl']
                source_version = source_info['version']
                if source_name != oss_name:
                    continue
                if source_version not in versions:
                    continue
                source_paths.add(source_info['path'])
                source_type = source_info['type']
                if source_type == 'contract':
                    source_contracts.add(source_info['contract'])
                else:
                    contract = source_info['contract']
                    function = source_info['function']
                    source_contracts.add(contract + '-' + function)
            target_paths = set()
            for target_info in target_infos:
                target_paths.add(target_info['path'])
            # get current source path
            target_path_str = ','.join(target_paths)
            for source_path in source_paths:
                if source_path not in source_path_to_contracts:
                    source_path_to_contracts[source_path] = set()
                    source_path_to_target_path[source_path] = set()
                source_path_to_contracts[source_path] = source_path_to_contracts[source_path].union(source_contracts)
                source_path_to_target_path[source_path].add(target_path_str)
        # build contract dep
        condeps = []
        for source_path in source_path_to_contracts:
            names = source_path.split('/')
            simple_source_path = '/'.join(names[-2:]) if len(names) > 1 else names[0]
            keep_contracts = self.file_contract_info[oss_name][simple_source_path]
            contracts = source_path_to_contracts[source_path]
            related_contracts = []
            for contract in contracts:
                contract_name = contract.split('-')[0]
                if contract_name in keep_contracts:
                    related_contracts.append(contract)
            target_paths = source_path_to_target_path[source_path]
            target_paths_str = ','.join(target_paths)
            condep = ContractDep(target_paths_str, source_path, related_contracts)
            condeps.append(condep)
        return condeps
    
    def get_the_candidate_name(self, candidate_tpls):
        possible_tpls_name = set()
        for tpl in candidate_tpls:
            name = tpl.split(SPLITTER)[0]
            possible_tpls_name.add(name)
        # print(possible_tpls_name)
        if len(possible_tpls_name) == 1:
            return possible_tpls_name.pop()
        else:
            return self.get_the_easiest_date_name(possible_tpls_name, candidate_tpls)
    
    def get_the_easiest_date_name(self, possible_tpls_name, candidate_tpls):
        tplname_verison_date = {}
        tplname_date = []
        for tpl in candidate_tpls:
            name, version = tpl.split(SPLITTER, 1)
            # not in
            if name not in possible_tpls_name:
                continue
            # get date
            if name not in tplname_verison_date:
                tplname_verison_date[name] = self.version_info[name][version]['date']
            else:
                less_version_date = min(tplname_verison_date[name], self.version_info[name][version]['date'])
                tplname_verison_date[name] = less_version_date
        for name in tplname_verison_date:
            date = tplname_verison_date[name]
            tplname_date.append((name, date))
        tplname_date = sorted(tplname_date, key=lambda x: x[1])
        return tplname_date[0][0]

    def flatten_target_code(self):
        for con_hash, items in self.target_code.items():
            if con_hash not in self.flattend_target_code:
                self.flattend_target_code[con_hash] = []
            for item in items:
                self.flattend_target_code[con_hash].append(item.to_less_info_dict())
                functions = item.functions
                for func_hash, func_info in functions.items():
                    if func_hash not in self.flattend_target_code:
                        self.flattend_target_code[func_hash] = []
                    self.flattend_target_code[func_hash].append(func_info)
        
    def remove_corverd_hash(self, covered_hash: set):
        self.rest_hash = self.rest_hash - covered_hash

    # endregion Dependency Inference

def test_sort_version_and_date():
    version_path = '.test_data/TPLData/Uniswap@@uniswap-v3-periphery/version.json'
    version = load_json_file(version_path)
    name_version_tuple = []
    name_date_tuple = []
    for version, item in version.items():
        name_version_tuple.append(('project', version))
        name_date_tuple.append(('project', item['date']))
    print(name_version_tuple)
    name_version_tuple = sorted(name_version_tuple, key=lambda x: x[1])
    print(name_version_tuple)
    name_date_tuple = sorted(name_date_tuple, key=lambda x: x[1], reverse=True)
    print(name_date_tuple)

if __name__ == '__main__':
    pass
    # oss_db = OSSDB()
    # test_sort_version_and_date()