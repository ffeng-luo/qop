import os
import glob
from pathlib import Path
from typing import Tuple, Dict
from math import ceil
import numpy as np
import pandas as pd
import tabulate
import sys

# Criteria used to optimize according to the initial category
optimized_criteria = {"gasol_size": "size", "gasol_gas": "gas", "greedy": "length", "sat_base_greedy": "length", "sat_all_greedy": "length"}

subset_language = {"benchmark1": "wasm", "benchmark2": "wasm", "benchmark3": "evm", "benchmark4": "evm", "benchmark5": "evm"}
subset_criteria = {"benchmark1": ["length"], "benchmark2": ["length"], "benchmark3": ["gas", "size"], 
                   "benchmark4": ["gas", "size"], "benchmark5": ["gas", "size"]}

def set_name(set_n: int, criteria: str):
    criteria_repr = "g" if criteria == "gas" else "s" if criteria == "size" else "l" 
    return f"({set_n}){criteria_repr}"

def process_info_results_folder(results_dir: str, criteria: str) -> Tuple[pd.DataFrame, pd.DataFrame]: 
    info_per_file_category = []
    df_seq_list = []
    for folder in [Path(f.path) for f in os.scandir(results_dir) if f.is_dir()]:
        csv_folder = folder.joinpath('csv')
        output_folder = folder.joinpath('output')  
        
        for analyzed_file_path in glob.glob(str(csv_folder) + "/*csv"):
            analyzed_file = analyzed_file_path.split("/")[-1]
            analyzed_df = pd.read_csv(analyzed_file_path)
            analyzed_file_name = analyzed_file[:-4]

            analyzed_output_file = output_folder.joinpath(analyzed_file_name + ".txt")
            with open(analyzed_output_file, 'r') as f:
                output = f.read()
                lines = [line for line in output.split("\n") if line != '']
                # The time spent by the parsing, symbolic execution and reconstruction of the generated solution
                # is stored in the second to last line in the output. We need to add it to the time spent by the solver
                symbolic_time = float(lines[-1].split(" ")[2])

                # The total cost according to the corresponding criteria (gas, size or length) is included in the 
                # output file. These costs cannot be inferred directly from the results from the sequences 
                # because JUMP instructions and other control flow are missing
                cost_lines = [line for line in lines if line.startswith("Initial")]
                
                # Format: "Initial {length,size,gas} cost: XX"
                cost_dict = dict()
                for cost_line in cost_lines:
                    param = cost_line.split(" ")[1]
                    total_cost = int(cost_line.split(" ")[3])
                    cost_dict[f"total_{param}"] = total_cost

            # Filter the blocks that achieve some savings to compute the gains according to 
            # the corresponding criteria
            gains = analyzed_df[analyzed_df[f"saved_{optimized_criteria[folder.name]}"] > 0][f"saved_{criteria}"].sum()
            solver_time = analyzed_df["solver_time_in_sec"].sum()
            
            # Relevant information to consider
            dataset_info = {"file": analyzed_file_name, 
                            "solver_time": solver_time / 60,
                            "total_time": solver_time / 60 + symbolic_time / 60,
                            "gains": gains, 
                            "category": folder.name
                        }
            dataset_info.update(cost_dict)
            
            analyzed_df["category"] = folder.name
            analyzed_df["file"] = analyzed_file        
            info_per_file_category.append(dataset_info)
            df_seq_list.append(analyzed_df)

    df_file = pd.DataFrame(info_per_file_category)
    df_seqs = pd.concat(df_seq_list)

    return df_file, df_seqs

def printk(number):
    if number > 1000:
        return f"{number//1000}k"
    return number

def info_wsouper(programs):
    # File that contains the savings from csv
    csv_file = "wsouper_results.csv"
    df_wsouper = pd.read_csv(csv_file)

    files_rows = df_wsouper["name"].isin(programs)

    # The achieved savings correspond to the difference between the number of instructions in the
    # optimized file and the original. Sometimes, the resulting optimized file is larger, and
    # hence, we compute the max with 0.
    df_wsouper["savings"] = df_wsouper.apply(lambda x: max(x["original"] - x["optimized"], 0), axis=1)
    return df_wsouper[files_rows]["savings"].sum(), df_wsouper[files_rows]["original"].sum()


def other_superstack_row_from_information(results_dir: str, dataset_id: int, criteria: str, language: str) -> Tuple[Dict, Dict]: 
    df_file_dataset, df_seqs_dataset = process_info_results_folder(results_dir, criteria)
    
    # We group the obtained results per category and sum the results (as we are retrieving
    # the total time and overhead)
    grouped_df = df_file_dataset[["category", "total_time", "gains", f"total_{criteria}"]].groupby(by=["category"]).sum()

    # We first filter the sequences for the category all
    all_seqs = df_seqs_dataset[df_seqs_dataset["category"] == "sat_all_greedy"]
    
    if language == "evm":
        # For EVM, timeout blocks correspond to those blocks for which the SAT encoder has found no model
        # and the time limit has been reached. If the SAT encoder has found no model but the time limit was
        # not reached, it means that the initial problem was unsatisfiable (due to dominance and redundant constraints)
        tout_distr = all_seqs[(all_seqs["chosen_block_tag"] == "greedy_no_model") & (abs(all_seqs["solver_time_in_sec"] - all_seqs["timeout"]) < 1)]["initial_n_instrs"]
    else:
        # For Wasm, we have annotated the outcome as 'no_model' for unsatisfiable blocks 
        tout_distr = all_seqs[(all_seqs["outcome"] == "no_model")]["initial_n_instrs"]

    sz = round(tout_distr.agg("mean"), 2)
    touts = tout_distr.shape[0]
    t_grd = grouped_df.loc["greedy", "total_time"]
    
    # Avoid showing 0 if time is less than a minute (for smoke test phase)
    t_grd =  1 if round(t_grd) == 0 else t_grd
    
    # Relevant fields shown in Table 1 for SuperStack
    superstack_row = {"set": set_name(dataset_id, criteria), 
                      "T_gr": ceil(grouped_df.loc["greedy", "total_time"]), 
                      "S_gr": printk(grouped_df.loc["greedy", "gains"]),
                      "T_basic": round(grouped_df.loc["sat_base_greedy", "total_time"]),
                      "S_basic": printk(grouped_df.loc["sat_base_greedy", "gains"]),
                      "T_all": round(grouped_df.loc["sat_all_greedy", "total_time"]),
                      "S_all": printk(grouped_df.loc["sat_all_greedy", "gains"]),
                      "%S_all": round((100 * grouped_df.loc["sat_all_greedy", "gains"]) / grouped_df.loc["sat_all_greedy", f"total_{criteria}"],2),
                      "#tout": touts,
                      "sz": sz,
    }

    # Times and gains from the tool we are comparing with
    gains_comparison = None 
    time_comparison = None 

    comparison_row = {
        "set": set_name(dataset_id, criteria), 
        "T_oth": np.nan,
        "S_oth": np.nan,
        "%S_oth": np.nan,
        "#tout": np.nan,
        "sz": np.nan,
    }

    # If we are analyzing the EVM datasets, we also retrieve the results from GASOL
    if language == "evm":
        category = f"gasol_{criteria}"
        oth_seqs = df_seqs_dataset[df_seqs_dataset["category"] == category]
        
        # In GASOL, we just need to consider those blocks with no model, as there is no
        # greedy algorithm to find an equivalent solution.
        tout_distr_gasol = oth_seqs[(oth_seqs["outcome"] == "no_model")]["initial_n_instrs"]
        sz = round(tout_distr_gasol.agg("mean"), 2)
        touts = tout_distr_gasol.shape[0]

        gains_comparison = int(grouped_df.loc[category, "gains"]) 
        time_comparison = float(grouped_df.loc[category, "total_time"])

        comparison_row.update({
            "T_oth": round(time_comparison),
            "S_oth": printk(gains_comparison),
            "%S_oth": round((100 * grouped_df.loc[category, "gains"]) / grouped_df.loc[category, f"total_{criteria}"],2),
            "#tout": touts,
            "sz": sz,
        })
    else:
        if dataset_id == 1:
            programs_without_suffix = set("_".join(program.split("_")[:-1]) for program in df_file_dataset["file"])
            # To compute the gains from wsouper, we need to compare the number of instructions
            # from the initial code and the optimized code
            gains_comparison, original_n_instrs = info_wsouper(programs_without_suffix)
            comparison_row.update({
                "S_oth": gains_comparison,
                "%S_oth": round(100 * gains_comparison / original_n_instrs,2),

            })
        # No information regarding wsouper for dataset2
    
    # Information for gain_rows is deduced from the information from superstack and the comparison
    gains_row = {"set": set_name(dataset_id, criteria), "T": np.nan, "%S": np.nan}
    
    if time_comparison is not None:
        time_superstack = float(grouped_df.loc["sat_all_greedy", "total_time"])
        gains_row["T"] = round(time_comparison / time_superstack, 2)
    if gains_comparison is not None:
        gains_superstack = int(grouped_df.loc["sat_all_greedy", "gains"])
        gains_row["%S"] = round(100*(gains_superstack - gains_comparison) / gains_comparison, 2)

    return superstack_row, comparison_row, gains_row

def table3(evaluation_folder: str):
    if not Path(evaluation_folder).is_dir():
        raise ValueError("Provide a path to a directory")

    benchmarks_info = []

    for subdir in [Path(f.path) for f in os.scandir(evaluation_folder) if f.is_dir()]:
        benchmark_set = subdir.name.split("_")[0]
        if not benchmark_set.startswith("benchmark"):
            raise ValueError("Wrong format for subfolder. Expected 'benchmark*'")
        benchmark_number = int(benchmark_set[9])

        for criteria in subset_criteria[benchmark_set]:
            benchmarks_info.append([subdir, benchmark_number, criteria, subset_language[benchmark_set]])

    # Same order as  in the Paper
    benchmarks_info = sorted(benchmarks_info, key=lambda x: 10* ["length", "gas", "size"].index(x[2]) + x[1])
    comparison_rows = []
    superstack_rows = []
    gains_rows = []

    for benchmark_info in benchmarks_info:
        print(f"Processing {benchmark_info[0]} results for {benchmark_info[2]}")
        superstack_row, comparison_row, gains_row = other_superstack_row_from_information(*benchmark_info)
        
        superstack_rows.append(superstack_row)
        comparison_rows.append(comparison_row)
        gains_rows.append(gains_row)

    df_superstack = pd.DataFrame(superstack_rows)
    df_comparison = pd.DataFrame(comparison_rows)
    df_gains = pd.DataFrame(gains_rows)

    print("")
    print("wsouper/GASOL Table:")
    print(tabulate.tabulate(df_comparison, headers='keys', tablefmt='psql', showindex=False))
    print("")


    print("SuperStack Table:")
    print(tabulate.tabulate(df_superstack, headers='keys', tablefmt='psql', showindex=False))
    print("")


    print("gains Table:")
    print(tabulate.tabulate(df_gains, headers='keys', tablefmt='psql', showindex=False))

if __name__ == "__main__":
    folder = sys.argv[1]
    table3(folder)

