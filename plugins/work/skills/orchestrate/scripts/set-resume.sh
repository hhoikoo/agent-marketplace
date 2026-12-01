#!/usr/bin/env bash
# Store the command that resumes this agent's session in the label work.resume of its Herdr
# terminal. After a crash Herdr gives the terminal a shell and never reruns the program; the shell
# offers this command. Claude Code writes it from a SessionStart hook; Codex and agy run this
# script as the first step of their task. Outside Herdr ($HC_TERMINAL_ID unset) it does nothing.
# Usage: set-resume.sh [session-id]
#   The command is the template's command (label work.template) plus the session id:
#     claude   <command> --resume <id>
#     codex    <command> resume <id>
#     agy      <command without its trailing -i> --resume <id>
#   Without an id it is looked up for the current folder: the newest Codex rollout whose cwd is
#   this folder (~/.codex/sessions, or $CODEX_HOME), or agy's cache/last_conversations.json entry
#   for this folder (~/.gemini/antigravity-cli, or $AGY_HOME). Claude needs the id passed in.
# Prints the stored command.
set -euo pipefail
[[ -n ${HC_TERMINAL_ID:-} ]] || exit 0
id=${1:-}
tpl=$(hc get "$HC_TERMINAL_ID" --json | jq -r '.labels["work.template"] // empty')
cmd=""
[[ -z $tpl ]] || cmd=$(hc templates --json | jq -r --arg n "$tpl" '[.templates[] | select(.name == $n) | .command] | first // empty')
[[ -n $cmd ]] || { echo "no template command for this terminal (label work.template='$tpl')" >&2; exit 1; }
kind=$(awk '{print $1}' <<<"$cmd")
kind=${kind##*/}

if [[ -z $id ]]; then
  here=$(pwd -P)
  case $kind in
    codex)
      while IFS= read -r f; do
        c=$(head -n 1 "$f" | jq -r '.payload.cwd // empty' 2>/dev/null || true)
        [[ $c == "$here" || $c == "$PWD" ]] && { id=$(head -n 1 "$f" | jq -r '.payload.id // empty'); break; }
      done < <(find "${CODEX_HOME:-$HOME/.codex}/sessions" -name 'rollout-*.jsonl' -type f -print0 2>/dev/null | xargs -0 ls -1t 2>/dev/null)
      ;;
    agy)
      f=${AGY_HOME:-$HOME/.gemini/antigravity-cli}/cache/last_conversations.json
      [[ -f $f ]] && id=$(jq -r --arg a "$here" --arg b "$PWD" '.[$a] // .[$b] // empty' "$f")
      ;;
  esac
fi
[[ -n $id ]] || { echo "no session id for $kind in $PWD; pass it as the argument" >&2; exit 1; }

case $kind in
  claude) resume="$cmd --resume $id" ;;
  codex) resume="$cmd resume $id" ;;
  agy) resume="${cmd% -i} --resume $id" ;;
  *) echo "unknown agent kind: $kind" >&2; exit 1 ;;
esac
hc label "$HC_TERMINAL_ID" "work.resume=$resume" >/dev/null
echo "$resume"
