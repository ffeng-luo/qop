import glob
from pathlib import Path
import pandas as pd
import sys
import os

def combine_seqs_from_config(config_dir1: Path, config_dir2: Path):
    mismatch = 0
    diff_gains = 0
    for analyzed_file_path in glob.glob(str(config_dir1) + "/*csv"):
        df1 = pd.read_csv(analyzed_file_path)
        df2 = pd.read_csv(config_dir2.joinpath(Path(analyzed_file_path).name))
        missing_mask = df2["shown_optimal"] & (df1[f"saved_length"] > df2[f"saved_length"])
        mismatch += missing_mask.sum() 
    return mismatch, diff_gains

def claims_q2(evaluation_folder: str):
    mismatch_base_all = dict()
    missing_savings = dict()
    for folder in [Path(f.path) for f in os.scandir(evaluation_folder) if f.is_dir()]:
        all_dir = folder.joinpath("sat_all_greedy/csv")
        base_dir = folder.joinpath("sat_base_greedy/csv")
        n_seqs, diff_gains = combine_seqs_from_config(base_dir, all_dir)
        mismatch_base_all[folder.name] = n_seqs 
        missing_savings[folder.name] = diff_gains
    print("# Worse sequences Wasm:", mismatch_base_all["benchmark1"] + mismatch_base_all["benchmark2"])
    print("# Worse sequences EVM:", mismatch_base_all["benchmark3"] + mismatch_base_all["benchmark4"] + mismatch_base_all["benchmark5"])


if __name__ == "__main__":
    claims_q2(sys.argv[1])