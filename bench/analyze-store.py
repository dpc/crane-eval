#!/usr/bin/env python3

import argparse
import json
import subprocess
from collections import defaultdict
from pathlib import Path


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
    return "other-runtime"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("logs", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    outputs = set()
    build_paths = set()
    records = []
    for output_file in sorted(args.logs.glob("*-realize-*.stdout")):
        # Rooted project-cold stores are deleted at the end of the run. Their
        # complete path metadata is captured beside the setup inventory before
        # deletion, so do not query those paths in the host store here.
        if "-project-cold-" in output_file.name:
            continue
        realized = [
            line
            for line in output_file.read_text().splitlines()
            if line.startswith("/nix/store/") and not line.endswith(".drv")
        ]
        outputs.update(realized)
        drv_file = output_file.with_name(output_file.name.replace("-realize-", "-eval-"))
        drv = drv_file.read_text().strip() if drv_file.exists() else None
        requisites = []
        if drv:
            query = subprocess.run(
                ["nix-store", "--query", "--requisites", "--include-outputs", drv],
                text=True,
                stdout=subprocess.PIPE,
                check=True,
            )
            candidates = query.stdout.splitlines()
            # The root was just realized, so every requisite (including
            # outputs requested above) is valid. Avoid thousands of
            # per-path nix-store processes; the batched path-info call below
            # also fails the analysis if this invariant does not hold.
            requisites.extend(candidates)
            build_paths.update(candidates)
        records.append(
            {
                "realize_log": output_file.name,
                "drv": drv,
                "outputs": realized,
                "realized_build_requisites": requisites,
            }
        )

    paths = {}
    all_paths = outputs | build_paths
    if all_paths:
        result = subprocess.run(
            ["nix", "path-info", "--json", "--closure-size", *sorted(all_paths)],
            text=True,
            stdout=subprocess.PIPE,
            check=True,
        )
        paths = json.loads(result.stdout)

    totals = defaultdict(lambda: {"nar_bytes": 0, "closure_bytes": 0, "paths": 0})
    for store_path, info in paths.items():
        bucket = totals[category(store_path)]
        bucket["nar_bytes"] += info.get("narSize", 0)
        bucket["closure_bytes"] += info.get("closureSize", 0)
        bucket["paths"] += 1

    args.output.write_text(
        json.dumps(
            {
                "note": (
                    "realized_build_requisites comes from each derivation's requisites "
                    "with outputs after realization; it includes build-time paths absent "
                    "from runtime closures. Categories are exclusive name heuristics. "
                    "nar_bytes is additive; closure_bytes overlaps."
                ),
                "build_records": records,
                "categories": totals,
                "store_paths": paths,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
