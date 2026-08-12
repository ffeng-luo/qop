"""Tests for WCNF to QUBO conversion."""

import pytest
from itertools import product as iprod
from pysat.formula import WCNFPlus

from quantum.wcnf_to_qubo import clause_penalty, wcnf_to_qubo, evaluate_qubo


def _min_energy_over_aux(Q, offset, orig_assign, num_orig_vars):
    """Compute the minimum QUBO energy over all auxiliary variable assignments.

    For clauses with 3+ literals, auxiliary variables are introduced.
    The effective penalty for the original variables is the minimum energy
    over all possible auxiliary variable assignments.
    """
    if not Q:
        return offset

    max_idx = max(max(i, j) for i, j in Q.keys())
    num_aux = max_idx - num_orig_vars + 1

    if num_aux <= 0:
        return evaluate_qubo(Q, offset, orig_assign, num_orig_vars)

    best = float('inf')
    for aux_combo in iprod((0, 1), repeat=num_aux):
        assign = dict(orig_assign)
        for a_i, a_val in enumerate(aux_combo):
            assign[num_orig_vars + a_i] = a_val
        e = evaluate_qubo(Q, offset, assign, max_idx + 1)
        if e < best:
            best = e
    return best


class TestClauseToQubo:
    """Tests for clause_penalty conversion."""

    def test_unit_clause_positive(self):
        """Single positive literal (x1): penalised when x1=0, zero when x1=1."""
        clause = [1]
        Q, offset = clause_penalty(clause, num_vars=1)

        # x1=0 -> penalty > 0
        energy_0 = evaluate_qubo(Q, offset, {0: 0}, 1)
        # x1=1 -> penalty == 0
        energy_1 = evaluate_qubo(Q, offset, {0: 1}, 1)

        assert energy_1 == 0.0, "Satisfied clause should have zero penalty"
        assert energy_0 > 0.0, "Unsatisfied clause should have positive penalty"

    def test_unit_clause_negative(self):
        """Single negative literal (not x1): penalised when x1=1, zero when x1=0."""
        clause = [-1]
        Q, offset = clause_penalty(clause, num_vars=1)

        # x1=1 -> clause not satisfied
        energy_1 = evaluate_qubo(Q, offset, {0: 1}, 1)
        # x1=0 -> clause satisfied
        energy_0 = evaluate_qubo(Q, offset, {0: 0}, 1)

        assert energy_0 == 0.0, "Satisfied clause should have zero penalty"
        assert energy_1 > 0.0, "Unsatisfied clause should have positive penalty"

    def test_two_literal_clause(self):
        """Two-literal clause (x1 v x2): only (0,0) is unsatisfied."""
        clause = [1, 2]
        Q, offset = clause_penalty(clause, num_vars=2)

        assignments = [
            ({0: 0, 1: 0}, True),   # unsatisfied
            ({0: 0, 1: 1}, False),   # satisfied
            ({0: 1, 1: 0}, False),   # satisfied
            ({0: 1, 1: 1}, False),   # satisfied
        ]
        for assign, should_penalise in assignments:
            energy = evaluate_qubo(Q, offset, assign, 2)
            if should_penalise:
                assert energy > 0.0, f"Assignment {assign} should be penalised"
            else:
                assert energy == 0.0, f"Assignment {assign} should have zero penalty"

    def test_three_literal_mixed_clause(self):
        """Three-literal mixed clause (x1 v not x2 v x3):
        only x1=0, x2=1, x3=0 is unsatisfied.

        For 3-literal clauses, auxiliary variables are used in the QUBO
        encoding. The effective penalty is obtained by minimising over
        auxiliary variable assignments.
        """
        clause = [1, -2, 3]
        num_orig = 3
        Q, offset = clause_penalty(clause, num_vars=num_orig)

        for q0, q1, q2 in iprod((0, 1), repeat=3):
            assign = {0: q0, 1: q1, 2: q2}
            energy = _min_energy_over_aux(Q, offset, assign, num_orig)
            unsatisfied = (q0 == 0 and q1 == 1 and q2 == 0)
            if unsatisfied:
                assert energy > 0.0, (
                    f"Assignment {assign} should be penalised"
                )
            else:
                assert energy == 0.0, (
                    f"Assignment {assign} should have zero penalty"
                )


class TestWcnfToQubo:
    """Tests for full WCNF to QUBO conversion."""

    def _make_formula(self, hard_clauses, soft_clauses=None, weights=None):
        """Helper to build a WCNFPlus formula."""
        formula = WCNFPlus()
        for cl in hard_clauses:
            formula.append(cl)
        if soft_clauses:
            for cl, w in zip(soft_clauses, weights):
                formula.append(cl, weight=w)
        return formula

    def test_simple_hard_clauses_only(self):
        """Formula with only hard clauses returns correct types."""
        formula = self._make_formula([[1, 2], [-1, 3]])
        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)

        assert isinstance(Q, dict)
        assert isinstance(offset, (int, float))
        assert isinstance(var_map, dict)
        # All keys in Q should be (int, int) tuples with i <= j
        for (i, j) in Q:
            assert i <= j

    def test_with_soft_clauses(self):
        """Formula with hard and soft clauses returns correct types."""
        formula = self._make_formula(
            hard_clauses=[[1, 2]],
            soft_clauses=[[-1], [2, 3]],
            weights=[3, 5],
        )
        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)

        assert isinstance(Q, dict)
        assert isinstance(offset, (int, float))
        assert isinstance(var_map, dict)
        assert len(var_map) > 0

    def test_satisfying_assignment_has_lower_energy(self):
        """An assignment satisfying all hard clauses has lower energy than one
        that violates a hard clause."""
        # (x1 v x2) AND (not x1 v x3)
        formula = self._make_formula([[1, 2], [-1, 3]])
        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)

        num_vars = len(var_map)

        # Satisfying: x1=1, x2=1, x3=1 -> both clauses satisfied
        sat_assign = {var_map[1]: 1, var_map[2]: 1, var_map[3]: 1}
        sat_energy = _min_energy_over_aux(Q, offset, sat_assign, num_vars)

        # Violating: x1=0, x2=0, x3=0 -> first clause (x1 v x2) violated
        viol_assign = {var_map[1]: 0, var_map[2]: 0, var_map[3]: 0}
        viol_energy = _min_energy_over_aux(Q, offset, viol_assign, num_vars)

        assert sat_energy < viol_energy, (
            "Satisfying assignment should have lower energy"
        )

    def test_variable_mapping_consistency(self):
        """SAT variables are correctly mapped to 0-based QUBO indices."""
        formula = self._make_formula([[3, -5], [5, 7]])
        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)

        # Variables 3, 5, 7 should all appear in var_map
        assert 3 in var_map
        assert 5 in var_map
        assert 7 in var_map

        # QUBO indices should be 0-based contiguous
        indices = sorted(var_map.values())
        assert indices == list(range(len(var_map)))
