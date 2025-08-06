import sys
sys.path.append('.')
import os
import re
from detector.dependency import Dependency, ContractDep

VERSION_RE = re.compile(r'v?\d+\.\d+(\.\d+)?', re.IGNORECASE)
NPM_RE = re.compile(r'@(\w*)?/')
GIT_RE = re.compile(r'git\w*.com/(\w*)/(\w*)?/?')
IPFS_RE = re.compile(r'ipfs://(\w*)/?')
SWARM_RE = re.compile(r'bzz-raw://(\w*)?/?')

class ImportAnalyzer():
    def __init__(self, base_path):
        self.project_path = base_path
        self.cur_file = ''
        self.map2importdep = {}
        self.unkown_con_deps = []
        self.inferred_deps = []
        self.dep_path_sorted = []
        self.current_folder = ''
        self.all_sol_files = None

    def bind_remapping_and_deps(self, remapping, deps):
        self.remapping = remapping
        self.deps = deps    
        self.build_name2dep()
        self.dep_path_sorted = sorted(self.map2importdep.keys(), key=lambda x: len(x), reverse=True)

    def update_all_sol_files(self, all_sol_files):
        self.all_sol_files = all_sol_files

    def build_name2dep(self):
        for dep in self.deps:
            # a dep must map to a path with the least path name
            depname = dep.depname
            dep_path = dep.path
            dep_type = dep.type
            # npm case            
            if dep_type == 'npm':
                id_path = depname
                self.map2importdep[id_path] = dep
                continue
            id_path = dep_path
            # basic
            self.map2importdep[id_path] = dep
            # remapping
            # maybe multipath related to one dep
            for remap in self.remapping.re_mapping:
                map_source_path = remap[0]
                map_to_str = remap[1]
                # special handle for xxx@version
                if '@' in map_source_path:
                    map_source_path = map_source_path.split('@')[0]
                if self.check_dep_path_with_remapping(dep_path, map_source_path):
                    # lib case
                    if map_to_str == '':
                        id_path = dep_path.replace(map_source_path, '')
                    # normal case
                    else:
                        id_path = map_to_str    
                    if id_path in self.map2importdep:
                        continue
                    self.map2importdep[id_path] = dep
                elif map_source_path in dep_path and not dep_path.startswith(map_source_path):
                    if map_to_str == '':
                        id_path = dep_path.replace(map_source_path, '')
                    else:
                        id_path = map_to_str
                    if id_path in self.map2importdep:
                        continue
                    self.map2importdep[id_path] = dep
            # auto infer map 
            if dep_path.endswith('/src') or dep_path.endswith('/contracts'):
                id_path = dep_path.split('/')[-2]
            else:
                id_path = os.path.basename(dep_path)
            # special guess
            if dep_type == 'download':
                id_path = os.path.basename(id_path) + '/'                
                
            if id_path not in self.map2importdep:
                self.map2importdep[id_path] = dep

    def check_dep_path_with_remapping(self, dep_path, remap):
        if dep_path in remap:
            endidx = remap.index(dep_path) + len(dep_path)
            if endidx == len(remap) or remap[endidx] == '/':
                return True
        return False
    
    def update_current_file(self, file_path, imports):
        self.cur_file = file_path
        self.current_folder = file_path.split('/')[0]
        for source, import_contracts in imports.items():
            self.handle_import_path(source, import_contracts)    


    def check_file_name_stat_after_mapping(self, dep_idpath, import_source, deptype):
        if '://' in import_source:
            return False
        if import_source.startswith(dep_idpath):
            return True
        if deptype != 'npm':
            full_import_source = os.path.join(self.current_folder, import_source)
            if full_import_source.startswith(dep_idpath):
                return True
            if deptype == 'download':
                if dep_idpath in import_source:
                    return True
        return False
    
    def handle_import_path(self, source, import_contracts):
        path = str(source).strip()
        # normal case, must match to a dep or goto unknown
        for cur_dep in self.dep_path_sorted:
            if self.check_file_name_stat_after_mapping(cur_dep, path, self.map2importdep[cur_dep].type):
                condep = self.get_import_contracts(path, import_contracts)
                dep_path = self.map2importdep[cur_dep].path
                condep.update_dep_path(dep_path)
                real_path = source
                real_path = real_path.replace(cur_dep, dep_path)
                condep.update_real_path(real_path)
                self.map2importdep[cur_dep].add_contract_dep(condep)
                return True
        
        # local file
        if self.check_is_local_file(path):
            return True
        # local remapping to local folder or lose TPL
        for _, remapping in self.remapping.re_mapping:
            if remapping == '' or remapping is None:
                continue
            if path.startswith(remapping):
                return True
        
        self.infer_unknown_deps(source, import_contracts)
        return False

    def check_is_local_file(self, path):
        if path.startswith('./') or path.startswith('../'):
            return True
        for sol_file in self.all_sol_files:
            if sol_file.endswith(path):
                return True
        return False        

    def get_import_contracts(self, source, import_contracts):
        if len(import_contracts) == 0:
            import_contracts = ['*']
        ipt_item = ContractDep(self.cur_file, source, import_contracts)
        ipt_item.ensure_is_tpl()
        return ipt_item

    def infer_unknown_deps(self, source, import_contracts):
        # creat basic contract deps
        ipt_item = ContractDep(self.cur_file, source, import_contracts)
        # check version
        re_version = re.search(VERSION_RE, source)
        if re_version is not None:
            version = re_version.group(0)
        else:           
            version = 'latest'
        
        # get dep name
        dep_name = source
        if source.startswith('@'):
            names = source.split('/')
            if len(names) > 1:
                dep_name = '/'.join(names[:2])
            else:
                dep_name = names[0]
            dep = Dependency(dep_name, version, 'UKN:npm')
            dep.add_contract_dep(ipt_item)
            self.inferred_deps.append(dep)
        elif 'git' in source and '.com/' in source:
            gitinfo = source.split('.com/')[1]
            names = gitinfo.split('/')
            if len(names) > 1:
                dep_name = '@@'.join(names[:2])
            else:
                dep_name = names[0]
            dep = Dependency(dep_name, version, 'UKN:git')
            dep.add_contract_dep(ipt_item)
            self.inferred_deps.append(dep)
        elif 'ipfs' in source.lower():
            re_res = IPFS_RE.search(source)
            if re_res is not None:
                dep_name = re_res.group(1)
            dep = Dependency(dep_name, version, 'UKN:ipfs')
            dep.add_contract_dep(ipt_item)
            self.inferred_deps.append(dep)
        elif 'bzz' in source.lower():
            re_res = SWARM_RE.search(source)
            if re_res is not None:
                dep_name = re_res.group(1)
            dep = Dependency(dep_name, version, 'UKN:swarm')
            dep.add_contract_dep(ipt_item)
            self.inferred_deps.append(dep)
        else:
            self.unkown_con_deps.append(ipt_item)
            return False
        return True
    
    def combine_inferred_deps(self):
        infer_dep_dict = {}
        combined_deps = []
        for dep in self.inferred_deps:
            depname = dep.depname
            version = dep.version
            uni_name = f'{depname}_{version}'
            if uni_name in infer_dep_dict:
                infer_dep_dict[uni_name].add_contract_deps(dep.contractdeps)
            else:
                infer_dep_dict[uni_name] = dep
        for infer_dep in infer_dep_dict.values():
            combined_deps.append(infer_dep)
        self.deps.extend(combined_deps)

    def get_all_deps(self):
        return self.deps
    
    def get_unknown_deps(self):
        return self.unkown_con_deps
