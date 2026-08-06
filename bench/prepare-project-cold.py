#!/usr/bin/env python3

import argparse
import json
import subprocess
from pathlib import Path


def run(*command: str) -> str:
    return subprocess.run(
        command,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout


def project_derivation(name: str) -> bool:
    return "selfci" in name or "-rust_" in name or "-cargo-artifacts" in name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drv", required=True)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    args = parser.parse_args()

    args.root.mkdir(parents=True)
    store = f"local?root={args.root}"
    derivation_json = json.loads(run("nix", "derivation", "show", "-r", args.drv))
    derivations = derivation_json.get("derivations", derivation_json)

    project_outputs = set()
    seed_outputs = set()
    project_derivations = set()
    seed_derivations = set()
    for name, derivation in derivations.items():
        outputs = {
            "/nix/store/" + output["path"]
            for output in derivation["outputs"].values()
            if output.get("path")
        }
        if project_derivation(name):
            project_derivations.add("/nix/store/" + name)
            project_outputs.update(outputs)
        else:
            seed_derivations.add("/nix/store/" + name)
            seed_outputs.update(outputs)

    root_name = Path(args.drv).name
    root_outputs = {
        "/nix/store/" + output["path"]
        for output in derivations[root_name]["outputs"].values()
        if output.get("path")
    }
    valid_paths_json = json.loads(run("nix", "path-info", "--json", "--all"))
    valid_paths = set(valid_paths_json)
    seed_outputs &= valid_paths

    # Copy derivations and fixed source inputs so the isolated store can build
    # offline. These are recipes and input bytes, not realized build outputs.
    graph_inputs = set(run("nix-store", "--query", "--requisites", args.drv).splitlines())
    subprocess.run(
        ["nix", "copy", "--no-check-sigs", "--to", store, *sorted(graph_inputs)],
        check=True,
    )

    # Seed realized native tools, toolchains, builders, and fetched sources.
    # Refuse a seed whose runtime closure would smuggle in a project or Rust
    # dependency output.
    seed_closure = set(
        run("nix-store", "--query", "--requisites", *sorted(seed_outputs)).splitlines()
    )
    leaked = seed_closure & project_outputs
    if leaked:
        raise SystemExit("project outputs reached seed closure:\n" + "\n".join(sorted(leaked)))
    subprocess.run(
        ["nix", "copy", "--no-check-sigs", "--to", store, *sorted(seed_outputs)],
        check=True,
    )

    present_project_outputs = []
    for output in sorted(project_outputs):
        result = subprocess.run(
            ["nix", "path-info", "--store", store, output],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            present_project_outputs.append(output)
    if present_project_outputs:
        raise SystemExit(
            "isolated store already contains project outputs:\n"
            + "\n".join(present_project_outputs)
        )

    inventory = {
        "store_uri": store,
        "physical_root": str(args.root),
        "root_derivation": args.drv,
        "root_outputs": sorted(root_outputs),
        "seed_semantics": (
            "All derivation recipes and fixed source inputs are copied. Realized "
            "outputs are copied only for derivations whose names are not project "
            "or Rust dependency derivations. Substitution is disabled for the "
            "measured realization."
        ),
        "project_derivation_count": len(project_derivations),
        "project_output_count": len(project_outputs),
        "seed_derivation_count": len(seed_derivations),
        "seed_output_count": len(seed_outputs),
        "seed_closure_path_count": len(seed_closure),
        "project_derivations": sorted(project_derivations),
        "project_outputs_absent_before_build": sorted(project_outputs),
        "seed_outputs": sorted(seed_outputs),
        "seed_closure_paths": sorted(seed_closure),
        "recipe_and_fixed_input_paths": sorted(graph_inputs),
        "pre_build_paths": sorted(graph_inputs | seed_closure),
    }
    args.inventory.parent.mkdir(parents=True, exist_ok=True)
    args.inventory.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
