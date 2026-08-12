import sys 
import pandas as pd
import os
from pathlib import Path
from datetime import datetime
import glob
from collections import defaultdict
import shutil

def toM(n: float):
    return f"{round(n / 10**6, 2)}M"


def compute_savings_benchmark4(evaluation_folder: Path):
    total_gains = 0
    total_gas = 0
    analyzed_addresses = set()
    benchmark5 = evaluation_folder.joinpath("benchmark5/sat_all_greedy")

    times = []

    for analyzed_file_path in glob.glob(str(benchmark5.joinpath("csv")) + "/*csv"):
        analyzed_file = analyzed_file_path.split("/")[-1]
        analyzed_df = pd.read_csv(analyzed_file_path)
        analyzed_file_name = analyzed_file[:-4]

        analyzed_addresses.add(analyzed_file_name)

        analyzed_output_file = benchmark5.joinpath("output").joinpath(analyzed_file_name + ".txt")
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
        total_gains += analyzed_df[analyzed_df[f"saved_length"] > 0][f"saved_gas"].sum()
        total_gas += cost_dict["total_gas"]
        times.append({"time": symbolic_time + analyzed_df["solver_time_in_sec"].sum()})

    # Finally, compute the average optimization time
    avg_time = pd.DataFrame(times)["time"].mean()
    return total_gains / total_gas, avg_time, analyzed_addresses

def q5(combined_transactions_csv: str, evaluation_folder: str):
    savings_percentage, avg_time, analyzed_addresses = compute_savings_benchmark4(Path(evaluation_folder))

    combined_df = pd.read_csv(combined_transactions_csv)
    transactions_analyzed = combined_df[combined_df["address"].isin(analyzed_addresses)]

    print("Number of transaction:", transactions_analyzed["#transactions"].sum())
    print("Total transaction fees:", toM(transactions_analyzed["transactionUSD"].sum()))
    print("Execution fees:", toM(transactions_analyzed["executionUSD"].sum())) 
    print("Gas savings in $:", toM(transactions_analyzed["executionUSD"].sum() * savings_percentage))
    print("Average optimization time:", round(avg_time / 60, 2), "min")

if __name__ == "__main__":
    combined_transactions_csv = sys.argv[1]
    evaluation_folder = Path(sys.argv[2])
    q5(combined_transactions_csv, evaluation_folder)