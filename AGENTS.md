# Nix Rust benchmark agent notes

This project uses the Linked Specs convention; consult the `linked-specs`
skill before working with specs or governed code.

## Repository map

- `src/main.rs` wires the CLI entry point.
- `src/lib.rs` exposes the library surface.
- `src/cmd/` contains command implementations like `check`, `mq`, and worker-related logic.
- `src/config.rs`, `src/protocol.rs`, `src/mq_protocol.rs`, and `src/revision.rs` hold core project types and behavior.
- `README.md` explains the benchmark, current results, and reproduction workflow.
- `BENCHMARK.md` defines the detailed measurement protocol.
- `src/` contains the SelfCI application used as the fixed benchmark specimen.
- `.config/selfci/` contains this project's own SelfCI configuration.

## Validation

Prefer repository-native checks:

- `nix flake check`
- `selfci check` (final verification)
