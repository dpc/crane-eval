# Checked Cargo.nix focused benchmark, n=5

This focused run corrects the original comparative run's unfair automatic
crate2nix lane. The headline wrapper imports a checked `Cargo.nix`: clean and
Rust-source edits reuse it, while the dependency-change end-to-end clock
regenerates it after changing `Cargo.toml` and `Cargo.lock`.

All 52 measured commands succeeded. Five samples remain exploratory, so p95 is
omitted.


## Timings

Median seconds; parenthesized values are the observed minimum–maximum.

| Workload | End-to-end | Eval to drv | Realization | Generation |
| --- | ---: | ---: | ---: | ---: |
| Clean project | 7.12 (7.02–7.29) | 0.77 | 6.33 | not run |
| Source edit | 7.23 (7.10–7.31) | 0.80 | 6.46 | not run |
| Dependency change | 9.52 (9.34–9.69) | 0.81 | 6.64 | 2.05 |

The source-edit median is 1.74 seconds lower than the original automatic
crate2nix lane's 8.97-second median, consistent with removing its approximately
1.98-second generation step. The dependency change still pays generation
inside its end-to-end clock.

This was a separate focused run rather than a contemporaneous randomized block
with crane and cargo-nix-plugin. Comparing its medians with the earlier run is
indicative only; machine load and cache state may differ.


## Invalidation and footprint

The source-edit events contain no generation phase, and their drv paths differ
only after evaluating the checked graph against edited source. Dependency
events contain generation before evaluation in both the uninterrupted and
separated lanes.

Clean, source-edit, and dependency-change workloads respectively added 70.76,
71.07, and 71.07 MiB of build-requisite NARs relative to the checked crate2nix
baseline. The synthetic checked-graph source contains exactly the common
Cargo/build/source fileset; unrelated Nix, benchmark, documentation, result,
and test files cannot invalidate the local crate. The compact store summary
retains the project/Rust-dependency path identities and sizes used for this
calculation. These are build requisites, not runtime closures.


## Evidence and limitations

The committed bundle contains raw events, environment and flake pins, timing
summary, status, and compact path evidence. It omits logs, expanded store data,
and the 8.9 MiB resolver cache. `environment.json` retains its hash and records
that this was a `crate2nix`-only run.

The benchmark source was dirty relative to `f1c1abc0` while aligning the
checked lane; its source NAR hash is preserved in `environment.json`. Use the
committed `Cargo.nix` and current harness for subsequent comparisons.
