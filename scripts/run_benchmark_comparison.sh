#!/bin/bash
# Comprehensive comparison: Classical vs CPU Quantum vs GPU Quantum
set -e
cd /home/fengluo/qop

OUTDIR="results/benchmark_comparison"
mkdir -p "$OUTDIR"

declare -a TESTS=(
    "benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc|Example"
    "benchmarks/benchmark4_subset/0xDc3bEaB28Eef06a89ABEd76BC4814cF525aEb236.json_solc|SafeERC20Upgradeable"
    "benchmarks/benchmark4_subset/0xDc3bEaB28Eef06a89ABEd76BC4814cF525aEb236.json_solc|BPEGChef"
    "benchmarks/benchmark4_subset/0x059149491437550d770e1bebd58f902e0444d3c5.json_solc|ERC20Burnable"
    "benchmarks/benchmark4_subset/0x059149491437550d770e1bebd58f902e0444d3c5.json_solc|ERC20Lockable"
    "benchmarks/benchmark4_subset/0x059149491437550d770e1bebd58f902e0444d3c5.json_solc|Landmarker"
    "benchmarks/benchmark4_subset/0x1e0996356abe1f7190173b1a6a6e41b9a562ef9d.json_solc|PET"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc|Ownable"
)

TIMEOUT=60  # per-contract wall time limit

RESULTS_CSV="$OUTDIR/comparison_results.csv"
echo "contract,approach,wall_time,blocks,saved_length,saved_gas,saved_size,status" > "$RESULTS_CSV"

run_one() {
    local FILE="$1" CONTRACT="$2" APPROACH="$3" FLAGS="$4"
    local FNAME=$(basename "$FILE" .json_solc)
    local KEY="${FNAME}_${CONTRACT}_${APPROACH}"
    local CSV_OUT="$OUTDIR/${KEY}.csv"

    local START=$(python3 -c "import time; print(time.time())")
    timeout "$TIMEOUT" python3 superstack.py evm "$FILE" \
        -c "$CONTRACT" $FLAGS \
        -csv "$CSV_OUT" > /dev/null 2>&1
    local EXIT=$?
    local END=$(python3 -c "import time; print(time.time())")
    local WALL=$(python3 -c "print(round($END - $START, 2))")

    local STATUS="ok"
    if [ $EXIT -eq 124 ]; then
        STATUS="timeout"
    elif [ $EXIT -ne 0 ]; then
        STATUS="error"
    fi

    # Extract stats from CSV
    if [ -f "$CSV_OUT" ]; then
        local STATS=$(python3 -c "
import csv
with open('$CSV_OUT') as f:
    rows = list(csv.DictReader(f))
bl = len(rows)
sl = sum(int(r['saved_length']) for r in rows if r.get('saved_length'))
sg = sum(int(r['saved_gas']) for r in rows if r.get('saved_gas'))
ss = sum(int(r['saved_size']) for r in rows if r.get('saved_size'))
print(f'{bl},{sl},{sg},{ss}')
")
        echo "${CONTRACT},${APPROACH},${WALL},${STATS},${STATUS}" >> "$RESULTS_CSV"
    else
        echo "${CONTRACT},${APPROACH},${WALL},0,0,0,0,${STATUS}" >> "$RESULTS_CSV"
    fi

    echo "  $APPROACH: ${WALL}s ($STATUS)"
}

for TEST in "${TESTS[@]}"; do
    IFS='|' read -r FILE CONTRACT <<< "$TEST"
    echo "=== $CONTRACT ==="

    # Classical
    run_one "$FILE" "$CONTRACT" "classical" "--sat --length --ub-greedy -sat-config all"

    # CPU Quantum
    run_one "$FILE" "$CONTRACT" "cpu_quantum" "--sat --length --ub-greedy -sat-config all --quantum --quantum-approach annealing"

    # GPU Quantum (parallel)
    run_one "$FILE" "$CONTRACT" "gpu_quantum" "--sat --length --ub-greedy -sat-config all --quantum --quantum-approach annealing --use-gpu"

    echo ""
done

echo "Results saved to $RESULTS_CSV"
echo ""
echo "=== Summary ==="
python3 -c "
import csv
print(f'{'Contract':<25} {'Approach':<14} {'Time':>6} {'Blocks':>6} {'SvLen':>6} {'SvGas':>6} {'SvSize':>6} {'Status'}')
print('-' * 90)
with open('$RESULTS_CSV') as f:
    for r in csv.DictReader(f):
        print(f'{r[\"contract\"]:<25} {r[\"approach\"]:<14} {r[\"wall_time\"]:>6} {r[\"blocks\"]:>6} {r[\"saved_length\"]:>6} {r[\"saved_gas\"]:>6} {r[\"saved_size\"]:>6} {r[\"status\"]}')
"
