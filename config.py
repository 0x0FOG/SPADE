# Path: config.py
# including params
import os
import sys
from pathlib import Path

# TEST_ON = True
TEST_ON = False
COMPARE_ON = False
ON_CHAIN = False

OUTPUT_FOLDER = '.data'

if TEST_ON:
    OUTPUT_FOLDER = '.test_data'

CUR_PATH = os.path.dirname(os.path.abspath(__file__))

ALL_REPOS = Path(CUR_PATH) / OUTPUT_FOLDER / 'library.txt'
FULL_ANALYSIS = Path(CUR_PATH) / OUTPUT_FOLDER / 'full_dataset.txt'

# basic repo path
CLONE_PATH = Path(CUR_PATH) / OUTPUT_FOLDER / 'repo_src'
# collector data save path
OSS_RES_PATH = Path(CUR_PATH) / OUTPUT_FOLDER / 'TPLData'
OSS_EXTRA_INFO_PATH = Path(CUR_PATH) / OUTPUT_FOLDER / 'TPLExtra'
# CLONE DETECTION RELATED
# clone database
TPL_DATABASE = Path(CUR_PATH) / OUTPUT_FOLDER / 'TPLDB'

# result save path
TARGET_REPO_PATH = Path(CUR_PATH) / '.repo_data'
if not COMPARE_ON:
    RESULT_PATH = Path(CUR_PATH) / OUTPUT_FOLDER / 'result_new'
else:
    RESULT_PATH = Path(CUR_PATH) / OUTPUT_FOLDER / 'compare_result'

if ON_CHAIN:
    RESULT_PATH =  Path(CUR_PATH) / '.contracts'

# FILE_LEVEL_INFO
REPO_VERSION = 'version.json'
REPO_CODE = 'code_info.json'
REPO_METADATA= 'metadata_info.json'

DB_VERSION = 'version_info.json'
DB_METADATA = 'metadata_info.json'
DB_INDEX = 'hash_index.json'
DB_FILE_INFO = 'file_info.json'

# check forlder exist
for path in [CLONE_PATH, OSS_RES_PATH, TPL_DATABASE, TARGET_REPO_PATH, RESULT_PATH, OSS_EXTRA_INFO_PATH]:
    if not path.exists():
        os.makedirs(path)
