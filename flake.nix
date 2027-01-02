{
  description = "Development Flake for Quod Libet";
  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-26.11";
    flake-parts.url = "github:hercules-ci/flake-parts";
    flake-parts.inputs.nixpkgs-lib.follows = "nixpkgs";
    treefmt-nix.url = "github:numtide/treefmt-nix";
    treefmt-nix.inputs.nixpkgs.follows = "nixpkgs";
  };
  outputs =
    inputs@{ flake-parts, ... }:
    flake-parts.lib.mkFlake { inherit inputs; } {
      imports = [
        inputs.treefmt-nix.flakeModule
      ];

      systems = [
        # systems for which you want to build the `perSystem` attributes
        "x86_64-linux"
        "aarch64-darwin"
      ];
      perSystem =
        { pkgs, ... }:
        let
          # Keep in sync with `poetry env use` in CI workflows and devenv.rst
          qlPython = pkgs.python312;
        in
        {
          treefmt = {
            # Used to find the project root
            projectRootFile = "flake.nix";

            programs = {
              nixfmt.enable = pkgs.lib.meta.availableOn pkgs.stdenv.buildPlatform pkgs.nixfmt.compiler;
              shellcheck.enable = true;
              shfmt.enable = true;
              statix.enable = true;
              deadnix.enable = true;
              prettier.enable = true;
              taplo.enable = true;
            };
            settings = {
              global.excludes = [
                "*.lock"
                "*.rst"
                "*.md"
                "*.png"
                "*.po"
                "*.mp3"
                # Handled within Python venv tooling
                "*.py"
              ];
              formatter = {
                # Doesn't support setext headers amongst other things
                prettier.excludes = [ "*.md" ];
                shellcheck = {
                  excludes = [
                    ".envrc"
                    "quodlibet.bash"
                  ];
                };
              };
            };
          };
          devShells.default =
            with pkgs;
            mkShell {
              POETRY_VIRTUALENV_CREATE = 1;
              # GI typelib loader needs these libs on LD_LIBRARY_PATH to resolve symbols
              LD_LIBRARY_PATH = lib.makeLibraryPath [
                glib.out
                gtk4
                pango.out
                fontconfig.lib
                cairo
                gdk-pixbuf
                librsvg
              ];
              GIO_MODULE_DIR = "${glib-networking}/lib/gio/modules/";
              # Outside NixOS, Nix can't find the system's graphics drivers,
              # and GTK's software fallback draws blurrier text
              shellHook = lib.optionalString stdenv.hostPlatform.isLinux ''
                if [ ! -e /run/opengl-driver ]; then
                  export __EGL_VENDOR_LIBRARY_DIRS="${mesa}/share/glvnd/egl_vendor.d"
                  export LIBGL_DRIVERS_PATH="${mesa}/lib/dri"
                  export GBM_BACKENDS_PATH="${mesa}/lib/gbm"
                  # Only link NVIDIA's own libraries, as the system's others would clash
                  nvidia=/usr/share/glvnd/egl_vendor.d/10_nvidia.json
                  if [ -e "$nvidia" ]; then
                    links="''${XDG_CACHE_HOME:-$HOME/.cache}/quodlibet-nvidia"
                    mkdir -p "$links"
                    PATH="$PATH:/sbin:/usr/sbin" command ldconfig -C /etc/ld.so.cache -p |
                      awk '/nvidia.*x86-64/ { print $NF }' |
                      xargs -r ln -sft "$links"
                    ln -sf libnvidia-allocator.so.1 "$links/nvidia-drm_gbm.so"
                    export GBM_BACKENDS_PATH="$links:$GBM_BACKENDS_PATH"
                    export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$links:${
                      lib.makeLibraryPath [
                        libdrm
                        libffi
                        libgbm
                        wayland
                      ]
                    }"
                    # Mesa is still needed for virtual displays
                    export __EGL_VENDOR_LIBRARY_FILENAMES="$nvidia:${mesa}/share/glvnd/egl_vendor.d/50_mesa.json"
                    export __EGL_EXTERNAL_PLATFORM_CONFIG_DIRS=/usr/share/egl/egl_external_platform.d
                  fi
                fi
              '';
              packages = [
                poetry
                qlPython
                adwaita-icon-theme
                cairo
                fontconfig
                file
                gdk-pixbuf
                glib
                glib-networking
                gobject-introspection
                gtk4
                gtksourceview5
                kakasi
                libmodplug
                librsvg
                libsoup_3
                pcre2
                shared-mime-info
                pkg-config
              ]
              ++ lib.optionals stdenv.hostPlatform.isLinux [
                glibcLocales
                # keybinder3 omitted: the backend refuses to load under GTK4
                libappindicator-gtk3
                libnotify
                xvfb
              ]
              ++ lib.optionals stdenv.hostPlatform.isDarwin [
                gettext
              ]
              ++ (with gst_all_1; [
                gstreamer
                gst-plugins-bad
                gst-plugins-base
                gst-plugins-good
                gst-plugins-ugly
                gst-libav
              ]);
            };
        };
    };
}
