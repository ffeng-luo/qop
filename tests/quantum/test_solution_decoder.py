"""Tests for quantum.solution_decoder module."""

import pytest
from pysat.formula import WCNFPlus

from quantum.solution_decoder import decode_qubo_to_model, verify_model


class TestSolutionDecoder:
    """Unit tests for QUBO solution decoding and model verification."""

    def test_decode_simple_assignment(self):
        """Basic decoding: var_map={1:0, 2:1, 3:2}, qubo x0=1,x1=0,x2=1."""
        var_map = {1: 0, 2: 1, 3: 2}
        qubo_result = {0: 1, 1: 0, 2: 1}
        model = decode_qubo_to_model(qubo_result, var_map)
        assert model == [1, -2, 3]

    def test_decode_preserves_all_variables(self):
        """Non-contiguous SAT variables should all appear in the model."""
        var_map = {1: 0, 3: 1, 5: 2}
        qubo_result = {0: 1, 1: 1, 2: 0}
        model = decode_qubo_to_model(qubo_result, var_map)
        assert len(model) == 3

    def test_verify_against_hard_clauses(self):
        """A satisfying assignment should be verified as True."""
        wcnf = WCNFPlus()
        wcnf.append([1, 2], weight=None)   # hard clause: (x1 OR x2)
        wcnf.append([-1, 3], weight=None)  # hard clause: (NOT x1 OR x3)

        # model: x1=True, x2=False, x3=True  ->  [1, -2, 3]
        model = [1, -2, 3]
        assert verify_model(model, wcnf) is True

    def test_verify_unsatisfied_clause(self):
        """An assignment that falsifies a hard clause should return False."""
        wcnf = WCNFPlus()
        wcnf.append([1], weight=None)  # hard clause: (x1)

        # model: x1=False  ->  [-1]
        model = [-1]
        assert verify_model(model, wcnf) is False
