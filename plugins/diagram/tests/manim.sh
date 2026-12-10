#!/usr/bin/env bash
# Renders a small scene with Manim to prove two house-style helpers:
# redraw_fade (a redrawn object fades in; fade_in on one raises) and
# clip_lines (a rotated grid keeps only what lies inside the region).
# Needs uv and cairo, and a theme CSS: THEME_CSS="base.css dark.css". Skips without them.
set -uo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
scripts="${here}/../skills/motion/scripts"
if [ -z "${THEME_CSS:-}" ] || ! command -v uvx >/dev/null 2>&1; then
  echo "skip manim helpers (set THEME_CSS and install uv)"; exit 0
fi
args=()
for f in ${THEME_CSS}; do args+=(--css "${f}"); done
out="$(mktemp -d)"
log="${out}/log"
"${scripts}/render.sh" "${args[@]}" --size 640x360 --scene "${here}/helpers_scene.py" --name T --out "${out}" >"${log}" 2>&1
rc=$?
if grep -q "check redraw_fade ok" "${log}"; then echo "ok   redraw_fade fades a redrawn object, fade_in raises"; else echo "FAIL redraw_fade (render rc ${rc})"; tail -5 "${log}"; exit 1; fi
if grep -q "check redraw_fade end soft fill=0.20 stroke=0.60 ring fill=0.00 stroke=1.00" "${log}"; then echo "ok   redraw_fade ends on the opacities the factory built"; else echo "FAIL redraw_fade end opacity"; grep "check redraw_fade end" "${log}"; exit 1; fi
if grep -q "check clip_lines kept 8 of 12" "${log}"; then echo "ok   clip_lines keeps 8 of 12 rotated lines"; else echo "FAIL clip_lines"; tail -5 "${log}"; exit 1; fi
