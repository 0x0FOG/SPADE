import sys
import os
sys.path.append('.')

from detector.analyze import Analyzer
import config
from multiprocessing import Pool
import time
import json
import shutil
from downstream_analyzer.refine_deps import ResultInfo
from onchain_analysis.construct_contracts import write_contract_to_RAM_dir, get_solved_contracts
from pathlib import Path

RAMDIR = '/dev/shm/ramdisk'
all_Lib_TPLs = config.ALL_REPOS
all_analysis_repo = config.FULL_ANALYSIS
# change the config property
RES_BASE_PATH = Path(config.CUR_PATH) / '.contracts'


def check_RAM_dir():
    """Check if the RAM directory exists and is writable"""
    if not os.path.exists(RAMDIR):
        # Create the directory if it doesn't exist
        try:
            os.makedirs(RAMDIR)
        except OSError as e:
            print(f"Error creating {RAMDIR}: {e}")
            return False
    if not os.access(RAMDIR, os.W_OK):
        print(f"Warning: {RAMDIR} is not writable. Using current directory instead.")
        return False
    return True

def empty_use_time_file():
    with open('./onchain_analysis/time_use_contract.txt', 'w+') as f:
        f.write('')

def append_write_use_time(project_path, used_time):    
    with open('./onchain_analysis/time_use_contract.txt', 'a') as f:
        f.write(f'{project_path}\t{used_time}\n')

def run_multiple_analysis(dirs):
    with Pool(8) as p:
        p.map(analyze_one_address, dirs)
        
def analyze_one_address(directory):
    # start
    address = os.path.basename(directory)
    st_time = time.time()
    analyzer = Analyzer(directory, 'all', 'all', need_rerun=True)
    analyzer.analyze()
    used_time = time.time() - st_time
    del analyzer
    append_write_use_time(address, used_time)
    result = ResultInfo(address)
    result.update_result_info()
    result.write_down_combine_results()

def load_addresses_from_json(file_path):    
    with open(file_path, 'r') as f:
        data = json.load(f)
    return data

def get_all_verified_contracts():
    directory = '../contract_data/verifiedContract'
    files = os.listdir(directory)
    file_list = []
    for file in files:
        file_path = os.path.join(directory, file)
        assert file_path.endswith('.json')
        file_list.append(file_path)
    return file_list

# stat the sol files under the folder
def stat_sol_files(directory):
    filenum = 0
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith('.sol'):
                filenum += 1
    return filenum

def main():
    check_RAM_dir()
    alladdr, allfiles = 0, 0
    # get all verified contract files 
    files = get_all_verified_contracts()
    # get_one_data_file
    for file in files:
        file_basename = os.path.basename(file).split('.')[0]
        base_dir = os.path.join(RAMDIR, file_basename)
        contract_data = load_addresses_from_json(file)
        config.RESULT_PATH = Path(RES_BASE_PATH) / file_basename
        if not os.path.exists(config.RESULT_PATH):
            os.makedirs(config.RESULT_PATH)
        print(f'Load {file} done to {base_dir}')
        target_dirs = write_contract_to_RAM_dir(contract_data, base_dir)
        print(f'Write contract to {base_dir} done: Len {len(target_dirs)}')
        # stat the sol files
        sol_files = stat_sol_files(base_dir)
        allfiles += sol_files
        # run analysis
        run_multiple_analysis(target_dirs)
        # del temp folder
        shutil.rmtree(base_dir)
        print(f'Total solved {get_solved_contracts()} contracts')
        
    print(f'Total {alladdr} addresses, {allfiles} sol files analyzed.')

if __name__ == '__main__':
    empty_use_time_file()
    main()