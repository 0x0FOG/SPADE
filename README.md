# Solidity TPL dependency

Thanks for your review. This is the artifact, empirical study and dataset of *SPADE*.

We open source all relevant data and processes related to how we detect and analyze TPL dependencies in Solidity projects. By following the provided steps, you can reproduce the entire results within several hours or days.

Due to different repository licenses and large storage requirements, we only provide the list of repositories. So, you may need to download them. In addition, there are some extra analyses beyond the paper—their significance and correctness are not guaranteed. If you are interested, welcome to conduct further analysis based on this tool or improve it.

## Quick Start

### Small Usage

A simple case to run *SPADE*. This is a part of *SPADE*. More information can be seen in the full usage. 

You can download data from `https://figshare.com/s/8f8c1af57a3db585ab05` (A lite version of *SPADE*).

**Under the `SPADE.zip`.** We provide partial TPL database data and raw results.

First, download the zip file `SPADE.zip`, and unzip it. The folder `SPADE/` includes the code.

Then, `cd SPADE`. In the following part, we assume you put it on the base path (see folder list in the last).

1. python env requirements

​	New a python 3.10, and install requirements from `requirements.txt`. 

2. Run `main.py`

3. The results are in the `.test_data/result/<project>/results.json`

> The full file structure is below to avoid make mistake.

### Full Usage

To reproduce our study, please run the full usage.

As illustrated in our paper, we need a TPL list, and build the TPL dataset.Now you can choose the config to `TEST_ON = False`, see `config.py`. To start this, it could take lots of time, please see Empirical Study Reproduce first.

1. run `collector/tpl_collector.py` to collect all TPLs.
2. run `collector/db_constructor.py` to build the database.
3. run `main_test.py <proj>`  for all projects or use  `main.py`.

> We do not test all units in help functions. So, there could be bugs. If there are problem with downloading repos, please just run `download_repos.py` or clone all repos in `.data/full_dataset.txt`. Meanwhile, we use the git ssh to clone repos, so please make the configuration consistent.

The results are in `.data/result` folder.

After running all projects, you can do the further analysis.

## DataSet

**Under the `Dataset/` folder.**

- Full Analyzed Repo:  `Valid_repos.txt`
  - We provide repositories in our work in a list.
  - Besides, the full download dataset is in  `.data/full_dataset.txt`
- Label Dataset: `project_label.json`
  - The detail format is in the xlsx file.
- Vulnerability Dataset: `Vul-dataset.csv`
  - The 19 TPL vulnerabilities in the paper.


## Empirical results 

**Under the `RQdata/` folder.**

We supply the full data of each RQ in the folder.

- RQ1 `RQ1/`: Dataset landscape.
- RQ2 `RQ2/`: The latest version adoption.
- RQ3 `RQ3/`: The unstable version usage.
- RQ4 `RQ4/`: The vulnerabilities from 1-day vulnerability propagation.  `detected_vul_res.json`
- RQ5 `RQ5/`: The on-chain validation results.


## Empirical study reproduce
Of course, you can reproduce our empirical study and make further findings by running as follows. 

Since there are many details, you may first be familiar with the quick start and core programs.

1. Do the all steps in Full Usage. 

   > 1. Please keep the folder structures like the following list.
   
2. Run all scripts (`.ipynb`) under `downstream_analyzer`.  After that, by using data analytics, the empirical study could be conducted.

   > 1. If you build from scratch, first run the `generate_vaild_data.ipynb`. 
   > 2. The `recurring_vuls.py` use to check vulnerabilities. The result is in `RQ3`, but you can run it again.
   > 3. We provide our python notebook analysis script. You need to run them with `ipython`. Since they are related to the running env, there could be some relative path problems you may need to solve.
```
In detail:
#### Evaluation
1. Run pre-process
    - downstream_analyzer/generate_vaild_data.ipynb 
    - See Label Dataset for effe.

Then the following are in downstream.
2. Perf. 
    generate_valid_performance.ipynb

#### Study
3. usage
downstream_analyzer/analyze_usage.ipynb
4. popularity
downstream_analyzer/analyze_popularity.ipynb
5. latest
downstream_analyzer/check_latest_version.ipynb
6. stable 
downstream_analyzer/check_unstable_version.ipynb
7. vul check
    1. downstream_analyzer/analyze_recurring_vul.py
    2. downstream_analyzer/check_vul_res.ipynb
    3. timeline analysis: 
8. on-chain
    - change config ONCHAIN_2_TRUE
    - python main_contract.py
    - see onchian_analysis/
```

#### **Disclaimer:**  
This project is a prototype primarily intended for research and empirical analysis. It may not be fully suitable for production use and could contain bugs or incomplete features. For a detailed discussion of potential threats to validity, please refer to the paper.


```
SPADA
- .data (the same as .test_data)
  - result
     - Similar to .test_data
  - TPLData
     - xxxx@xxxx
  - ...
- .test_data
  - full_dataset.txt
  - library.txt
  - result
    - xxxxx@@xxxxxx
      - results.json
  - TPLDB
    - file_info.json
    - hash_index.json
    - metadata_info.json
    - version_info.json
  - TPLDB.zip 
- .repo_data (target repos)
  - ...
- collector
- detector
- download_repos.py
- LICENSE
- main.py
- main_test.py
- README.md
- config.py
- requirements.txt
```
