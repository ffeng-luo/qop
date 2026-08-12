import sys
import os
import re
import subprocess
import shlex
from pathlib import Path
import pandas as pd
from etherscan import Etherscan
import json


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


if __name__ == "__main__":
    flags = "--via-ir" if sys.argv[4] == "yul" else ""
    csv_options, sol_path, final_path, max_number = sys.argv[1], Path(sys.argv[2]).resolve(), \
        Path(sys.argv[3]).resolve(), int(sys.argv[5])

    # Etherscan private key
    eth = Etherscan("KCKPNC7B44V3XJZT8K9J1XY52ZPE1XN4CS")

    # Create repo (even if exists)
    Path(final_path).mkdir(parents=True, exist_ok=True)

    options = pd.read_csv(csv_options).to_dict(orient='records')

    error_files = []
    current = 0

    for compile_option in options:

        if current >= max_number:
            break
        contract_address = compile_option["address"]
        executable = get_executable(compile_option["version"])
        main_contract = compile_option["contract"]
        is_optimized = True if compile_option["is_optimized"] == 1 else False
        n_runs = int(compile_option["runs"])

        final_files = []
        contract_path = sol_path.joinpath(contract_address).resolve()
        if not contract_path.exists():
            print(f"{contract_address} does not exist!")
            continue
        final_file = final_path.joinpath(f'{contract_address}.json_solc').resolve()

        # Uncomment to obtain the sol file with the same name as its address
        final_f = f'"{contract_address}.sol"'

        # Uncomment to obtain all the sol files in the hierarchy
        # for prefix, _, files in os.walk(contract_path):
        #     for name in files:
        #         final_files.append(Path(os.path.join(prefix, name)))
        # final_f = ' '.join([f'"{str(file)}"' for file in final_files])

        # print(f"{executable} --optimize --combined-json asm {flags} {final_f} --pretty-json")

        # Change solc version to the one in executable use solc-select.

        # Just in case it isn't installed, install it (should produce no error)
        output1, error1 = run_command(f"solc-select install {executable}")

        # Use it afterward
        output2, error2 = run_command(f"solc-select use {executable}")

        optimized_options = f"--optimize --optimize-runs {n_runs}" if is_optimized else ""
        command = f"solc --combined-json asm {flags} {final_f} --pretty-json {optimized_options}"
        os.chdir(contract_path)

        output, error = run_command(command)

        if "Error:" in error:
            print(f"Error in {contract_address}")
            etherscan_info = eth.get_contract_source_code(contract_address)
            assert len(etherscan_info) == 1

            # Source code comes with extra {} that need to be removed
            source_code = etherscan_info[0]["SourceCode"][1:-1]
            input_json_code = json.loads(source_code)

            # with open()
            # json.dumps()
            error_files.append({"file": contract_address, "reason": error, "output": output})
        else:
            current += 1
            with open(final_file, 'w') as f:
                f.write(output)

        os.chdir(sol_path)

    pd.DataFrame(error_files).to_csv(final_path.joinpath(f'log.csv').resolve())
