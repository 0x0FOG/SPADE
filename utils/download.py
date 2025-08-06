import os

def check_and_download_from_github(repo_name, dpath):
    # github url
    repo_url = "git@github.com:{}.git"
    try:
        if not os.path.exists(dpath):
            cmd = f"git clone {repo_url.format(repo_name)} {dpath}"
            os.system(cmd)
        else:
            print(f"Repo {repo_name} already exists")
    except:
        print(f"Error cloning {repo_name}")
        return False
    return True

def check_and_download_from_npm(pkg_name, dpath):
    # npm url
    try:
        if not os.path.exists(dpath):
            cmd = f"npm install {pkg_name} --prefix {dpath}"
            os.system(cmd)
        else:
            print(f"Package {pkg_name} already exists")
    except:
        print(f"Error installing {pkg_name}")
        return False
    return True