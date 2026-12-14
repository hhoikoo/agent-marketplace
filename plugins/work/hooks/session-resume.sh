#!/usr/bin/env bash
# SessionStart hook: store the command that resumes this Claude session in the label work.resume
# of its Herdr terminal. After a crash Herdr gives the terminal a shell and never reruns the
# program; the shell offers this command. Outside Herdr ($HC_TERMINAL_ID unset) it does nothing.
# Sessions nested inside this terminal's agent (claude -p from a tool call, a subagent's own
# process) inherit $HC_TERMINAL_ID but must not overwrite the label: only the session whose
# process has no Claude process among its ancestors writes it.
# It also runs ensure-relay.sh in the background, so an adopted child's notes are relayed again after an hc core restart.
# Input: the hook JSON on stdin (session_id). Output: none. Always exits 0 so it never blocks a start.
set -uo pipefail
[[ -n ${HC_TERMINAL_ID:-} ]] || exit 0
command -v hc >/dev/null 2>&1 && command -v jq >/dev/null 2>&1 || exit 0

# The hook's parent is the Claude process that fired it; walk up from there. A Claude ancestor
# means this session was started by another one, so it is nested.
is_claude() { # is_claude <ps command line>: the program, or the script a runtime was given, is called claude
  local a b _
  read -r a b _ <<<"$1"
  [[ ${a##*/} == claude || ( ${a##*/} =~ ^(node|bun|bash|sh|zsh)$ && ${b##*/} == claude ) ]]
}
p=$(ps -o ppid= -p "$PPID" 2>/dev/null | tr -d ' ')
for _ in $(seq 1 30); do
  [[ -n $p && $p -gt 1 ]] || break
  is_claude "$(ps -o command= -p "$p" 2>/dev/null)" && exit 0
  p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
done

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
# A session that starts or resumes after an hc core restart may be an adopted child, or the parent of one, with no note relay running; start one in the background.
ensure=$(dirname "${BASH_SOURCE[0]}")/../skills/spawn/scripts/ensure-relay.sh
[[ ! -x $ensure ]] || (nohup "$ensure" </dev/null >/dev/null 2>&1 &)
exit 0
