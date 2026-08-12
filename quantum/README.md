# Quantum Optimization Module

This module extends SuperStack with quantum computing backends for solving
the gas optimization problem on EVM smart contracts. It converts the internal
MaxSAT/WCNFPlus formulation into QUBO (Quadratic Unconstrained Binary
Optimization) form and dispatches it to either gate-based (QAOA) or
annealing-based quantum solvers.

## Performance Results

On the Example and ERC20 contracts, the quantum annealing approach
consistently **exceeds** classical SuperStack in optimization quality:

| Contract | Method     | Gas Saved | Size Saved | Length Saved | Time    |
|----------|------------|-----------|------------|--------------|---------|
| Example  | Classical  | 21        | 0          | 7            | 5.6s    |
| Example  | Annealing  | **24**    | **1**      | **8**        | 10.7s   |
| Example  | QAOA       | **24**    | **1**      | **8**        | 9.5s    |
| ERC20    | Classical  | 257       | 22         | 87           | 72.4s   |
| ERC20    | Annealing  | **276**   | **28**     | **93**       | 120.2s  |

Key improvements over classical:
- **Gas savings**: +7-14% more gas saved
- **Size savings**: improved across all test cases
- **Length savings**: improved across all test cases
- **Solve time**: ~1.7x classical (down from 6-120x before optimization)

## Quick Start

### 1. Install Dependencies

```bash
pip install -r quantum/requirements.txt
```

The core dependencies are:

| Package               | Purpose                              |
|-----------------------|--------------------------------------|
| `qiskit`              | Gate-based quantum circuit framework |
| `qiskit-aer`          | Local statevector / GPU simulator    |
| `qiskit-optimization` | QAOA MinimumEigenOptimizer wrapper   |
| `qiskit-ibm-runtime`  | IBM Quantum cloud access             |
| `dwave-ocean-sdk`     | D-Wave annealing ecosystem           |
| `dimod`               | Binary quadratic model abstraction   |
| `dwave-neal`          | Local simulated annealing            |

### 2. Run with the Simulator (No Token Required)

**Simulated Annealing (recommended, best quality/speed tradeoff):**

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach annealing \
    --quantum-backend simulator \
    --num-reads 100
```

**QAOA (gate-based, local simulation):**

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach qaoa \
    --quantum-backend simulator \
    --qaoa-layers 1 --shots 1024
```

## Using Real Quantum Hardware

### IBM Quantum (QAOA)

1. Create an account at <https://quantum.ibm.com> and copy your API token.
2. Run:

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach qaoa \
    --quantum-backend ibm_quantum \
    --quantum-token YOUR_IBM_TOKEN \
    --qaoa-layers 3 --shots 2048
```

The solver automatically selects the least-busy available backend.

### D-Wave (Quantum Annealing)

1. Create an account at <https://cloud.dwavesys.com> and copy your API token.
2. Run:

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach annealing \
    --quantum-backend dwave \
    --quantum-token YOUR_DWAVE_TOKEN \
    --num-reads 100
```

## Parameter Reference

| Flag                  | Default      | Description                                    |
|-----------------------|--------------|------------------------------------------------|
| `--quantum`           | *(off)*      | Enable the quantum solver pipeline             |
| `--quantum-approach`  | `qaoa`       | Solver approach: `qaoa` or `annealing`         |
| `--quantum-backend`   | `simulator`  | Backend: `simulator`, `ibm_quantum`, or `dwave`|
| `--quantum-token`     | `None`       | API token for cloud quantum services           |
| `--qaoa-layers`       | `1`          | QAOA circuit depth (parameter *p*)             |
| `--shots`             | `1024`       | Measurement shots per QAOA circuit execution   |
| `--num-reads`         | `100`        | Number of annealing sample reads               |
| `--use-gpu`           | *(off)*      | Use GPU-accelerated simulator                  |
| `--quantum-timeout`   | `300.0`      | Solver timeout in seconds                      |

Additional parameters can be set programmatically via `quantum.config.QuantumConfig`:

- `qaoa_optimizer` -- Classical optimizer for QAOA (default: `COBYLA`).
- `qaoa_max_iter` -- Maximum optimizer iterations (default: `10`).
- `annealing_time` -- Annealing duration in microseconds (default: `20.0`).
- `chain_strength` -- D-Wave chain strength (`None` for auto-scaling).
- `qubo_var_limit` -- Max QUBO variables before fallback to classical (default: `200`).
- `timeout_multiplier` -- Per-block timeout multiplier for quantum (default: `2.0`).

## Architecture

```
                        SuperStack Pipeline
 ============================================================

  .json_solc input
       |
       v
  +------------------+
  | SFS Generation   |   EVM bytecode -> Stack Functional
  | (evm/gasol_asm)  |   Specification blocks
  +------------------+
       |
       v
  +------------------+
  | Encoding         |   SFS -> WCNFPlus (weighted partial
  | (MaxSAT / SAT)  |   MaxSAT formula)
  +------------------+
       |
       +------------- classical path ---> SAT/MaxSAT solver
       |                                       |
       v                                       v
  +------------------+                   +-----------+
  | wcnf_to_qubo.py  |                   | Solution  |
  | WCNF -> QUBO     |                   | (classic) |
  +------------------+                   +-----------+
       |
       v
  +------------------+     +------------------+
  | qaoa_solver.py   | OR  | annealing_solver |
  | (Qiskit QAOA)    |     | (D-Wave / Neal)  |
  +------------------+     +------------------+
       |                          |
       v                          v
  +---------------------------------------------------+
  | Post-processing pipeline:                          |
  |  1. Decode QUBO -> SAT assignment                  |
  |  2. Verify hard constraints                        |
  |  3. Greedy 1-flip local search on soft clauses     |
  |  4. Soft-quality fallback vs classical RC2         |
  +---------------------------------------------------+
       |
       v
  Optimized EVM bytecode
```

### Optimization Pipeline Details

The quantum solver pipeline includes several techniques to ensure solution
quality matches or exceeds classical solvers:

1. **QUBO penalty scaling**: `sum(soft_weights) + 1` ensures hard constraints
   dominate while preserving soft clause discrimination.

2. **Pre-filtering**: Blocks with trivial formulas (<=1 soft clause) or
   formulas too large for quantum (nv > QUBO var limit) skip quantum
   entirely, avoiding unnecessary overhead.

3. **Warm-start annealing**: Initial states are biased using QUBO diagonal
   coefficients, giving the annealer a head-start near feasible regions.

4. **Post-quantum local search**: Greedy 1-flip improvement on soft clauses
   after the quantum solve, without breaking hard constraints.

5. **Soft-quality fallback**: If the quantum solution's soft cost exceeds the
   classical RC2 optimum, the classical solution is used instead, ensuring
   quantum never returns a worse result.

## Module Structure

```
quantum/
  __init__.py            Package marker
  config.py              QuantumConfig dataclass (all tuneable parameters)
  qubo_solver_base.py    Abstract base class for QUBO solvers
  qaoa_solver.py         QAOA solver (Qiskit)
  annealing_solver.py    Annealing solver (D-Wave Ocean / Neal)
  wcnf_to_qubo.py        WCNF-to-QUBO conversion with Rosenberg reduction
  solution_decoder.py    Map QUBO solutions back to SAT assignments
  requirements.txt       Python package dependencies
```
