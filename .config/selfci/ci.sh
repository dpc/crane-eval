#!/usr/bin/env bash
set -euo pipefail

job_lint() {
  nix build -L .#checks."$(nix eval --raw --impure --expr builtins.currentSystem)".harness
}

job_build() {
  selfci step start "flake"
  nix flake check

  selfci step start "crane"
  nix build -L .#crane

  selfci step start "crate2nix"
  nix build -L .#crate2nix

  selfci step start "cargo-nix-plugin"
  system=$(nix eval --raw --impure --expr builtins.currentSystem)
  ./bench/nix-with-plugin build -L \
    ".#legacyPackages.$system.benchmark.dev.cargo-nix-plugin"

}

case "$SELFCI_JOB_NAME" in
  main)
    selfci job start "lint"
    selfci job start "build"
    selfci job wait "lint"
    selfci job wait "build"
    ;;
  lint)
    job_lint
    ;;
  build)
    job_build
    ;;
  *)
    echo "unknown job: $SELFCI_JOB_NAME" >&2
    exit 1
    ;;
esac
