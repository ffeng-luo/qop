"""End-to-end integration tests for quantum solvers.

Each test exercises the full pipeline: WCNFPlus formula -> QUBO conversion ->
quantum solver (simulator backend) -> solution decoding -> verification.
"""

import pytest
from pysat.formula import WCNFPlus

from quantum.wcnf_to_qubo import wcnf_to_qubo, evaluate_qubo
from quantum.qaoa_solver import QAOASolver
from quantum.annealing_solver import AnnealingSolver
from quantum.solution_decoder import decode_qubo_to_model, verify_model
from quantum.config import QuantumConfig


class TestQuantumOracleIntegration:
    """Test quantum solvers through the complete optimization pipeline."""

    def _make_simple_formula(self):
        """Construct a small MaxSAT formula for integration testing.

        Hard constraints:
            x1 v x2   (at least one must be true)
            x1 v x3   (at least one must be true)

        Soft constraints (preferences):
            x1 = 1    weight 5
            x2 = 0    weight 3
            x3 = 1    weight 2
        """
        formula = WCNFPlus()
        # Hard clauses
        formula.append([1, 2])
        formula.append([1, 3])
        # Soft clauses
        formula.append([1], weight=5)
        formula.append([-2], weight=3)
        formula.append([3], weight=2)
        return formula

    def test_qaoa_through_optimizer(self):
        """QAOA simulator produces a valid model satisfying all hard clauses."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", shots=4096, qaoa_layers=2)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = QAOASolver(config)
        result = solver.solve(Q, offset, len(var_map))
        model = decode_qubo_to_model(result, var_map)

        assert verify_model(model, formula), \
            "QAOA solution must satisfy all hard clauses"

    def test_annealing_through_optimizer(self):
        """Simulated annealing produces a valid model satisfying all hard clauses."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", num_reads=1000)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = AnnealingSolver(config)
        result = solver.solve(Q, offset, len(var_map))
        model = decode_qubo_to_model(result, var_map)

        assert verify_model(model, formula), \
            "Annealing solution must satisfy all hard clauses"

    def test_qaoa_optimality_direction(self):
        """QAOA solution energy should be no worse than a trivial all-zero assignment."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", shots=4096, qaoa_layers=3)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = QAOASolver(config)
        result = solver.solve(Q, offset, len(var_map))

        quantum_energy = evaluate_qubo(Q, offset, result, len(var_map))

        # All-zero assignment (a poor baseline)
        worst = {i: 0 for i in range(len(var_map))}
        worst_energy = evaluate_qubo(Q, offset, worst, len(var_map))

        assert quantum_energy <= worst_energy, (
            f"QAOA energy ({quantum_energy}) should be <= "
            f"all-zero energy ({worst_energy})"
        )

    def test_annealing_optimality_direction(self):
        """Annealing solution energy should be no worse than a trivial all-zero assignment."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", num_reads=2000)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = AnnealingSolver(config)
        result = solver.solve(Q, offset, len(var_map))

        quantum_energy = evaluate_qubo(Q, offset, result, len(var_map))

        worst = {i: 0 for i in range(len(var_map))}
        worst_energy = evaluate_qubo(Q, offset, worst, len(var_map))

        assert quantum_energy <= worst_energy, (
            f"Annealing energy ({quantum_energy}) should be <= "
            f"all-zero energy ({worst_energy})"
        )

    def test_classical_fallback_on_invalid_quantum_result(self):
        """verify_model correctly rejects a solution that violates hard clauses."""
        formula = WCNFPlus()
        formula.append([1])           # x1 must be true
        formula.append([2])           # x2 must be true
        formula.append([1], weight=1) # soft preference

        # Simulate a bad solver result: both variables set to 0
        var_map = {1: 0, 2: 1}
        bad_result = {0: 0, 1: 0}  # x1=0, x2=0 violates both hard clauses
        model = decode_qubo_to_model(bad_result, var_map)

        assert not verify_model(model, formula), \
            "A solution violating hard clauses must fail verification"

    def test_qaoa_solver_reports_time(self):
        """QAOA solver records a positive solve time after execution."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", shots=1024, qaoa_layers=1)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = QAOASolver(config)
        solver.solve(Q, offset, len(var_map))

        assert solver.solve_time > 0, "Solve time must be positive"

    def test_annealing_solver_reports_time(self):
        """Annealing solver records a positive solve time after execution."""
        formula = self._make_simple_formula()
        config = QuantumConfig(backend="simulator", num_reads=100)

        Q, offset, var_map = wcnf_to_qubo(formula, penalty=50.0)
        solver = AnnealingSolver(config)
        solver.solve(Q, offset, len(var_map))

        assert solver.solve_time > 0, "Solve time must be positive"
