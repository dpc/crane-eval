# Project-cold functional result

This run answered the previously unmeasured question: how long does each
approach take to compile all Rust dependencies and the project when no project
or compiled Rust dependency output exists in its build store?

It is a functional `n=1` result, not statistically meaningful performance
evidence.


## Result

| Approach | Project-cold realization | Seed setup | Evaluation |
| --- | ---: | ---: | ---: |
| crane | 21.11 s | 72.46 s | 0.97 s |
| cargo-nix-plugin | 26.60 s | 314.66 s | 0.95 s |
| crate2nix (checked graph) | 31.80 s | 315.42 s | 0.84 s |

All three isolated builds and all 46 events in the encompassing benchmark run
passed.


## Store protocol

Each solution and repetition received a new `local?root=...` store. Before the
timed realization, setup copied:

1. every derivation recipe and fixed source input needed by the target graph;
2. realized outputs only for derivations not classified as the project or a
   compiled Rust dependency;
3. the runtime closures of those standard toolchain, native, builder, and
   fetched-source outputs.

Setup then queried the isolated store and failed if any excluded output was
already present. The timed realization used `substitute = false`, so it could
neither consult the host store nor download a compiled project result.

| Approach | Excluded project/dependency derivations | Excluded outputs | Seed closure paths |
| --- | ---: | ---: | ---: |
| crane | 2 | 2 | 369 |
| cargo-nix-plugin | 129 | 258 | 183 |
| crate2nix | 129 | 258 | 153 |

Crane compiles dependencies together in one `selfci-deps` derivation.
crate2nix and cargo-nix-plugin expose one `rust_*` build derivation per crate;
their larger excluded counts describe that graph shape rather than more source
dependencies.

`project-cold/*.json` retains each pre-build exclusion inventory, including the
exact seeded outputs and complete seed closure. The first run wrote the seed
counts but predated those two list fields; the committed lists were reconstructed
from each recorded root derivation graph and the expanded rooted-store map
captured before result compaction. Each reconstructed output and closure count
exactly matched the count written during setup.
`project-cold/*-store.json` records the post-build project outputs, path counts,
and additive NAR bytes by category. The multi-megabyte expanded path maps and
temporary rooted stores were intentionally not retained.


## Interpretation

The realization clock is the answer to “build this project from scratch” under
a staged Nix build environment. It excludes seed copying and flake evaluation,
which are shown separately rather than hidden.

This protocol is not OS- or machine-cold. It retains kernel page cache,
filesystem cache, CPU thermal history, and background-machine effects. A single
sample cannot establish an ordering. Use at least 20 randomized blocks for a
durable comparison.
