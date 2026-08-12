from evmopt.dzn_api import dzn_optimization_from_sms
from evmopt.evmx.evmx_api import evmx_from_sms
from smt_encoding.complete_encoding.synthesis_full_encoding import SMS_T
from global_params.paths import mzn_path, dzn_generation_path
from smt_encoding.solver.solver import OptimizeOutcome
from sfs_generator.asm_bytecode import AsmBytecode
from evm.greedy.block_generation import greedy_from_json
import resource
from typing import List, Tuple, Dict, Any
import tempfile
import json
import os
from multiprocessing import Process
import global_params.paths as paths

def evmx_opt_outcome_to_gasol(opt_outcome: str) -> OptimizeOutcome:
    if opt_outcome == 'unsat':
        return OptimizeOutcome.unsat
    if opt_outcome == 'error':
        return OptimizeOutcome.error
    elif opt_outcome == 'no_model':
        return OptimizeOutcome.no_model
    elif opt_outcome == 'non_optimal':
        return OptimizeOutcome.non_optimal
    elif opt_outcome == 'optimal':
        return OptimizeOutcome.optimal
    raise ValueError(f'{opt_outcome} not recognized')


def id_to_asm_bytecode(uf_instrs: Dict[str, Dict[str, Any]], instr_id: str) -> AsmBytecode:
    # AsmBytecode(-1, -1, -1, , )
    if instr_id in uf_instrs:
        associated_instr = uf_instrs[instr_id]

        # Special PUSH cases that were transformed to decimal are analyzed separately
        if associated_instr['disasm'] == "PUSH" or associated_instr['disasm'] == "PUSH data" \
                or associated_instr['disasm'] == "PUSHIMMUTABLE":
            value = hex(int(associated_instr['value'][0]))[2:]
            return AsmBytecode(-1, -1, -1, associated_instr['disasm'], value)
        else:
            return AsmBytecode(-1, -1, -1, associated_instr['disasm'],
                               None if 'value' not in associated_instr else associated_instr['value'][0])

    else:
        # The id is the instruction itself
        return AsmBytecode(-1, -1, -1, instr_id, None)


def id_seq_to_asm_bytecode(uf_instrs: Dict[str, Dict[str, Any]], id_seq: List[str]) -> List[AsmBytecode]:
    return [id_to_asm_bytecode(uf_instrs, instr_id) for instr_id in id_seq if instr_id != 'NOP']


def gasol_optimization_output_from_representation(id_seq: List[str], optimization_outcome: str,
                                                  time: float, instr_id_to_instr) -> Tuple[OptimizeOutcome, float, List[AsmBytecode]]:
    gasol_opt_outcome = evmx_opt_outcome_to_gasol(optimization_outcome)

    asm_seq = id_seq_to_asm_bytecode(instr_id_to_instr, id_seq)
    return gasol_opt_outcome, time, asm_seq


def evmx_to_gasol(sms: SMS_T, timeout: float, parsed_args) -> Tuple[OptimizeOutcome, float, List[AsmBytecode]]:
    # There was an error when initializing the optimizer
    id_seq, optimization_outcome, time = evmx_from_sms(sms, timeout, parsed_args, "evm")
    instr_id_to_instr = {instr['id']: instr for instr in sms['user_instrs']}
    return gasol_optimization_output_from_representation(id_seq, optimization_outcome, time, instr_id_to_instr)


def dzn_to_gasol(sms:SMS_T, timeout: float, parsed_args) -> Tuple[OptimizeOutcome, float, List[AsmBytecode]]:
    id_seq, optimization_outcome, time = dzn_optimization_from_sms(sms, timeout, mzn_path, dzn_generation_path,
                                                                   parsed_args)
    instr_id_to_instr = {instr['id']: instr for instr in sms['user_instrs']}
    return gasol_optimization_output_from_representation(id_seq, optimization_outcome, time, instr_id_to_instr)


def invoke_greedy(sms:SMS_T, timeout:float, file: str) -> Tuple[OptimizeOutcome, float, List[AsmBytecode]]:
    try:
        greedy_json, _, _, resids, error = greedy_from_json(sms)
        error = 0
    except:
        error = 1
    greedy_info = {"e": error, "ids": resids}
    with open(file, 'w') as f:
        json.dump(greedy_info, f)

def greedy_to_gasol(sms: SMS_T, timeout: float):
    fd, tmp_file = tempfile.mkstemp(dir=paths.tmp_path)
    os.close(fd)

    try:
        usage_start = resource.getrusage(resource.RUSAGE_CHILDREN)
        p = Process(target=invoke_greedy, args=(sms, timeout, tmp_file))
        p.start()
        p.join(timeout)

        if p.is_alive():
            p.terminate()
            p.join()

        usage_stop = resource.getrusage(resource.RUSAGE_CHILDREN)
        total_time = usage_stop.ru_utime + usage_stop.ru_stime - usage_start.ru_utime - usage_start.ru_stime

        with open(tmp_file, 'r') as f:
            try:
                d = json.load(f)
                error = d["e"]
                resids = d["ids"]
                instr_id_to_instr = {instr['id']: instr for instr in greedy_json['user_instrs']}
                optimal_code = id_seq_to_asm_bytecode(instr_id_to_instr, resids)

            except:
                error = 1
                optimal_code = []
            
        optimization_outcome = OptimizeOutcome.error if error == 1 else OptimizeOutcome.non_optimal

    finally:
        os.remove(tmp_file)

    return optimization_outcome, total_time, optimal_code
