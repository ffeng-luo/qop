"""GPU batch QUBO solver using Simulated Bifurcation.

Solves multiple independent QUBO problems in a single GPU call by packing
them into a block-diagonal matrix.  This amortises GPU kernel launch
overhead across many small problems that would individually be too small
to benefit from GPU parallelism.
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

QuboDict = Dict[Tuple[int, int], float]


def batch_solve_gpu(
    problems: List[Tuple[QuboDict, float, int]],
    num_reads: int = 100,
) -> List[Dict[int, int]]:
    """Solve multiple QUBO problems in one GPU SB call.

    Parameters
    ----------
    problems : list of (Q, offset, num_vars)
        Each element is a QUBO problem: sparse matrix dict, energy offset,
        and number of binary variables.
    num_reads : int
        Number of SB agents (parallel samples).

    Returns
    -------
    list of dict
        One solution dict ``{var_index: 0|1}`` per input problem.
    """
    import torch
    import simulated_bifurcation as sb

    if not problems:
        return []

    # --- Build block-diagonal matrix ---
    # Total size = sum of all num_vars
    sizes = [nv for _, _, nv in problems]
    total = sum(sizes)
    offsets_list: List[int] = []
    acc = 0
    for s in sizes:
        offsets_list.append(acc)
        acc += s

    matrix = torch.zeros((total, total), dtype=torch.float64)
    vector = torch.zeros(total, dtype=torch.float64)

    for idx, (Q, _offset, nv) in enumerate(problems):
        base = offsets_list[idx]
        for (i, j), coeff in Q.items():
            gi, gj = base + i, base + j
            if i == j:
                vector[gi] += coeff
            else:
                matrix[gi, gj] += coeff / 2.0
                matrix[gj, gi] += coeff / 2.0

    # --- Solve ---
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    best_vector, _energy = sb.minimize(
        matrix,
        vector,
        domain='binary',
        agents=num_reads,
        device=device,
        best_only=True,
    )

    # --- Unpack solutions ---
    results: List[Dict[int, int]] = []
    for idx, (_, _, nv) in enumerate(problems):
        base = offsets_list[idx]
        sol = {}
        for i in range(nv):
            sol[i] = int(best_vector[base + i].item())
        results.append(sol)

    return results
