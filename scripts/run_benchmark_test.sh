#!/bin/bash
# Benchmark: Classical vs CPU Quantum vs GPU Quantum (post-fix)
set -e
cd /home/fengluo/qop
export PYTHONPATH=/home/fengluo/qop

OUTDIR="/tmp/benchmark_postfix"
mkdir -p "$OUTDIR"

# Use Example (small) and bankrun (large) contracts
declare -a TESTS=(
    "benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc|Example"
    "benchmarks/benchmark4_subset/0xf9bA05CcD54f8BfF8f01AAeE76f60a010b44DbDB.json_solc|bankrun"
)

COMMON_FLAGS="--sat --length --ub-greedy -sat-config all"

run_one() {
    local FILE="$1" CONTRACT="$2" LABEL="$3" EXTRA="$4" TOUT="$5"
    local CSV_OUT="$OUTDIR/${CONTRACT}_${LABEL}.csv"
    local LOG_OUT="$OUTDIR/${CONTRACT}_${LABEL}.log"

    echo -n "  [$LABEL] running... "
    local START=$(python3 -c "import time; print(time.time())")
    timeout "$TOUT" python3 superstack.py evm "$FILE" \
        -c "$CONTRACT" $COMMON_FLAGS $EXTRA \
        -csv "$CSV_OUT" > "$LOG_OUT" 2>&1
    local EXIT=$?
    local END=$(python3 -c "import time; print(time.time())")
    local WALL=$(python3 -c "print(round($END - $START, 1))")

    if [ $EXIT -eq 124 ]; then
        echo "TIMEOUT (${WALL}s)"
    elif [ $EXIT -ne 0 ]; then
        echo "ERROR=$EXIT (${WALL}s)"
        tail -5 "$LOG_OUT"
    elif [ -f "$CSV_OUT" ]; then
        python3 -c "
import csv
with open('$CSV_OUT') as f:
    rows = list(csv.DictReader(f))
bl = len(rows)
sg = sum(int(r['saved_gas']) for r in rows)
ss = sum(int(r['saved_size']) for r in rows)
sl = sum(int(r['saved_length']) for r in rows)
print(f'done {WALL}s  blocks={bl} saved_len={sl} saved_gas={sg} saved_size={ss}')
" 2>/dev/null
    fi
}

for TEST in "${TESTS[@]}"; do
    FILE=$(echo "$TEST" | cut -d'|' -f1)
    CONTRACT=$(echo "$TEST" | cut -d'|' -f2)
    echo ""
    echo "=== $CONTRACT ==="
    run_one "$FILE" "$CONTRACT" "classical" "" 600
    run_one "$FILE" "$CONTRACT" "cpu_quantum" "--quantum --quantum-approach annealing --quantum-backend simulator --num-reads 100" 600
    run_one "$FILE" "$CONTRACT" "gpu_quantum" "--quantum --quantum-approach annealing --quantum-backend simulator --num-reads 100 --use-gpu" 600
done

echo ""
echo "=== Done at $(date) ==="
