#!/usr/bin/env python3

import argparse
import json
import os
import subprocess
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--solution", required=True)
    parser.add_argument("--workload", required=True)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--repetition", required=True, type=int)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]

    stem = "-".join(
        (
            args.solution,
            args.workload,
            args.phase,
            str(args.repetition),
        )
    )
    args.logs.mkdir(parents=True, exist_ok=True)
    stdout_path = args.logs / f"{stem}.stdout"
    stderr_path = args.logs / f"{stem}.stderr"

    started_ns = time.time_ns()
    started_monotonic_ns = time.perf_counter_ns()
    with stdout_path.open("w") as stdout, stderr_path.open("w") as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
    finished_monotonic_ns = time.perf_counter_ns()
    finished_ns = time.time_ns()

    event = {
        "solution": args.solution,
        "workload": args.workload,
        "phase": args.phase,
        "profile": args.profile,
        "repetition": args.repetition,
        "started_unix_ns": started_ns,
        "finished_unix_ns": finished_ns,
        "elapsed_seconds": (
            finished_monotonic_ns - started_monotonic_ns
        ) / 1_000_000_000,
        "status": result.returncode,
        "command": command,
        "stdout": str(stdout_path),
        "stderr": str(stderr_path),
    }
    with args.events.open("a") as events:
        events.write(json.dumps(event, sort_keys=True) + "\n")

    if result.returncode != 0:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
