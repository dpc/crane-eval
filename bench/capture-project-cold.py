#!/usr/bin/env python3

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path


def category(path: str) -> str:
    name = Path(path).name
    if "selfci" in name:
        return "project"
    if "-rust_" in name or "-cargo-artifacts" in name:
        return "rust-dependencies"
    if any(tool in name for tool in ("cargo-nix-plugin", "crate2nix", "crane")):
        return "builder-tools"
    if any(tool in name for tool in ("rustc-", "cargo-", "gcc-", "clang-", "llvm-")):
        return "toolchain"
    if name.endswith(".drv"):
        return "derivation-recipes"
    return "other-inputs"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drv", required=True)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    store = f"local?root={args.root}"

    requisites = subprocess.run(
        [
            "nix-store",
            "--store",
            store,
            "--query",
            "--requisites",
            "--include-outputs",
            args.drv,
        ],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout.splitlines()
    path_info = json.loads(
        subprocess.run(
            ["nix", "path-info", "--store", store, "--json", *requisites],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
        ).stdout
    )
    inventory = json.loads(args.inventory.read_text())
    present = set(path_info)
    expected_project_outputs = set(inventory["project_outputs_absent_before_build"])
    realized_project_outputs = expected_project_outputs & present

    category_counts = Counter(category(path) for path in present)
    category_nar_bytes = Counter()
    for path, info in path_info.items():
        category_nar_bytes[category(path)] += info["narSize"]

    args.output.write_text(
        json.dumps(
            {
                "store_uri": store,
                "root_derivation": args.drv,
                "requisite_path_count": len(present),
                "requisite_nar_bytes": sum(info["narSize"] for info in path_info.values()),
                "category_path_counts": category_counts,
                "category_nar_bytes": category_nar_bytes,
                "realized_project_output_count": len(realized_project_outputs),
                "realized_project_outputs": sorted(realized_project_outputs),
                "expected_but_unrealized_project_outputs": sorted(
                    expected_project_outputs - present
                ),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
