import config
from collector.tpl_collector import TPLCollector
import time
from multiprocessing import Pool
import os
import json

all_TPLs = config.ALL_REPOS
all_analysis_repo = config.FULL_ANALYSIS

CLONE_PATH = config.TARGET_REPO_PATH
TPL_FILE = '<NEED_SET>.txt'

def get_todo_repos(file_path):
    with open(file_path, 'r') as f:
        data = f.readlines()
    data = [line.strip('\n') for line in data]
    data = [line.split('\t')[0] for line in data]
    return data

def get_sol_projects():
    projects = set()
    repo_folders = os.listdir(config.TARGET_REPO_PATH)
    for folder in repo_folders:
        folder = folder.replace('@@', '/')
        projects.add(folder.lower())
    repo_folders = os.listdir(config.CLONE_PATH)
    for folder in repo_folders:
        folder = folder.replace('@@', '/')
        projects.add(folder.lower())
    with open('downstream_analyzer/npm_mapping.json', 'r') as f:
        data = json.load(f)
    for key in data:
        projects.add(str(key).lower())
    non_empty_projects = get_todo_repos('downstream_analyzer/sol_dependency.txt')
    for proj in non_empty_projects:
        projects.add(proj.lower())
    return projects

def clone_repo(repo):
    TPLCollector(repo, CLONE_PATH)
    time.sleep(1)

def download_repos():
    repos = get_todo_repos(TPL_FILE)
    repos = [repo.replace('@@', '/') for repo in repos]
    with Pool(2) as p:
        p.map(clone_repo, repos)

if __name__ == '__main__':
    download_repos()
    # get_current_repos()
    # clone_repo('EquationDAO/equation-contracts')
    # res = get_sol_projects()
    # if '' in res:
    #     print('Empty string')
    # pass