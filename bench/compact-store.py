#!/usr/bin/env python3

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


RECORD = re.compile(
    r"^(cargo-nix-plugin|crate2nix|crane(?:-use-(?:zstd|symlink))?)-"
    r"(.+)-realize-([0-9]+)\.stdout$"
)


def category(path: str) -> str:
    name = Path(path).name
    if "selfci" in name:
        return "project"
    if (
        "crates-io-" in name
        or "-cargo-artifacts" in name
        or "cargo-package-" in name
        or "-rust_" in name
    ):
        return "rust-dependencies"
    if any(tool in name for tool in ("cargo-nix-plugin", "crate2nix", "crane")):
        return "builder-tools"
    if any(tool in name for tool in ("rustc-", "cargo-", "gcc-", "clang-", "llvm-")):
        return "toolchain"
    return "other"


def summarize(paths: set[str], info: dict[str, dict]) -> dict[str, dict[str, int]]:
    totals = defaultdict(lambda: {"paths": 0, "nar_bytes": 0})
    for path in paths:
        bucket = totals[category(path)]
        bucket["paths"] += 1
        bucket["nar_bytes"] += info[path].get("narSize", 0)
    return dict(sorted(totals.items()))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("store_json", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    store = json.loads(args.store_json.read_text())
    info = store["store_paths"]
    parsed = []
    baseline = {}

    for record in store["build_records"]:
        match = RECORD.match(record["realize_log"])
        if not match:
            continue
        solution, workload, repetition = match.groups()
        paths = set(record["realized_build_requisites"])
        item = {
            "solution": solution,
            "workload": workload,
            "repetition": int(repetition),
            "drv": record["drv"],
            "outputs": record["outputs"],
            "requisites": summarize(paths, info),
            "_paths": paths,
        }
        parsed.append(item)
        if workload == "baseline":
            baseline[solution] = paths

    result = []
    relevant_paths = set()
    for item in parsed:
        base = baseline[item["solution"]]
        paths = item.pop("_paths")
        path_sets = {
            "added": paths - base,
            "removed": base - paths,
            "shared": paths & base,
        }
        item["added_from_baseline"] = summarize(path_sets["added"], info)
        item["removed_from_baseline"] = summarize(path_sets["removed"], info)
        item["relevant_path_identities"] = {}
        for set_name, members in path_sets.items():
            grouped = {}
            for category_name in ("project", "rust-dependencies"):
                # Added/removed identities establish invalidation. Repeating the
                # large unchanged Cargo source set in every record adds no audit
                # value; baseline records retain its identities once per lane.
                retain = set_name != "shared" or item["workload"] == "baseline"
                selected = (
                    sorted(path for path in members if category(path) == category_name)
                    if retain
                    else []
                )
                grouped[category_name] = selected
                relevant_paths.update(selected)
            item["relevant_path_identities"][set_name] = grouped
        result.append(item)

    args.output.write_text(
        json.dumps(
            {
                "schema": 1,
                "units": {"nar_bytes": "bytes"},
                "note": (
                    "Requisites include derivations and outputs. Categories are "
                    "exclusive filename heuristics; changed sets compare each lane "
                    "with that solution's baseline. Relevant identities retain the "
                    "project and Rust-dependency paths needed to audit invalidation."
                ),
                "relevant_path_nar_bytes": {
                    path: info[path].get("narSize", 0) for path in sorted(relevant_paths)
                },
                "records": result,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
