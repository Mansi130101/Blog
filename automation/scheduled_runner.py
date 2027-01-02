"""Retry explicitly identified pre-publication network failures without repeating a click."""

import json
from pathlib import Path
import subprocess
import sys
import time


def run(run_once, sleep=time.sleep, max_retries=3, delay_seconds=180, max_delay_seconds=480):
    for attempt in range(max_retries + 1):
        code, output = run_once()
        print(output, flush=True)
        try:
            report = json.loads(output)
        except (ValueError, TypeError):
            return code or 1
        if code == 0:
            return 0
        if report.get("retryable_prepublication") is not True or attempt == max_retries:
            return code
        wait = min(delay_seconds * (2 ** attempt), max_delay_seconds)
        print(f"Transient pre-publication network error; retry {attempt + 1}/{max_retries} "
              f"in {wait} seconds.", flush=True)
        sleep(wait)
    return 1


def main():
    worker = Path(__file__).with_name("weekly_worker.py")

    def run_once():
        result = subprocess.run([sys.executable, str(worker), "run"], capture_output=True,
                                text=True, encoding="utf-8", check=False)
        if result.stderr:
            print(result.stderr, file=sys.stderr, flush=True)
        return result.returncode, result.stdout

    return run(run_once)


if __name__ == "__main__":
    raise SystemExit(main())
