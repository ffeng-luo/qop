import sys
import os
import glob
import subprocess
import shlex
from pathlib import Path
import pandas as pd


def run_command(cmd):
    solc_p = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE)
    outs, err = solc_p.communicate()
    return outs.decode(), err.decode()


if __name__ == "__main__":
    flags = "--via-ir" if sys.argv[4] == "yul" else ""
    executable, sol_path, final_path = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()

    # Create repo (even if exists)
    Path(final_path).mkdir(parents=True, exist_ok=True)

    error_files = []

    for contract_dir in os.listdir(sol_path):
        contract_address = str(contract_dir)
        final_files = []
        contract_path = sol_path.joinpath(contract_address).resolve()
        final_file = final_path.joinpath(f'{contract_address}.json_solc').resolve()

        # Uncomment to obtain the sol file with the same name as its address
        final_f = f'"{contract_address}.sol"'

        # Uncomment to obtain all the sol files in the hierarchy
        # for prefix, _, files in os.walk(contract_path):
        #     for name in files:
        #         final_files.append(Path(os.path.join(prefix, name)))
        # final_f = ' '.join([f'"{str(file)}"' for file in final_files])

        # print(f"{executable} --optimize --combined-json asm {flags} {final_f} --pretty-json")
        os.chdir(contract_path)
        output, error = run_command(f"{executable} --optimize --combined-json asm {flags} {final_f} --pretty-json")

        if "Error:" in error:
            print(f"Error in {contract_address}")
            error_files.append({"file": contract_address, "reason": error, "output": output})
        else:
            with open(final_file, 'w') as f:
                f.write(output)

        os.chdir(sol_path)

    pd.DataFrame(error_files).to_csv(final_path.joinpath(f'log.csv').resolve())
