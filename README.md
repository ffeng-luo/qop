# QOP: Quantum-Accelerated Superoptimization for Smart Contract Gas Optimization

QOP extends the [SuperStack](https://zenodo.org/records/10801691) (PLDI'24) superoptimizer with quantum computing backends, enabling quantum-accelerated gas optimization for EVM and Wasm smart contract bytecode. The system uses a **Projected QUBO** approach that builds a compact QUBO formulation over soft-clause decisions and solves it via simulated annealing (CPU) or simulated bifurcation (GPU), combined with parallel block processing for significant speedups over the classical solver.

## Benchmark Results

Evaluated on three EVM smart contracts:

| Contract | Method | Wall Time (s) | Speedup | Saved Gas | Saved Size | Saved Length |
|----------|--------|---------------|---------|-----------|------------|--------------|
| bankrun | Classical | 318 | 1.0x | 1234 | 272 | 372 |
| bankrun | CPU Quantum | 62 | 5.1x | 1258 | 280 | 380 |
| bankrun | GPU Quantum | 65 | 4.9x | 1255 | 280 | 379 |
| GPT | Classical | 316 | 1.0x | 1234 | 272 | 372 |
| GPT | CPU Quantum | 62 | 5.1x | 1258 | 280 | 380 |
| GPT | GPU Quantum | 65 | 4.9x | 1255 | 280 | 379 |
| BPEGChef | Classical | 260 | 1.0x | 865 | 202 | 266 |
| BPEGChef | CPU Quantum | 93 | 2.8x | 894 | 212 | 276 |
| BPEGChef | GPU Quantum | 78 | 3.3x | 891 | 211 | 275 |

## System Requirements

- Python 3.9+
- NVIDIA GPU + CUDA (optional, for GPU-accelerated simulation)

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd qop
```

### 2. Install Dependencies

Install all dependencies (core + CPU quantum) in one step:

```bash
pip install -r requirements.txt
```

This installs:

| Package | Purpose |
|---------|---------|
| `python-sat` | SAT solver (Glucose) for bytecode optimization and feasibility checks |
| `numpy`, `pandas` | Numerical computation and data processing |
| `networkx` | Graph analysis for constraint structures |
| `sympy` | Symbolic mathematics for encoding |
| `dimod` | Binary quadratic model (BQM/QUBO) abstraction |
| `dwave-neal` | CPU simulated annealing solver |
| `tabulate` | Result table formatting |
| `stopit` | Timeout control for solver processes |
| `pywasm` | Wasm bytecode parsing (for Wasm target) |

### 3. Install Optional Dependencies

**GPU simulated bifurcation** (requires NVIDIA GPU + CUDA):

```bash
pip install torch>=2.0.0 simulated-bifurcation>=1.0.0
```

**QAOA gate-based quantum** (for QAOA approach):

```bash
pip install qiskit>=1.0.0 qiskit-aer>=0.14.0 qiskit-optimization>=0.6.0
```

**IBM Quantum cloud** (for running on IBM quantum hardware):

```bash
pip install qiskit-ibm-runtime>=0.20.0
```

**D-Wave cloud** (for running on D-Wave quantum annealer):

```bash
pip install dwave-ocean-sdk>=6.0.0 dwave-system>=1.20.0
```

---

## Quick Start

### Classical Optimization

```bash
python3 superstack.py evm benchmarks/benchmark4/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc \
    --sat --length --ub-greedy -c Example
```

### CPU Quantum Optimization (Simulated Annealing)

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach annealing \
    --quantum-backend simulator \
    --num-reads 1000 -c ContractName
```

### GPU Quantum Optimization (Simulated Bifurcation)

Requires `torch` and `simulated-bifurcation` installed with CUDA support.

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach annealing \
    --quantum-backend simulator --use-gpu \
    --num-reads 1000 -c ContractName
```

### D-Wave Cloud (Quantum Annealing)

Requires a D-Wave account and API token from https://cloud.dwavesys.com.

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach annealing \
    --quantum-backend dwave \
    --quantum-token YOUR_DWAVE_TOKEN \
    --num-reads 1000 -c ContractName
```

### IBM Quantum Cloud (QAOA)

Requires an IBM Quantum account and API token from https://quantum.ibm.com.

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach qaoa \
    --quantum-backend ibm_quantum \
    --quantum-token YOUR_IBM_TOKEN \
    --qaoa-layers 3 --shots 2048 -c ContractName
```

### QAOA on CPU Simulator

```bash
python3 superstack.py evm <input.json_solc> --length \
    --quantum --quantum-approach qaoa \
    --quantum-backend simulator \
    --qaoa-layers 3 --shots 1024 -c ContractName
```

---

## Architecture

### QUBO Approach

EVM bytecode optimization formulas have very large variable counts (1,410-34,775) and massive hard clause counts (62K-5.3M), but very few soft clauses (10-25). Converting the full WCNF to QUBO would produce an intractable problem. Instead, QOP uses **Projected QUBO**:

1. **SAT-first**: Run the iterative SAT solver with init/phases heuristics
2. **Build compact QUBO**: Project onto soft-clause binary decisions (y_i=1 means enforce soft clause i). Only 10-25 QUBO variables regardless of formula size
3. **Feasibility analysis**: Use SAT solver to check individual and pairwise feasibility of enforcing soft clauses, encoding infeasibility as penalty terms in the QUBO matrix
4. **Solve QUBO**: Solve via CPU Neal (simulated annealing) or GPU SB (simulated bifurcation)
5. **Quality gate**: Only replace SAT result if QUBO solution achieves strictly lower soft cost

This guarantees optimization quality >= Classical while enabling parallel processing for significant speedups.

### Parallel Block Processing

Each contract is decomposed into independent bytecode blocks. QOP processes all blocks in parallel using `ProcessPoolExecutor` with auto-detected physical CPU cores. Per-block timeouts are compensated for CPU contention. For GPU mode, devices are assigned round-robin across blocks.

### Pipeline

```
  .json_solc / .wasm input
       |
       v
  +------------------+
  | SFS Generation   |   Bytecode -> Stack Functional
  | (evm / wasm)     |   Specification blocks
  +------------------+
       |
       v
  +------------------+
  | SAT/MaxSAT       |   SFS -> WCNFPlus formula
  | Encoding         |   (PySAT)
  +------------------+
       |
       +--- classical path ---> Glucose SAT solver ---+
       |                                              |
       +--- quantum path (per block, in parallel):    |
       |    1. Run iterative SAT (same as classical)  |
       |    2. Build Projected QUBO (10-25 vars)      |
       |    3. Solve QUBO (CPU Neal / GPU SB)         |
       |    4. Replace SAT result only if better      |
       |                                              |
       v                                              v
  Optimized bytecode output
```

---

## Execution Backends

| Route | Backend Flag | `--use-gpu` | Execution Environment | Requirements |
|-------|-------------|:-----------:|----------------------|-------------|
| Annealing | `simulator` | No | CPU simulated annealing (Neal) | dwave-neal |
| Annealing | `simulator` | Yes | GPU simulated bifurcation (PyTorch CUDA) | torch + simulated-bifurcation + CUDA |
| Annealing | `dwave` | -- | D-Wave quantum annealer | D-Wave token |
| QAOA | `simulator` | No | CPU statevector simulation | qiskit |
| QAOA | `simulator` | Yes | GPU-accelerated Aer simulation | qiskit-aer + CUDA |
| QAOA | `ibm_quantum` | -- | IBM Quantum cloud hardware | IBM Quantum token |

---

## Command-Line Reference

### General Options

| Flag | Description |
|------|-------------|
| `evm` / `wasm` | Target bytecode language |
| `--sat` | Enable SAT-based superoptimization |
| `--greedy` | Enable greedy-only optimization |
| `--length` | Pure SAT approach (minimize instruction count) |
| `--size` | Minimize bytes-in-size objective |
| `--ub-greedy` | Use greedy algorithm for upper bound |
| `--sat-config <cfg>` | SAT configuration: `base`, `all`, etc. |
| `-c <name>` | Optimize a specific contract by name |
| `-v` | Verbose output |

### Quantum Options

| Flag | Default | Description |
|------|---------|-------------|
| `--quantum` | *(off)* | Enable the quantum solver pipeline |
| `--quantum-approach` | `qaoa` | Solver approach: `qaoa` or `annealing` |
| `--quantum-backend` | `simulator` | Backend: `simulator`, `ibm_quantum`, or `dwave` |
| `--quantum-token` | `None` | API token for cloud quantum services |
| `--use-gpu` | *(off)* | Use GPU-accelerated simulation |
| `--num-reads` | `1000` | Number of annealing sample reads |
| `--quantum-timeout` | `300.0` | Solver timeout in seconds |
| `--qaoa-layers` | `3` | QAOA circuit depth (parameter *p*) |
| `--shots` | `1024` | Measurement shots per QAOA circuit execution |

Additional parameters available via `QuantumConfig` (in `quantum/config.py`):

| Parameter | Default | Description |
|-----------|---------|-------------|
| `qaoa_optimizer` | `COBYLA` | Classical optimizer for QAOA variational loop |
| `qaoa_max_iter` | `100` | Maximum classical optimizer iterations |
| `annealing_time` | `20.0` | Annealing duration in microseconds (D-Wave) |
| `chain_strength` | `None` | D-Wave chain strength (`None` = auto-scaling) |
| `gpu_device_id` | `0` | CUDA device ID for multi-GPU systems |

---

## Project Structure

```
qop/
  superstack.py              Entry point
  README.md                  This file
  requirements.txt           Python dependencies (core + quantum)
  format.md                  SFS format specification

  quantum/                   Quantum optimization module
    projected_qubo.py        Projected QUBO: build compact QUBO over soft-clause decisions
    annealing_solver.py      Annealing solver (CPU Neal / GPU Simulated Bifurcation / D-Wave)
    config.py                QuantumConfig dataclass (backend, GPU, timeout settings)
    qaoa_solver.py           QAOA solver (Qiskit CPU/GPU/IBM Quantum)
    wcnf_to_qubo.py          Full WCNF-to-QUBO converter (Rosenberg reduction)
    solution_decoder.py      Map QUBO binary vectors back to SAT assignments
    qubo_solver_base.py      Abstract solver base class
    batch_solver.py          Batch QUBO solving utilities

  evm/                       EVM symbolic execution, greedy algorithm, SFS generation
    gasol_asm.py             EVM CLI entry point with parallel block processing
    sfs_generator/           SFS generation from EVM bytecode
    smt_encoding/            SAT/MaxSAT encoding engine
    greedy/                  Greedy optimization algorithm
    solution_generation/     Optimized bytecode output
    verification/            Solution verification

  evmopt/                    SAT encoding for stack-based languages (PySAT)
    evmx/
      oracle.py              SAT/quantum oracle with Projected QUBO integration
      options.py             Command-line options with quantum parameters
      evmx_api.py            API layer with quantum parameter overrides
      enc.py                 WCNF formula encoding
      evmx.py                Core optimization engine

  wasm/                      Wasm symbolic execution and optimization
    main.py                  Wasm CLI entry point
    greedy/                  Wasm greedy algorithm
    pywasm_developer/        Extended pywasm interpreter for symbolic execution

  scripts/                   Evaluation and benchmark scripts
    quantum_benchmark.py     Quantum vs classical comparison tool
    quantum_comparison.py    Multi-contract comparison script
    smoke_evaluation.py      Quick smoke test
    execute_all_subsets.py   Full benchmark evaluation
    table3.py                Generate Table 3 from results

  tests/
    quantum/                 Quantum module test suite

  results/                   Benchmark results
    benchmark_comparison.csv Three-contract comparison data

  benchmarks/                Benchmark programs (EVM and Wasm)
```

---

## Running Tests

```bash
# Quantum module tests
python3 -m pytest tests/quantum/ -v

# Original SuperStack smoke test (~15 min)
cd scripts
python3 smoke_evaluation.py [n_cpus]
```

---

## EVM Optimization Flags

| Objective Flag | Description |
|---------------|-------------|
| `--length` | Pure SAT: minimize instruction count |
| `--size` | MaxSAT: minimize bytes-in-size |
| *(none)* | MaxSAT: minimize gas cost |

| Configuration | Description |
|--------------|-------------|
| `--sat-config base` | Base constraints only |
| `--sat-config all` or `-A` | All optimization flags enabled |
| `--greedy` | Greedy algorithm only (fastest) |
| `--sat --ub-greedy` | SAT + greedy upper bound |

---

## Reproducing the Evaluation

### Smoke Test (~15 min)

```bash
cd scripts
python3 smoke_evaluation.py [n_cpus]
python3 gains_from_wsouper.py
python3 table3.py ../evaluation_smoke
```

### Full Evaluation (~10 hours)

```bash
cd scripts
python3 execute_all_subsets.py [n_cpus]
python3 table3.py ../evaluation_pldi_ae
```


