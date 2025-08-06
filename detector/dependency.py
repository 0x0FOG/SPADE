import json
import re

VERSION_SUFFIX_PATTERN = '[._-]?\d+(\.\d+){1,6}([._-]?(snapshot|release|final|alpha|beta|rc$|[a-zA-Z]{1,3}[_-]?\d{1,8}))?$'

def check_source(source:str):
    if source.startswith('http'):
        return 'web'
    if source.startswith('@'):
        return 'npm'
    if source.startswith('git'):
        return 'git'
    return 'local'

class Dependency(object):
    def __init__(self, dep_name, version, dtype, operator = None) -> None:
        super().__init__()
        self.depname = dep_name
        self.version = version
        self.path = dep_name
        self.type = dtype
        self.version_op = operator
        self.identier_path = dep_name
        self.contractdeps = []
        self.extra_info = ''
        
    def add_evidence(self, extractor_type, context, confidence):
        self.extractor_type = extractor_type
        self.context = context
        self.confidence = confidence
    
    def add_path(self, rel_path):
        self.path = rel_path

    def add_unified_name(self):
        version = re.search(VERSION_SUFFIX_PATTERN, name)
        if version is not None:
            name = name.replace(version.group(0), '')
            version = version.group(0).strip('._-')
            if self.version is None:
                self.version = version
        self.unified_name = name

    def add_extra_info(self, extra_info):
        try:
            self.extra_info += extra_info
        except Exception as e:
            self.extra_info = extra_info
            
    def get_lib_version(self):
        return self.depname, self.version

    def add_fine_grained_files(self, files):
        self.file_dependencies = files

    def add_contract_dep(self, contract_dep):
        self.contractdeps.append(contract_dep)

    def add_contract_deps(self, contract_deps):
        self.contractdeps.extend(contract_deps)

    def print_dict(self):
        return {
            'depname': self.depname,
            'version': self.version,
            'type': self.type,
            'path': self.path,
            'id_path':self.identier_path,
            'version_op': self.version_op,
            'extra_info': self.extra_info,
            'contractdeps': [c.print_dict() for c in self.contractdeps]
        }

    def to_dict(self):
        return json.loads(json.dumps(self, default=lambda o: o.__dict__))
    


class ContractDep(object):
    """
    dependency has one/multiple FileUsed objs
    """
    def __init__(self, file, source, contracts=[]) -> None:
        super().__init__()
        # base & dep info 
        self.file_path = file
        self.source_path = source
        self.contracts = contracts
        
        self.real_path = None
        self.dep_path = None
        self.dependency = None

    def add_used_contract(self, contract):
        self.contracts.append(contract)

    def ensure_is_tpl(self):
        self.isTPL = True

    def update_dep_path(self, path):
        self.dep_path = path

    def update_real_path(self, path):
        self.real_path = path

    def update_dependency(self, dep):
        self.dependency = dep

    def print_dict(self):
        return {
            'file_path': self.file_path,
            'source_path': self.source_path,
            'contracts': self.contracts,
            'real_path': self.real_path,
            'dep_path': self.dep_path,
            'dependency': self.dependency
        }

    def to_dict(self):
        return json.loads(json.dumps(self, default=lambda o: o.__dict__))