#!/usr/bin/env python3

import argparse
from pathlib import Path


def add_dependency(root: Path, repetition: int, run_id: str) -> None:
    manifest = root / "Cargo.toml"
    text = manifest.read_text()
    anchor = "[dependencies]\n"
    dependency = 'benchmark-dep = { path = "bench/fixtures/benchmark-dep" }\n'
    if dependency not in text:
        text = text.replace(anchor, anchor + dependency, 1)
        manifest.write_text(text)

    lock = root / "Cargo.lock"
    text = lock.read_text()
    package = '[[package]]\nname = "benchmark-dep"\nversion = "0.1.0"\n\n'
    if package not in text:
        first_package = text.index("[[package]]")
        text = text[:first_package] + package + text[first_package:]

    root_package = text.index('name = "selfci"')
    dependencies = text.index("dependencies = [", root_package)
    insertion = dependencies + len("dependencies = [")
    entry = '\n "benchmark-dep",'
    if entry not in text[dependencies : text.index("]", dependencies)]:
        text = text[:insertion] + entry + text[insertion:]
    lock.write_text(text)

    fixture = root / "bench/fixtures/benchmark-dep/src/lib.rs"
    fixture.write_text(
        fixture.read_text()
        + f"\n// dependency-change run {run_id} repetition {repetition}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("workload", choices=("clean-project", "source-edit", "dependency-change"))
    parser.add_argument("repetition", type=int)
    parser.add_argument("run_id")
    args = parser.parse_args()

    if args.workload == "clean-project":
        (args.root / "bench/salt").write_text(
            f"clean-project run {args.run_id} repetition {args.repetition}\n"
        )
        return
    if args.workload == "dependency-change":
        add_dependency(args.root, args.repetition, args.run_id)
        return

    source = args.root / "src/main.rs"
    source.write_text(
        source.read_text()
        + f"\n// {args.workload} run {args.run_id} repetition {args.repetition}\n"
    )


if __name__ == "__main__":
    main()
