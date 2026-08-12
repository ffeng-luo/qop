import glob
from pathlib import Path
import pandas as pd
import sys


def combine_seqs_from_config(config_dir: str, category: str):
    analyzed_dfs = []
    n_seqs = 0
    # Pick any of the categories
    folder = Path(config_dir).joinpath(category)
    csv_folder = folder.joinpath('csv')
    print(csv_folder)
            
    for analyzed_file_path in glob.glob(str(csv_folder) + "/*csv"):
        analyzed_df = pd.read_csv(analyzed_file_path)
        analyzed_dfs.append(analyzed_df)
    return pd.concat(analyzed_dfs)

def claims_q4(folder: str):
    benchmark = Path(folder).joinpath("benchmark4")
    gt_number = 60

    seqs_all_df = combine_seqs_from_config(benchmark, "sat_all_greedy")
    seqs_greedy_df = combine_seqs_from_config(benchmark, "greedy")

    gt_mask_all = seqs_all_df["initial_n_instrs"] > gt_number
    gt_mask_greedy = seqs_greedy_df["initial_n_instrs"] > gt_number

    # Restrict df to gt_number of instructions
    seqs_gt_df = seqs_all_df[gt_mask_all]
    seqs_gt_greedy = seqs_greedy_df[gt_mask_greedy]

    total_seqs_gt = seqs_gt_df.shape[0]

    print(f"# Sequences with more than {gt_number} instructions:", total_seqs_gt)

    # The files that reach no time limit corresponds to those for which 
    # optimality has been proven
    count_no_tout = seqs_gt_df[seqs_gt_df["shown_optimal"]].shape[0]

    print("% Sequences that reach the time limit:", round(100 - (100 * count_no_tout) / total_seqs_gt, 2) if total_seqs_gt > 0 else 0)

    # The sequences with no solution from SearchSAT corresponds to those with the greedy_no_model tag
    only_greedy_mask = seqs_gt_df["chosen_block_tag"] == "greedy_no_model"
    count_only_greed = seqs_gt_df[only_greedy_mask].shape[0]

    print("% Sequences with no solution from SearchSAT:", round((100 * count_only_greed) / total_seqs_gt, 2) if total_seqs_gt > 0 else 0)

    sat_time = seqs_gt_df["solver_time_in_sec"].sum() 
    greedy_time = seqs_gt_greedy["solver_time_in_sec"].sum() 
    print("Time spent in seconds (greedy, sat, percentage)", round(greedy_time, 2), round(sat_time, 2), 100-round(100* greedy_time / sat_time, 2) if total_seqs_gt > 0 else 0)

    sat_gas = seqs_gt_df[seqs_gt_df["saved_gas"] > 0]["saved_gas"].sum() 
    greedy_gas = seqs_gt_greedy[seqs_gt_greedy["saved_gas"] > 0]["saved_gas"].sum() 

    print("Gas gains (greedy, sat, percentage)", greedy_gas, sat_gas, round(100 * greedy_gas / sat_gas, 2) if total_seqs_gt > 0 else 0)

    sat_size = seqs_gt_df[seqs_gt_df["saved_size"] > 0]["saved_size"].sum() 
    greedy_size = seqs_gt_greedy[seqs_gt_greedy["saved_size"] > 0]["saved_size"].sum() 

    print("Size gains (greedy, sat, percentage)", greedy_size, sat_size, round(100 * greedy_size / sat_size, 2) if total_seqs_gt > 0 else 0)


if __name__ == "__main__":
    claims_q4(sys.argv[1])