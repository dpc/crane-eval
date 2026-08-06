# Crane artifact modes, project-cold, n=1

Each mode built in its own fresh rooted local store. Setup seeded only standard
tools, recipes, and fixed/fetched inputs, asserted project and compiled
dependency outputs absent, and disabled substitution during realization. All
10 measured commands passed.


## Timing and absolute size

| Mode | Realization | Setup | Eval | Final output | Dependencies | Compiled total | All added |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `use-zstd` | 21.49 s | 82.92 s | 0.74 s | 13.02 MiB | 109.63 MiB | 122.65 MiB | 122.65 MiB |
| `use-symlink` | 25.48 s | 74.29 s | 1.07 s | 13.02 MiB | 474.65 MiB | 487.67 MiB | 487.67 MiB |

Sizes are additive NAR sizes of distinct paths. They are not physical disk use
or sums of closure sizes. Final output and dependencies are disjoint;
“compiled total” combines them. “All added” includes every post-build path
absent from the pre-build seed and is the primary total.

Setup copies existing standard inputs and is reported separately from build
time. This is project-cold, not OS- or machine-cold. With one sample, the
four-second timing difference is descriptive rather than durable evidence.


## Evidence

The bundle retains raw events, environment metadata, setup-time seed and
exclusion inventories, exact pre-build path identities, and compact post-build
artifact metrics. Temporary rooted stores and command logs are omitted.

The benchmark source was dirty relative to `8e07c333` while implementing these
lanes. `environment.json` preserves the evaluated source NAR hash
`sha256-isTDShXb8STOb3EAUooAy4/bYZgCgGjm8JI10Mjcnz8=`.
