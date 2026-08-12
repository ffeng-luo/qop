"""Quantum backend configuration."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class QuantumConfig:
    """Configuration for quantum solvers and backends."""

    # General parameters
    backend: str = "simulator"        # simulator / ibm_quantum / dwave
    token: Optional[str] = None       # Cloud service API token
    shots: int = 1024                 # Number of measurement shots
    timeout: float = 300.0            # Solver timeout in seconds

    # QAOA parameters
    qaoa_layers: int = 1              # QAOA circuit depth (p)
    qaoa_optimizer: str = "COBYLA"    # Classical optimizer
    qaoa_max_iter: int = 10           # Max optimizer iterations
    use_gpu: bool = False             # Whether simulator uses GPU
    gpu_device_id: int = 0            # Which GPU device to use (for multi-GPU)

    # Quantum annealing parameters
    num_reads: int = 100              # Number of annealing reads
    annealing_time: float = 20.0      # Annealing time in microseconds
    chain_strength: Optional[float] = None  # Chain strength (None = auto)

    # Hybrid parameters
    qubo_var_limit: int = 200         # CPU: skip quantum if QUBO exceeds this many vars
    qubo_var_limit_gpu: int = 5000    # GPU: SB handles much larger problems efficiently
    timeout_multiplier: float = 3.0   # Multiply per-block timeout for quantum
