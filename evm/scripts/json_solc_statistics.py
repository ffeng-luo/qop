import collections
import sys
import pandas as pd
import json
import glob
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from gasol_asm import AsmBytecode, AsmBlock, generate_block_from_plain_instructions, parse_asm
from sfs_generator.asm_bytecode import get_push_number_hex
from typing import List
import global_params.constants as constants
from pathlib import Path
from typing import Dict

def sum_blocks_size(blocks_size: List[AsmBlock]):
    return sum(block.bytes_required for block in blocks_size)

def sum_blocks_gas(blocks_gas: List[AsmBlock]):
    return sum(block.gas_spent for block in blocks_gas)


def sum_blocks_length(blocks_length: List[AsmBlock]):
    return sum(block.length for block in blocks_length)


def address_to_deployed_contract(csv_file: str) -> Dict[str, str]:
    rows = pd.read_csv(csv_file).to_dict(orient='records')
    return {contract_row["ContractAddress"]: contract_row["ContractName"] for contract_row in rows}


if __name__ == "__main__":

    if len(sys.argv) != 4:
        raise ValueError('Wrong number of arguments. Expected path to folder with json solc files, csv file with'
                         'the deployed contracts and the csv file to store the results')

    files = glob.glob(f"{sys.argv[1]}/*.json_solc")
    address_dict = address_to_deployed_contract(sys.argv[2])

    # files = glob.glob(f"{sys.argv[1]}/*simplified/optimized/*.json_solc")
    # files = glob.glob(f"{sys.argv[1]}/*simplified/optimized/*.json_solc")
    rows = []
    for json_file in files:
        print(f"Analyzing {json_file}")
        json_file_name = json_file.split('/')[-1].split('.')[0]
        # category_folder = json_file.split('/')[-3]
        asm_contract = parse_asm(json_file)
        for contract in asm_contract.contracts:
            real_name = contract.contract_name.split(':')[-1]
            if contract.has_asm_field and real_name == address_dict[json_file_name]:
                row = {"name": contract.contract_name,
                       "address": json_file_name,
                       'init_code_size': sum_blocks_size(contract.init_code),
                       'init_code_gas': sum_blocks_gas(contract.init_code),
                       'init_code_length': sum_blocks_length(contract.init_code),
                       'init_code_basic_blocks': len(contract.init_code)}

                for data_id in contract.get_data_ids_with_code():
                    row[f'run_code_size_{data_id}'] = sum_blocks_size(contract.get_run_code(data_id))
                    row[f'run_code_gas_{data_id}'] = sum_blocks_gas(contract.get_run_code(data_id))
                    row[f'run_code_length_{data_id}'] = sum_blocks_length(contract.get_run_code(data_id))
                    row[f'run_code_basic_blocks_{data_id}'] = len(contract.get_run_code(data_id))

                rows.append(row)

    pd.DataFrame(rows).to_csv(sys.argv[3])