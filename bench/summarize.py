#!/usr/bin/env python3

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * fraction)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("events", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for line in args.events.read_text().splitlines():
        event = json.loads(line)
        key = (event["solution"], event["workload"], event["phase"])
        groups[key].append(event)

    rows = []
    for (solution, workload, phase), events in sorted(groups.items()):
        values = [event["elapsed_seconds"] for event in events if event["status"] == 0]
        rows.append(
            {
                "solution": solution,
                "workload": workload,
                "phase": phase,
                "attempted": len(events),
                "succeeded": len(values),
                "failed": len(events) - len(values),
                "minimum_seconds": min(values) if values else None,
                "median_seconds": statistics.median(values) if values else None,
                "p95_seconds": percentile(values, 0.95) if len(values) >= 20 else None,
                "maximum_seconds": max(values) if values else None,
            }
        )

    output = json.dumps(rows, indent=2) + "\n"
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
