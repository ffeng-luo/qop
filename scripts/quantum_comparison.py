#!/usr/bin/env python3
"""
Quantum vs Classical Comparison Experiment.

Compares five optimization approaches on EVM smart contract benchmarks:
  1. Classical SAT (SuperStack baseline)
  2. QAOA CPU simulator
  3. QAOA GPU simulator
  4. Quantum Annealing CPU simulator
  5. Quantum Annealing GPU simulator

Metrics: gas saved, size saved, length saved, solver time, total time.
Results are written to CSV and a summary table is printed.
"""

import argparse
import csv
import os
import re
import subprocess
import sys
import time
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUPERSTACK = str(PROJECT_ROOT / "superstack.py")


# ---------------------------------------------------------------------------
# Approach definitions
# ---------------------------------------------------------------------------

APPROACHES = {
    "classical_sat": {
        "label": "Classical SAT",
        "flags": ["--sat", "--length", "--ub-greedy", "-sat-config", "all"],
    },
    "qaoa_cpu": {
        "label": "QAOA CPU",
        "flags": ["--quantum", "--quantum-approach", "qaoa",
                  "--quantum-backend", "simulator",
                  "--sat", "--length", "--ub-greedy", "-sat-config", "all",
                  "--qaoa-layers", "3", "--shots", "1024"],
    },
    "qaoa_gpu": {
        "label": "QAOA GPU",
        "flags": ["--quantum", "--quantum-approach", "qaoa",
                  "--quantum-backend", "simulator", "--use-gpu",
                  "--sat", "--length", "--ub-greedy", "-sat-config", "all",
                  "--qaoa-layers", "3", "--shots", "1024"],
    },
    "annealing_cpu": {
        "label": "Annealing CPU",
        "flags": ["--quantum", "--quantum-approach", "annealing",
                  "--quantum-backend", "simulator",
                  "--sat", "--length", "--ub-greedy", "-sat-config", "all",
                  "--num-reads", "1000"],
    },
    "annealing_gpu": {
        "label": "Annealing GPU",
        "flags": ["--quantum", "--quantum-approach", "annealing",
                  "--quantum-backend", "simulator", "--use-gpu",
                  "--sat", "--length", "--ub-greedy", "-sat-config", "all",
                  "--num-reads", "1000"],
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def find_benchmark_files(benchmark_dir):
    """Return sorted list of .json_solc files in a benchmark directory."""
    d = Path(benchmark_dir)
    if not d.exists():
        return []
    return sorted(d.glob("*.json_solc"))


def get_contracts_from_file(json_solc_path):
    """Extract contract names from a json_solc file."""
    try:
        with open(json_solc_path) as f:
            data = json.load(f)
        if "contracts" in data:
            contracts = []
            for key in data["contracts"]:
                # key format: "filename:ContractName"
                parts = key.split(":")
                if len(parts) >= 2:
                    contracts.append(parts[-1])
                else:
                    contracts.append(key)
            return contracts
        return [None]
    except Exception:
        return [None]


def parse_csv_results(csv_path):
    """Parse a SuperStack CSV output file and aggregate statistics."""
    result = {
        "total_initial_gas": 0,
        "total_optimized_gas": 0,
        "total_saved_gas": 0,
        "total_initial_size": 0,
        "total_optimized_size": 0,
        "total_saved_size": 0,
        "total_saved_length": 0,
        "total_solver_time": 0.0,
        "blocks_optimized": 0,
        "blocks_total": 0,
        "blocks_optimal": 0,
        "blocks_fallback": 0,
    }

    if not os.path.exists(csv_path):
        return None

    try:
        import pandas as pd
        df = pd.read_csv(csv_path)

        result["blocks_total"] = len(df)

        if "saved_gas" in df.columns:
            result["total_saved_gas"] = int(df["saved_gas"].sum())
        if "saved_size" in df.columns:
            result["total_saved_size"] = int(df["saved_size"].sum())
        if "saved_length" in df.columns:
            result["total_saved_length"] = int(df["saved_length"].sum())
        if "initial_estimated_gas" in df.columns:
            result["total_initial_gas"] = int(df["initial_estimated_gas"].sum())
        if "optimized_estimated_gas" in df.columns:
            result["total_optimized_gas"] = int(df["optimized_estimated_gas"].sum())
        if "initial_estimated_size" in df.columns and "initial_estimated_size" in df.columns:
            result["total_initial_size"] = int(df["initial_estimated_size"].sum())
        if "optimized_estimated_size" in df.columns:
            result["total_optimized_size"] = int(df["optimized_estimated_size"].sum())
        if "solver_time_in_sec" in df.columns:
            result["total_solver_time"] = float(df["solver_time_in_sec"].sum())
        if "model_found" in df.columns:
            result["blocks_optimized"] = int(df["model_found"].sum())
        if "shown_optimal" in df.columns:
            result["blocks_optimal"] = int(df["shown_optimal"].sum())

        return result
    except Exception as e:
        print(f"  Warning: failed to parse CSV {csv_path}: {e}")
        return None


def run_single_experiment(json_solc_file, contract, approach_key, approach_flags, timeout, output_dir):
    """Run SuperStack with given flags and return results dict."""
    fname = Path(json_solc_file).stem
    contract_label = contract or "all"
    tag = f"{fname}_{contract_label}_{approach_key}"

    csv_path = str(Path(output_dir) / f"{tag}.csv")
    output_path = str(Path(output_dir) / f"{tag}_optimized.json_solc")

    cmd = [
        sys.executable, SUPERSTACK, "evm", str(json_solc_file),
    ]
    if contract:
        cmd.extend(["-c", contract])
    cmd.extend(approach_flags)
    cmd.extend(["-csv", csv_path, "-o", output_path])

    start_wall = time.time()
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            cwd=str(PROJECT_ROOT),
        )
        wall_time = time.time() - start_wall
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        output = stdout + stderr
        returncode = proc.returncode

        # Check for quantum fallback
        fallback = "falling back to classical" in output.lower()

        # Check for optimal
        status = "completed"
        if "Optimal" in output:
            status = "optimal"
        elif returncode != 0:
            status = "error"

    except subprocess.TimeoutExpired:
        wall_time = timeout
        status = "timeout"
        fallback = False
        output = ""
    except Exception as e:
        wall_time = time.time() - start_wall
        status = f"error: {str(e)}"
        fallback = False
        output = ""

    # Parse CSV for detailed metrics
    csv_data = parse_csv_results(csv_path)

    result = {
        "file": fname,
        "contract": contract_label,
        "approach": approach_key,
        "wall_time": round(wall_time, 3),
        "status": status,
        "fallback": fallback,
    }

    if csv_data:
        result.update({
            "initial_gas": csv_data["total_initial_gas"],
            "saved_gas": csv_data["total_saved_gas"],
            "saved_size": csv_data["total_saved_size"],
            "saved_length": csv_data["total_saved_length"],
            "solver_time": round(csv_data["total_solver_time"], 3),
            "blocks_total": csv_data["blocks_total"],
            "blocks_optimized": csv_data["blocks_optimized"],
            "blocks_optimal": csv_data["blocks_optimal"],
        })
    else:
        result.update({
            "initial_gas": 0,
            "saved_gas": 0,
            "saved_size": 0,
            "saved_length": 0,
            "solver_time": 0.0,
            "blocks_total": 0,
            "blocks_optimized": 0,
            "blocks_optimal": 0,
        })

    return result


# ---------------------------------------------------------------------------
# Summary printing
# ---------------------------------------------------------------------------

def print_summary_table(results, approaches_used):
    """Print a formatted comparison table."""
    print("\n" + "=" * 100)
    print("COMPARISON RESULTS SUMMARY")
    print("=" * 100)

    # Group by file+contract
    groups = {}
    for r in results:
        key = (r["file"], r["contract"])
        if key not in groups:
            groups[key] = {}
        groups[key][r["approach"]] = r

    # Per-file table
    for (fname, contract), approach_data in groups.items():
        print(f"\n--- {fname} (contract: {contract}) ---")
        print(f"{'Approach':<20s} {'Wall Time':>10s} {'Solver Time':>12s} {'Gas Saved':>10s} "
              f"{'Size Saved':>10s} {'Len Saved':>10s} {'Blocks Opt':>10s} {'Status':>10s} {'Fallback':>10s}")
        print("-" * 112)

        for ak in approaches_used:
            if ak not in approach_data:
                continue
            r = approach_data[ak]
            print(f"{APPROACHES[ak]['label']:<20s} "
                  f"{r['wall_time']:>9.2f}s "
                  f"{r['solver_time']:>11.3f}s "
                  f"{r['saved_gas']:>10d} "
                  f"{r['saved_size']:>10d} "
                  f"{r['saved_length']:>10d} "
                  f"{r['blocks_optimized']:>6d}/{r['blocks_total']:<3d} "
                  f"{r['status']:>10s} "
                  f"{'Yes' if r['fallback'] else 'No':>10s}")

    # Aggregate table
    print("\n" + "=" * 100)
    print("AGGREGATE RESULTS (across all files)")
    print("=" * 100)
    print(f"{'Approach':<20s} {'Total Wall':>11s} {'Total Solver':>13s} {'Total Gas':>10s} "
          f"{'Total Size':>10s} {'Total Len':>10s} {'Blocks Opt':>11s} {'Fallbacks':>10s}")
    print("-" * 105)

    for ak in approaches_used:
        subset = [r for r in results if r["approach"] == ak]
        if not subset:
            continue
        total_wall = sum(r["wall_time"] for r in subset)
        total_solver = sum(r["solver_time"] for r in subset)
        total_gas = sum(r["saved_gas"] for r in subset)
        total_size = sum(r["saved_size"] for r in subset)
        total_len = sum(r["saved_length"] for r in subset)
        total_opt = sum(r["blocks_optimized"] for r in subset)
        total_blocks = sum(r["blocks_total"] for r in subset)
        total_fb = sum(1 for r in subset if r["fallback"])

        print(f"{APPROACHES[ak]['label']:<20s} "
              f"{total_wall:>10.2f}s "
              f"{total_solver:>12.3f}s "
              f"{total_gas:>10d} "
              f"{total_size:>10d} "
              f"{total_len:>10d} "
              f"{total_opt:>7d}/{total_blocks:<3d} "
              f"{total_fb:>10d}")

    # Comparison with classical baseline
    classical_results = [r for r in results if r["approach"] == "classical_sat"]
    if classical_results:
        classical_gas = sum(r["saved_gas"] for r in classical_results)
        classical_time = sum(r["wall_time"] for r in classical_results)

        print("\n" + "=" * 100)
        print("COMPARISON vs CLASSICAL BASELINE")
        print("=" * 100)
        print(f"{'Approach':<20s} {'Gas Ratio':>12s} {'Speed Ratio':>12s} {'Notes'}")
        print("-" * 70)

        for ak in approaches_used:
            if ak == "classical_sat":
                continue
            subset = [r for r in results if r["approach"] == ak]
            if not subset:
                continue
            q_gas = sum(r["saved_gas"] for r in subset)
            q_time = sum(r["wall_time"] for r in subset)

            gas_ratio = f"{q_gas/classical_gas:.2f}x" if classical_gas > 0 else "N/A"
            speed_ratio = f"{classical_time/q_time:.2f}x" if q_time > 0 else "N/A"
            fallbacks = sum(1 for r in subset if r["fallback"])
            note = f"{fallbacks} fallbacks" if fallbacks > 0 else "no fallbacks"

            print(f"{APPROACHES[ak]['label']:<20s} "
                  f"{gas_ratio:>12s} "
                  f"{speed_ratio:>12s} "
                  f"  {note}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Quantum vs Classical Comparison Experiment for SuperStack",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--benchmark-dir", required=True,
                        help="Directory containing .json_solc benchmark files")
    parser.add_argument("--approaches", nargs="+",
                        default=["classical_sat", "qaoa_cpu", "qaoa_gpu", "annealing_cpu", "annealing_gpu"],
                        choices=list(APPROACHES.keys()),
                        help="Approaches to compare (default: all five)")
    parser.add_argument("--contract", default=None,
                        help="Specific contract name to optimize (default: first found)")
    parser.add_argument("--timeout", type=float, default=600,
                        help="Per-file timeout in seconds (default: 600)")
    parser.add_argument("--output-dir", default=None,
                        help="Directory for output CSVs (default: results/<timestamp>)")
    parser.add_argument("--output-csv", default=None,
                        help="Path for combined results CSV")
    parser.add_argument("--max-files", type=int, default=None,
                        help="Max number of benchmark files to process")

    args = parser.parse_args()

    # Setup output directory
    if args.output_dir is None:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        args.output_dir = str(PROJECT_ROOT / "results" / timestamp)
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)

    if args.output_csv is None:
        args.output_csv = str(Path(args.output_dir) / "comparison_results.csv")

    # Find benchmark files
    files = find_benchmark_files(args.benchmark_dir)
    if not files:
        print(f"Error: no .json_solc files found in {args.benchmark_dir}")
        sys.exit(1)

    if args.max_files:
        files = files[:args.max_files]

    print(f"Benchmark dir : {args.benchmark_dir}")
    print(f"Files         : {len(files)}")
    print(f"Approaches    : {', '.join(args.approaches)}")
    print(f"Timeout       : {args.timeout}s")
    print(f"Output dir    : {args.output_dir}")
    print("=" * 70)

    all_results = []

    for fpath in files:
        fname = fpath.name

        # Determine contract(s) to optimize
        if args.contract:
            contracts = [args.contract]
        else:
            contracts = get_contracts_from_file(fpath)
            if not contracts or contracts == [None]:
                contracts = [None]

        for contract in contracts:
            contract_label = contract or "all"
            print(f"\n{'='*70}")
            print(f"File: {fname} | Contract: {contract_label}")
            print(f"{'='*70}")

            for ak in args.approaches:
                approach_info = APPROACHES[ak]
                print(f"  [{approach_info['label']:<20s}] ", end="", flush=True)

                result = run_single_experiment(
                    fpath, contract, ak, approach_info["flags"],
                    args.timeout, args.output_dir,
                )
                all_results.append(result)

                status_str = result["status"]
                if result["fallback"]:
                    status_str += " (fallback)"
                print(f"wall={result['wall_time']:>8.2f}s  "
                      f"solver={result['solver_time']:>8.3f}s  "
                      f"gas_saved={result['saved_gas']:>6d}  "
                      f"len_saved={result['saved_length']:>4d}  "
                      f"status={status_str}")

    # Write combined CSV
    fieldnames = ["file", "contract", "approach", "wall_time", "solver_time",
                  "status", "fallback", "initial_gas", "saved_gas", "saved_size",
                  "saved_length", "blocks_total", "blocks_optimized", "blocks_optimal"]
    with open(args.output_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_results)

    print(f"\nResults saved to {args.output_csv}")

    # Print summary
    print_summary_table(all_results, args.approaches)


if __name__ == "__main__":
    main()
