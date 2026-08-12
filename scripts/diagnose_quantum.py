#!/usr/bin/env python3
"""
Diagnostic script: for each block in a benchmark contract, capture:
  - WCNF formula statistics (variables, hard/soft clauses, weights)
  - QUBO statistics after conversion (variables, entries)
  - Classical optimal cost (via RC2)
  - Quantum solver cost (annealing + QAOA)
  - Whether quantum solution is optimal
  - Penalty scaling
"""
import sys, json, time
sys.path.insert(0, '/home/fengluo/qop')
sys.path.insert(0, '/home/fengluo/qop/evm')
sys.path.insert(0, '/home/fengluo/qop/evm/evmopt/evmx')

import warnings
warnings.filterwarnings('ignore')

from pysat.examples.rc2 import RC2
from quantum.wcnf_to_qubo import wcnf_to_qubo, evaluate_qubo
from quantum.solution_decoder import decode_qubo_to_model, verify_model
from quantum.annealing_solver import AnnealingSolver
from quantum.qaoa_solver import QAOASolver
from quantum.config import QuantumConfig

# ---------------------------------------------------------------
# Hook into the block optimization pipeline
# ---------------------------------------------------------------
from evmopt.evmx.options import Options
from evmopt.evmx.oracle import Optimizer

block_records = []

_orig_init = Optimizer.__init__

def patched_init(self, encoding, vpool, options):
    _orig_init(self, encoding, vpool, options)
    formula = encoding.formula
    if options.approach in ('qaoa', 'annealing'):
        penalty = max(10.0, sum(formula.wght)*10) if formula.wght else 100.0
        Q, offset, var_map = wcnf_to_qubo(formula, penalty=penalty)

        # Classical optimal via RC2
        rc2 = RC2(formula, solver='g3')
        cls_model = rc2.compute()
        cls_cost = rc2.cost   # sum of violated soft weights
        rc2.delete()

        # Quantum solve
        cfg_ann = QuantumConfig(backend='simulator', num_reads=1000)
        solver = AnnealingSolver(cfg_ann)
        t0 = time.perf_counter()
        q_result = solver.solve(Q, offset, len(var_map))
        q_time = time.perf_counter() - t0
        q_model = decode_qubo_to_model(q_result, var_map)
        q_valid = verify_model(q_model, formula)

        # Compute quantum soft cost (sum of violated soft weights)
        if q_valid:
            q_viol_cost = sum(
                w for cl, w in zip(formula.soft, formula.wght)
                if not any(l in q_model for l in cl)
            )
        else:
            q_viol_cost = None

        block_records.append({
            'orig_vars': formula.nv,
            'hard_clauses': len(formula.hard),
            'soft_clauses': len(formula.soft),
            'max_clause_len': max((len(c) for c in formula.hard), default=0),
            'weights': list(formula.wght),
            'penalty': penalty,
            'qubo_vars': len(var_map),
            'qubo_entries': len(Q),
            'cls_cost': cls_cost,
            'q_cost': q_viol_cost,
            'q_valid': q_valid,
            'q_time': round(q_time, 3),
            'is_optimal': q_valid and (q_viol_cost == cls_cost),
        })

Optimizer.__init__ = patched_init

# ---------------------------------------------------------------
# Run pipeline on Example contract
# ---------------------------------------------------------------
import subprocess

result = subprocess.run([
    sys.executable, '/home/fengluo/qop/superstack.py', 'evm',
    '/home/fengluo/qop/benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc',
    '-c', 'Example', '--sat', '--length', '--ub-greedy', '-sat-config', 'all',
    '--quantum', '--quantum-approach', 'annealing', '--quantum-backend', 'simulator',
    '-csv', '/tmp/diag_final.csv', '-o', '/tmp/diag_final.json_solc',
], capture_output=True, text=True,
   cwd='/home/fengluo/qop', timeout=300)

# This won't work because subprocess doesn't share the patched code.
# Instead, run the diagnostic inline by importing the sfs files directly.
print("NOTE: subprocess won't share patches. Running inline diagnostic instead.")
print()

# ---------------------------------------------------------------
# Inline diagnostic: load SFS JSON blocks directly
# ---------------------------------------------------------------
from evmopt.evmx.bcode import ByteCode
from evmopt.evmx.enc import Encoding

def diagnose_formula(formula, block_name):
    """Diagnose one WCNFPlus formula."""
    if not formula.soft:
        print(f"  {block_name}: no soft clauses, skipping")
        return

    penalty = max(10.0, sum(formula.wght)*10) if formula.wght else 100.0
    Q, offset, var_map = wcnf_to_qubo(formula, penalty=penalty)

    # Classical optimal
    rc2 = RC2(formula, solver='g3')
    cls_model = rc2.compute()
    cls_cost = rc2.cost
    rc2.delete()

    # Annealing solve
    cfg = QuantumConfig(backend='simulator', num_reads=2000)
    solver = AnnealingSolver(cfg)
    t0 = time.perf_counter()
    q_result = solver.solve(Q, offset, len(var_map))
    q_time = time.perf_counter() - t0
    q_model = decode_qubo_to_model(q_result, var_map)
    q_valid = verify_model(q_model, formula)

    q_cost = None
    if q_valid:
        q_cost = sum(
            w for cl, w in zip(formula.soft, formula.wght)
            if not any(
                (l > 0 and l in q_model) or (l < 0 and l in q_model)
                for l in cl
            )
        )

    optimal = q_valid and (q_cost == cls_cost)
    max_cl = max((len(c) for c in formula.hard), default=0)

    print(f"Block: {block_name}")
    print(f"  WCNF  : {formula.nv} vars | {len(formula.hard)} hard (max_len={max_cl}) | {len(formula.soft)} soft")
    print(f"  Penalty: {penalty:.0f}  (sum_weights={sum(formula.wght)}, factor=x{penalty/sum(formula.wght):.0f})" if formula.wght else "")
    print(f"  QUBO  : {len(var_map)} vars ({len(var_map)/formula.nv:.1f}x expansion) | {len(Q)} entries")
    print(f"  Classical cost: {cls_cost}  (violated soft weight)")
    print(f"  Quantum cost  : {q_cost}  (valid={q_valid}, time={q_time:.2f}s)")
    print(f"  Optimal       : {'YES' if optimal else 'NO  <-- SUBOPTIMAL'}")
    print()
    return {
        'block': block_name, 'orig_vars': formula.nv, 'hard': len(formula.hard),
        'soft': len(formula.soft), 'max_clause_len': max_cl,
        'qubo_vars': len(var_map), 'expansion': round(len(var_map)/formula.nv, 1),
        'penalty': penalty, 'sum_weights': sum(formula.wght),
        'cls_cost': cls_cost, 'q_cost': q_cost, 'q_valid': q_valid,
        'q_time': q_time, 'optimal': optimal
    }


# Load the extended SFS files
import glob, os
from global_params import paths

ext_path = paths.json_extended_path
print(f"Looking for extended SFS files in: {ext_path}")

# First, generate them by running without quantum
result2 = subprocess.run([
    sys.executable, '/home/fengluo/qop/superstack.py', 'evm',
    '/home/fengluo/qop/benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc',
    '-c', 'Example', '--sat', '--length', '--ub-greedy', '-sat-config', 'all',
    '--intermediate',
    '-csv', '/tmp/diag_sfs.csv', '-o', '/tmp/diag_sfs.json_solc',
], capture_output=True, text=True, cwd='/home/fengluo/qop', timeout=120)

ext_files = sorted(glob.glob(f'{ext_path}/*.json'))
print(f"Found {len(ext_files)} extended SFS files")

records = []
for fpath in ext_files:
    block_name = os.path.basename(fpath).replace('_extended_input.json','')
    with open(fpath) as f:
        sfs = json.load(f)

    # Build formula for this SFS block
    try:
        opts_raw = ['-vvv','-o','len','-a','sat','--config','all','-e','pw','-s','g3']
        options = Options(opts_raw)
        bcode = ByteCode(options, from_dict=sfs)
        enc = Encoding(bcode, options)
        formula = enc.formula
        rec = diagnose_formula(formula, block_name)
        if rec:
            records.append(rec)
    except Exception as e:
        print(f"  {block_name}: ERROR {e}")

# Summary
if records:
    import pandas as pd
    df = pd.DataFrame(records)
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(df[['block','orig_vars','qubo_vars','expansion','cls_cost','q_cost','optimal']].to_string())
    print()
    print(f"Optimal rate: {df['optimal'].sum()}/{len(df)}")
    print(f"Avg QUBO expansion: {df['expansion'].mean():.1f}x")
    print(f"Total classical cost: {df['cls_cost'].sum()}")
    print(f"Total quantum cost:   {df['q_cost'].sum()}")
