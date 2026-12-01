#!/usr/bin/env bash
# SessionStart hook: store the command that resumes this Claude session in the label work.resume
# of its Herdr terminal. After a crash Herdr gives the terminal a shell and never reruns the
# program; the shell offers this command. Outside Herdr ($HC_TERMINAL_ID unset) it does nothing.
# Input: the hook JSON on stdin (session_id). Output: none. Always exits 0 so it never blocks a start.
set -uo pipefail
[[ -n ${HC_TERMINAL_ID:-} ]] || exit 0
command -v hc >/dev/null 2>&1 && command -v jq >/dev/null 2>&1 || exit 0

sid=$(jq -r '.session_id // empty' 2>/dev/null || true)
[[ -n $sid ]] || exit 0

# The template this terminal was started from fixes the command line (model, permission mode).
tpl=$(hc get "$HC_TERMINAL_ID" --json 2>/dev/null | jq -r '.labels["work.template"] // empty' 2>/dev/null || true)
cmd=""
if [[ -n $tpl ]]; then
  cmd=$(hc templates --json 2>/dev/null | jq -r --arg n "$tpl" '[.templates[] | select(.name == $n) | .command] | first // empty' 2>/dev/null || true)
fi
cmd=${cmd:-claude}
hc label "$HC_TERMINAL_ID" "work.resume=$cmd --resume $sid" >/dev/null 2>&1 || true
exit 0
