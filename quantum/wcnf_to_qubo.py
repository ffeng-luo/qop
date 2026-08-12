"""Convert PySAT WCNFPlus formulas to QUBO (Quadratic Unconstrained Binary
Optimization) representations.

The mapping follows the standard SAT-to-QUBO reduction:
  - SAT variable x_i (1-based) maps to binary QUBO variable q_{i-1} in {0,1}.
  - Positive literal x_i  corresponds to q_{i-1}.
  - Negative literal ~x_i corresponds to (1 - q_{i-1}).
  - Each clause is converted into a penalty function that is zero when the
    clause is satisfied and positive otherwise.

For clauses with more than 2 literals, auxiliary variables are introduced via
the Rosenberg substitution to reduce higher-order penalty terms to quadratic
form while preserving exact equivalence.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple


def _literal_factor(lit: int) -> Tuple[int, int, int]:
    """Return (var_index, sign, const) for a literal's unsatisfied factor.

    The unsatisfied factor equals 1 when the literal is false and 0 when true:
      - Positive literal x_i  -> factor = (1 - q_{i-1}), sign=-1, const=1
      - Negative literal ~x_i -> factor = q_{i-1},        sign=+1, const=0

    Here var_index is 0-based.
    """
    var_idx = abs(lit) - 1
    if lit > 0:
        return (var_idx, -1, 1)
    else:
        return (var_idx, 1, 0)


def _two_literal_penalty(
    f1: Tuple[int, int, int], f2: Tuple[int, int, int]
) -> Tuple[Dict[Tuple[int, int], float], float]:
    """Compute the exact QUBO penalty for a 2-literal clause.

    The penalty is the product of two linear factors:
        (c1 + s1*q_v1) * (c2 + s2*q_v2)
    """
    v1, s1, c1 = f1
    v2, s2, c2 = f2

    Q: Dict[Tuple[int, int], float] = defaultdict(float)
    offset = float(c1 * c2)

    if v1 == v2:
        Q[(v1, v1)] += c1 * s2 + c2 * s1 + s1 * s2
    else:
        if c2 * s1 != 0:
            Q[(v1, v1)] += c2 * s1
        if c1 * s2 != 0:
            Q[(v2, v2)] += c1 * s2
        key = (min(v1, v2), max(v1, v2))
        if s1 * s2 != 0:
            Q[key] += s1 * s2

    return {k: v for k, v in Q.items() if v != 0.0}, offset


def _single_literal_penalty(
    f: Tuple[int, int, int],
) -> Tuple[Dict[Tuple[int, int], float], float]:
    """Compute the QUBO penalty for a single-literal clause."""
    v, s, c = f
    Q: Dict[Tuple[int, int], float] = {}
    if s != 0:
        Q[(v, v)] = float(s)
    return Q, float(c)


def clause_penalty(
    clause: List[int], num_vars: int
) -> Tuple[Dict[Tuple[int, int], float], float]:
    """Convert a single CNF clause into a QUBO penalty term.

    For a clause C = (l_1 v l_2 v ... v l_k), the penalty function P(C)
    equals 0 when C is satisfied and is positive when C is unsatisfied.

    For k <= 2 the product of unsatisfied factors is directly quadratic.
    For k >= 3, the product f_1 * f_2 * ... * f_k is reduced to quadratic
    form using the Rosenberg substitution: auxiliary variables z_i are
    introduced to represent intermediate products, and quadratic penalties
    enforce z_i = (previous product) * f_{i+1}.

    Parameters
    ----------
    clause : list[int]
        A CNF clause as a list of non-zero integers (1-based SAT variables).
    num_vars : int
        Total number of original SAT variables.  Auxiliary variables are
        allocated starting at this index.

    Returns
    -------
    Q : dict[(int, int), float]
        Upper-triangular QUBO coefficient dictionary with keys (i, j), i <= j.
    offset : float
        Constant energy offset.
    """
    k = len(clause)
    factors = [_literal_factor(lit) for lit in clause]

    if k == 0:
        return {}, 0.0
    if k == 1:
        return _single_literal_penalty(factors[0])
    if k == 2:
        return _two_literal_penalty(factors[0], factors[1])

    # --- k >= 3: Rosenberg reduction ---
    #
    # The clause penalty is prod(f_i) where f_i is the unsatisfied factor for
    # literal i.  We reduce this to quadratic form by chaining auxiliary
    # variables: z_0 = f_0 * f_1, z_i = z_{i-1} * f_{i+1}.
    #
    # Each z_i = a * b constraint is enforced by the Rosenberg penalty:
    #   R(z, a, b) = 3z + ab - 2az - 2bz
    # which equals 0 when z = a*b and is positive otherwise.
    #
    # The overall penalty is: z_{k-2} * f_{k-1} + M * sum(Rosenberg penalties)
    # where M is chosen large enough (M >= 2) to prevent cheating.

    Q: Dict[Tuple[int, int], float] = defaultdict(float)
    offset = 0.0
    M = 2.0  # Rosenberg penalty multiplier
    aux_idx = num_vars

    def _add(key: Tuple[int, int], val: float) -> None:
        Q[key] += val

    def _add_rosenberg(z: int, a: Tuple[int, int, int],
                       b: Tuple[int, int, int]) -> None:
        """Add M * R(z, a, b) to enforce z = a * b."""
        nonlocal offset
        va, sa, ca = a
        vb, sb, cb = b

        # 3z
        _add((z, z), 3.0 * M)

        # ab = (ca + sa*qa)(cb + sb*qb)
        offset += M * ca * cb
        if ca * sb != 0:
            _add((vb, vb), M * ca * sb)
        if cb * sa != 0:
            _add((va, va), M * cb * sa)
        if sa * sb != 0:
            if va == vb:
                _add((va, va), M * sa * sb)
            else:
                _add((min(va, vb), max(va, vb)), M * sa * sb)

        # -2az = -2(ca + sa*qa) * z
        if ca != 0:
            _add((z, z), -2.0 * M * ca)
        if sa != 0:
            if va == z:
                _add((z, z), -2.0 * M * sa)
            else:
                _add((min(va, z), max(va, z)), -2.0 * M * sa)

        # -2bz = -2(cb + sb*qb) * z
        if cb != 0:
            _add((z, z), -2.0 * M * cb)
        if sb != 0:
            if vb == z:
                _add((z, z), -2.0 * M * sb)
            else:
                _add((min(vb, z), max(vb, z)), -2.0 * M * sb)

    # z_0 = f_0 * f_1
    z_prev = aux_idx
    aux_idx += 1
    _add_rosenberg(z_prev, factors[0], factors[1])

    # z_i = z_{i-1} * f_{i+1} for i = 1, ..., k-3
    for i in range(2, k - 1):
        z_new = aux_idx
        aux_idx += 1
        z_prev_factor = (z_prev, 1, 0)  # bare binary variable as factor
        _add_rosenberg(z_new, z_prev_factor, factors[i])
        z_prev = z_new

    # Final term: z_prev * f_{k-1} is the clause penalty (quadratic)
    vl, sl, cl = factors[k - 1]
    if cl != 0:
        _add((z_prev, z_prev), float(cl))
    if sl != 0:
        if z_prev == vl:
            _add((z_prev, z_prev), float(sl))
        else:
            _add((min(z_prev, vl), max(z_prev, vl)), float(sl))

    return {k_: v for k_, v in Q.items() if v != 0.0}, offset


def wcnf_to_qubo(
    formula, penalty: float = 10.0
) -> Tuple[Dict[Tuple[int, int], float], float, Dict[int, int]]:
    """Convert a WCNFPlus formula to a QUBO problem.

    Hard clauses are penalised with the given ``penalty`` coefficient.
    Soft clauses are penalised with their associated weight.

    Parameters
    ----------
    formula : pysat.formula.WCNFPlus
        The weighted partial MaxSAT formula.
    penalty : float
        Penalty multiplier for hard constraints.

    Returns
    -------
    Q : dict[(int, int), float]
        Upper-triangular QUBO matrix in sparse dictionary form.
    offset : float
        Constant energy offset.
    var_map : dict[int, int]
        Mapping from 1-based SAT variable to 0-based QUBO index.
    """
    sat_vars = set()
    for cl in formula.hard:
        for lit in cl:
            sat_vars.add(abs(lit))
    for cl in formula.soft:
        for lit in cl:
            sat_vars.add(abs(lit))

    # Deterministic mapping: sorted SAT vars -> contiguous 0-based indices
    var_map: Dict[int, int] = {
        sv: idx for idx, sv in enumerate(sorted(sat_vars))
    }
    num_qubo_vars = len(var_map)

    def reindex_clause(clause: List[int]) -> List[int]:
        """Re-index a clause from original SAT vars to contiguous QUBO vars."""
        return [
            (1 if lit > 0 else -1) * (var_map[abs(lit)] + 1)
            for lit in clause
        ]

    total_Q: Dict[Tuple[int, int], float] = defaultdict(float)
    total_offset = 0.0

    for cl in formula.hard:
        ri_cl = reindex_clause(cl)
        Q_cl, off_cl = clause_penalty(ri_cl, num_qubo_vars)
        for key, val in Q_cl.items():
            total_Q[key] += penalty * val
        total_offset += penalty * off_cl

    weights = formula.wght if formula.wght else []
    for cl, w in zip(formula.soft, weights):
        ri_cl = reindex_clause(cl)
        Q_cl, off_cl = clause_penalty(ri_cl, num_qubo_vars)
        for key, val in Q_cl.items():
            total_Q[key] += w * val
        total_offset += w * off_cl

    return dict(total_Q), total_offset, var_map


def evaluate_qubo(
    Q: Dict[Tuple[int, int], float],
    offset: float,
    assignment: Dict[int, int],
    num_vars: int,
) -> float:
    """Evaluate the QUBO energy for a given binary assignment.

    Parameters
    ----------
    Q : dict[(int, int), float]
        QUBO matrix in sparse upper-triangular form.
    offset : float
        Constant energy offset.
    assignment : dict[int, int]
        Mapping from QUBO variable index to its value (0 or 1).
    num_vars : int
        Number of QUBO variables.

    Returns
    -------
    float
        The total energy x^T Q x + offset.
    """
    energy = offset
    for (i, j), coeff in Q.items():
        xi = assignment.get(i, 0)
        xj = assignment.get(j, 0)
        energy += coeff * xi * xj
    return energy
