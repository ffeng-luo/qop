#!/bin/bash
# Run quantum vs classical comparison experiments v2
# Uses smaller contracts + longer timeouts for quantum approaches

set -e
cd /home/fengluo/qop

OUTDIR="results/comparison_v2"
mkdir -p "$OUTDIR"

echo "Output directory: $OUTDIR"
echo "Started at: $(date)"
echo "========================================"

# Test cases with manageable sizes (small-medium contracts)
declare -a TESTS=(
    "benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc|Example"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc|GPT"
    "benchmarks/benchmark4_subset/0xf9bA05CcD54f8BfF8f01AAeE76f60a010b44DbDB.json_solc|bankrun"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc|Ownable"
    "benchmarks/benchmark4_subset/0xDc3bEaB28Eef06a89ABEd76BC4814cF525aEb236.json_solc|OwnableUpgradeable"
    "benchmarks/benchmark4_subset/0xDc3bEaB28Eef06a89ABEd76BC4814cF525aEb236.json_solc|SafeERC20Upgradeable"
)

declare -a APPROACHES=(
    "classical|--sat --length --ub-greedy -sat-config all"
    "qaoa_cpu|--quantum --quantum-approach qaoa --quantum-backend simulator --sat --length --ub-greedy -sat-config all --qaoa-layers 3 --shots 1024"
    "qaoa_gpu|--quantum --quantum-approach qaoa --quantum-backend simulator --use-gpu --sat --length --ub-greedy -sat-config all --qaoa-layers 3 --shots 1024"
    "anneal_cpu|--quantum --quantum-approach annealing --quantum-backend simulator --sat --length --ub-greedy -sat-config all --num-reads 1000"
    "anneal_gpu|--quantum --quantum-approach annealing --quantum-backend simulator --use-gpu --sat --length --ub-greedy -sat-config all --num-reads 1000"
)

RESULTS_CSV="$OUTDIR/all_results.csv"
echo "file,contract,approach,wall_time,saved_gas,saved_size,saved_length,solver_time,blocks_total,blocks_optimized,status" > "$RESULTS_CSV"

run_one() {
    local FILE="$1"
    local CONTRACT="$2"
    local AKEY="$3"
    local AFLAGS="$4"
    local TOUT="$5"
    local FNAME=$(basename "$FILE" .json_solc)
    local CSV_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.csv"
    local OPT_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}_opt.json_solc"
    local LOG_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.log"

    echo -n "  [$AKEY] "

    local START_TIME=$(python3 -c "import time; print(time.time())")

    timeout "$TOUT" python3 superstack.py evm "$FILE" \
        -c "$CONTRACT" $AFLAGS \
        -csv "$CSV_OUT" -o "$OPT_OUT" \
        > "$LOG_OUT" 2>&1
    local EXIT_CODE=$?

    local END_TIME=$(python3 -c "import time; print(time.time())")
    local WALL_SEC=$(python3 -c "print(round($END_TIME - $START_TIME, 3))")

    if [ $EXIT_CODE -eq 124 ]; then
        echo "TIMEOUT (${WALL_SEC}s)"
        echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,timeout" >> "$RESULTS_CSV"
    elif [ $EXIT_CODE -ne 0 ]; then
        echo "ERROR code=$EXIT_CODE (${WALL_SEC}s)"
        echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,error" >> "$RESULTS_CSV"
    else
        if [ -f "$CSV_OUT" ]; then
            local STATS=$(python3 -c "
import pandas as pd
df = pd.read_csv('$CSV_OUT')
sg = int(df['saved_gas'].sum()) if 'saved_gas' in df.columns else 0
ss = int(df['saved_size'].sum()) if 'saved_size' in df.columns else 0
sl = int(df['saved_length'].sum()) if 'saved_length' in df.columns else 0
st = round(df['solver_time_in_sec'].sum(), 3) if 'solver_time_in_sec' in df.columns else 0
bt = len(df)
bo = int(df['model_found'].sum()) if 'model_found' in df.columns else 0
print(f'{sg},{ss},{sl},{st},{bt},{bo}')
" 2>/dev/null)
            local SG=$(echo "$STATS" | cut -d, -f1)
            local SS=$(echo "$STATS" | cut -d, -f2)
            local SL=$(echo "$STATS" | cut -d, -f3)
            local ST=$(echo "$STATS" | cut -d, -f4)
            local BT=$(echo "$STATS" | cut -d, -f5)
            local BO=$(echo "$STATS" | cut -d, -f6)
            echo "OK wall=${WALL_SEC}s solver=${ST}s gas=${SG} size=${SS} len=${SL} blocks=${BO}/${BT}"
            echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,$SG,$SS,$SL,$ST,$BT,$BO,ok" >> "$RESULTS_CSV"
        else
            echo "OK wall=${WALL_SEC}s (no CSV)"
            echo "$FNAME,$CONTRACT,$AKEY,$WALL_SEC,0,0,0,0,0,0,no_csv" >> "$RESULTS_CSV"
        fi
    fi
}

for TEST in "${TESTS[@]}"; do
    FILE=$(echo "$TEST" | cut -d'|' -f1)
    CONTRACT=$(echo "$TEST" | cut -d'|' -f2)
    FNAME=$(basename "$FILE" .json_solc)

    echo ""
    echo "========================================"
    echo "File: $FNAME | Contract: $CONTRACT"
    echo "========================================"

    for APPROACH_DEF in "${APPROACHES[@]}"; do
        AKEY=$(echo "$APPROACH_DEF" | cut -d'|' -f1)
        AFLAGS=$(echo "$APPROACH_DEF" | cut -d'|' -f2)
        # Classical gets 600s, quantum gets 900s
        if [ "$AKEY" = "classical" ]; then
            TOUT=600
        else
            TOUT=900
        fi
        run_one "$FILE" "$CONTRACT" "$AKEY" "$AFLAGS" "$TOUT"
    done
done

echo ""
echo "========================================"
echo "All experiments completed at: $(date)"
echo "Results: $RESULTS_CSV"
echo "========================================"

# Generate summary
python3 << 'PYEOF'
import pandas as pd
import sys

df = pd.read_csv("results/comparison_v2/all_results.csv")

print()
print("=" * 130)
print("PER-CONTRACT RESULTS")
print("=" * 130)
header = f"{'Contract':<30s} {'Approach':<12s} {'Wall(s)':>9s} {'Solver(s)':>10s} {'Gas↓':>7s} {'Size↓':>7s} {'Len↓':>6s} {'Blocks':>9s} {'Status':>8s}"
print(header)
print("-" * 130)

for (f, c), group in df.groupby(['file', 'contract']):
    label = f"{c} ({f[:12]}...)"
    for _, r in group.iterrows():
        blocks_str = f"{r['blocks_optimized']:>3d}/{r['blocks_total']:<3d}"
        print(f"{label:<30s} {r['approach']:<12s} {r['wall_time']:>9.2f} {r['solver_time']:>10.3f} {r['saved_gas']:>7d} {r['saved_size']:>7d} {r['saved_length']:>6d} {blocks_str:>9s} {r['status']:>8s}")
    print()

print()
print("=" * 130)
print("AGGREGATE TOTALS BY APPROACH")
print("=" * 130)

order = ['classical', 'qaoa_cpu', 'qaoa_gpu', 'anneal_cpu', 'anneal_gpu']
agg = df[df['status'] == 'ok'].groupby('approach').agg(
    n_files=('file', 'count'),
    avg_wall=('wall_time', 'mean'),
    total_wall=('wall_time', 'sum'),
    total_solver=('solver_time', 'sum'),
    total_gas=('saved_gas', 'sum'),
    total_size=('saved_size', 'sum'),
    total_len=('saved_length', 'sum'),
    total_opt=('blocks_optimized', 'sum'),
    total_blocks=('blocks_total', 'sum'),
).reindex(order).dropna(how='all')

print(f"{'Approach':<12s} {'N':>3s} {'Avg Wall':>10s} {'Tot Wall':>10s} {'Tot Solver':>11s} {'Gas↓':>8s} {'Size↓':>8s} {'Len↓':>7s} {'Blocks Opt':>12s}")
print("-" * 95)
for idx, r in agg.iterrows():
    blocks_str = f"{int(r['total_opt'])}/{int(r['total_blocks'])}"
    print(f"{idx:<12s} {int(r['n_files']):>3d} {r['avg_wall']:>9.2f}s {r['total_wall']:>9.2f}s {r['total_solver']:>10.3f}s {int(r['total_gas']):>8d} {int(r['total_size']):>8d} {int(r['total_len']):>7d} {blocks_str:>12s}")

# Comparison
print()
print("=" * 130)
print("COMPARISON vs CLASSICAL BASELINE (only files where both completed)")
print("=" * 130)

classical_ok = set(df[(df['approach']=='classical') & (df['status']=='ok')].apply(lambda r: (r['file'], r['contract']), axis=1))

print(f"{'Approach':<12s} {'Gas Ratio':>10s} {'Gas Saved':>10s} {'Classical Gas':>13s} {'Wall Ratio':>11s} {'Avg Wall':>10s} {'Classical Avg':>13s}")
print("-" * 90)

for approach in ['qaoa_cpu', 'qaoa_gpu', 'anneal_cpu', 'anneal_gpu']:
    q_ok = set(df[(df['approach']==approach) & (df['status']=='ok')].apply(lambda r: (r['file'], r['contract']), axis=1))
    common = classical_ok & q_ok
    if not common:
        print(f"{approach:<12s} {'N/A':>10s} (no common completed files)")
        continue

    c_rows = df[(df['approach']=='classical') & df.apply(lambda r: (r['file'], r['contract']) in common, axis=1)]
    q_rows = df[(df['approach']==approach) & df.apply(lambda r: (r['file'], r['contract']) in common, axis=1)]

    c_gas = c_rows['saved_gas'].sum()
    q_gas = q_rows['saved_gas'].sum()
    c_wall = c_rows['wall_time'].mean()
    q_wall = q_rows['wall_time'].mean()

    gas_r = f"{q_gas/c_gas:.2%}" if c_gas > 0 else "N/A"
    wall_r = f"{c_wall/q_wall:.2f}x" if q_wall > 0 else "N/A"
    print(f"{approach:<12s} {gas_r:>10s} {q_gas:>10d} {c_gas:>13d} {wall_r:>11s} {q_wall:>9.2f}s {c_wall:>12.2f}s")

PYEOF
echo ""
echo "Done."
