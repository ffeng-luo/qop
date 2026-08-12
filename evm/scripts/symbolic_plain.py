from typing import List, Tuple, Dict, Any
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from sfs_generator.parser_asm import parse_blocks_from_plain_instructions
from sfs_generator.asm_block import AsmBlock
from sfs_generator.opcodes import get_opcode


def generate_sms_rep(asm_block : AsmBlock) -> Tuple[List[str], List[str]]:
    current_stack = [f's({i})' for i in range(asm_block.source_stack)]
    other_expressions = []
    for asm_bytecode in asm_block.instructions_to_optimize_bytecode():
        instr_name = asm_bytecode.disasm
        print(asm_bytecode.to_plain())
        print(current_stack)
        print(other_expressions)
        print("")
        if instr_name == "PUSH":
            current_stack.insert(0, str(int(asm_bytecode.value, 16)))
        elif instr_name.startswith("SWAP"):
            index = int(instr_name[4:])
            current_stack[0], current_stack[index] = current_stack[index], current_stack[0]
        elif instr_name.startswith("DUP"):
            index = int(instr_name[3:])
            current_stack.insert(0, current_stack[index - 1])
        elif instr_name == "POP":
            current_stack.pop(0)
        else:
            opcode_info = get_opcode(instr_name)
            operands = []
            for _ in range(opcode_info[1]):
                operands.append(current_stack[0])
                current_stack.pop(0)
            joined_operands = ','.join(operands)
            if opcode_info[2] == 0:
                other_expressions.append( f'{instr_name}({joined_operands})')
            elif instr_name == "KECCAK256":
                other_expressions.append(f'{instr_name}({joined_operands})')
                current_stack.insert(0, f'{instr_name}({joined_operands})')
            elif operands == []:
                current_stack.insert(0, instr_name)
            else:
                joined_operands = ','.join(operands)
                current_stack.insert(0, f'{instr_name}({joined_operands})')
    return current_stack, other_expressions


def generate_sms_from_instructions(instructions: str) -> List[Dict[str, Any]]:
    solutions = []
    blocks = parse_blocks_from_plain_instructions(instructions)
    for block in blocks:
        stack, other = generate_sms_rep(block)
        solutions.append({'id': block.block_name, 'stack': stack, 'other': other})
    return solutions

if __name__=="__main__":
    in_file = sys.argv[1]
    with open(in_file, 'r') as f:
        instructions = f.read()

    blocks = parse_blocks_from_plain_instructions(instructions)
    for block in blocks:
        print(generate_sms_rep(block))
        print("")
        print("")