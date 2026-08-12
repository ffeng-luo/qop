#!/usr/bin/env python3
"""
Quantum vs Classical Benchmark for SuperStack.

Compare classical SAT/MaxSAT solvers with quantum solvers (QAOA, simulated annealing)
on smart contract gas optimization benchmarks.

Usage:
    python3 quantum_benchmark.py --benchmark smoke --approach both --output results.csv
    python3 quantum_benchmark.py --benchmark 4_subset --approach qaoa --backend ibm_quantum --token YOUR_TOKEN
"""
import argparse
import csv
import os
import subprocess
import sys
import time
from pathlib import Path


def find_benchmark_files(benchmark_name):
    """Find all .json_solc files in the benchmark directory.

    Searches several conventional directory names under ``benchmarks/``.

    Parameters
    ----------
    benchmark_name : str
        Short name for the benchmark set (e.g. ``"4_smoke"``, ``"3_subset"``).

    Returns
    -------
    tuple[list[Path], Path | None]
        Sorted list of matching files and the benchmark directory, or an
        empty list and ``None`` when nothing is found.
    """
    base = Path(__file__).resolve().parent.parent / "benchmarks"
    candidates = [
        base / f"benchmark{benchmark_name}",
        base / f"benchmark{benchmark_name}_smoke",
        base / f"benchmark{benchmark_name}_subset",
    ]
    for d in candidates:
        if d.exists():
            files = sorted(d.glob("*.json_solc"))
            if files:
                return files, d
    return [], None


def run_optimization(input_file, contract, extra_args, timeout=300):
    """Run superstack.py with given arguments and return timing + status.

    Parameters
    ----------
    input_file : Path
        Path to the ``.json_solc`` contract input file.
    contract : str or None
        Contract name to pass via ``-c``, or ``None`` to optimise all.
    extra_args : list[str]
        Additional CLI flags (e.g. solver selection).
    timeout : float
        Maximum wall-clock seconds before the run is killed.

    Returns
    -------
    dict
        ``{"time": float, "status": str}`` where *status* is one of
        ``"optimal"``, ``"completed"``, ``"timeout"``, or ``"error: ..."``.
    """
    project_root = Path(__file__).resolve().parent.parent
    cmd = [
        sys.executable, str(project_root / "superstack.py"),
        "evm", str(input_file), "--length",
    ]
    if contract:
        cmd.extend(["-c", contract])
    cmd.extend(extra_args)

    start = time.time()
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            cwd=str(project_root),
        )
        elapsed = time.time() - start
        output = result.stdout + result.stderr
        if "Optimal" in output:
            status = "optimal"
        elif result.returncode == 0:
            status = "completed"
        else:
            status = "error"
    except subprocess.TimeoutExpired:
        elapsed = timeout
        status = "timeout"
    except Exception as e:
        elapsed = time.time() - start
        status = f"error: {str(e)}"

    return {"time": round(elapsed, 2), "status": status}


def get_contracts(json_file):
    """Extract contract names from a json_solc file.

    For simplicity the benchmark is run without the ``-c`` flag so that all
    contracts in the file are processed.  Returns a list containing a single
    ``None`` sentinel.
    """
    return [None]


def build_approaches(args):
    """Build a list of (label, extra_args) pairs from CLI arguments.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command-line arguments.

    Returns
    -------
    list[tuple[str, list[str]]]
        Each entry is ``(human_label, extra_cli_flags)``.
    """
    approaches = []

    # Classical baseline (SAT encoding via evmx)
    approaches.append(("classical_sat", ["--sat", "--sat-config", "all"]))

    # Quantum common flags
    quantum_base = ["--quantum", "--quantum-backend", args.backend]
    if args.token:
        quantum_base.extend(["--quantum-token", args.token])

    if args.approach in ("qaoa", "both"):
        approaches.append(("qaoa", quantum_base + [
            "--quantum-approach", "qaoa",
            "--qaoa-layers", str(args.qaoa_layers),
            "--shots", str(args.shots),
        ]))

    if args.approach in ("annealing", "both"):
        approaches.append(("annealing", quantum_base + [
            "--quantum-approach", "annealing",
            "--num-reads", str(args.num_reads),
        ]))

    return approaches


def print_summary(results, approaches):
    """Print an aggregate summary table to stdout.

    Parameters
    ----------
    results : list[dict]
        Collected per-run result dicts.
    approaches : list[tuple[str, list[str]]]
        The approach definitions used during benchmarking.
    """
    print(f"\nSummary:")
    for label, _ in approaches:
        subset = [r for r in results if r["approach"] == label]
        if not subset:
            continue
        avg_time = sum(r["time"] for r in subset) / len(subset)
        optimal = sum(1 for r in subset if r["status"] == "optimal")
        completed = sum(1 for r in subset if r["status"] in ("optimal", "completed"))
        errors = sum(1 for r in subset if r["status"].startswith("error"))
        timeouts = sum(1 for r in subset if r["status"] == "timeout")
        print(f"  {label:20s}: avg_time={avg_time:.2f}s  "
              f"optimal={optimal}/{len(subset)}  "
              f"completed={completed}/{len(subset)}  "
              f"errors={errors}  timeouts={timeouts}")


def main():
    parser = argparse.ArgumentParser(
        description="Quantum vs Classical Benchmark for SuperStack",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  %(prog)s --benchmark 4_smoke --approach both --output results.csv\n"
            "  %(prog)s --benchmark 3_subset --approach qaoa --backend ibm_quantum --token TOKEN\n"
            "  %(prog)s --benchmark 4_smoke --approach annealing --backend dwave --token TOKEN\n"
        ),
    )
    parser.add_argument("--benchmark", default="4_smoke",
                        help="Benchmark set name, e.g. 4_smoke, 3_subset (default: 4_smoke)")
    parser.add_argument("--approach", default="both",
                        choices=["qaoa", "annealing", "both"],
                        help="Quantum approach to benchmark (default: both)")
    parser.add_argument("--backend", default="simulator",
                        choices=["simulator", "ibm_quantum", "dwave"],
                        help="Quantum backend (default: simulator)")
    parser.add_argument("--token", default=None,
                        help="API token for quantum cloud service")
    parser.add_argument("--qaoa-layers", type=int, default=3,
                        help="QAOA circuit depth p (default: 3)")
    parser.add_argument("--shots", type=int, default=2048,
                        help="Number of measurement shots for QAOA (default: 2048)")
    parser.add_argument("--num-reads", type=int, default=1000,
                        help="Number of annealing reads (default: 1000)")
    parser.add_argument("--timeout", type=float, default=300,
                        help="Per-run timeout in seconds (default: 300)")
    parser.add_argument("--output", default="quantum_benchmark_results.csv",
                        help="Output CSV file path (default: quantum_benchmark_results.csv)")
    args = parser.parse_args()

    # Locate benchmark files
    files, bench_dir = find_benchmark_files(args.benchmark)
    if not files:
        print(f"Error: no benchmark files found for '{args.benchmark}'")
        print("Searched under benchmarks/ for directories matching the name.")
        sys.exit(1)

    print(f"Benchmark : {args.benchmark}")
    print(f"Directory : {bench_dir}")
    print(f"Files     : {len(files)}")
    print(f"Approach  : {args.approach}")
    print(f"Backend   : {args.backend}")
    print(f"Timeout   : {args.timeout}s")
    print("=" * 70)

    approaches = build_approaches(args)
    results = []

    for fpath in files:
        fname = fpath.name
        contracts = get_contracts(fpath)

        for contract in contracts:
            contract_label = contract or "all"
            print(f"\n--- {fname} ({contract_label}) ---")

            for label, extra_args in approaches:
                print(f"  [{label:20s}] ", end="", flush=True)
                result = run_optimization(fpath, contract, extra_args, args.timeout)
                print(f"time={result['time']:>8.2f}s  status={result['status']}")
                results.append({
                    "file": fname,
                    "contract": contract_label,
                    "approach": label,
                    "time": result["time"],
                    "status": result["status"],
                })

    # Write CSV output
    fieldnames = ["file", "contract", "approach", "time", "status"]
    with open(args.output, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\n{'=' * 70}")
    print(f"Results saved to {args.output}")

    print_summary(results, approaches)


if __name__ == "__main__":
    main()
