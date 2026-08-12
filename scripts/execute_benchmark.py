import re
import glob
import shutil
import os
import shlex
import subprocess
import multiprocessing as mp
from pathlib import Path
from itertools import product
import pandas as pd
import uuid


def run_command(cmd):
    FNULL = open(os.devnull, 'w')
    solc_p = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE,
                              stderr=FNULL)
    return solc_p.communicate()[0].decode()


def initialize_folders(final_dir: str):
    csv_dir = f'{final_dir}/csv'
    output_dir = f'{final_dir}/output'

    shutil.rmtree(final_dir, ignore_errors=True)
    for folder in (output_dir, csv_dir):
        Path(folder).mkdir(parents=True, exist_ok=True)


def dict_file_to_contract(contract_csv_file):
    rows = pd.read_csv(contract_csv_file).to_dict(orient='records')
    return {row["ContractAddress"]: row["ContractName"] for row in rows}


def analyze_wasm(wasm_file: str, wasm_dir: str, wasm_flags: str, final_dir: str) -> None:
    superstack = f'{wasm_dir}/superstack.py'
    csv_dir = f'{final_dir}/csv'
    output_dir = f'{final_dir}/output'

    print(f'Analyzing {wasm_file} with flags {wasm_flags}')
    filename = wasm_file.split('/')[-1][0:-5]
    command = f'python3 {superstack} wasm {wasm_file} {wasm_flags} -o ../tmp --csv {csv_dir}/{filename}.csv'

    output = run_command(command)
    print(f"Done analyzing {wasm_file} with flags {wasm_flags}")

    # Write information
    with open(f'{output_dir}/{filename}.txt', 'w') as f:
        f.write(output)


def remove_intermediate_files(output: str) -> None:
    path = re.search(re.compile("Intermediate files stored at (.+)"), output)

    if path is not None:
        print(f'Path {path.group(1)}')
        # Finally delete
        shutil.rmtree(path.group(1))


def analyze_json_solc(json_solc_file: str, project_dir: str, flags: str, final_dir: str) -> None:
    main = f'{project_dir}/superstack.py'
    csv_dir = f'{final_dir}/csv'
    output_dir = f'{final_dir}/output'

    print(f'Analyzing {json_solc_file} with flags {flags}')
    filename = json_solc_file.split('/')[-1][:-10]

    # Random name to store the program optimized in a file that is later erased,
    # as the same file is optimized using different configurations
    random_filename = uuid.uuid4().hex

    command = f'python3 {main} evm {json_solc_file} {flags}  -o ../tmp/{random_filename}.json_solc ' \
              f'-csv {csv_dir}/{filename}.csv'

    print(command)
    output = run_command(command)
    print(f"Done analyzing {json_solc_file} with flags {flags}")

    # Delete optimized file to avoid using too much space. We are only interested
    # in the csv files to generate the statistics
    os.remove(f"../tmp/{random_filename}.json_solc")

    # Remove intermediate files
    remove_intermediate_files(output)

    with open(f'{output_dir}/{filename}.txt', 'w') as f:
        f.write(output)


def run_instance_language(input_file: str, project_dir: str, flags: str, final_dir: str, language: str):
    if language == "evm":
        analyze_json_solc(input_file, project_dir, flags, final_dir)
    else:
        analyze_wasm(input_file, project_dir, flags, final_dir)


def run_experiments(configurations, n_cpus):
    # Set how many process to be running in parallel
    # Project folder
    run_combinations = []
    project_folder = '..'

    for config_param, benchmark_dir, final_dir, contract_file, language in configurations:
        Path(final_dir).mkdir(parents=True, exist_ok=True)

        # Include file that specifies the deployed bytecode
        contract_dict = dict_file_to_contract(contract_file) if contract_file is not None else None

        # Iterator with all files to analyze
        if language == "wasm":
            files_to_analyze = glob.glob(f'{benchmark_dir}/*.wasm')
        else:
            files_to_analyze = glob.glob(f'{benchmark_dir}/*.json_solc')

        # Combination of all needed information for every process to run: file, gasol version, gasol flags
        # and where to store the results
        # Add the contract flag is only one contract is used
        for combination in product(files_to_analyze, config_param):
            contract_flag = ""
            if contract_dict is not None:
                filename = combination[0].split('/')[-1][:-10]
                if filename in contract_dict:
                    contract_flag = f" -c {contract_dict[filename]}"

            run_combinations.append([combination[0], project_folder, combination[1][0] + contract_flag,
                                     f'{final_dir}/{combination[1][1]}', language])

        # Initialize all folders that are going to be used in the process
        for combination in config_param:
            initialize_folders(f'{final_dir}/{combination[1]}')

    with mp.Pool(n_cpus) as p:
        p.starmap(run_instance_language, run_combinations)
