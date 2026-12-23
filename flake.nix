{
  inputs = {
    naersk.url = "github:nix-community/naersk/master";
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    rust-overlay.url = "github:oxalica/rust-overlay";
    rust-overlay.inputs.nixpkgs.follows = "nixpkgs";
    gpui-src = {
      url = "github:zed-industries/gpui/ae352876787d0f3ec39592b7ba8fc6186eb4700e";
      flake = false;
    };
    utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      nixpkgs,
      utils,
      naersk,
      rust-overlay,
      gpui-src,
      ...
    }:
    utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs {
          inherit system;
          overlays = [ rust-overlay.overlays.default ];
        };
        lib = pkgs.lib;
        rustToolchain = pkgs.rust-bin.fromRustupToolchainFile ./rust-toolchain.toml;
        naersk-lib = pkgs.callPackage naersk {
          cargo = rustToolchain;
          rustc = rustToolchain;
        };
        nativeBuildInputs = with pkgs; [
          cmake
          llvmPackages.clang
          pkg-config
          rustPlatform.bindgenHook
        ];
        commonBuildInputs = with pkgs; [
          # add build inputs
        ];
        linuxBuildInputs = with pkgs; [
          alsa-lib
          fontconfig
          glib
          libGL
          libva
          libxkbcommon
          libx11
          libxcb
          libxcursor
          libxi
          libxrandr
          pipewire
          vulkan-loader
          wayland
          xdg-desktop-portal
        ];
        darwinBuildInputs = with pkgs; [
          # add build inputs
        ];
        buildInputs =
          commonBuildInputs
          ++ lib.optionals pkgs.stdenv.hostPlatform.isLinux linuxBuildInputs
          ++ lib.optionals pkgs.stdenv.hostPlatform.isDarwin darwinBuildInputs;
        devTools =
          with pkgs;
          [
            rustToolchain
            cargo-make
            cargo-watch
            nixpkgs-fmt
            pre-commit

            python313
            python313Packages.tomlkit
            codegraph
            ty
          ]
          ++ lib.optionals pkgs.stdenv.hostPlatform.isLinux (
            with pkgs;
            [
              vulkan-tools
            ]
          );
        runtimeLibraryPath = pkgs.lib.makeLibraryPath buildInputs;
        gpuiRevision = (builtins.fromTOML (builtins.readFile ./Cargo.toml)).workspace.dependencies.gpui.rev;
        patchedGpui = assert gpui-src.rev == gpuiRevision; pkgs.applyPatches {
          name = "soukou-gpui";
          src = gpui-src;
          patches = [
            ./patches/gpui/0001-vertical-text.patch
            ./patches/gpui/0002-workspace-root.patch
          ];
        };
        packageSource = pkgs.runCommand "soukou-source" { } ''
          cp -R ${./.} $out
          chmod -R u+w $out
          mkdir -p $out/vendor
          cp -R ${patchedGpui} $out/vendor/gpui
        '';
        package = naersk-lib.buildPackage {
          src = packageSource;
          copySources = [ "vendor/gpui" ];
          inherit nativeBuildInputs buildInputs;
        };
        devShell = pkgs.mkShell (
          {
            packages = devTools;
            inherit nativeBuildInputs buildInputs;

            LIBCLANG_PATH = "${pkgs.llvmPackages.libclang.lib}/lib";
            RUST_SRC_PATH = "${rustToolchain}/lib/rustlib/src/rust/library";
          }
          // lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
            LD_LIBRARY_PATH = runtimeLibraryPath;
          }
        );
      in
      {
        packages.default = package;
        apps.default = utils.lib.mkApp { drv = package; };
        devShells.default = devShell;
        checks.default = package;
        formatter = pkgs.nixpkgs-fmt;
      }
    );
}
