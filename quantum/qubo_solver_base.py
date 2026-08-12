"""Abstract base class for QUBO solvers."""

from abc import ABC, abstractmethod
from typing import Dict

from quantum.config import QuantumConfig


class QUBOSolverBase(ABC):
    """Base class that all QUBO solver backends must implement."""

    def __init__(self, config: QuantumConfig) -> None:
        self.config = config
        self._solve_time: float = 0.0

    @abstractmethod
    def solve(self, Q: Dict, offset: float, num_vars: int) -> Dict[int, int]:
        """Solve a QUBO problem.

        Parameters
        ----------
        Q : dict
            QUBO matrix as {(i, j): coefficient} pairs.
        offset : float
            Constant energy offset.
        num_vars : int
            Number of binary variables.

        Returns
        -------
        dict
            Mapping {variable_index: 0 or 1} for the best solution found.
        """

    def delete(self):
        """Clean up resources. Called by Optimizer destructor."""
        pass

    @property
    def solve_time(self) -> float:
        """Wall-clock time of the most recent solve call, in seconds."""
        return self._solve_time
