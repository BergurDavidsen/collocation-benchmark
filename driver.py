import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

TEMPLATE_PATH = Path("config_templates/torchvision_inference.yaml.template")
OUTPUT_DIR = Path("generated_configs")
OUTPUT_DIR.mkdir(exist_ok=True)

TOPIC = "straw-nugget-doorstop-pouring"
NTFY_URL = f"https://ntfy.sh/{TOPIC}"

# Default values
DEFAULTS = {
    "NUM_WORKERS": 8,
    "BATCH_SIZE": 32,
    "QUEUE_DEPTH": 10,
    "RATE": 10,
    "MAX_QUERIES": 1562,
    "DATASET_WEIGHTS": "#"
}

# --------------------------------------------------
# Notifications
# --------------------------------------------------
def notify_run_done(param, value, rep, seconds):
    """
    Very small low-priority notification after each run.
    """
    try:
        requests.post(
            NTFY_URL,
            data=f"✓ {param}={value} rep={rep} ({seconds:.1f}s)",
            headers={
                "Title": "Run done",
                "Priority": "2",   # 1=min, 2=low
                "Tags": "white_check_mark,stopwatch",
            },
            timeout=5,
        )
    except Exception:
        pass


def render_template(text, variables):
    for key, value in variables.items():
        text = text.replace(f"${{{key}}}", str(value))
    return text
    

def drop_cache():
    cmd = 'sync && echo 3 | sudo tee /proc/sys/vm/drop_caches > /dev/null'
    result = subprocess.run(cmd, shell=True)
    return result.returncode == 0


def run_pipeline(config_path):
    cmd = ["python", "main.py", str(config_path), "-e", "6"]
    result = subprocess.run(cmd)
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--param", required=True,
                        help="Variable to sweep (NUM_WORKERS, BATCH_SIZE, RATE...)")
    parser.add_argument("--values", nargs="+", required=True)
    parser.add_argument("--repeats", type=int, default=3)

    args = parser.parse_args()

    param = args.param.upper()

    if param not in DEFAULTS:
        print(f"Unknown parameter: {param}")
        sys.exit(1)

    template = TEMPLATE_PATH.read_text()

    for value in args.values:
        for rep in range(1, args.repeats + 1):

            variables = DEFAULTS.copy()
            variables[param] = value
            variables["REP"] = rep
            variables["MAX_QUERIES"] = 50_000 // int(variables["BATCH_SIZE"])
            variables["PARAM"] = param
            variables["PARAM_VALUE"] = value
            if rep == args.repeats:
                variables["DATASET_WEIGHTS"] = ""
                variables["REP"] = "dataset_weights"
            rendered = render_template(template, variables)

            filename = f"{param.lower()}_{value}_rep{rep}.yml"
            config_path = OUTPUT_DIR / filename
            config_path.write_text(rendered)

            print(f"\nRunning {filename}")

            if not drop_cache():
                print("Cache drop failed")
                sys.exit(1)
            
            start = time.time() 
            
            if not run_pipeline(config_path):
                print("Run failed. Stopping.")
                sys.exit(1)
                
            elapsed = time.time() - start
            notify_run_done(param, value, rep, elapsed)
    print("\nSweep complete.")


if __name__ == "__main__":
    main()