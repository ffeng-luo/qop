"""Quantum annealing QUBO solver.

Supports three backends:
  - ``simulator`` (CPU): local simulated annealing via D-Wave Neal.
  - ``simulator`` (GPU, ``--use-gpu``): Simulated Bifurcation algorithm via PyTorch CUDA.
  - ``dwave``: execution on D-Wave quantum annealing cloud hardware.
"""

from __future__ import annotations

import time
from typing import Dict, Tuple

import dimod

from quantum.config import QuantumConfig
from quantum.qubo_solver_base import QUBOSolverBase


class AnnealingSolver(QUBOSolverBase):
    """Solve QUBO problems via (simulated or hardware) quantum annealing."""

    def __init__(self, config: QuantumConfig) -> None:
        super().__init__(config)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _dict_to_bqm(
        Q: Dict[Tuple[int, int], float],
        offset: float,
        num_vars: int,
    ) -> dimod.BinaryQuadraticModel:
        """Convert a QUBO dictionary to a dimod BinaryQuadraticModel.

        Parameters
        ----------
        Q : dict
            Sparse QUBO matrix ``{(i, j): coefficient}``.
        offset : float
            Constant energy offset.
        num_vars : int
            Number of binary decision variables.

        Returns
        -------
        dimod.BinaryQuadraticModel
            Equivalent BQM in BINARY variable space.
        """
        linear: Dict[int, float] = {}
        quadratic: Dict[Tuple[int, int], float] = {}

        for (i, j), coeff in Q.items():
            if i == j:
                linear[i] = linear.get(i, 0.0) + coeff
            else:
                pair = (min(i, j), max(i, j))
                quadratic[pair] = quadratic.get(pair, 0.0) + coeff

        return dimod.BinaryQuadraticModel(linear, quadratic, offset, dimod.BINARY)

    def _get_sampler(self):
        """Return the appropriate annealing sampler for the configured backend.

        Returns
        -------
        sampler
            A dimod-compatible sampler instance.

        Raises
        ------
        ValueError
            If the backend string is not recognised.
        """
        backend_name = self.config.backend

        if backend_name == "simulator":
            import neal
            return neal.SimulatedAnnealingSampler()

        if backend_name == "dwave":
            from dwave.system import DWaveSampler, EmbeddingComposite
            return EmbeddingComposite(DWaveSampler(token=self.config.token))

        raise ValueError(f"Unsupported backend: {backend_name!r}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def _solve_gpu(
        self,
        Q: Dict[Tuple[int, int], float],
        offset: float,
        num_vars: int,
    ) -> Dict[int, int]:
        """Solve QUBO on GPU using the Simulated Bifurcation algorithm.

        The SB algorithm simulates quantum bifurcation dynamics using PyTorch,
        leveraging GPU parallelism for high-dimensional problems.

        Parameters
        ----------
        Q : dict
            QUBO matrix as ``{(i, j): coefficient}`` pairs.
        offset : float
            Constant energy offset (not used in SB, only affects reported energy).
        num_vars : int
            Number of binary variables.

        Returns
        -------
        dict
            Mapping ``{variable_index: 0 or 1}`` for the best solution found.
        """
        import torch
        import simulated_bifurcation as sb

        # Build the dense QUBO matrix for SB
        matrix = torch.zeros((num_vars, num_vars), dtype=torch.float64)
        vector = torch.zeros(num_vars, dtype=torch.float64)

        for (i, j), coeff in Q.items():
            if i == j:
                vector[i] += coeff
            else:
                # SB expects a symmetric matrix for the quadratic term
                matrix[i, j] += coeff / 2.0
                matrix[j, i] += coeff / 2.0

        start = time.perf_counter()
        # sb.minimize returns (vectors, energies).
        # With best_only=True: vectors has shape [num_vars], energies is scalar.
        best_vector, best_energy = sb.minimize(
            matrix,
            vector,
            domain='binary',
            agents=self.config.num_reads,
            device=f'cuda:{self.config.gpu_device_id}' if torch.cuda.is_available() else 'cpu',
            best_only=True,
        )
        self._solve_time = time.perf_counter() - start

        solution: Dict[int, int] = {}
        for i in range(num_vars):
            solution[i] = int(best_vector[i].item())

        return solution

    @staticmethod
    def _best_of_sampleset(sampleset) -> Dict[int, int]:
        """Extract the lowest-energy sample as a {var_idx: 0|1} dict."""
        best = sampleset.first.sample
        return {var_idx: int(val) for var_idx, val in best.items()}

    def _make_initial_states(
        self, bqm: "dimod.BinaryQuadraticModel", num_vars: int
    ) -> "dimod.SampleSet":
        """Build a warm-start initial state for Neal from the QUBO diagonal.

        Variables with strong negative diagonal terms are biased toward 1
        (they lower energy when set); others are biased toward 0.  This gives
        the annealer a head-start near a good feasible region.
        """
        sample = {}
        for v in bqm.variables:
            bias = bqm.linear.get(v, 0.0)
            sample[v] = 1 if bias < 0 else 0
        return dimod.SampleSet.from_samples(sample, vartype=dimod.BINARY, energy=0.0)

    def solve(
        self,
        Q: Dict[Tuple[int, int], float],
        offset: float,
        num_vars: int,
    ) -> Dict[int, int]:
        """Solve a QUBO problem using quantum annealing.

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
        # GPU mode: use Simulated Bifurcation with PyTorch CUDA
        # Use GPU for problems with >= 50 vars (SB kernel launch overhead
        # is negligible compared to neal sampling for problems this size).
        if self.config.backend == "simulator" and self.config.use_gpu \
                and num_vars >= 50:
            return self._solve_gpu(Q, offset, num_vars)

        # CPU / D-Wave mode: use dimod-compatible sampler
        bqm = self._dict_to_bqm(Q, offset, num_vars)
        sampler = self._get_sampler()

        sample_kwargs: Dict = {"num_reads": self.config.num_reads}

        if self.config.backend == "simulator":
            # Warm-start: bias initial states toward low-energy region
            initial = self._make_initial_states(bqm, num_vars)
            sample_kwargs["initial_states"] = initial
            sample_kwargs["initial_states_generator"] = "tile"

        if self.config.backend == "dwave":
            sample_kwargs["annealing_time"] = self.config.annealing_time
            if self.config.chain_strength is not None:
                sample_kwargs["chain_strength"] = self.config.chain_strength

        start = time.perf_counter()
        sampleset = sampler.sample(bqm, **sample_kwargs)
        self._solve_time = time.perf_counter() - start

        return self._best_of_sampleset(sampleset)
