# Crane artifact modes, warm store, n=5

This run compares Crane's `use-zstd` and `use-symlink` artifact installation
modes contemporaneously. Both dependency artifact production and final package
consumption use the named mode. All 94 measured commands passed.


## Timing

Median end-to-end seconds; parentheses show observed minimum–maximum.

| Mode | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| `use-zstd` | 7.68 (7.08–8.99) | 7.13 (6.95–7.95) | 7.60 (6.98–9.93) |
| `use-symlink` | 7.37 (7.26–8.15) | 7.42 (7.10–12.23) | 7.51 (7.23–10.15) |

Five samples are exploratory and do not support p95. The run randomized each
workload's initial two-mode order from the run ID, then rotated that selected
list. First position was split 3/2 for every workload.


## Incremental artifact footprint

Additive build-requisite NAR size added relative to the corresponding mode's
baseline:

| Mode | Clean project | Source edit | Dependency change |
| --- | ---: | ---: | ---: |
| `use-zstd` | 13.03 MiB | 13.34 MiB | 122.95 MiB |
| `use-symlink` | 13.03 MiB | 13.34 MiB | 489.10 MiB |

These values sum distinct path NAR sizes, not overlapping closure sizes or
physical allocated blocks. A source edit reuses the dependency artifact in
both modes. A dependency change replaces it; the symlink target tree is about
four times the compressed artifact size for this application.


## Evidence

The bundle retains raw events, exact environment and flake metadata, status,
summary statistics, and compact store/path identities. Resolver bytes, logs,
and the expanded store map are omitted.

The benchmark source was dirty relative to `a27c2469` while implementing these
lanes. `environment.json` preserves the evaluated source NAR hash
`sha256-clkV17YW5ZXzBF7OoPYjRMxGCWJlsnnHDANSegGssp8=`.
