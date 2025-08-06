import sys
import os
sys.path.append('.')

from detector.analyze import Analyzer
import config
from multiprocessing import Pool
import time

all_Lib_TPLs = config.ALL_REPOS
all_analysis_repo = config.FULL_ANALYSIS


def get_todo_repos():
    all_analyzed_repo = []
    with open(all_Lib_TPLs, 'r') as f:
        repo_names = f.readlines()
        for repo_name in repo_names:
            repo_name = repo_name.strip()
            if repo_name != '':
                all_analyzed_repo.append(repo_name)
    return all_analyzed_repo

def get_new_todo_repos():
    with open(all_analysis_repo, 'r') as f:
        data = f.readlines()
    data = [line.strip('\n') for line in data]
    data = [line.split('\t')[0] for line in data]

def only_run_import_stage():
    pass

# all_todo_repos = get_todo_repos()

def analyze_projects(project_paths):
    with Pool(6) as p:
        p.map(analyze_project, project_paths)

def run_in_import_mode(project_path):
    analyzer = Analyzer(project_path, option='notall', consolid='not', need_rerun=True)
    print(f'Analyze {project_path} in not all mode')
    analyzer.analyze()
    del analyzer

def run_in_all_mode(project_path):
    st_time = time.time()
    analyzer = Analyzer(project_path, 'all', 'all', need_rerun=True)
    print(f'Analyze {project_path} in all mode')
    analyzer.analyze()
    used_time = time.time() - st_time
    append_write_use_time(project_path, used_time)
    del analyzer

def analyze_project(project_path):
    basename = os.path.basename(project_path)
    basename = basename.replace('@@', '/')
    print(f'Analyze {basename}')
    run_in_all_mode(project_path)

def empty_use_time_file():
    with open('time_use.txt', 'w') as f:
        f.write('')

def append_write_use_time(project_path, used_time):    
    with open('time_use.txt', 'a+') as f:
        f.write(f'{project_path}\t{used_time}\n')

def get_full_repos():
    with open(all_analysis_repo, 'r') as f:
        data = f.readlines()
    data = [line.strip('\n') for line in data]
    data = [line.split('\t')[0] for line in data]
    return data

def get_error_repos_for_rerun():
    full_dataset = get_full_repos()
    error_folders = []
    for repo in full_dataset:
        error_msg_path = os.path.join(config.RESULT_PATH, repo, 'error_msg.txt')
        if not os.path.exists(error_msg_path):
            error_folders.append(repo)
    print(f'{len(error_folders)} projects to rerun')
    return [os.path.join(config.TARGET_REPO_PATH, folder) for folder in error_folders]

def main():
    main_folder_path = '.repo_data'
    full_dataset = get_full_repos()
    forders = [os.path.join(main_folder_path, folder) for folder in full_dataset]
    print(f'{len(forders)} projects to analyze')
    analyze_projects(forders)

def main_import():
    main_folder_path = '.repo_data'
    full_dataset = get_full_repos()
    forders = [os.path.join(main_folder_path, folder) for folder in full_dataset]
    print(f'{len(forders)} projects to analyze')
    for folder in forders:
        run_in_import_mode(folder)

def rerun_error_repos():
    error_folders = get_error_repos_for_rerun()
    analyze_projects(error_folders)

if __name__ == '__main__':
    empty_use_time_file()
    main()
    # main_import()