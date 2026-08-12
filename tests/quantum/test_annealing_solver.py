"""Tests for the quantum annealing QUBO solver."""

import pytest
from pysat.formula import WCNFPlus

from quantum.config import QuantumConfig
from quantum.annealing_solver import AnnealingSolver
from quantum.wcnf_to_qubo import wcnf_to_qubo
from quantum.solution_decoder import decode_qubo_to_model, verify_model


def _make_solver(num_reads: int = 500) -> AnnealingSolver:
    """Create a simulator-backed annealing solver with sensible test defaults."""
    config = QuantumConfig(
        backend="simulator",
        num_reads=num_reads,
    )
    return AnnealingSolver(config)


class TestAnnealingSolverSimulator:
    """Verify annealing solver correctness on small QUBO instances."""

    def test_solve_trivial_problem(self):
        """Single variable: minimize -x0. Optimal solution is x0=1."""
        solver = _make_solver(num_reads=500)
        Q = {(0, 0): -1.0}
        result = solver.solve(Q, offset=0.0, num_vars=1)

        assert result[0] == 1, f"Expected x0=1, got x0={result[0]}"

    def test_solve_two_variable_problem(self):
        """Two variables: Q={(0,0):-10, (1,1):5, (0,1):2}.

        The energy landscape:
          (0,0) -> 0, (1,0) -> -10, (0,1) -> 5, (1,1) -> -3
        Optimal: x0=1, x1=0 with energy -10.
        """
        solver = _make_solver(num_reads=500)
        Q = {(0, 0): -10.0, (1, 1): 5.0, (0, 1): 2.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)

        assert result[0] == 1, f"Expected x0=1, got x0={result[0]}"
        assert result[1] == 0, f"Expected x1=0, got x1={result[1]}"

    def test_solve_returns_valid_binary(self):
        """All returned values must be 0 or 1."""
        solver = _make_solver(num_reads=500)
        Q = {(0, 0): -3.0, (1, 1): -2.0, (0, 1): 1.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)

        for idx, val in result.items():
            assert val in (0, 1), f"Variable {idx} has non-binary value {val}"
        assert len(result) == 2

    def test_solve_time_recorded(self):
        """solve_time must be positive after a solve call."""
        solver = _make_solver(num_reads=500)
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
        formula.append([1, 2])       # hard: x1 OR x2
        formula.append([-2, 3])      # hard: ~x2 OR x3
        formula.append([1, -3])      # hard: x1 OR ~x3
        formula.append([-1], weight=1)  # soft: prefer ~x1

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)
        num_vars = max(max(i, j) for i, j in Q.keys()) + 1

        solver = _make_solver(num_reads=1000)
        result = solver.solve(Q, offset=offset, num_vars=num_vars)

        model = decode_qubo_to_model(result, var_map)
        assert verify_model(model, formula), (
            f"Decoded model {model} does not satisfy all hard clauses"
        )


def _make_gpu_solver(num_reads: int = 128) -> AnnealingSolver:
    """Create a GPU-backed annealing solver (Simulated Bifurcation)."""
    config = QuantumConfig(
        backend="simulator",
        num_reads=num_reads,
        use_gpu=True,
    )
    return AnnealingSolver(config)


class TestAnnealingSolverGPU:
    """Verify GPU-accelerated Simulated Bifurcation solver correctness."""

    def test_solve_trivial_problem(self):
        """Single variable: minimize -x0. Optimal solution is x0=1."""
        solver = _make_gpu_solver()
        Q = {(0, 0): -1.0}
        result = solver.solve(Q, offset=0.0, num_vars=1)
        assert result[0] == 1

    def test_solve_two_variable_problem(self):
        """Two variables: optimal x0=1, x1=0."""
        solver = _make_gpu_solver()
        Q = {(0, 0): -10.0, (1, 1): 5.0, (0, 1): 2.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)
        assert result[0] == 1
        assert result[1] == 0

    def test_solve_returns_valid_binary(self):
        """All returned values must be 0 or 1."""
        solver = _make_gpu_solver()
        Q = {(0, 0): -3.0, (1, 1): -2.0, (0, 1): 1.0}
        result = solver.solve(Q, offset=0.0, num_vars=2)
        for idx, val in result.items():
            assert val in (0, 1)

    def test_solve_time_recorded(self):
        """solve_time must be positive after a solve call."""
        solver = _make_gpu_solver()
        Q = {(0, 0): -1.0}
        solver.solve(Q, offset=0.0, num_vars=1)
        assert solver.solve_time > 0.0

    def test_solve_maxsat_encoded_problem(self):
        """QUBO from MaxSAT: verify hard clauses satisfied."""
        formula = WCNFPlus()
        formula.append([1, 2])
        formula.append([-2, 3])
        formula.append([1, -3])
        formula.append([-1], weight=1)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=10.0)
        num_vars = max(max(i, j) for i, j in Q.keys()) + 1

        solver = _make_gpu_solver(num_reads=256)
        result = solver.solve(Q, offset=offset, num_vars=num_vars)

        model = decode_qubo_to_model(result, var_map)
        assert verify_model(model, formula)
