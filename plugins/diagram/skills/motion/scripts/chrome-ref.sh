#!/usr/bin/env bash
# chrome-ref.sh: render a figure as the page shows it, for comparison with a Manim frame.
#   chrome-ref.sh --css theme.css [--css more.css] [--size WxH] [--scope section] [--density 2] [--step K] <in.svg> <out.png>
# The figure is inlined in an element matching the scope, inside a page that
# loads the theme CSS, fitted and centred the way Manim fits it into the frame
# (full width, or full height for a tall figure). --step K hides data-at parts
# above K, to compare with the frame at that step. Needs Chrome (CHROME, the
# macOS app, or google-chrome or chromium on PATH) and python3.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

css=() size="1280x720" scope="section" density=2 step="" pos=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --css|--size|--scope|--density|--step)
      [ "$#" -ge 2 ] || { echo "chrome-ref.sh: $1 needs a value" >&2; exit 2; }
      case "$1" in
        --css) css+=("$2") ;; --size) size="$2" ;; --scope) scope="$2" ;;
        --density) density="$2" ;; --step) step="$2" ;;
      esac
      shift 2 ;;
    -h|--help) sed -n '2,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "chrome-ref.sh: unknown option $1" >&2; exit 2 ;;
    *) pos+=("$1"); shift ;;
  esac
done
[ "${#css[@]}" -gt 0 ] && [ "${#pos[@]}" -eq 2 ] || { echo "usage: chrome-ref.sh --css theme.css [...] <in.svg> <out.png>" >&2; exit 2; }

chrome="${CHROME:-}"
if [ -z "${chrome}" ]; then
  mac="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  if [ -x "${mac}" ]; then chrome="${mac}"; else
    for c in google-chrome google-chrome-stable chromium chromium-browser; do
      command -v "${c}" >/dev/null 2>&1 && chrome="$(command -v "${c}")" && break
    done
  fi
fi
[ -n "${chrome}" ] || { echo "chrome-ref.sh: no Chrome found; set CHROME" >&2; exit 2; }

tmp="$(mktemp -d "${TMPDIR:-/tmp}/chrome-ref.XXXXXXXX")"
trap 'rm -rf "${tmp:?}"' EXIT
page="${tmp}/page.html"
dims="$(python3 "${here}/chrome_page.py" "${pos[0]}" "${page}" "${size}" "${scope}" "${step}" "${css[@]}")"
w="${dims% *}"; h="${dims#* }"
out_dir="$(dirname -- "${pos[1]}")"; mkdir -p "${out_dir}"
out="$(cd -- "${out_dir}" && pwd)/$(basename -- "${pos[1]}")"
rm -f "${out}"
"${chrome}" --headless --disable-gpu --hide-scrollbars --allow-file-access-from-files \
  --force-device-scale-factor="${density}" --virtual-time-budget=5000 \
  --screenshot="${out}" --window-size="${w},${h}" "file://${page}" >/dev/null 2>&1 || true
[ -s "${out}" ] || { echo "chrome-ref.sh: Chrome produced no image" >&2; exit 1; }
echo "${out}"
