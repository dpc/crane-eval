# Nix Rust builder benchmark

This repository compares minimal wrappers around `cargo-nix-plugin`, crate2nix,
and Crane while holding the application, nixpkgs, Rust toolchain, target,
features, and Cargo profile constant. Crane has explicit `use-zstd` and
`use-symlink` artifact lanes. The default output uses Cargo's `dev` profile.
Each approach also exposes a release configuration.

The previous flake used flakebox to construct one production and CI setup. The
new flake exposes the three underlying approaches directly. This removes
framework policy from the comparison and makes each builder's invalidation
boundary visible.


## Build the packages

```console
nix build .#crane-use-zstd
nix build .#crane-use-symlink
nix build .#crate2nix
./bench/nix-with-plugin build \
  .#legacyPackages.x86_64-linux.benchmark.dev.cargo-nix-plugin

nix build .#crane-use-zstd-release
nix build .#crane-use-symlink-release
nix build .#crate2nix-release
./bench/nix-with-plugin build \
  .#legacyPackages.x86_64-linux.benchmark.release.cargo-nix-plugin
```

Regenerate the checked crate2nix graph after changing dependencies:

```console
./bench/regenerate-crate2nix "$PWD"
```

`cargo-nix-plugin` uses Nix's unstable plugin ABI. A matching numeric version
is insufficient: this host runs Determinate Nix, whose symbols differ from the
upstream Nix build. `bench/nix-with-plugin` therefore builds and executes the
same pinned `nixVersions.nix_2_34` package against which the plugin was linked.


## Run the benchmark

Run from the pinned environment so Python and the other harness tools do not
come from the host:

```console
nix run .#benchmark -- --repetitions 5 --profile dev
```

For a short CI smoke run:

```console
nix run .#benchmark -- --repetitions 1 --profile dev \
  --output "$PWD/benchmark-results/ci"
```

Accepted `--solution` values are `all`, `crane-modes`, `crane-use-zstd`,
`crane-use-symlink`, `crate2nix`, and `cargo-nix-plugin`. `crane` is a
compatibility alias for `crane-use-zstd`. Use `--suite warm` or
`--suite project-cold` to run only that protocol. Run
`nix run .#benchmark -- --help` for the complete option summary.

The harness writes raw JSON Lines events, per-command logs, an environment and
flake-pin snapshot, summary statistics, derivation/output paths, and store-size
categories. Keep the raw directory with any published interpretation.
It assigns a UUID run ID by default and incorporates it into every measured
derivation so an earlier invocation cannot silently supply project outputs.
Pass `--run-id ID` to make that input explicit; reusing an ID against the same
store intentionally permits cache hits.


## Workloads and clocks

Every mutation starts from a fresh copy of the same baseline tree. The harness
realizes every selected baseline lane first, then creates independent copies; it
never applies the source edit after the dependency edit.

* `clean-project` leaves the Cargo source unchanged and adds a
  repetition-specific salt only to the top-level derivation. This forces a new,
  unrooted top-level project build without changing dependency derivations.
  Existing dependency, registry, and toolchain paths remain available. This is
   a clean top-level project build with warm shared dependencies, not a
   cold-cache build.
* `project-cold` uses the same salted source but realizes it in a fresh rooted
  `local?root=...` store. Setup copies derivation recipes, fixed source inputs,
  and realized outputs for native tools, builder tools, toolchains, and fetched
  sources. It identifies and excludes the top-level project, Crane dependency
  artifact, and crate2nix/plugin `rust_*` dependency outputs, then asserts that
  none is present before timing a substitution-disabled realization.
* `source-edit` adds a deterministic comment to `src/main.rs`.
* `dependency-change` adds the local `benchmark-dep` path dependency to
  `Cargo.toml` and `Cargo.lock`, then changes that dependency's source. This
  defines a graph change without network index drift or a floating version.

Each repetition uses two deterministic variants. One records an uninterrupted
end-to-end clock. The other reports generation/resolution, evaluation to a
derivation path, and realization separately. Reusing one variant would turn
the second realization into a cache hit.

The headline crate2nix lane imports the checked `Cargo.nix`. It reports
`generation` only for a dependency change, where regeneration is included in
the uninterrupted end-to-end clock. Clean builds and Rust source edits reuse
the checked graph. cargo-nix-plugin reports `resolution-and-eval` because its
resolver is a Nix primop and cannot be timed independently from the expression
which calls it. Crane has no separate graph generation phase. Never compare
only the realization clock as total user cost.

Measured realizations pass `substitute = false`. The three edit workloads use
the host store, so a missing non-project dependency builds locally. The
`project-cold` workload instead uses a fresh rooted store whose explicit seed
inventory is retained. Its setup and evaluation clocks are reported separately;
the realization clock answers how long dependency and project compilation took
after standard inputs were staged. Setup is not charged because it copies
toolchains and fetched inputs rather than downloading or rebuilding them.

This is **project-cold**, not OS- or machine-cold. The protocol does not flush
the kernel page cache, reboot, isolate CPU scheduling, or discard filesystem
cache effects. The rooted stores are deleted after their inventories and
post-build path summaries are captured.

Before timing, the harness runs upstream `cargo-nix-prefetch` once and stores
the sparse-index snapshot as `cargo-home` in the result directory. Every copied
tree points cargo-nix-plugin at that immutable directory. Its NAR hash is
recorded in `environment.json`, and retaining the result directory retains the
exact bytes needed to reproduce resolver input. The setup fetch is
intentionally excluded from measured resolution and end-to-end clocks.
The environment snapshot separately records the host Nix executable, the
upstream Nix executable used to load the plugin, and both plugin-related store
paths.


## Invalidation and disk interpretation

Compare derivation paths and realized build requisites before interpreting wall
time. `store.json` records each derivation's requisites with outputs after
realization, including build-time paths which are absent from a runtime
closure. It groups exclusive store paths into project, Rust dependency,
builder-tool, toolchain, and other categories. Categories use documented name
heuristics; inspect the raw paths when a boundary matters. `nar_bytes` is
additive. Per-path `closure_bytes` overlaps and must not be summed.

Expected mechanics, which results must confirm rather than assume:

* Both Crane lanes set `installCargoArtifactsMode` consistently on
  `buildDepsOnly` and `buildPackage`. Their dependency artifact derivations stay
  stable for an ordinary `.rs` edit and change for a manifest/lock edit.
  `use-zstd` stores `target.tar.zst`; `use-symlink` stores a target tree and
  symlink-deduplicates unchanged files against the previous artifact.
* Classic crate2nix generates separately cleaned local-crate sources. The
  checked graph is imported from a synthetic tree containing `Cargo.nix` plus
  exactly the common Cargo/build/source fileset, so its relative local-crate
  source excludes unrelated repository files. This matters in multi-crate
  workspaces; this repository currently has one root crate.
* cargo-nix-plugin's default `localSrc` gives every local crate the full
  workspace source. A source edit can therefore invalidate every local crate.
  A tuned `localSrc` would be a different benchmark lane and is intentionally
  not hidden in this minimal wrapper.

Report medians with the minimum, maximum, repetition count, exact flake lock,
Nix version, CPU/memory, and attempted/succeeded/failed counts. The summary
reports the nearest-rank p95 only with at least 20 successful samples; below
that it is `null`. Treat every run as descriptive for its recorded machine and
store state rather than stable, portable performance evidence.


## Current interpretation

The wrappers establish a fair functional comparison. A complete one-repetition
smoke run passed during implementation, but its numerical data is deliberately
not published without its ignored raw result directory. No result set should
be treated as portable performance evidence. The global Nix store
on a developer machine contains an uncontrolled set of prior outputs, and CI
machines often start with a different substituter and page-cache state.

Use results to answer concrete local questions:

1. How much explicit generation or resolver evaluation does each edit require?
2. Which derivation and store paths change?
3. How much local realization work follows from those changes?
4. What project and dependency store footprint remains?

Wall time without those path diffs cannot distinguish a good invalidation
boundary from an accidental cache hit.

The committed
[comparative report](./results/2026-08-05-dev-n5/REPORT.md) and fair
[checked-Cargo.nix follow-up](./results/2026-08-05-crate2nix-checked-dev-n5/REPORT.md)
contain actual medians, separated costs, invalidation and footprint findings.
Both remain exploratory (`n=5`, no p95), not statistically robust evidence.

Their indicative dev-profile end-to-end medians were:

| Approach | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| cargo-nix-plugin | 5.29 s | 4.91 s | 5.40 s |
| Crane `use-zstd` (original run) | 7.23 s | 7.28 s | 7.08 s |
| crate2nix (checked graph) | 7.12 s | 7.23 s | 9.52 s |

A separate functional `project-cold` run (`n=1`) measured fresh rooted-store
realization times:

| Approach | Project-cold realization | Seed setup | Evaluation |
| --- | ---: | ---: | ---: |
| Crane `use-zstd` (original run) | 21.11 s | 72.46 s | 0.97 s |
| cargo-nix-plugin | 26.60 s | 314.66 s | 0.95 s |
| crate2nix (checked graph) | 31.80 s | 315.42 s | 0.84 s |

The setup column reflects copying many immutable Nix paths into three fresh
stores and is not application build time. The ordering is only a functional
single sample, not performance evidence. See the
[project-cold report](./results/2026-08-05-project-cold-dev-n1/REPORT.md) for
the exact seed counts, limitations, and retained path evidence.

The original Crane wrapper omitted `installCargoArtifactsMode`. Pinned Crane
defaulted it to `use-zstd`; the previously pinned flakebox revision also set
`use-zstd` as its enhanced Crane default. The original rows therefore measured
compressed incremental artifacts.

A contemporaneous `n=5` Crane-mode run measured these end-to-end medians:

| Mode | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| `use-zstd` | 7.68 s | 7.13 s | 7.60 s |
| `use-symlink` | 7.37 s | 7.42 s | 7.51 s |

Their `n=1` project-cold realization and absolute added artifact NAR sizes were:

| Mode | Realization | Final output | Dependencies | Compiled total | All added |
| --- | ---: | ---: | ---: | ---: | ---: |
| `use-zstd` | 21.49 s | 13.02 MiB | 109.63 MiB | 122.65 MiB | 122.65 MiB |
| `use-symlink` | 25.48 s | 13.02 MiB | 474.65 MiB | 487.67 MiB | 487.67 MiB |

These size columns contain additive NAR sizes for distinct path sets, not
physical disk use or overlapping closure-size sums. “All added” is every
post-build path absent from the explicit seed. The detailed
[warm](./results/2026-08-06-crane-modes-warm-dev-n5/REPORT.md) and
[project-cold](./results/2026-08-06-crane-modes-project-cold-dev-n1/REPORT.md)
reports retain the evidence and limitations.

The crate2nix row comes from a separate focused run. It is not a
contemporaneous head-to-head sample. The dependency-change clock includes
approximately 2.05 seconds of graph regeneration; clean and source-edit lanes
do not regenerate.

The path data confirmed that Crane `use-zstd` retained its dependency artifact for a
source edit (13.34 MiB added relative to baseline) and replaced it for the
manifest/lock edit (122.95 MiB added). cargo-nix-plugin added about 84.5 MiB
and checked crate2nix about 71.1 MiB in either edit lane. These are build-requisite NAR
sizes, not runtime closures.

The comparative run used crane → automatic-crate2nix → cargo-nix-plugin order,
so shared warming and thermal/background position systematically favor or
penalize each approach. The corrected crate2nix row was measured later by
itself. These data do not establish a performance winner.
cargo-nix-plugin's lowest observed medians justify a randomized follow-up when
exact Nix ABI and registry-prefetch management are acceptable. Crane `use-zstd`
is the conservative operational choice here and has the narrowest source-edit
artifact footprint. `use-symlink` had similar warm timing but a much larger
dependency artifact. Checked crate2nix was close to Crane on clean and source edits, but
dependency updates additionally pay explicit generation. Current harness runs
randomize an initial per-workload order from the run ID and rotate it across
repetitions; use at least 20 such blocks for a durable comparison.
