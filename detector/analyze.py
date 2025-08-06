import os
import json
import sys
import shutil
sys.path.append('.')

from detector.dependency import Dependency, ContractDep
from detector.extractor.package_extractor import PackageExtractor
from detector.extractor.submodule_extractor import SubmodExtractor
from detector.extractor.brownie_extractor import BrownieExtractor
from detector.extractor.foundry_extractor import FoundryExtractor
from detector.extractor.soldeer_extract import SoldeerExtractor

from detector.analyzer.remapping_handler import ReMappingHandler
from detector.analyzer.import_analyzer import ImportAnalyzer

from detector.clone_detector import METADATADB, OSSDB, CloneDetector

from parser.parse import SolParser

from collector.tpl_collector import CodeCollector, TPLCollector
from download_repos import get_sol_projects
from utils import *
import config
import traceback
import time

SOL_PROJECTS = get_sol_projects()
print(f'Now have {len(SOL_PROJECTS)} solidity projects')
# EARLY READ REDUCE IO 

# cur_time = time.time()
metadata_db = METADATADB()
clone_db = OSSDB()


class Analyzer:
    
    def __init__(self, folder_path, option='all', consolid='all', need_rerun=False):
        # root is the path of the project
        self.root = folder_path
        self.repo_path = folder_path
        self.version = 'analyze'
        self.project_name = os.path.basename(self.root)
        self.need_rerun = need_rerun
        
        # check need to clone
        if not os.path.exists(folder_path) and consolid == 'all':
            logger.info(f"Cloning {folder_path}")
            TPLCollector(self.project_name.replace('@@', '/'), str(config.TARGET_REPO_PATH))
        
        logger.info(f"Analyzing {self.project_name}")
        
        if self.need_rerun:
            if os.path.exists(config.RESULT_PATH / self.project_name):
                logger.info(f"Rerun {self.project_name}")
                shutil.rmtree(config.RESULT_PATH / self.project_name)
                
        if not os.path.exists(config.RESULT_PATH / self.project_name):
            os.mkdir(config.RESULT_PATH / self.project_name)
        
        self.project_res_path = config.RESULT_PATH / self.project_name 
        self.res_output = self.project_res_path /'dependency.json'
        self.consolid = consolid
        # check metadata / config existence
        self.has_gitsubmodule = False
        self.has_package = False
        self.has_remapping = False
        
        # xxxxxx
        self.analyzed_root = set()
        self.visited = set()

        self.all_sol_files = set()
        
        # check how many types of analysis we want to do
        self.option = option # Library, Contract, All 
        self.analyzer = []
        # results
        self.all_sol_files = set()
        self.possible_root = set()
        self.possible_main_contract_folders = []
        
        # results
        # immediate results
        self.remapping = ReMappingHandler()
        self.frameworks = []
        self.metadata = {}

        # immediate result for download and clone 
        self.codecollector = CodeCollector(self.project_name, self.repo_path, 'main')
        self.import_analyzer = ImportAnalyzer(self.root)
        # {unified_tplname: Dependency1}
        # final results
        self.check_usetime = 0
        self.clone_usetime = 0
        self.use_time = 0
        self.deps = []
        self.valid_deps = []
        self.unknown_deps = []

    def check_already_run(self):
        if os.path.exists(self.res_output):
            return True
        return False

    def analyze(self):
        if self.check_already_run(): 
            if self.need_rerun is False:
                logger.info(f"Dependency results already exist in {self.res_output}")
                return
            else:
                logger.info(f"Dependency results already exist in {self.res_output}, rerun") 
            
        try:
            start_time = time.time()

            logger.info(f"Analyzing {self.root}")
            
            # check project metadata      
            self.check_project_metadata()

            # infer possible contract folders
            logger.info(f"Infering possible contract folders")
            self.infer_possible_contract_folders()

            logger.debug(f'remapping: {self.remapping.re_mapping}')
            for dep in self.deps:
                logger.debug(f'dep: {dep.print_dict()}')
            logger.debug(f'analyzed root path: {self.analyzed_root}')
            # prepare for import analysis
            self.import_analyzer.update_all_sol_files(self.all_sol_files)
            self.import_analyzer.bind_remapping_and_deps(self.remapping, self.deps)
            
            logger.info(f"Analyzing sol files")
            self.analyze_sol_files()

            self.import_analyzer.combine_inferred_deps()
            self.unknown_deps = self.import_analyzer.get_unknown_deps()

            check_time = time.time()
            self.check_usetime = check_time - start_time

            # clone contract analysis
            if self.option == 'all':
                # self.write_down_clone_results()
                logger.info(f"Start: Cloning Contract Composition analysis")
                self.clone_contract_analysis() 
                clone_time = time.time()
                self.clone_usetime = clone_time - check_time
        
            self.clone_usetime = time.time() - start_time
            logger.info(f"Clone Analysis finished in {self.use_time} seconds")
            
            self.consolidate_deps()
            self.use_time = time.time() - start_time
            logger.info(f"Analysis finished in {self.use_time} seconds")
        except Exception as e:
            trace_info = traceback.format_exc()
            logger.error(f"Analysis failed with error: {e}")
            self.write_down_error_msg(f'{str(e)}\n{trace_info}')
        
        # valid results
        try:
            self.report_results()
        except Exception as e:
            logger.error(f"Report failed with error: {e}")    

    def add_denpendencies(self, deps):
        for dep in deps:
            self.deps.append(dep)

    def infer_possible_contract_folders(self):
        # get folders under possible root
        if len(self.frameworks) > 0:
            self.possible_main_contract_folders = list(self.possible_root)
        else:
            self.possible_main_contract_folders = [self.root]      
        # exclude folders of known deps
        for dep in self.deps:
            dep_type = dep.type
            if dep_type == 'npm':
                continue
            dep_path = dep.path
            if self.root in dep_path:
                self.analyzed_root.add(dep_path)
            else:
                self.analyzed_root.add(os.path.join(self.root, dep_path))

    def analyze_sol_files(self):
        # consider main contract sol path
        for contract_root in self.possible_main_contract_folders:
            logger.info(f"Analyzing project folder {contract_root}")
            for root, dirs, files in os.walk(contract_root):
                if self.check_already_analyzed(root) or root in self.visited:
                    continue
                logger.debug(f"Analyzing folder {root}")
                self.visited.add(root)
                for file in files:
                    if file.endswith('.sol'):
                        file_path = os.path.join(root, file)
                        self.analyze_file(file_path)
    
    def check_already_analyzed(self, current_root):
        if current_root == self.root:
            return False
        for root in self.analyzed_root:
            if current_root.startswith(root):
                return True
        relative_path = current_root.replace(f'{str(self.repo_path)}/', '')
        # not replace
        if current_root == relative_path:
            return False
        if relative_path.startswith('node_modules') or relative_path.startswith('.'):
            return True
        return False
                
    def analyze_file(self, file_path):
        # get the file content and ast node
        with open(file_path, 'r') as f:
            content = f.read()
        parser = SolParser()
        parser.parse_code_as_string(content)
        self.parser_import_analysis(file_path, parser)
        # prepare for clone 
        if self.option == 'all':
            self.parser_clone_analysis(file_path, parser)

    def parser_import_analysis(self, file_path, parser):
        # {file:[conA, contB, ...] }
        store_path = file_path.replace(f'{str(self.repo_path)}/', '')
        imports = parser.get_all_imports_tuple()
        self.import_analyzer.update_current_file(store_path, imports)

    def parser_clone_analysis(self, file_path, parser):
        # get the file content and ast node
        store_path = file_path.replace(f'{str(self.repo_path)}/', '')
        self.codecollector.handle_current_file(parser, store_path)

    def clone_contract_analysis(self):
        clone = CloneDetector(self.project_name, clone_db)
        clone.add_targets(self.codecollector)
        res_deps = clone.analyze_all_contracts()
        if res_deps is None:
            logger.error("Clone analysis failed")
            return
        self.add_denpendencies(res_deps)

    def report_results(self):
        logger.info('Reporting dependency results...')
        with open(self.res_output, 'w') as f:
            f.write(json.dumps(self.valid_deps, default=lambda o: o.print_dict(), indent=4))
        # print(f"Results are saved in {self.res_output}")

        # extra
        logger.info('Reporting unknown dependency results')
        with open(self.project_res_path / 'unknown_deps.json', 'w') as f:
            f.write(json.dumps(self.unknown_deps, default=lambda o: o.print_dict(), indent=4))
        # print(f"Results are saved in {config.RESULT_PATH / self.project_name / 'unknown_deps.json'}")        
        logger.info(f'result saved in {self.res_output}')

        basic_info = {
            'project': self.project_name,
            'has_package': self.has_package,
            'has_gitsubmodule': self.has_gitsubmodule,
            'has_remapping': self.has_remapping,
            'frameworks': self.frameworks,
            'check_time': self.check_usetime,
            'clone_usetime': self.clone_usetime,
            'use_time': self.use_time
        }
        with open(self.project_res_path / 'basic_info.json', 'w') as f:
            f.write(json.dumps(basic_info, indent=4))

    def write_down_error_msg(self, msg):
        with open(self.project_res_path / 'error_msg.txt', 'w') as f:
            f.write(msg)

    def check_project_metadata(self):
        for root, dirs, files in os.walk(self.root):
            for file in files:

                if file.endswith('.sol'):
                    self.all_sol_files.add(os.path.join(root, file))
                
                # check metadata
                download_deps, new_remappings = metadata_db.check_download_metadata(self.repo_path, root, file)
                if len(download_deps) > 0:
                    self.add_denpendencies(download_deps)
                    self.analyzed_root.add(root)
                    self.remapping.add_remapping_from_dict(new_remappings)
                    continue

                # consider pkg json
                if file == 'package.json':
                    self.has_package = True
                    self.possible_root.add(root)
                    pkg = PackageExtractor(root)
                    deps = pkg.get_deps()
                    logger.debug(f"Found package.json in {root} with {len(deps)} dependencies")
                    self.add_denpendencies(deps)
                                                
                # consider submodule
                if file == '.gitmodules':
                    # a main project should only have one
                    self.has_gitsubmodule = True
                    self.possible_root.add(root)
                    sub_mod = SubmodExtractor(root)
                    deps = sub_mod.get_deps()
                    logger.debug(f"Found .gitmodules in {root} with {len(deps)} dependencies")
                    self.add_denpendencies(deps)

                # record remapping
                if file == 'remappings.txt':
                    self.has_remapping = True
                    self.possible_root.add(root)
                    remaps = self.remapping.handle_remapping_txt(os.path.join(root, file))
                    self.remapping.add_remapping_from_dict(remaps, self.root, root)
                
                # record frameworks and corresponding config
                if file == 'foundry.toml':
                    self.possible_root.add(root)
                    self.frameworks.append('foundry')
                    foundry = FoundryExtractor(os.path.join(root, file))
                    deps = foundry.get_deps()
                    self.add_denpendencies(deps)
                    remaps = foundry.get_remapping()
                    self.remapping.add_remapping_from_dict(remaps, self.root, root)

                if 'brownie-config' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('brownie')
                    file = os.path.join(root, file)
                    brownie = BrownieExtractor(file)
                    deps = brownie.get_deps()
                    self.add_denpendencies(deps)
                    remaps = brownie.get_remapping()
                    self.remapping.add_remapping_from_dict(remaps, self.root, root)

                if 'truffle' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('truffle')
                
                if 'waffle' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('waffle')

                if 'hardhat.config' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('hardhat')

                if 'dapp.sol.json' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('dapp')

                if 'embark.json' in file:
                    self.possible_root.add(root)
                    self.frameworks.append('embark')

                if 'soldeer' in file:
                    soldeer = SoldeerExtractor(root)
                    deps = soldeer.get_deps()
                    self.add_denpendencies(deps)
                    self.possible_root.add(root)
                    self.frameworks.append('soldeer')

        logger.debug(f'remappings: {self.remapping.re_mapping}')

    def get_valid_deps(self):
        return self.valid_deps

    def consolidate_deps(self):
        if self.consolid == 'all':
            consolidator = Consolidator(self.project_name, self.deps, SOL_PROJECTS)
            consolidator.remove_non_solidity_tpl()
            self.valid_deps = consolidator.get_valid_deps()
        else:
            self.valid_deps = self.deps

class Consolidator:
    def __init__(self, project_name, deps, sol_db):
        self.project = project_name 
        self.owner= project_name.split('@@')[0]
        self.deps = deps
        self.sol_db = sol_db
        self.valid_deps = []

    def remove_non_solidity_tpl(self):
        # Remove non-solidity templates
        for dep in self.deps:
            if len(dep.contractdeps) == 0:
               if not self.check_dep_name(dep):
                    continue
            self.valid_deps.append(dep)

    def check_dep_name(self, dep):
        deptype = dep.type
        if deptype not in ['npm', 'gitsubmod']:
            return True
        # match
        depname = dep.depname.lower()
        if depname in self.sol_db:
            return True
        # match /
        depname = depname.replace('@@', '/')
        if depname in self.sol_db:
            return True
        return False
        
    def get_valid_deps(self):
        return self.valid_deps


if __name__ == '__main__':
    pass
    folder_path = '.test_data/TPLExtra/test@@test'
    print(folder_path)
    analyzer = Analyzer(folder_path, 'all', need_rerun=True)
    analyzer.analyze()
    del analyzer