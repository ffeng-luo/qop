import glob
import json
import sys
import os
import re
import subprocess
import shlex
from pathlib import Path
import pandas as pd
from typing import Dict, Any
import tempfile


def run_command(cmd):
    solc_p = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE)
    outs, err = solc_p.communicate()
    return outs.decode(), err.decode()


def get_executable(version_with_commit: str) -> str:
    pattern = re.compile("v([0-9]+\.[0-9]+\.[0-9]+)+")
    match = pattern.search(version_with_commit)
    if match is not None:
        return match.group(1)
    else:
        raise ValueError(f"{version_with_commit} does not contain solc version in proper format")


def change_pragma(initial_contract: str, pragma_name: str = "0.8.17"):
    pattern = re.compile("pragma solidity .*?;")
    contract_with_pragma = re.sub(pattern, f"pragma solidity ^{pragma_name};",initial_contract)
    return contract_with_pragma


def compile_source_code(source_code_plain: str, contract_address: str, file_path: str):
    fd, tmp_file = tempfile.mkstemp()

    with open(tmp_file, 'w') as f:
        f.write(source_code_plain)

    command = f"solc --combined-json asm --optimize --pretty-json {tmp_file}"
    output, error = run_command(command)
    # print(command)

    if "Error:" in error:
        print(f"Error in {contract_address}")
        error_files.append({"file": contract_address, "reason": error, "output": output})
    else:
        if error != "":
            print(f"Warning in Contract {contract_address}")
            print(error)
            print("")
        with open(file_path, 'w') as f:
            f.write(output)

    os.close(fd)
    os.remove(tmp_file)


def compile_json_input(source_code_dict: Dict[str, Any], contract_address: str, file_path: str):
    # Optimizer enabled with default number of runs
    optimization_settings = {"enabled": True,  'runs': 200}

    # Output selection is legacyAssembly
    output_selection = {'*': {'*': ['evm.legacyAssembly']}}

    source_code_dict["settings"]["optimizer"] = optimization_settings
    source_code_dict["settings"]["outputSelection"] = output_selection

    # Uncomment to activate via-ir optimization
    # source_code_dict["settings"]["viaIR"] = True

    fd, tmp_file = tempfile.mkstemp()

    with open(tmp_file, 'w') as f:
        f.write(json.dumps(source_code_dict))

    command = f"solc --standard-json {tmp_file}"
    output, error = run_command(command)
    # print(command)

    # Check no field errors appear when parsing as a json
    if "errors" in json.loads(output):
        error_files.append({"file": contract_address, "reason": error, "output": output})
    else:
        if error != "":
            print(f"Warning in Contract {contract_address}")
            print(error)
            print("")
        with open(file_path, 'w') as f:
            f.write(output)

    os.close(fd)
    os.remove(tmp_file)


if __name__ == "__main__":
    etherscan_output_folder, final_folder = sys.argv[1], sys.argv[2]

    final_folder_path = Path(final_folder)

    # Create repo (even if exists)
    final_folder_path.mkdir(parents=True, exist_ok=True)

    error_files = []
    current = 0

    for etherscan_json_file in glob.glob(f"{etherscan_output_folder}/*.json"):

        address = etherscan_json_file.split("/")[-1][:-5]

        # Load file
        with open(etherscan_json_file, 'r') as f:
            etherscan_info = json.load(f)

        json_solc_path = str(final_folder_path.joinpath(f"{address}.json"))

        source_code = etherscan_info[0]["SourceCode"]
        print(address, etherscan_info[0]["CompilerVersion"])

        # Directly change all the pragmas over the string representation directly
        source_code = change_pragma(source_code)

        try:
            code_dict = json.loads(source_code[1:-1])
            compile_json_input(code_dict, address, json_solc_path)
        except:
            compile_source_code(source_code, address, json_solc_path)

    pd.DataFrame(error_files).to_csv(final_folder_path.joinpath(f'log.csv').resolve())
