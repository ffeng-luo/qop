from typing import List, Tuple, Dict, Any
import sys
import os
from argparse import Namespace

sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from sfs_generator.parser_asm import parse_blocks_from_plain_instructions
from gasol_asm import compare_asm_block_asm_format

def compare_instructions(instructions1: str, instructions2: str):
    blocks_file1 = parse_blocks_from_plain_instructions(instructions1)
    blocks_file2 = parse_blocks_from_plain_instructions(instructions2)

    assert(len(blocks_file1) == len(blocks_file2))
    assert(len(blocks_file1) <= 1)

    if len(blocks_file1) == 1:

        # These are the parsed args by default in GASOL. If you want to use a different setting to compare,
        # you need to change this object. The easiest way to infer which values you must use is executing GASOL
        # with the desired configuration and print parsed_args
        parsed_args = Namespace(ac_solver=False, at_most=False, backend=True, block=True, bound_class='none',
                                csv_path=None, debug_flag=False, direct=False, direct_timeout=False, empty=False,
                                encode_terms='uninterpreted_uf', input_path='in5.txt', intermediate=False, log=False,
                                log_path=None, log_stored_final=None, memory_encoding='direct',
                                no_output_before_pop=True, no_simp=False,
                                optimized_predictor_class='none', order_bounds=True, order_conflicts=True,
                                output_path=None, partition=False, pop_basic=True, push_basic=False, pushed_once=False,
                                size=False, solver='oms', storage=False, terminal=False, tout=100)

        comparison, reason = compare_asm_block_asm_format(blocks_file1[0], blocks_file2[0], parsed_args)

        if comparison:
            print('Blocks are equivalent')
        else:
            print('Blocks are not equivalent')
            print(f'Reason: {reason}')
    else:
        print('There are no opcodes to optimize')


def compare_instructions_from_files(file1: str, file2: str):
    with open(file1, "r") as f:
        instr1 = f.read()

    with open(file2, "r") as f:
        instr2 = f.read()

    print('')
    print(f'Comparing {file1} and {file2}...')
    print('')
    compare_instructions(instr1, instr2)


def compare_files_input():
    if len(sys.argv) != 3:
        raise ValueError('This script requires two files that include the code to compare')

    compare_instructions_from_files(sys.argv[1], sys.argv[2])

def compare_files_hierarchy():
    if len(sys.argv) != 2:
        raise ValueError('This script requires the path to the root folder')

    for contract_folder in [f.path for f in os.scandir(sys.argv[1]) if f.is_dir()]:
        for block_folder in [f.path for f in os.scandir(contract_folder) if f.is_dir()]:
            old_block = f'{block_folder}/prev.txt'
            new_block = f'{block_folder}/new.txt'
            compare_instructions_from_files(old_block, new_block)

if __name__ == "__main__":
    compare_files_input()
    # compare_files_hierarchy()