#!/bin/bash
# Run quantum vs classical comparison experiments
# Runs all 5 approaches on selected benchmark files

set -e
cd /home/fengluo/qop

OUTDIR="results/comparison_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUTDIR"

echo "Output directory: $OUTDIR"
echo "Started at: $(date)"
echo "========================================"

# Define test cases: file contract
declare -a TESTS=(
    "benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc Example"
    "benchmarks/benchmark4_subset/0xDc3bEaB28Eef06a89ABEd76BC4814cF525aEb236.json_solc BPEGChef"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc GPT"
    "benchmarks/benchmark4_subset/0xf9bA05CcD54f8BfF8f01AAeE76f60a010b44DbDB.json_solc bankrun"
)

# Define approaches: key flags
declare -a APPROACHES=(
    "classical|--sat --length --ub-greedy -sat-config all"
    "qaoa_cpu|--quantum --quantum-approach qaoa --quantum-backend simulator --sat --length --ub-greedy -sat-config all --qaoa-layers 3 --shots 1024"
    "qaoa_gpu|--quantum --quantum-approach qaoa --quantum-backend simulator --use-gpu --sat --length --ub-greedy -sat-config all --qaoa-layers 3 --shots 1024"
    "anneal_cpu|--quantum --quantum-approach annealing --quantum-backend simulator --sat --length --ub-greedy -sat-config all --num-reads 1000"
    "anneal_gpu|--quantum --quantum-approach annealing --quantum-backend simulator --use-gpu --sat --length --ub-greedy -sat-config all --num-reads 1000"
)

# Results header
RESULTS_CSV="$OUTDIR/all_results.csv"
echo "file,contract,approach,wall_time,saved_gas,saved_size,saved_length,solver_time,blocks_total,blocks_optimized,status" > "$RESULTS_CSV"

for TEST in "${TESTS[@]}"; do
    FILE=$(echo "$TEST" | awk '{print $1}')
    CONTRACT=$(echo "$TEST" | awk '{print $2}')
    FNAME=$(basename "$FILE" .json_solc)

    echo ""
    echo "========================================"
    echo "File: $FNAME | Contract: $CONTRACT"
    echo "========================================"

    for APPROACH_DEF in "${APPROACHES[@]}"; do
        AKEY=$(echo "$APPROACH_DEF" | cut -d'|' -f1)
        AFLAGS=$(echo "$APPROACH_DEF" | cut -d'|' -f2)

        CSV_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.csv"
        OPT_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}_optimized.json_solc"

        echo -n "  [$AKEY] "

        START_TIME=$(date +%s%N)

        timeout 300 python3 superstack.py evm "$FILE" \
            -c "$CONTRACT" $AFLAGS \
            -csv "$CSV_OUT" -o "$OPT_OUT" \
            > "$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.log" 2>&1
        EXIT_CODE=$?

        END_TIME=$(date +%s%N)
        WALL_MS=$(( (END_TIME - START_TIME) / 1000000 ))
        WALL_SEC=$(echo "scale=3; $WALL_MS / 1000" | bc)

        if [ $EXIT_CODE -eq 124 ]; then
            STATUS="timeout"
            echo "TIMEOUT (${WALL_SEC}s)"
            echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,timeout" >> "$RESULTS_CSV"
        elif [ $EXIT_CODE -ne 0 ]; then
            STATUS="error"
            echo "ERROR (${WALL_SEC}s)"
            echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,error" >> "$RESULTS_CSV"
        else
            # Parse CSV results
            if [ -f "$CSV_OUT" ]; then
                STATS=$(python3 -c "
import pandas as pd
import sys
df = pd.read_csv('$CSV_OUT')
sg = int(df['saved_gas'].sum()) if 'saved_gas' in df.columns else 0
ss = int(df['saved_size'].sum()) if 'saved_size' in df.columns else 0
sl = int(df['saved_length'].sum()) if 'saved_length' in df.columns else 0
st = round(df['solver_time_in_sec'].sum(), 3) if 'solver_time_in_sec' in df.columns else 0
bt = len(df)
bo = int(df['model_found'].sum()) if 'model_found' in df.columns else 0
print(f'{sg},{ss},{sl},{st},{bt},{bo}')
" 2>/dev/null)
                SAVED_GAS=$(echo "$STATS" | cut -d, -f1)
                SAVED_SIZE=$(echo "$STATS" | cut -d, -f2)
                SAVED_LEN=$(echo "$STATS" | cut -d, -f3)
                SOLVER_TIME=$(echo "$STATS" | cut -d, -f4)
                BLOCKS_TOTAL=$(echo "$STATS" | cut -d, -f5)
                BLOCKS_OPT=$(echo "$STATS" | cut -d, -f6)
                echo "OK wall=${WALL_SEC}s solver=${SOLVER_TIME}s gas=${SAVED_GAS} size=${SAVED_SIZE} len=${SAVED_LEN} blocks=${BLOCKS_OPT}/${BLOCKS_TOTAL}"
                echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,$SAVED_GAS,$SAVED_SIZE,$SAVED_LEN,$SOLVER_TIME,$BLOCKS_TOTAL,$BLOCKS_OPT,ok" >> "$RESULTS_CSV"
            else
                echo "OK wall=${WALL_SEC}s (no CSV output)"
                echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,no_csv" >> "$RESULTS_CSV"
            fi
        fi
    done
done

echo ""
echo "========================================"
echo "All experiments completed at: $(date)"
echo "Results saved to: $RESULTS_CSV"
echo "========================================"

# Print summary table
python3 -c "
import pandas as pd
import sys

df = pd.read_csv('$RESULTS_CSV')
print()
print('=' * 120)
print('DETAILED RESULTS')
print('=' * 120)
print(f'{\"File\":<45s} {\"Contract\":<12s} {\"Approach\":<12s} {\"Wall(s)\":>8s} {\"Solver(s)\":>10s} {\"Gas\":>6s} {\"Size\":>6s} {\"Len\":>5s} {\"Blocks\":>8s} {\"Status\":>8s}')
print('-' * 120)
for _, r in df.iterrows():
    print(f'{r[\"file\"]:<45s} {r[\"contract\"]:<12s} {r[\"approach\"]:<12s} {r[\"wall_time\"]:>8.2f} {r[\"solver_time\"]:>10.3f} {r[\"saved_gas\"]:>6d} {r[\"saved_size\"]:>6d} {r[\"saved_length\"]:>5d} {r[\"blocks_optimized\"]:>3d}/{r[\"blocks_total\"]:<3d}  {r[\"status\"]:>8s}')

print()
print('=' * 120)
print('AGGREGATE BY APPROACH')
print('=' * 120)
agg = df.groupby('approach').agg(
    total_wall=('wall_time', 'sum'),
    total_solver=('solver_time', 'sum'),
    total_gas=('saved_gas', 'sum'),
    total_size=('saved_size', 'sum'),
    total_len=('saved_length', 'sum'),
    total_blocks_opt=('blocks_optimized', 'sum'),
    total_blocks=('blocks_total', 'sum'),
    files=('file', 'count'),
).reset_index()

print(f'{\"Approach\":<12s} {\"Files\":>5s} {\"Wall(s)\":>9s} {\"Solver(s)\":>10s} {\"Gas Saved\":>10s} {\"Size Saved\":>10s} {\"Len Saved\":>10s} {\"Blocks Opt\":>12s}')
print('-' * 90)
for _, r in agg.iterrows():
    print(f'{r[\"approach\"]:<12s} {r[\"files\"]:>5d} {r[\"total_wall\"]:>9.2f} {r[\"total_solver\"]:>10.3f} {r[\"total_gas\"]:>10d} {r[\"total_size\"]:>10d} {r[\"total_len\"]:>10d} {r[\"total_blocks_opt\"]:>6d}/{r[\"total_blocks\"]:<5d}')

# Comparison with classical baseline
print()
print('=' * 120)
print('COMPARISON vs CLASSICAL BASELINE')
print('=' * 120)
classical = df[df['approach'] == 'classical']
c_gas = classical['saved_gas'].sum()
c_wall = classical['wall_time'].sum()
c_solver = classical['solver_time'].sum()

print(f'{\"Approach\":<12s} {\"Gas Ratio\":>12s} {\"Wall Speedup\":>12s} {\"Solver Speedup\":>14s}')
print('-' * 60)
for approach in ['qaoa_cpu', 'qaoa_gpu', 'anneal_cpu', 'anneal_gpu']:
    subset = df[df['approach'] == approach]
    if len(subset) == 0:
        continue
    q_gas = subset['saved_gas'].sum()
    q_wall = subset['wall_time'].sum()
    q_solver = subset['solver_time'].sum()
    gas_r = f'{q_gas/c_gas:.2f}x' if c_gas > 0 else 'N/A'
    wall_r = f'{c_wall/q_wall:.2f}x' if q_wall > 0 else 'N/A'
    solver_r = f'{c_solver/q_solver:.2f}x' if q_solver > 0 else 'N/A'
    print(f'{approach:<12s} {gas_r:>12s} {wall_r:>12s} {solver_r:>14s}')
" 2>/dev/null

echo ""
echo "Done."
