import os
import resource
import shlex
import sys
import json
import re
# from global_params.paths import evmx
from .bcode import ByteCode
from .enc import Encoding
from .options import Options
from .oracle import Optimizer
from typing import Dict, Any, Tuple, List
from multiprocessing import Process
from contextlib import redirect_stdout
import tempfile
import signal
import resource
import subprocess

def memory_limit():
    """Limit max memory usage for artifact evaluation"""
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (12000000000, hard))

def initialize_options(parsed_args, language: str) -> Options:
    if language == "evm":
        # Assume the options correspond to the command line
        # python -u evmx.py -vvvv -o len -a sat -A -e pw -s g3 file.json
        # Last arg is empty, simulating the corresponding file name that is not needed
        if parsed_args.size:
            crit_arg, sat_engine = 'size', 'rc2'
        elif parsed_args.length:
            crit_arg, sat_engine = 'len', 'sat'
        else:
            crit_arg, sat_engine = 'gas', 'rc2'

        sat_engine = sat_engine if not parsed_args.external else 'nuwls-c'

        parsed_options = ['-vvv', '-o', crit_arg, '-a', sat_engine, '--config', parsed_args.config_sat, '-e', 'pw',
                          '-s', 'g3', '-i' if parsed_args.initial_sat or parsed_args.initial_block else '']
    elif language == "wasm":

        sat_engine = "sat" # if not parsed_args.external else 'nuwls-c'

        parsed_options = ['-vvv', '-o', 'len', '-a', sat_engine, '--config', parsed_args.config_sat, '-e', 'pw',
                          '-s', 'g3', '-w']
    else:
        raise ValueError(f"Stack language {language} not recognized")
    options = Options(parsed_options)

    if getattr(parsed_args, 'quantum', False):
        options.approach = getattr(parsed_args, 'quantum_approach', 'qaoa')
        options.quantum_backend = getattr(parsed_args, 'quantum_backend', 'simulator')
        options.quantum_token = getattr(parsed_args, 'quantum_token', None)
        options.qaoa_layers = getattr(parsed_args, 'qaoa_layers', 1)
        options.qaoa_optimizer = getattr(parsed_args, 'qaoa_optimizer', 'COBYLA')
        options.qaoa_max_iter = getattr(parsed_args, 'qaoa_max_iter', 10)
        options.shots = getattr(parsed_args, 'shots', 2048)
        options.num_reads = getattr(parsed_args, 'num_reads', 1000)
        options.annealing_time = getattr(parsed_args, 'annealing_time', 20.0)
        options.chain_strength = getattr(parsed_args, 'chain_strength', None)
        options.use_gpu = getattr(parsed_args, 'use_gpu', False)
        options.quantum_timeout = getattr(parsed_args, 'quantum_timeout', 300.0)
        options.qubo_penalty = getattr(parsed_args, 'qubo_penalty', None)
        options.qubo_var_limit = getattr(parsed_args, 'qubo_var_limit', 200)
        options.qubo_var_limit_gpu = getattr(parsed_args, 'qubo_var_limit_gpu', 5000)
        options.timeout_multiplier = getattr(parsed_args, 'timeout_multiplier', 3.0)
        options.gpu_device_id = getattr(parsed_args, '_gpu_device_id', 0)

    return options


_quantum_modules_preloaded = False

def preload_quantum_modules(approach='annealing', use_gpu=False):
    """Pre-import quantum modules in the parent process.

    Since multiprocessing.Process uses fork() on Linux, child processes
    inherit the already-imported modules, eliminating ~0.5s import overhead
    per block.  Call this once before the per-block optimisation loop.
    """
    global _quantum_modules_preloaded
    if _quantum_modules_preloaded:
        return
    try:
        from quantum.wcnf_to_qubo import wcnf_to_qubo          # noqa: F401
        from quantum.config import QuantumConfig                # noqa: F401
        from quantum.solution_decoder import decode_qubo_to_model, verify_model  # noqa: F401
        import dimod                                            # noqa: F401
        if approach == 'annealing':
            from quantum.annealing_solver import AnnealingSolver # noqa: F401
            import neal                                         # noqa: F401
            if use_gpu:
                import torch                                    # noqa: F401
                import simulated_bifurcation                    # noqa: F401
        elif approach == 'qaoa':
            from quantum.qaoa_solver import QAOASolver          # noqa: F401
        _quantum_modules_preloaded = True
    except ImportError:
        pass


def run_optimizer(json_file, options, tmp_file):
    memory_limit()
    try:
        bcode = ByteCode(options, from_dict=json_file)

        if options.mlen:
            bcode.mlen = options.mlen
        if options.sksz:
            bcode.sksz = options.sksz
        options.verbose = 0
        enc = Encoding(bcode, options)

        options.verbose = 3
        with open(tmp_file, 'w') as tmp, redirect_stdout(tmp), Optimizer(enc, enc.vpool, options) as opt:
            model = opt.compute()
    except BaseException as e:
        print(str(e), flush=True)





def evmx_with_json(json_file: Dict[str, Any], timeout: float, parsed_args, language: str) -> Tuple[str, float]:
    options = initialize_options(parsed_args, language)

    if getattr(parsed_args, 'quantum', False):
        preload_quantum_modules(
            approach=getattr(parsed_args, 'quantum_approach', 'annealing'),
            use_gpu=getattr(parsed_args, 'use_gpu', False),
        )

    fd, tmp_file = tempfile.mkstemp()

    try:
        import time as _time
        wall_start = _time.time()

        p = Process(target=run_optimizer, args=(json_file, options, tmp_file))
        p.start()
        p.join(timeout)

        if p.is_alive():
            p.terminate()
            p.join()

        # Use wall time for consistent measurement across all approaches
        total_time = _time.time() - wall_start

        with open(tmp_file, 'r') as file:
            msg = file.read()
    finally:
        os.close(fd)
        os.remove(tmp_file)

    return msg, total_time


def find_best_seq(msg: str) -> List[str]:
    rev_lines = reversed(msg.splitlines())
    for line in rev_lines:
        seq_match = re.search(re.compile('c len \d* program: (.+)'), line)
        if seq_match is not None:
            return [elem for elem in seq_match.group(1).split(',') if elem != '']

    return []


def process_msg_process(msg: str) -> Tuple[List[str], str]:
    # Msg is initially assigned to ERROR. If it keeps that way or when reading, the file is empty an error have occurred.
    if msg == 'ERROR':
        return [], 'error'

    elif msg == '':
        return [], 'no_model'

    seq = find_best_seq(msg)

    # Unsat situation: exception caught with the error message:
    # local variable 'model' referenced before assignment
    if 'referenced before assignment' in msg:
        optimization_outcome = 'unsat'
    elif seq == []:
        optimization_outcome = 'no_model'
    elif 'Optimal' in msg:
        optimization_outcome = 'optimal'
    else:
        optimization_outcome = 'non_optimal'

    # No line contains a solution
    return seq, optimization_outcome


def process_msg_subprocess(msg: str, timelimit: bool) -> Tuple[List[str], str]:
    # Msg is initially assigned to ERROR. If it keeps that way or when reading, the file is empty an error have occurred.
    if msg == 'ERROR' or msg == '':
        return [], 'error'

    seq = find_best_seq(msg)

    # Unsat situation: exception caught with the error message:
    # local variable 'model' referenced before assignment
    if 'referenced before assignment' in msg:
        optimization_outcome = 'unsat'
    elif seq == []:
        optimization_outcome = 'no_model'
    elif timelimit:
        optimization_outcome = 'optimal'
    elif not timelimit:
        optimization_outcome = 'non_optimal'
    else:
        raise ValueError('Msg should contain either "Optimal" or "Not optimal"')

    # No line contains a solution
    return seq, optimization_outcome


# def evmx_from_sms_with_subprocess(json_file: Dict[str, Any], timeout: float) -> Tuple[List[str], str, float]:
#     # msg, final_time = evmx_with_json(json_file, timeout)
#     fd, tmp_file = tempfile.mkstemp('.json')
#     os.close(fd)
#     with open(tmp_file, 'w') as f:
#         f.write(json.dumps(json_file))
#     msg, timelimit, final_time = run_and_measure_command(f'python3 -u {evmx} -vvvv -o len -a sat -A -e pw -s g3 {tmp_file}', timeout)
#     os.remove(tmp_file)
#     return *process_msg_subprocess(msg, timelimit), final_time


def evmx_from_sms_with_process(json_file: Dict[str, Any], timeout: float, parsed_args, language: str) -> Tuple[List[str], str, float]:
    msg, final_time = evmx_with_json(json_file, timeout, parsed_args, language)
    return *process_msg_process(msg), final_time


def evmx_from_sms(json_file: Dict[str, Any], timeout: float, parsed_args, language: str) -> Tuple[List[str], str, float]:
    return evmx_from_sms_with_process(json_file, timeout, parsed_args, language)
    # return evmx_from_sms_with_subprocess(json_file, timeout)




def id_to_asm_bytecode(instr_id: str, uf_instrs: Dict[str, Dict[str, Any]]) -> str:
    if instr_id in uf_instrs:
        associated_instr = uf_instrs[instr_id]
        opc = associated_instr['disasm']

        # Special PUSH cases that were transformed to decimal are analyzed separately
        if opc == "PUSH" or opc == "PUSH [tag]" or opc == "PUSH data" or opc == "PUSHIMMUTABLE":
            value = hex(int(associated_instr['value'][0]))[2:]
            return f'{opc} {value}'
        else:
            return f'{opc} {associated_instr["value"][0]}' if 'value' in associated_instr else opc

    else:
        # The id is the instruction itself
        return instr_id


def opcode_seq_from_id_seq(id_seq: List[str], instrs: List[Dict[str, Any]]) -> List[str]:
    instr_id_to_instr = {instr['id']: instr for instr in instrs}
    return [id_to_asm_bytecode(instr_id, instr_id_to_instr) for instr_id in id_seq if instr_id != 'NOP']


def optimize_evmx(sms, timeout) -> Tuple[str, float, List[str]]:
    # There was an error when initializing the optimizer
    id_seq, optimization_outcome, time = evmx_from_sms(sms, timeout)
    return optimization_outcome, time, opcode_seq_from_id_seq(id_seq, sms['user_instrs'])


if __name__ == '__main__':
    json_file = sys.argv[1]
    timeout = float(sys.argv[2])

    with open(json_file, 'r') as path:
        old_sms = json.load(path)

    solution = optimize_evmx(old_sms, timeout)

    print('Initial solution')
    print(solution)
