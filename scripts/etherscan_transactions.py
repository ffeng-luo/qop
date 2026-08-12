import sys 
import pandas as pd
from etherscan import Etherscan
from pathlib import Path

if __name__ == "__main__":
    etherscan_key = sys.argv[1]
    csv_contracts = sys.argv[2]
    final_folder = "transaction_information"

    # Etherscan private key
    eth = Etherscan(etherscan_key)

    # Create repo (even if exists)
    final_folder = Path(final_folder)
    final_folder.mkdir(parents=True, exist_ok=True)

    etherscan_contract_rows = pd.read_csv(csv_contracts).to_dict(orient='records')
    final_block = 17226487
        
    for etherscan_contract_row in etherscan_contract_rows:

        current_block, last_block = 0, 17226487
        upper_bound = last_block
        contract_address = etherscan_contract_row["address"]
        
        contract_folder = final_folder.joinpath(contract_address)
        contract_folder.mkdir(parents=True, exist_ok=True)
        
        print(f"Analyzing {contract_address}")

        while current_block < last_block:
            try:
                print(current_block, last_block)
                transactions = eth.get_normal_txs_by_address(contract_address, current_block, last_block, 'asc')
                # print(transactions)
                sys.stdout.flush()
                
                next_block = int(transactions[-1]["blockNumber"])
                
                print(f"{contract_address} Blocks {current_block}-{next_block-1}")
                
                transactions_df = pd.DataFrame(transactions)
                
                transactions_df["blockNumber"] = transactions_df["blockNumber"].apply(lambda x: int(x))

                if transactions_df[transactions_df["blockNumber"] < next_block].shape[0] == 0:
                    break

                transactions_df["inputGas"] = transactions_df["input"].apply(lambda x: sum([4 if x[i:i+2] == '00' else 16 for i in range(2, len(x), 2)]))
               
                transactions_df[transactions_df["blockNumber"] < next_block][["hash", "blockNumber", "timeStamp", "blockHash", "gas", "gasPrice", "isError", "cumulativeGasUsed", "gasUsed", "inputGas", "methodId"]].to_csv(contract_folder.joinpath(f"{current_block}_{next_block-1}.csv"))

                current_block = next_block
                last_block = final_block
                upper_bound = final_block
                
            except Exception as e:
                error_msg = str(e)
                print("Reducing the bound...")
                if "found" in error_msg: 
                    last_block = (upper_bound + last_block) // 2
                else:
                    upper_bound = min(last_block, upper_bound)
                    last_block = (current_block + upper_bound) // 2
                continue
