#!/usr/bin/env bash
# Decide which backend the work skills use and check that it can be used.
# Usage: backend.sh [--template <name>]
# Prints one word on stdout, herdr or tmux, and exits 0. When neither backend is usable it
# prints nothing on stdout and exits 1. A line on stderr says why Herdr was not chosen, so the
# caller can tell the user in one line.
#   herdr  $HC_TERMINAL_ID is set (this session is a Herdr terminal), `hc --version` is inside
#          the tested range, and the named template exists (when --template is given)
#   tmux   $TMUX_PANE is set and Herdr was not chosen: the original tmux path
# Env:
#   WORK_BACKEND   herdr or tmux forces that backend and skips the preflight (for tests)
#   HC_TESTED      the tested hc version (default: 0.1.22); the range is that version up to the
#                  last patch of its minor line
set -euo pipefail

tested=${HC_TESTED:-0.1.22}
template=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --template) [[ $# -ge 2 ]] || { echo "usage: $0 [--template <name>]" >&2; exit 2; }; template=$2; shift 2 ;;
    *) echo "usage: $0 [--template <name>]" >&2; exit 2 ;;
  esac
done

case ${WORK_BACKEND:-} in
  herdr | tmux) echo "$WORK_BACKEND"; exit 0 ;;
  "") ;;
  *) echo "WORK_BACKEND must be herdr or tmux" >&2; exit 2 ;;
esac

herdr_problem() { # prints why Herdr cannot be used, or nothing
  command -v hc >/dev/null 2>&1 || { echo "hc is not installed"; return; }
  local out ver
  out=$(hc --version 2>/dev/null) || { echo "hc --version failed"; return; }
  ver=$(grep -oE '[0-9]+\.[0-9]+\.[0-9]+' <<<"$out" | head -n 1 || true)
  [[ -n $ver ]] || { echo "hc --version printed no version"; return; }
  local IFS=.
  # shellcheck disable=SC2206
  local v=($ver) t=($tested)
  if [[ ${v[0]} -ne ${t[0]} || ${v[1]} -ne ${t[1]} || ${v[2]} -lt ${t[2]} ]]; then
    echo "hc $ver is outside the tested range ${t[0]}.${t[1]}.${t[2]} to ${t[0]}.${t[1]}.x"
    return
  fi
  unset IFS
  if [[ -n $template ]]; then
    hc templates 2>/dev/null | grep -qE "\"name\":\"$template\"" || { echo "hc has no template named $template"; return; }
  fi
}

reason=""
if [[ -n ${HC_TERMINAL_ID:-} ]]; then
  reason=$(herdr_problem)
  if [[ -z $reason ]]; then echo herdr; exit 0; fi
  reason="Herdr is not usable: $reason"
fi

if [[ -n ${TMUX_PANE:-} ]]; then
  [[ -z $reason ]] || echo "$reason; using tmux" >&2
  echo tmux
  exit 0
fi
echo "${reason:-neither \$HC_TERMINAL_ID nor \$TMUX_PANE is set: not inside Herdr or tmux}" >&2
exit 1
