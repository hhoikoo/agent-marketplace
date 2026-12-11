#!/usr/bin/env bash
# render.sh THEME_CSS... : render this scene into ./out. Pass every theme file the page loads, base first.
# AGENT_MARKETPLACE is the agent-marketplace checkout, or leave it unset inside the plugin.
set -euo pipefail
H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
P=${AGENT_MARKETPLACE:+$AGENT_MARKETPLACE/plugins/diagram/skills/motion/scripts}
P=${P:-$H/../../scripts}
args=()
for css in "$@"; do args+=(--css "$css"); done
[ "${#args[@]}" -gt 0 ] || { echo "usage: render.sh THEME_CSS..." >&2; exit 2; }
PYTHONPATH=$H "$P/render.sh" "${args[@]}" --size 1120x592 --scene "$H/lintrans.py" --name LinTrans --out "$H/out"
