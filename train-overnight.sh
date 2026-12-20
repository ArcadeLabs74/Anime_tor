#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
export UV_OFFLINE=1 PIP_NO_INDEX=1 PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME
mode="${1:-cmu}"
case "$mode" in
    check|probe|cmu|full|six|six-check|six-finish) ;;
    *) echo "Usage: $0 [check|probe|cmu|full|six|six-check|six-finish]" >&2; exit 2 ;;
esac
if [[ $# -gt 0 ]]; then shift; fi
cmd=(.venv-autopose/bin/python -u bridge/overnight/run.py "$mode" "$@")
if [[ "$mode" == six* ]]; then
    cmd=(.venv-autopose/bin/python -u bridge/six_hour.py "$mode" "$@")
    if [[ "$mode" == six-check ]]; then exec "${cmd[@]}"; fi
    # Backstop for a hung RPC or native operation, including graceful shutdown time.
    cmd=(timeout --signal=INT --kill-after=15s 21585s "${cmd[@]}")
    mode=six
fi
if [[ "$mode" == check || "$mode" == probe ]]; then
    exec "${cmd[@]}"
fi
mkdir -p overnight-runs
if command -v systemd-inhibit >/dev/null && systemd-inhibit --what=sleep:idle --mode=block true 2>/dev/null; then
    cmd=(systemd-inhibit --what=sleep:idle --mode=block --who="Motion Tools" --why="Offline AutoPosing training" "${cmd[@]}")
else
    echo 'Sleep inhibitor unavailable. Keep the computer awake and connected to power.'
fi
log="overnight-runs/$mode.log"
echo "Starting $mode at $(date -Iseconds)" | tee -a "$log"
"${cmd[@]}" 2>&1 | tee -a "$log"
