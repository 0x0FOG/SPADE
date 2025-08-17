import sys
sys.path.append('.')
import json
import os
import config

def get_valid_repos():
    with open('downstream_analyzer/valid_repos.txt', 'r') as f:
        data = f.readlines()
    valid_repos = [line.strip('\n') for line in data]
    return valid_repos

def get_all_unknown_dependency_results():
    cnt = 0
    all_projects = get_valid_repos()
    for project in all_projects:
        dep_res_file = os.path.join(config.RESULT_PATH, project, 'unknown_deps.json')
        with open(dep_res_file, 'r') as f:
            data = json.load(f)
            if len(data) > 0:
                print(f'dependency result for {project}: {os.path.join(config.RESULT_PATH, project, "unknown_deps.json")}, {os.path.join(config.TARGET_REPO_PATH, project)}')
                cnt += 1
    return cnt
print(f'Number of projects with unknown dependencies: {get_all_unknown_dependency_results()}')