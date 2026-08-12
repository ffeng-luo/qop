import sys
import multiprocessing as mp
from execute_benchmark import run_experiments


def config2_60_subset():
    config_wasm = [
        ["--greedy --sp 60", "greedy"],
        ["--ub-greedy --sp 60", "sat_all_greedy"],
        ["--ub-greedy -sat-d base --sp 60", "sat_base_greedy"]
    ]
    benchmark_wasm = "../benchmarks/benchmark2_subset"
    evaluation_wasm = "../evaluation_pldi_ae/benchmark2"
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
    run_experiments([config2_60_subset()], n_cpus)
