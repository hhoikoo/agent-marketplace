# shellcheck shell=bash
# Sourced by render.sh, mpython and chrome-ref.sh: the Manim toolchain run through uv.
# Manim and its Python dependencies come from uvx on every run (cached by uv);
# nothing is installed into the system Python. Cairo is the one system library
# it needs, to build pycairo.

MOTION_SCRIPTS="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export MOTION_SCRIPTS
MANIM_UVX=(uvx --from manim --with fonttools --with brotli --with uharfbuzz --with skia-pathops)

motion_preflight() {
  if ! command -v uvx >/dev/null 2>&1; then
    echo "motion: uv is not installed. Install it: curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
    return 1
  fi
  local found=0
  if command -v pkg-config >/dev/null 2>&1 && pkg-config --exists cairo 2>/dev/null; then
    found=1
  else
    local lib
    for lib in /opt/homebrew/lib/libcairo.2.dylib /usr/local/lib/libcairo.2.dylib \
               /usr/lib/x86_64-linux-gnu/libcairo.so.2 /usr/lib/aarch64-linux-gnu/libcairo.so.2 \
               /usr/lib64/libcairo.so.2 /usr/lib/libcairo.so.2; do
      [ -e "${lib}" ] && found=1 && break
    done
  fi
  if [ "${found}" = 0 ]; then
    cat >&2 <<'MSG'
motion: cairo was not found; Manim needs it (with pkg-config) to build pycairo.
  macOS:          brew install cairo pkg-config
  Debian, Ubuntu: sudo apt install libcairo2-dev pkg-config
  Fedora:         sudo dnf install cairo-devel pkgconf-pkg-config
MSG
    return 1
  fi
}

# Run Python inside the Manim environment, with this folder importable.
motion_python() {
  PYTHONPATH="${MOTION_SCRIPTS}${PYTHONPATH:+:${PYTHONPATH}}" PYTHONWARNINGS=ignore \
    "${MANIM_UVX[@]}" python "$@"
}

motion_manim() {
  PYTHONPATH="${MOTION_SCRIPTS}${PYTHONPATH:+:${PYTHONPATH}}" PYTHONWARNINGS=ignore \
    "${MANIM_UVX[@]}" manim "$@"
}
