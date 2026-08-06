{
  inputs,
  pkgs,
  profile ? "dev",
}:

assert builtins.elem profile [
  "dev"
  "release"
];

let
  lib = pkgs.lib;
  release = profile == "release";
  cargoHome = ../bench + "/cargo-home";
  benchmarkSaltPath = ../bench + "/salt";
  benchmarkSalt =
    if builtins.pathExists benchmarkSaltPath then builtins.readFile benchmarkSaltPath else "";

  commonFiles = lib.fileset.unions [
    ../Cargo.lock
    ../Cargo.toml
    ../build.rs
    ../bench/fixtures
    ../share
    ../src
  ];

  src = lib.fileset.toSource {
    root = ../.;
    fileset = commonFiles;
  };

  # Cargo.nix uses its own directory as each local crate's source root. Place
  # it beside exactly the common source files; its generated sourceFilter then
  # excludes Cargo.nix itself and yields the same crate source as `src`.
  crate2nixSrc = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [
      commonFiles
      ../Cargo.nix
    ];
  };

  craneLib = inputs.crane.mkLib pkgs;
  mkCrane =
    installCargoArtifactsMode:
    let
      cargoArtifacts = craneLib.buildDepsOnly {
        inherit src installCargoArtifactsMode;
        CARGO_PROFILE = profile;
      };
    in
    craneLib.buildPackage {
      inherit cargoArtifacts installCargoArtifactsMode src;
      pname = "selfci-crane-${installCargoArtifactsMode}-${profile}";
      CARGO_PROFILE = profile;
      doCheck = false;
      BENCHMARK_SALT = benchmarkSalt;
    };

  crate2nixGenerated = inputs.crate2nix.tools.${pkgs.system}.generatedCargoNix {
    name = "selfci";
    inherit src;
    cargo = pkgs.cargo;
  };
  crate2nixCargo = pkgs.callPackage (crate2nixSrc + "/Cargo.nix") { inherit release; };

  cargoPlugin = inputs.cargo-nix-plugin.lib {
    inherit pkgs src;
    cargoHome = if builtins.pathExists cargoHome then cargoHome else null;
    buildRustCrateForPkgs =
      _cratePkgs: base: args:
      base (
        args
        // {
          inherit release;
        }
      );
  };
in
{
  crane-use-zstd = mkCrane "use-zstd";
  crane-use-symlink = mkCrane "use-symlink";
  # Preserve the original public attribute. Crane and the pinned flakebox both
  # defaulted to use-zstd, so this alias retains the old wrapper's semantics.
  crane = mkCrane "use-zstd";

  crate2nix = crate2nixCargo.rootCrate.build.overrideAttrs (_: {
    BENCHMARK_SALT = benchmarkSalt;
  });
  crate2nix-auto-generated = crate2nixGenerated;
  cargo-nix-plugin = cargoPlugin.rootCrate.build.overrideAttrs (_: {
    BENCHMARK_SALT = benchmarkSalt;
  });

  # Benchmark-only introspection. Evaluation requires the matching plugin.
  cargo-nix-plugin-resolved = cargoPlugin.resolved;
}
