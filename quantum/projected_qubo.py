"""Projected QUBO construction over soft-clause decision variables.

Instead of converting the full WCNF to a large QUBO, this module projects
the optimization problem onto a small set of binary decision variables
(one per soft clause). QUBO coefficients are derived from SAT feasibility
checks on the hard constraints.
"""

from __future__ import annotations
from typing import Dict, Tuple
from pysat.solvers import Solver


def build_projected_qubo(formula):
    """Build a QUBO over soft-clause decision variables.

    Each variable y_i corresponds to soft clause i:
      y_i = 1  =>  clause i is relaxed (unsatisfied, incurs weight cost)
      y_i = 0  =>  clause i is enforced (must be satisfied)

    Returns (Q, offset, num_soft, soft_indices).
    """
    k = len(formula.soft)
    weights = formula.wght if formula.wght else [1] * k
    total_weight = sum(weights) + 1.0
    soft_lits = [cl[0] for cl in formula.soft]

    solver = Solver(name='g3', bootstrap_with=formula.hard, use_timer=False)
    for am in formula.atms:
        solver.add_atmost(am[0], am[1])

    # Individual feasibility
    individual_feasible = [False] * k
    for i in range(k):
        individual_feasible[i] = solver.solve(assumptions=[soft_lits[i]])

    # Pairwise feasibility
    pair_feasible = {}
    for i in range(k):
        if not individual_feasible[i]:
            continue
        for j in range(i + 1, k):
            if not individual_feasible[j]:
                continue
            pair_feasible[(i, j)] = solver.solve(
                assumptions=[soft_lits[i], soft_lits[j]])

    solver.delete()

    # Construct QUBO matrix
    Q: Dict[Tuple[int, int], float] = {}
    offset = 0.0

    for i in range(k):
        if not individual_feasible[i]:
            # Infeasible to enforce: penalise y_i = 0
            offset += total_weight
            Q[(i, i)] = Q.get((i, i), 0.0) + weights[i] - total_weight
        else:
            Q[(i, i)] = Q.get((i, i), 0.0) + weights[i]

    for (i, j), feasible in pair_feasible.items():
        if not feasible:
            # Infeasible to enforce both: penalise y_i = 0 AND y_j = 0
            offset += total_weight
            Q[(i, i)] = Q.get((i, i), 0.0) - total_weight
            Q[(j, j)] = Q.get((j, j), 0.0) - total_weight
            Q[(i, j)] = Q.get((i, j), 0.0) + total_weight

    return Q, offset, k, list(range(k))


def decode_projected_qubo(result, formula):
    """Decode a Projected QUBO solution to a full SAT model.

    Determines which soft clauses to enforce based on the QUBO solution,
    then solves the hard constraints with those assumptions to obtain a
    complete variable assignment.

    Returns (model, relaxed) where relaxed is the list of relaxed clause indices.
    """
    k = len(formula.soft)
    soft_lits = [cl[0] for cl in formula.soft]

    enforced = []
    relaxed = []
    for i in range(k):
        if result.get(i, 1) == 0:
            enforced.append(i)
        else:
            relaxed.append(i)

    assumptions = [soft_lits[i] for i in enforced]
    solver = Solver(name='g3', bootstrap_with=formula.hard, use_timer=False)
    for am in formula.atms:
        solver.add_atmost(am[0], am[1])

    feasible = solver.solve(assumptions=assumptions)
    model = solver.get_model() if feasible else None

    if not feasible:
        # Greedy repair: drop cheapest enforced clauses until feasible
        for idx in sorted(enforced, key=lambda i: formula.wght[i] if formula.wght else 1):
            enforced.remove(idx)
            relaxed.append(idx)
            assumptions = [soft_lits[i] for i in enforced]
            feasible = solver.solve(assumptions=assumptions)
            if feasible:
                model = solver.get_model()
                break

    if not feasible:
        feasible = solver.solve(assumptions=[])
        model = solver.get_model() if feasible else None
        relaxed = list(range(k))

    solver.delete()

    if model is None:
        return None, relaxed

    assigned = set(abs(v) for v in model)
    for v in range(1, formula.nv + 1):
        if v not in assigned:
            model.append(-v)
    model = sorted(model, key=lambda x: abs(x))

    return model, relaxed
