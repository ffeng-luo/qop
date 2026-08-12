import sys 
import pandas as pd
import os
from pathlib import Path
from datetime import datetime
import glob


if __name__ == "__main__":
    root_folder = Path("transaction_information")
    csv_address_info = "transactions_per_address_downloaded.csv"
    timestamp_csv = "prices_eth_by_date.csv"

    price_per_timestamp = pd.read_csv(timestamp_csv)

    combined_info_rows = []
    for contract_address in os.listdir(root_folder):

        print(f"Analyzing {contract_address}")
        contract_folder = root_folder.joinpath(contract_address)
        info_with_price = dict()
        combined_dfs = []
        
        for block_csv in glob.glob(f"{contract_folder}/*.csv"):
            transactions_df = pd.read_csv(block_csv)
            execution_gas = transactions_df["gasUsed"] - transactions_df["inputGas"] - 21000
            transactions_df["priceDollars"] = transactions_df["timeStamp"].apply(lambda x: float(price_per_timestamp[price_per_timestamp["date"] == datetime.utcfromtimestamp(x).strftime("%d/%m/%y")]["open"]))
            transactions_df["priceTransaction"] = transactions_df["gasUsed"] * transactions_df["gasPrice"] * transactions_df["priceDollars"] * 10**-18
            transactions_df["priceTransactionExecution"] = execution_gas * transactions_df["gasPrice"] * transactions_df["priceDollars"] * 10**-18
            combined_dfs.append(transactions_df)
        
        combined_df = pd.concat(combined_dfs)
        info_with_price["address"] = contract_address
        info_with_price["#transactions"] = combined_df.shape[0]
        info_with_price["transactionUSD"] = combined_df["priceTransaction"].sum()
        info_with_price["gasUsed"] = combined_df['gasUsed'].sum()
        info_with_price["executionUSD"] = combined_df["priceTransactionExecution"].sum()

        combined_info_rows.append(info_with_price)
    
    combined_info = pd.DataFrame(combined_info_rows)
    combined_info.to_csv(csv_address_info)

