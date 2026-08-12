"""QAOA-based QUBO solver using Qiskit.

Supports two backends:
  - ``simulator``: local simulation via Qiskit Aer (CPU or GPU).
  - ``ibm_quantum``: execution on IBM Quantum cloud hardware.
"""

from __future__ import annotations

import time
from typing import Dict, Tuple

from qiskit_optimization.algorithms import MinimumEigenOptimizer
from qiskit_optimization.problems import QuadraticProgram
from qiskit_algorithms import QAOA
from qiskit_algorithms.optimizers import COBYLA, SPSA

from quantum.config import QuantumConfig
from quantum.qubo_solver_base import QUBOSolverBase

_OPTIMIZER_MAP = {
    "COBYLA": COBYLA,
    "SPSA": SPSA,
}


class QAOASolver(QUBOSolverBase):
    """Solve QUBO problems via the Quantum Approximate Optimization Algorithm."""

    def __init__(self, config: QuantumConfig) -> None:
        super().__init__(config)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_qubo_operator(
        Q: Dict[Tuple[int, int], float],
        offset: float,
        num_vars: int,
    ) -> QuadraticProgram:
        """Convert a QUBO dictionary to a Qiskit ``QuadraticProgram``.

        Parameters
        ----------
        Q : dict
            Sparse upper-triangular QUBO matrix ``{(i, j): coeff}``.
        offset : float
            Constant energy offset.
        num_vars : int
            Number of binary decision variables.

        Returns
        -------
        QuadraticProgram
            The equivalent quadratic program ready for optimization.
        """
        qp = QuadraticProgram()
        for i in range(num_vars):
            qp.binary_var(f"x{i}")

        linear: Dict[str, float] = {}
        quadratic: Dict[Tuple[str, str], float] = {}

        for (i, j), coeff in Q.items():
            if i == j:
                # Diagonal entry -> linear term
                key = f"x{i}"
                linear[key] = linear.get(key, 0.0) + coeff
            else:
                # Off-diagonal entry -> quadratic term
                ki, kj = f"x{i}", f"x{j}"
                pair = (ki, kj)
                quadratic[pair] = quadratic.get(pair, 0.0) + coeff

        qp.minimize(constant=offset, linear=linear, quadratic=quadratic)
        return qp

    def _get_backend(self):
        """Return the appropriate Qiskit sampler primitive for the configured backend.

        For simulator mode:
          - CPU (default): uses StatevectorSampler for exact statevector simulation.
          - GPU (--use-gpu): uses Aer's statevector simulator with GPU acceleration,
            wrapped via BackendSamplerV2 for QAOA compatibility.

        Returns
        -------
        sampler
            A Qiskit BaseSamplerV2-compatible instance.
        """
        backend_name = self.config.backend

        if backend_name == "simulator":
            if self.config.use_gpu:
                from qiskit_aer import AerSimulator
                from qiskit_aer.primitives import SamplerV2 as AerSampler
                gpu_backend = AerSimulator(
                    method='statevector',
                    device='GPU',
                )
                return AerSampler(backend=gpu_backend)
            else:
                from qiskit.primitives import StatevectorSampler
                return StatevectorSampler()

        if backend_name == "ibm_quantum":
            from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

            if self.config.token:
                service = QiskitRuntimeService(
                    channel="ibm_quantum", token=self.config.token
                )
            else:
                # Assumes credentials were previously saved.
                service = QiskitRuntimeService(channel="ibm_quantum")

            backend = service.least_busy(simulator=False, operational=True)
            return SamplerV2(backend=backend)

        raise ValueError(f"Unsupported backend: {backend_name!r}")

    def _get_optimizer(self):
        """Instantiate the classical optimizer specified in config."""
        cls = _OPTIMIZER_MAP.get(self.config.qaoa_optimizer)
        if cls is None:
            raise ValueError(
                f"Unknown optimizer: {self.config.qaoa_optimizer!r}. "
                f"Supported: {list(_OPTIMIZER_MAP)}"
            )
        return cls(maxiter=self.config.qaoa_max_iter)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def solve(
        self,
        Q: Dict[Tuple[int, int], float],
        offset: float,
        num_vars: int,
    ) -> Dict[int, int]:
        """Solve a QUBO problem using QAOA.

        Parameters
        ----------
        Q : dict
            QUBO matrix as ``{(i, j): coefficient}`` pairs.
        offset : float
            Constant energy offset.
        num_vars : int
            Number of binary variables.

        Returns
        -------
        dict
            Mapping ``{variable_index: 0 or 1}`` for the best solution found.
        """
        qp = self._build_qubo_operator(Q, offset, num_vars)
        sampler = self._get_backend()
        optimizer = self._get_optimizer()

        qaoa = QAOA(
            sampler=sampler,
            optimizer=optimizer,
            reps=self.config.qaoa_layers,
        )

        eigen_optimizer = MinimumEigenOptimizer(min_eigen_solver=qaoa)

        start = time.perf_counter()
        result = eigen_optimizer.solve(qp)
        self._solve_time = time.perf_counter() - start

        solution: Dict[int, int] = {}
        for i, val in enumerate(result.x):
            solution[i] = int(val)

        return solution
