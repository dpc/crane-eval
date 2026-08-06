# Dev-profile exploratory benchmark with automatic crate2nix, n=5

All 171 measured commands completed successfully. These five samples provide
useful exploratory medians for this machine and warm shared Nix store, but they
are not statistically robust: the report omits p95, and the raw
`summary.json` records `p95_seconds: null`.

This historical run used automatic `generatedCargoNix`, which unfairly reran
generation on source edits. The checked-graph
[focused follow-up](../2026-08-05-crate2nix-checked-dev-n5/REPORT.md) supersedes
its crate2nix row for headline interpretation.


## End-to-end time

Median seconds; parenthesized values are the observed minimum–maximum.

| Approach | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| cargo-nix-plugin | 5.29 (4.75–8.15) | 4.91 (4.82–8.07) | 5.40 (4.90–6.31) |
| crane | 7.23 (7.03–12.61) | 7.28 (7.11–10.84) | 7.08 (6.94–7.81) |
| crate2nix | 7.57 (7.48–9.11) | 8.97 (8.69–9.31) | 9.10 (8.78–11.72) |

cargo-nix-plugin had the lowest observed median in all three workloads. Its
gap from crane was about 1.7–2.4 seconds; its gap from automatic crate2nix was
about 2.3–4.1 seconds. However, this run used the fixed order crane →
crate2nix → cargo-nix-plugin in every block. cargo-nix-plugin therefore always
ran after shared page-cache/toolchain warming and at a systematically different
thermal/background-load position. The small sample, visible outliers, and this
ordering confound prevent attributing the gaps to builder performance.


## Separated costs

Median seconds:

| Approach and phase | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| cargo-nix-plugin resolution/eval probe | 0.29 | 0.26 | 0.26 |
| cargo-nix-plugin eval to drv | 0.86 | 0.85 | 0.85 |
| cargo-nix-plugin realization | 3.93 | 3.84 | 4.19 |
| crane eval to drv | 0.91 | 0.91 | 0.89 |
| crane realization | 6.22 | 6.12 | 6.12 |
| crate2nix generation | 0.83 | 1.98 | 2.01 |
| crate2nix eval to drv | 0.94 | 0.92 | 0.94 |
| crate2nix realization | 6.73 | 6.49 | 6.66 |

The automatic crate2nix generation derivation receives the filtered project
source, so even a Rust source edit changed and reran generation. Committing
`Cargo.nix` would move that cost to dependency-update time, but that is a
different operational protocol from the minimal automatic wrapper measured
here.


## Invalidation and store footprint

Every repetition produced a distinct final derivation. The compact store
summary retains the actual changed and shared project/Rust-dependency path
identities. They confirm the expected crane boundary: a source edit shared the
same `selfci-deps-0.5.0` output and derivation with baseline and added about
13.34 MiB of build requisites, while the manifest/lock dependency change added
a new `selfci-deps-0.5.0` output and derivation and about
122.95 MiB. cargo-nix-plugin added about 84.46 MiB for a source edit and
84.49 MiB for the dependency change. crate2nix added about 71.28 MiB for both.

Those figures sum NAR sizes for paths added relative to each approach's
baseline. They include derivations and build outputs, use filename-based
categories, and are not runtime closure sizes. The project has one workspace
crate, so this run cannot demonstrate the multi-crate difference between
crate2nix's per-crate source filtering and cargo-nix-plugin's default
full-workspace `localSrc`.


## Recommendation

This fixed-order run does not justify selecting a performance winner.
cargo-nix-plugin warrants a randomized follow-up because it had the lowest
observed medians, provided the environment can reliably supply its exact Nix
plugin ABI and a retained, prefetched sparse-index snapshot. Those operational
constraints are real: prefetch time is outside the measured end-to-end clock.

Crane remains the conservative choice when simpler Cargo-compatible behavior
and a stable dependency-artifact boundary matter more than the roughly
two-second median difference observed here. Its source-edit footprint was much
smaller, although a dependency graph change replaced a substantially larger
artifact.

The measured automatic crate2nix wrapper was least attractive for frequent
source edits because generation reran on them. crate2nix may compare more
favorably when `Cargo.nix` is committed and regenerated only with dependency
changes, but that workflow must be benchmarked as a separate lane.

Before making a durable tooling decision, run at least 20 randomized or
counterbalanced blocks on the actual developer and CI machines, examine path
diffs as well as time, and include the operational cost of plugin-prefetch or
generated-file maintenance. The current harness now randomizes an initial
per-workload order from the run ID and rotates it across repetitions; this
result predates that correction.


## Environment and retained evidence

```text
run ID:           a6446c94-4092-4f66-b905-f8ce6abb71af
profile:          dev
host:             x86_64 Linux 7.1.4, 32 logical CPUs
benchmark Nix:    /nix/store/rbxglmgglqmq4l8xd0lc9ddbslv5gp32-nix-2.34.8
plugin Nix:       /nix/store/g1k5iczz0l8i8d7kk5bk8rwv139g3l02-nix-2.34.8
plugin:           /nix/store/falh8hvkyh675rl9ww0k3hkv84w9i84x-cargo-nix-plugin-0.1.0
cargoHome hash:   sha256-yctgpPiBY/uU31h5mWTDNela4k7y7hXdZT94ge5fAhI=
nixpkgs:          e72e4f299401a3689d4b3d5fc6496b11db7064eb
cargo-nix-plugin: 9884a4008b934f15a76fae2ed7479c465c2ed3dc
crate2nix:        5e1ecfd2d15b34ec90c2e51fdffbe8116595a767
crane:            2c71e194474d13de031d729b729c968ddbe3507f
```

The committed bundle retains raw events, the complete environment/flake
metadata, aggregate timing summary, completion status, category totals, and
the project/Rust-dependency path identities and NAR sizes needed to audit
invalidation. It omits 2.8 MiB of command logs, the 8.9 MiB `cargo-home`, and the
13 MiB expanded store-path map. The cargoHome hash identifies the exact
resolver input used, but does not make omitted bytes recoverable; therefore the
bundle supports audit and interpretation, not bit-for-bit resolver replay.
