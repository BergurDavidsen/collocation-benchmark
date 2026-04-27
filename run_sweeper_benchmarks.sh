#!/usr/bin/env bash
set -Eeuo pipefail

# ======================================================
# Benchmark Sweep Runner
# Runs driver.py sequentially for each parameter sweep.
# Edit the values below as needed.
# Stops immediately if any sweep fails.
# ======================================================

# ---------- Common settings ----------
REPEATS=5
PYTHON_BIN=python

# ---------- Sweep values ----------
RATE_VALUES=(1 5 20 40 80 320 1000)
QUEUE_DEPTH_VALUES=(1 5 20 40 80 320 1000)
NUM_WORKERS_VALUES=(0 1 2 4 8 16)
BATCH_SIZE_VALUES=(8 16 32 64 128 256 512)

TOPIC="straw-nugget-doorstop-pouring"
LOG_FILE="/tmp/benchmark_last_error.log"

notify_fail() {
    curl -s -d "❌ $1" https://ntfy.sh/$TOPIC >/dev/null
}

notify_done() {
    curl -s \
      -H "Title: Sweep Completed" \
      -H "Priority: 3" \
      -H "Tags: white_check_mark,rocket" \
      -d "✅ $1" \
      https://ntfy.sh/$TOPIC >/dev/null || true
}

notify_full_done() {
    curl -s \
      -H "Title: All Benchmarks Finished" \
      -H "Priority: 4" \
      -H "Tags: tada,chart_with_upwards_trend,white_check_mark" \
      -H "Markdown: yes" \
      -d "$(cat <<EOF
# Benchmark Sweeps Completed

✅ $1

**Host:** $(hostname)  
**Time:** $(date)

Everything finished successfully.
EOF
)" \
      https://ntfy.sh/$TOPIC >/dev/null || true
}

notify_status() {
    curl -s \
      -H "Title: Sweep Started" \
      -H "Priority: 2" \
      -H "Tags: hourglass_flowing_sand,gear" \
      -d "➡️ $1" \
      https://ntfy.sh/$TOPIC >/dev/null || true
}

notify_error() {
    cat $LOG_FILE
    local line="$1"
    local cmd="$2"

    local ERR_TEXT
    ERR_TEXT=$(tail -30 "$LOG_FILE" 2>/dev/null || echo "No log output found")

    curl -s \
      -H "Title: Benchmark FAILED" \
      -H "Priority: 5" \
      -H "Tags: warning,x" \
      -H "Markdown: yes" \
      -d "$(cat <<EOF
# Benchmark Script Error

**Host:** $(hostname)

**Line:** \`$line\`

**Command:**

\`\`\`
$cmd
\`\`\`

**Recent Output:**

\`\`\`
$ERR_TEXT
\`\`\`

**Time:** $(date)

EOF
)" \
      https://ntfy.sh/$TOPIC >/dev/null || true
}
# ------------------------------------------------------
# Automatic failure trap
# ------------------------------------------------------

trap 'notify_error "$LINENO" "$BASH_COMMAND"' ERR

# ------------------------------------------------------
# sudo keepalive
# ------------------------------------------------------

echo "Refreshing sudo credentials..."
sudo -v

# Keep sudo alive during long runs
( while true; do sudo -v; sleep 60; done ) &
SUDO_KEEPALIVE_PID=$!

cleanup() {
    kill "$SUDO_KEEPALIVE_PID" 2>/dev/null || true
}
trap cleanup EXIT

run_sweep() {
    local param="$1"
    shift
    local values=("$@")
    echo "=================================================="
    echo "Starting sweep: $param"
    echo "Values: ${values[*]}"
    echo "Repeats: $REPEATS"
    echo "=================================================="
    notify_status "Starting $param sweep with values [${values[*]}] for $REPEATS repeats"
    $PYTHON_BIN driver.py \
        --param "$param" \
        --values "${values[@]}" \
        --repeats "$REPEATS" \
        2>"$LOG_FILE"
    notify_done "$param sweep completed successfully"
}

# ======================================================
# Run sweeps sequentially
# ======================================================

run_sweep RATE         "${RATE_VALUES[@]}"
run_sweep QUEUE_DEPTH  "${QUEUE_DEPTH_VALUES[@]}"
run_sweep NUM_WORKERS  "${NUM_WORKERS_VALUES[@]}"
run_sweep BATCH_SIZE   "${BATCH_SIZE_VALUES[@]}"
notify_full_done "All benchmark sweeps completed successfully😛🎊"
echo "All benchmark sweeps completed successfully."