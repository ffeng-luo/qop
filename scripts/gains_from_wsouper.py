import glob
import os
import shlex
import subprocess
import pandas as pd
from collections import defaultdict 


def run_command(cmd):
    FNULL = open(os.devnull, 'w')
    solc_p = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE,
                              stderr=FNULL)
    return solc_p.communicate()[0].decode()


def analyze_wasm(wasm_file: str, wasm_dir: str):
    superstack = f'{wasm_dir}/superstack.py'
    command = f'python3 {superstack} wasm -info {wasm_file}'

    output = run_command(command)
    lines = [line for line in output.split("\n") if line != '']
    n_instrs = [int(line.split(" ")[3]) for line in lines if line.startswith("Initial")][0]
    
    # The number of instructions appears in the second to last line
    return n_instrs


def run_experiments(wasm_dir, program2instrs, keyword):    
    # Project folder
    project_folder = '..'

    # Iterator with all files to analyze
    files_to_analyze = glob.glob(f'{wasm_dir}/*.wasm')

    for wasm_file in files_to_analyze:
        filename = wasm_file.split("/")[-1].split(".")[0]
        # Remove the suffix that indicates if it is optimized (best) or not (initial)
        program_name = "_".join(filename.split("_")[:-1])
        n_instrs = analyze_wasm(wasm_file, project_folder)
        program2instrs[program_name][keyword] = n_instrs


if __name__ == "__main__":

    program_instrs = defaultdict(lambda:{})
    # First we compute the number of instructions in
    # the unoptimized programs
    wasm_dir = '../benchmarks/benchmark1'    

    run_experiments(wasm_dir, program_instrs, "original")

    # Then we compute the number of instructions in 
    # the optimized programs
    wasm_dir = '../benchmarks/benchmark1_wsouper'    

    run_experiments(wasm_dir, program_instrs, "optimized")

    df_rows = []
    for program_name, instruction_info in program_instrs.items():
        df_rows.append({"name": program_name, "original": instruction_info["original"],
                        "optimized": instruction_info["optimized"]})
    csv_file = "wsouper_results.csv"
    print("Optimization results stored in", csv_file)
    pd.DataFrame(df_rows).to_csv(csv_file)
