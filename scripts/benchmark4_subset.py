import sys
import multiprocessing as mp
from execute_benchmark import run_experiments


def config4_subset():
    config_evm = [
        [" -size -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_size'],
        [" -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_gas'],
        [" --ub-greedy -length --sat -tout 10 -run", 'sat_all_greedy'],
        ['--ub-greedy --length --sat --sat-config base -tout 10 -run', 'sat_base_greedy'],
        [" --length --greedy -run", 'greedy']
    ]
    benchmark_evm = "../benchmarks/benchmark4_subset"
    evaluation_evm = "../evaluation_pldi_ae/benchmark4"
    contract_evm = "benchmark4.csv"

    # Configuration: list with flags and folder name for each execution, benchmark, where to store the results,
    # the csv file that contains the deployed contract (optional for the EVM) and the language
    configuration = [config_evm, benchmark_evm, evaluation_evm, contract_evm, "evm"]
    return configuration


if __name__ == "__main__":
    if len(sys.argv) == 2:
        n_cpus = int(sys.argv[1])
    else:
        n_cpus = max(mp.cpu_count() - 1, 1)
    run_experiments([config4_subset()], n_cpus)
