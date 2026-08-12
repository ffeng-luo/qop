import sys
import multiprocessing as mp
from execute_benchmark import run_experiments


def config1():
    config_wasm = [
        ["--greedy -w", "greedy"],
        ["--ub-greedy -w", "sat_all_greedy"],
        ["--ub-greedy -sat-d base -w", "sat_base_greedy"]
    ]
    benchmark_wasm = "../benchmarks/benchmark1"
    evaluation_wasm = "../evaluation_complete/benchmark1"
    contract_wasm = None

    # Configuration: list with flags and folder name for each execution, benchmark, where to store the results,
    # the csv file that contains the deployed contract (optional for the EVM) and the language
    configuration = [config_wasm, benchmark_wasm, evaluation_wasm, contract_wasm, "wasm"]
    return configuration


if __name__ == "__main__":
    if len(sys.argv) == 2:
        n_cpus = int(sys.argv[1])
    else:
        n_cpus = max(mp.cpu_count() - 1, 1)
    run_experiments([config1()], n_cpus)
