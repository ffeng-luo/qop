#!/usr/bin/env python3
"""
Test QUBO solving quality vs SAT on bankrun blocks.

Strategy: Patch the Optimizer to dump WCNF formulas during a Classical run,
then test QUBO solving on those formulas.

Usage: PYTHONPATH=/home/fengluo/qop python3 scripts/qubo_quality_test.py
"""
import sys, os
sys.path.insert(0, '/home/fengluo/qop')

import types as _types
for _mod in ('bottleneck', 'numexpr'):
    if _mod not in sys.modules:
        _m = _types.ModuleType(_mod); _m.__version__ = '0.0.0'; sys.modules[_mod] = _m

import time
import tempfile
import pickle

DUMP_DIR = '/tmp/qop_wcnf_dump'

def phase1_dump_formulas():
    """Run Classical on bankrun, dump every formula to disk."""
    os.makedirs(DUMP_DIR, exist_ok=True)
    
    # Monkey-patch Optimizer.__init__ to dump formulas
    from evmopt.evmx import oracle
    _orig_init = oracle.Optimizer.__init__
    _counter = [0]
    
    def _patched_init(self, encoding, vpool, options):
        _orig_init(self, encoding, vpool, options)
        # Dump the formula for later QUBO testing
        if hasattr(self, 'formula') and self.formula and len(self.formula.soft) >= 10 and self.formula.nv >= 15:
            idx = _counter[0]
            _counter[0] += 1
            path = os.path.join(DUMP_DIR, f'block_{idx:04d}.wcnf')
            self.formula.to_file(path)
    
    oracle.Optimizer.__init__ = _patched_init
    
    # Run Classical on bankrun
    print("Phase 1: Running Classical on bankrun to dump formulas...")
    import subprocess
    result = subprocess.run(
        [sys.executable, 'superstack.py', 'evm',
         'benchmarks/benchmark4_subset/0xf9bA05CcD54f8BfF8f01AAeE76f60a010b44DbDB.json_solc',
         '-c', 'bankrun', '--sat', '--length', '--ub-greedy', '-sat-config', 'all',
         '-csv', '/tmp/qop_classical_baseline.csv'],
        cwd='/home/fengluo/qop',
        capture_output=True, text=True, timeout=600,
        env={**os.environ, 'PYTHONPATH': '/home/fengluo/qop'}
    )
    print(f"Classical finished. Exit code: {result.returncode}")
    if result.returncode != 0:
        print("STDERR:", result.stderr[-500:] if result.stderr else "")
    
    # Restore original
    oracle.Optimizer.__init__ = _orig_init
    
    files = sorted(f for f in os.listdir(DUMP_DIR) if f.endswith('.wcnf'))
    print(f"Dumped {len(files)} formulas to {DUMP_DIR}")
    return files

def phase2_test_quality():
    """Test QUBO quality on dumped formulas."""
    from pysat.formula import WCNFPlus
    from pysat.solvers import Solver
    from pysat.examples.rc2 import RC2
    from quantum.wcnf_to_qubo import wcnf_to_qubo
    from quantum.solution_decoder import decode_qubo_to_model, verify_model
    from quantum.config import QuantumConfig
    from quantum.annealing_solver import AnnealingSolver

    files = sorted(f for f in os.listdir(DUMP_DIR) if f.endswith('.wcnf'))
    print(f"\nPhase 2: Testing QUBO quality on {len(files)} formulas")

    def compute_soft_cost(formula, model):
        model_set = set(model)
        cost = 0
        for clause, w in zip(formula.soft, formula.wght):
            if not any(lit in model_set for lit in clause):
                cost += w
        return cost

    def local_search(formula, model):
        model = list(model)
        model_set = set(model)
        all_vars = sorted(set(abs(v) for v in model))
        improved = True
        while improved:
            improved = False
            current_cost = compute_soft_cost(formula, model)
            for var in all_vars:
                if var in model_set:
                    new_lit = -var
                else:
                    new_lit = var
                candidate = [new_lit if abs(v) == var else v for v in model]
                if verify_model(candidate, formula):
                    new_cost = compute_soft_cost(formula, candidate)
                    if new_cost < current_cost:
                        model = candidate
                        model_set = set(model)
                        improved = True
                        break
        return model

    def solve_sat_iterative(formula):
        oracle = Solver(name='g3', bootstrap_with=formula.hard, use_timer=True)
        for am in formula.atms:
            oracle.add_atmost(am[0], am[1])
        soft = [cl[0] for cl in formula.soft]
        for l in soft:
            st, _ = oracle.propagate(assumptions=[l], phase_saving=2)
            if not st:
                oracle.add_clause([-l])
            else:
                break
        all_assumps = list(soft)
        while True:
            st = oracle.solve(assumptions=all_assumps)
            if st:
                model = oracle.get_model()
                oracle.delete()
                return model
            core = oracle.get_core()
            if not core:
                oracle.delete()
                return None
            for l in core:
                if l in all_assumps:
                    all_assumps.remove(l)

    def solve_qubo(formula, use_gpu, num_reads):
        penalty = float(sum(formula.wght)) + 1.0 if formula.wght else 10.0
        qubo_data = wcnf_to_qubo(formula, penalty=penalty)
        Q, offset, var_map = qubo_data
        if Q:
            num_vars = max(max(i, j) for i, j in Q.keys()) + 1
        else:
            num_vars = len(var_map)

        config = QuantumConfig(backend='simulator', num_reads=num_reads, use_gpu=use_gpu)
        solver = AnnealingSolver(config)
        t0 = time.time()
        result = solver.solve(Q, offset, num_vars)
        solve_time = time.time() - t0
        model = decode_qubo_to_model(result, var_map)

        if not verify_model(model, formula):
            return None, None, solve_time, num_vars

        model = local_search(formula, model)
        cost = compute_soft_cost(formula, model)
        return model, cost, solve_time, num_vars

    # Bucket results by QUBO variable count
    buckets = {
        '≤100': (0, 100),
        '101-500': (101, 500),
        '501-1000': (501, 1000),
        '1001-2000': (1001, 2000),
        '2001-5000': (2001, 5000),
        '5001+': (5001, 999999),
    }
    
    stats = {b: {'total': 0, 'cpu_match': 0, 'gpu_match': 0, 'cpu_infeasible': 0, 'gpu_infeasible': 0} 
             for b in buckets}
    
    worse_blocks = []

    for fi, fname in enumerate(files):
        formula = WCNFPlus()
        formula.from_file(os.path.join(DUMP_DIR, fname))

        # SAT baseline
        sat_model = solve_sat_iterative(formula)
        if sat_model is None:
            continue
        sat_cost = compute_soft_cost(formula, sat_model)

        # QUBO conversion
        penalty = float(sum(formula.wght)) + 1.0 if formula.wght else 10.0
        qubo_data = wcnf_to_qubo(formula, penalty=penalty)
        Q, offset, var_map = qubo_data
        if Q:
            qv = max(max(i, j) for i, j in Q.keys()) + 1
        else:
            qv = len(var_map)

        # Find bucket
        bucket = None
        for bname, (lo, hi) in buckets.items():
            if lo <= qv <= hi:
                bucket = bname
                break
        if bucket is None:
            continue
        stats[bucket]['total'] += 1

        # CPU Neal (num_reads=100)
        _, cpu_cost, cpu_t, _ = solve_qubo(formula, use_gpu=False, num_reads=100)
        if cpu_cost is None:
            stats[bucket]['cpu_infeasible'] += 1
        elif cpu_cost <= sat_cost:
            stats[bucket]['cpu_match'] += 1
        else:
            worse_blocks.append(('CPU', fname, qv, cpu_cost, sat_cost))

        # GPU SB (num_reads=100)
        _, gpu_cost, gpu_t, _ = solve_qubo(formula, use_gpu=True, num_reads=100)
        if gpu_cost is None:
            stats[bucket]['gpu_infeasible'] += 1
        elif gpu_cost <= sat_cost:
            stats[bucket]['gpu_match'] += 1
        else:
            worse_blocks.append(('GPU', fname, qv, gpu_cost, sat_cost))

        if (fi + 1) % 20 == 0:
            print(f"  Progress: {fi+1}/{len(files)}")

    # Print results
    print(f"\n{'Bucket':<12s} {'Total':>5s} {'CPU≤SAT':>8s} {'CPU_inf':>8s} {'GPU≤SAT':>8s} {'GPU_inf':>8s}")
    print('-' * 55)
    for bname in buckets:
        s = stats[bname]
        if s['total'] == 0:
            continue
        cpu_ok = f"{s['cpu_match']}/{s['total']}"
        gpu_ok = f"{s['gpu_match']}/{s['total']}"
        print(f"{bname:<12s} {s['total']:5d} {cpu_ok:>8s} {s['cpu_infeasible']:>8d} {gpu_ok:>8s} {s['gpu_infeasible']:>8d}")

    if worse_blocks:
        print(f"\nBlocks where QUBO was worse than SAT ({len(worse_blocks)}):")
        for method, fname, qv, q_cost, s_cost in worse_blocks:
            print(f"  [{method}] {fname}: qv={qv}, qubo_cost={q_cost}, sat_cost={s_cost}, delta=+{q_cost-s_cost}")
    else:
        print("\nAll QUBO solutions matched or beat SAT quality!")

if __name__ == '__main__':
    if os.path.exists(DUMP_DIR) and any(f.endswith('.wcnf') for f in os.listdir(DUMP_DIR)):
        print(f"Found existing formulas in {DUMP_DIR}, skipping Phase 1.")
        phase2_test_quality()
    else:
        phase1_dump_formulas()
        phase2_test_quality()
