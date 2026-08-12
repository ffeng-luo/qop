"""Tests for the QAOA-based QUBO solver."""

import pytest
from pysat.formula import WCNFPlus

from quantum.config import QuantumConfig
from quantum.qaoa_solver import QAOASolver
from quantum.wcnf_to_qubo import wcnf_to_qubo
from quantum.solution_decoder import decode_qubo_to_model, verify_model


def _make_solver(layers: int = 1, shots: int = 4096, max_iter: int = 80) -> QAOASolver:
    """Create a simulator-backed QAOA solver with sensible test defaults."""
    config = QuantumConfig(
        backend="simulator",
        shots=shots,
        qaoa_layers=layers,
        qaoa_optimizer="COBYLA",
        qaoa_max_iter=max_iter,
    )
    return QAOASolver(config)


class TestQAOASolverSimulator:
    """Verify QAOA solver correctness on small QUBO instances."""

    def test_solve_trivial_problem(self):
        """Single variable: minimize -x0. Optimal solution is x0=1."""
        solver = _make_solver(layers=1, shots=4096)
        Q = {(0, 0): -1.0}
        result = solver.solve(Q, offset=0.0, num_vars=1)

        assert result[0] == 1, f"Expected x0=1, got x0={result[0]}"

    def test_solve_two_variable_problem(self):
        """Two variables: Q={(0,0):-10, (1,1):5, (0,1):2}.

        The energy landscape:
          (0,0) -> 0, (1,0) -> -10, (0,1) -> 5, (1,1) -> -3
        Optimal: x0=1, x1=0 with energy -10.
        """
        solver = _make_solver(layers=2, shots=4096)
        Q = {(0, 0): -10.0, (1, 1): 5.0, (0, 1): 2.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)

        assert result[0] == 1, f"Expected x0=1, got x0={result[0]}"
        assert result[1] == 0, f"Expected x1=0, got x1={result[1]}"

    def test_solve_returns_valid_binary(self):
        """All returned values must be 0 or 1."""
        solver = _make_solver(layers=1, shots=2048)
        Q = {(0, 0): -3.0, (1, 1): -2.0, (0, 1): 1.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)

        for idx, val in result.items():
            assert val in (0, 1), f"Variable {idx} has non-binary value {val}"
        assert len(result) == 2

    def test_solve_time_recorded(self):
        """solve_time must be positive after a solve call."""
        solver = _make_solver(layers=1, shots=1024)
        Q = {(0, 0): -1.0}
        solver.solve(Q, offset=0.0, num_vars=1)

        assert solver.solve_time > 0.0, "solve_time should be positive"

    def test_solve_maxsat_encoded_problem(self):
        """Encode a small MaxSAT instance as QUBO, solve it, and verify
        that the decoded model satisfies all hard clauses.

        Formula (3 variables):
          Hard: (x1 OR x2), (~x2 OR x3), (x1 OR ~x3)
          Soft: (~x1) with weight 1
        Satisfying assignment for hard clauses exists (e.g. x1=T, x2=T, x3=T).
        """
        formula = WCNFPlus()
        formula.append([1, 2])      # hard: x1 OR x2
        formula.append([-2, 3])     # hard: ~x2 OR x3
        formula.append([1, -3])     # hard: x1 OR ~x3
        formula.append([-1], weight=1)  # soft: prefer ~x1

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)
        num_vars = max(max(i, j) for i, j in Q.keys()) + 1

        solver = _make_solver(layers=2, shots=4096, max_iter=120)
        result = solver.solve(Q, offset=offset, num_vars=num_vars)

        model = decode_qubo_to_model(result, var_map)
        assert verify_model(model, formula), (
            f"Decoded model {model} does not satisfy all hard clauses"
        )
