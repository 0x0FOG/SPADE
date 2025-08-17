import sys
sys.path.append('.')
import os
import json
import config

# not used, but kept for future usage maybe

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

def combine_and_write_lib_file_info():
    repo_contract_version_type = {}
    all_TPLs = get_todo_repos()
    for lib_repo in all_TPLs:
        # xx@xx
        uni_name = lib_repo.replace('/', '@@')
        repo_contract_version_type[uni_name] = {}
        # read
        file_res_path = os.path.join(config.OSS_RES_PATH, uni_name, 'code_info.json')
        with open(file_res_path, 'r') as f:
            code_info = json.load(f)
            for _, code_info in code_info.items():
                for item in code_info:
                    contract_name = item['name']
                    contract_type = item['type']
                    version = item['version']
                    if contract_name not in repo_contract_version_type[uni_name]:
                        repo_contract_version_type[uni_name][contract_name] = {}
                    repo_contract_version_type[uni_name][contract_name][version] = contract_type
    with open('downstream_analyzer/contract_type_info.json', 'w') as f:
        json.dump(repo_contract_version_type, f)

if __name__ == '__main__':
    combine_and_write_lib_file_info()