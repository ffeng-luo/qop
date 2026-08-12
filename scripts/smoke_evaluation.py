import sys
import multiprocessing as mp
from execute_benchmark import run_experiments


if __name__ == "__main__":
    if len(sys.argv) == 2:
        n_cpus = int(sys.argv[1])
    else:
        n_cpus = max(mp.cpu_count() // 2, mp.cpu_count() - 4, 1)

    # Configuration for contracts in dataset 1 (with timeout of 300s)
    config_wasm = [
        ["--greedy -w", "greedy"],
        ["--ub-greedy -w", "sat_all_greedy"],
        ["--ub-greedy -sat-d base -w", "sat_base_greedy"]
    ]
    benchmark_wasm = "../benchmarks/benchmark1_smoke"
    evaluation_wasm = "../evaluation_smoke/benchmark1"
    contract_wasm = None

    # Configuration for contracts in dataset 2 (with timeout of 10*(1+#store) and splitting blocks)

    config_wasm_circom = [
        ["--greedy --sp 40", "greedy"],
        ["--ub-greedy --sp 40", "sat_all_greedy"],
        ["--ub-greedy -sat-d base --sp 40", "sat_base_greedy"]
    ]
    benchmark_wasm_circom = "../benchmarks/benchmark2_smoke"
    evaluation_wasm_circom = "../evaluation_smoke/benchmark2"
    contract_wasm_circom = None

    # Configuration for contracts in dataset 3 (sequences from all contracts in source file)
    config_evm_dataset3 = [
        [" -size -term-encoding stack_vars -memory-encoding l_vars -tout 10", 'gasol_size'],
        [" -term-encoding stack_vars -memory-encoding l_vars -tout 10", 'gasol_gas'],
        [" --ub-greedy -length --sat -tout 10", 'sat_all_greedy'],
        ['--ub-greedy --length --sat --sat-config base -tout 10', 'sat_base_greedy'],
        [" --length --greedy", 'greedy']
    ]
    benchmark_evm_dataset3 = "../benchmarks/benchmark3_smoke"
    evaluation_evm_dataset3 = "../evaluation_smoke/benchmark3"
    contract_evm_dataset3 = None

    config_evm_dataset4 = [
        [" -size -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_size'],
        [" -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_gas'],
        [" --ub-greedy -length --sat -tout 10 -run", 'sat_all_greedy'],
        ['--ub-greedy --length --sat --sat-config base -tout 10 -run', 'sat_base_greedy'],
        [" --length --greedy -run", 'greedy']
    ]
    benchmark_evm_dataset4 = "../benchmarks/benchmark4_smoke"
    evaluation_evm_dataset4 = "../evaluation_smoke/benchmark4"
    contract_evm_dataset4 = "benchmark4.csv"

    config_evm_dataset5 = [
        [" -size -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_size'],
        [" -term-encoding stack_vars -memory-encoding l_vars -tout 10 -run", 'gasol_gas'],
        [" --ub-greedy -length --sat -tout 10 -run", 'sat_all_greedy'],
        ['--ub-greedy --length --sat --sat-config base -tout 10 -run', 'sat_base_greedy'],
        [" --length --greedy -run", 'greedy']
    ]
    benchmark_evm_dataset5 = "../benchmarks/benchmark5_smoke"
    evaluation_evm_dataset5 = "../evaluation_smoke/benchmark5"
    contract_evm_dataset5 = "benchmark5.csv"


    configs = [[config_wasm, benchmark_wasm, evaluation_wasm, contract_wasm, "wasm"],
               [config_wasm_circom, benchmark_wasm_circom, evaluation_wasm_circom, contract_wasm_circom, "wasm"],
               [config_evm_dataset3, benchmark_evm_dataset3, evaluation_evm_dataset3, contract_evm_dataset3, "evm"],
               [config_evm_dataset4, benchmark_evm_dataset4, evaluation_evm_dataset4, contract_evm_dataset4, "evm"],
               [config_evm_dataset5, benchmark_evm_dataset5, evaluation_evm_dataset5, contract_evm_dataset5, "evm"]]
    run_experiments(configs, n_cpus)
