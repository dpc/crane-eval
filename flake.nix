{
  description = "Comparison of Nix Rust build strategies";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    cargo-nix-plugin = {
      url = "github:anthropics/cargo-nix-plugin";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    crate2nix = {
      url = "github:nix-community/crate2nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    crane.url = "github:ipetkov/crane";
  };

  outputs =
    inputs:
    let
      systems = [
        "aarch64-darwin"
        "aarch64-linux"
        "x86_64-linux"
      ];
      forAllSystems = inputs.nixpkgs.lib.genAttrs systems;
    in
    {
      packages = forAllSystems (
        system:
        let
          pkgs = inputs.nixpkgs.legacyPackages.${system};
          mkBuilders = profile: import ./nix/builders.nix { inherit inputs pkgs profile; };
          dev = mkBuilders "dev";
          release = mkBuilders "release";
          benchmark = pkgs.writeShellApplication {
            name = "benchmark-nix-rust-builders";
            runtimeInputs = with pkgs; [
              bash
              coreutils
              git
              gnutar
              jq
              nix
              procps
              python3
              util-linux
            ];
            text = ''
              export BENCHMARK_ROOT="''${BENCHMARK_ROOT:-$PWD}"
              exec ${./bench/run} "$@"
            '';
          };
        in
        {
          default = dev.crane;
          inherit (dev)
            crane
            crane-use-symlink
            crane-use-zstd
            crate2nix
            crate2nix-auto-generated
            ;
          inherit benchmark;

          crane-release = release.crane;
          crane-use-symlink-release = release.crane-use-symlink;
          crane-use-zstd-release = release.crane-use-zstd;
          crate2nix-release = release.crate2nix;

          # This must be loaded into a Nix 2.34 process before evaluating either
          # cargo-nix-plugin package. See bench/nix-with-plugin.
          cargo-nix-plugin-loader =
            inputs.cargo-nix-plugin.packages.${system}.cargo-nix-plugin-nix_2_34;
          cargo-nix-prefetch = inputs.cargo-nix-plugin.packages.${system}.cargo-nix-prefetch;
          nix-for-cargo-nix-plugin = pkgs.nixVersions.nix_2_34;
        }
      );

      legacyPackages = forAllSystems (
        system:
        let
          pkgs = inputs.nixpkgs.legacyPackages.${system};
          mkBuilders = profile: import ./nix/builders.nix { inherit inputs pkgs profile; };
        in
        {
          benchmark.dev = mkBuilders "dev";
          benchmark.release = mkBuilders "release";
        }
      );

      apps = forAllSystems (system: {
        benchmark = {
          type = "app";
          program = "${inputs.self.packages.${system}.benchmark}/bin/benchmark-nix-rust-builders";
        };
      });

      checks = forAllSystems (
        system:
        let
          pkgs = inputs.nixpkgs.legacyPackages.${system};
        in
        {
          harness = pkgs.runCommand "benchmark-harness-check" {
            nativeBuildInputs = [
              pkgs.python3
              pkgs.shellcheck
            ];
          } ''
            PYTHONPYCACHEPREFIX="$TMPDIR/pycache" python3 -m py_compile ${./bench}/*.py
            shellcheck ${./bench/run} ${./bench/nix-with-plugin} ${./bench/regenerate-crate2nix}
            touch "$out"
          '';

          checked-cargo-nix = pkgs.runCommand "checked-cargo-nix" { } ''
            # The generated command comment embeds a system-specific store
            # path for crate-hashes.json. Compare the generator version and
            # complete semantic body while ignoring only that provenance line.
            grep -v '^#   "generate" ' ${./Cargo.nix} > checked
            grep -v '^#   "generate" ' \
              ${inputs.self.packages.${system}.crate2nix-auto-generated}/crate/Cargo-generated.nix \
              > generated
            cmp checked generated
            touch "$out"
          '';
        }
      );
    };
}
