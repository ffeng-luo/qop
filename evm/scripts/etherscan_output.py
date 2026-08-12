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
    csv_contracts, final_path = sys.argv[1], sys.argv[2]

    # Etherscan private key
    eth = Etherscan("KCKPNC7B44V3XJZT8K9J1XY52ZPE1XN4CS")

    # Create repo (even if exists)
    final_folder = Path(final_path)
    final_folder.mkdir(parents=True, exist_ok=True)

    etherscan_contract_rows = pd.read_csv(csv_contracts).to_dict(orient='records')

    for etherscan_contract_row in etherscan_contract_rows:
        contract_address = etherscan_contract_row["ContractAddress"]
        response_path = final_folder.joinpath(Path(f"{contract_address}.json"))

        if response_path.exists():
            continue
        try:
            etherscan_info = eth.get_contract_source_code(contract_address)
            print(f"Downloading {contract_address}")

            with open(response_path, 'w') as f:
                f.write(json.dumps(etherscan_info))
        except:
            print(f"Error parsing {contract_address}")
