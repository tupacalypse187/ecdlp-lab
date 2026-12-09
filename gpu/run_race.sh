#!/bin/bash
# Run the full CPU/GPU race on aix1pro and log raw solver output.
# CPU runs only up to 32 bits: at the measured ~18.6M candidates/sec a
# 36-bit key would take roughly half an hour and a 40-bit key roughly
# half a day of single-core time. Those CPU figures are extrapolated
# in RESULTS.md and labelled as such. GPU runs the whole ladder.
set -u
cd "$(dirname "$0")"

run() {  # bits Qx Qy
    echo "=== $1 bits  Q=($2,$3) ==="
    if [ "$1" -le 32 ]; then
        echo "-- CPU --"
        timeout 1200 ./cpu_solver "$2" "$3"
    fi
    echo "-- GPU --"
    timeout 1800 python3 gpu_solver.py "$2" "$3" 2>/dev/null | tail -1
}

python3 - << 'PYEOF' > /tmp/targets.txt
import json
for t in json.load(open("targets.json")):
    print(t["bits"], t["Qx"], t["Qy"])
PYEOF

while read -r bits qx qy; do
    run "$bits" "$qx" "$qy"
done < /tmp/targets.txt
echo "ALL DONE"
