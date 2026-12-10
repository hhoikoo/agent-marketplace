#!/usr/bin/env bash
# render.sh: render a Manim scene in house style to MP4 plus a last-frame PNG.
set -euo pipefail
# shellcheck source=env.sh disable=SC1091
. "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/env.sh"

usage() {
  cat <<'USAGE'
usage: render.sh --css theme.css [--css more.css] [options] [figure.svg ...]

Render a scene with Manim (run through uvx) and write <out>/<Scene>.webm, a
transparent VP9 WebM, and <out>/<Scene>.png, its last frame with alpha, for the
poster and the print fallback. The page shows through, so the video never
shows as a panel of a slightly different colour. --mp4 writes an opaque MP4
on the theme background instead.

With no --scene, the built-in scenes in scenes.py run on the figures given:
one figure plays its data-at steps (Reveal); two or more figures are states
that morph into each other (Morph).

options:
  --css FILE       theme CSS, base theme first; repeat for each file (required)
  --scene FILE.py  a scene file of your own; it imports house_style
  --name SCENE     the Scene class to render (default Reveal, or Morph for 2+ figures)
  --size WxH       frame in CSS px, the box the video fills on the page (default 1280x720)
  --scope SEL      the element that hosts figures in the theme CSS (default section)
  --text MODE      paths (glyph outlines from the page's fonts, default) or pango
  --fps N          frame rate (default 30)
  --density D      video pixels per CSS px (default 2)
  --mp4            opaque MP4 on the theme background instead of transparent WebM
  --out DIR        output folder (default ./motion-out)
  -h, --help       show this help
USAGE
}

css=() svgs=() scene="${MOTION_SCRIPTS}/scenes.py" name="" size="1280x720" scope="section"
text="paths" fps=30 density=2 out="motion-out" format="webm"
while [ "$#" -gt 0 ]; do
  case "$1" in
    --css|--scene|--name|--size|--scope|--text|--fps|--density|--out)
      [ "$#" -ge 2 ] || { echo "render.sh: $1 needs a value" >&2; exit 2; }
      case "$1" in
        --css) css+=("$(cd -- "$(dirname -- "$2")" && pwd)/$(basename -- "$2")") ;;
        --scene) scene="$2" ;;
        --name) name="$2" ;;
        --size) size="$2" ;;
        --scope) scope="$2" ;;
        --text) text="$2" ;;
        --fps) fps="$2" ;;
        --density) density="$2" ;;
        --out) out="$2" ;;
      esac
      shift 2 ;;
    --mp4) format="mp4"; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "render.sh: unknown option $1" >&2; usage >&2; exit 2 ;;
    *) svgs+=("$(cd -- "$(dirname -- "$1")" && pwd)/$(basename -- "$1")"); shift ;;
  esac
done
[ "${#css[@]}" -gt 0 ] || { echo "render.sh: --css is required" >&2; usage >&2; exit 2; }
if [ -z "${name}" ]; then
  if [ "${#svgs[@]}" -gt 1 ]; then name="Morph"; else name="Reveal"; fi
fi
if [ "${scene}" = "${MOTION_SCRIPTS}/scenes.py" ] && [ "${#svgs[@]}" -eq 0 ]; then
  echo "render.sh: the built-in scenes need a figure" >&2; exit 2
fi
[ -f "${scene}" ] || { echo "render.sh: no such scene file: ${scene}" >&2; exit 2; }
motion_preflight

mkdir -p "${out}"
out="$(cd -- "${out}" && pwd)"
case "${scene}" in /*) ;; *) scene="$(cd -- "$(dirname -- "${scene}")" && pwd)/$(basename -- "${scene}")" ;; esac
fmt=(--format mp4)
[ "${format}" = "webm" ] && fmt=(--format webm --transparent)
media="${out}/.media"
rm -rf "${media:?}/videos"
join() { local IFS=":"; echo "$*"; }

MOTION_CSS="$(join "${css[@]}")" MOTION_SVG="$(join ${svgs[@]+"${svgs[@]}"})" \
MOTION_SIZE="${size}" MOTION_SCOPE="${scope}" MOTION_TEXT="${text}" MOTION_DENSITY="${density}" \
  motion_manim render --disable_caching --frame_rate "${fps}" --media_dir "${media}" "${fmt[@]}" \
    --progress_bar none -v WARNING "${scene}" "${name}"

video="$(find "${media}/videos" -name "${name}.${format}" -print 2>/dev/null | head -1)"
[ -n "${video}" ] || { echo "render.sh: Manim wrote no ${name}.${format} under ${media}" >&2; exit 1; }
cp "${video}" "${out}/${name}.${format}"
motion_python "${MOTION_SCRIPTS}/frames.py" last "${out}/${name}.${format}" "${out}/${name}.png" >/dev/null
echo "${out}/${name}.${format}"
echo "${out}/${name}.png"
