#!/bin/bash
# Quick comparison: Classical vs Annealing vs QAOA on multiple contracts
set -e
cd /home/fengluo/qop

OUTDIR="results/quick_comparison"
mkdir -p "$OUTDIR"

declare -a TESTS=(
    "benchmarks/benchmark4_smoke/0x7e75b45a32f5ff934518c12ed7d5dea4b71d5a21.json_solc|Example"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc|GPT"
    "benchmarks/benchmark4_subset/0xb0e06199bd6ce63d271f90eb5b904ec5b1cf6628.json_solc|Ownable"
    "benchmarks/benchmark4_subset/0xf9bA05CcD54f8BfF8f01AAeE76f60a010b44DbDB.json_solc|bankrun"
)

run_one() {
    local FILE="$1" CONTRACT="$2" AKEY="$3" AFLAGS="$4" TOUT="$5"
    local FNAME=$(basename "$FILE" .json_solc)
    local CSV_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.csv"
    local LOG_OUT="$OUTDIR/${FNAME}_${CONTRACT}_${AKEY}.log"

    local START=$(python3 -c "import time; print(time.time())")
    timeout "$TOUT" python3 superstack.py evm "$FILE" \
        -c "$CONTRACT" $AFLAGS \
        -csv "$CSV_OUT" > "$LOG_OUT" 2>&1
    local EXIT=$?
    local END=$(python3 -c "import time; print(time.time())")
    local WALL=$(python3 -c "print(round($END - $START, 2))")

    if [ $EXIT -eq 124 ]; then
        echo "  [$AKEY] TIMEOUT (${WALL}s)"
        echo "$CONTRACT,$AKEY,$WALL,0,0,0,0,timeout" >> "$OUTDIR/results.csv"
    elif [ $EXIT -ne 0 ]; then
        echo "  [$AKEY] ERROR=$EXIT (${WALL}s)"
        echo "$CONTRACT,$AKEY,$WALL,0,0,0,0,error" >> "$OUTDIR/results.csv"
    elif [ -f "$CSV_OUT" ]; then
        local STATS=$(python3 -c "
import csv
with open('$CSV_OUT') as f:
    rows = list(csv.DictReader(f))
sg = sum(int(r['saved_gas']) for r in rows)
ss = sum(int(r['saved_size']) for r in rows)
sl = sum(int(r['saved_length']) for r in rows)
st = sum(float(r['solver_time_in_sec']) for r in rows)
print(f'{sg},{ss},{sl},{st:.2f}')
")
        echo "  [$AKEY] wall=${WALL}s gas=$(echo $STATS|cut -d, -f1) size=$(echo $STATS|cut -d, -f2) len=$(echo $STATS|cut -d, -f3) solver=$(echo $STATS|cut -d, -f4)s"
        echo "$CONTRACT,$AKEY,$WALL,$STATS,ok" >> "$OUTDIR/results.csv"
    fi
}

echo "contract,approach,wall_time,saved_gas,saved_size,saved_length,solver_time,status" > "$OUTDIR/results.csv"

for TEST in "${TESTS[@]}"; do
    FILE=$(echo "$TEST" | cut -d'|' -f1)
    CONTRACT=$(echo "$TEST" | cut -d'|' -f2)
    echo ""
    echo "=== $CONTRACT ==="

    run_one "$FILE" "$CONTRACT" "classical" "--sat --length --ub-greedy -sat-config all" 300
    run_one "$FILE" "$CONTRACT" "annealing" "--quantum --quantum-approach annealing --quantum-backend simulator --sat --length --ub-greedy -sat-config all --num-reads 100" 300
    run_one "$FILE" "$CONTRACT" "qaoa" "--quantum --quantum-approach qaoa --quantum-backend simulator --sat --length --ub-greedy -sat-config all --qaoa-layers 1 --shots 1024" 300
done

echo ""
echo "=== SUMMARY ==="
python3 -c "
import csv
with open('$OUTDIR/results.csv') as f:
    rows = list(csv.DictReader(f))

print(f'{\"Contract\":<15s} {\"Approach\":<12s} {\"Wall(s)\":>8s} {\"Gas↓\":>6s} {\"Size↓\":>6s} {\"Len↓\":>6s} {\"Solver(s)\":>10s} {\"Status\":>8s}')
print('-' * 80)
for r in rows:
    print(f'{r[\"contract\"]:<15s} {r[\"approach\"]:<12s} {r[\"wall_time\"]:>8s} {r[\"saved_gas\"]:>6s} {r[\"saved_size\"]:>6s} {r[\"saved_length\"]:>6s} {r[\"solver_time\"]:>10s} {r[\"status\"]:>8s}')
"
echo ""
echo "Done at $(date)"
