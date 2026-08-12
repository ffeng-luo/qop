import glob
from pathlib import Path
import pandas as pd
import sys
import os

def greedy_too_deep_from_benchmark(config_dir: Path):
    greedy_fails = 0
    for analyzed_file_path in glob.glob(str(config_dir) + "/*csv"):
        df = pd.read_csv(analyzed_file_path)
        missing_mask = df["outcome"] == "error"
        greedy_fails += missing_mask.sum() 
    return greedy_fails

def greedy_too_deep(evaluation_folder: str):
    total_fails = 0
    for folder in [Path(evaluation_folder).joinpath(f).joinpath("greedy/csv") for f in ["benchmark3", "benchmark4", "benchmark5"]]:
        total_fails += greedy_too_deep_from_benchmark(folder)
    print("Stack too deep seqs:", total_fails)


if __name__ == "__main__":
    greedy_too_deep(sys.argv[1])