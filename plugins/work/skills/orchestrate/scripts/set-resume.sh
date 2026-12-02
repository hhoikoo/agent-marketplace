#!/usr/bin/env bash
# Store the command that resumes this agent's session in the label work.resume of its Herdr
# terminal. After a crash Herdr gives the terminal a shell and never reruns the program; the shell
# offers this command. Claude Code writes it from a SessionStart hook; Codex and agy run this
# script as the first step of their task. Outside Herdr ($HC_TERMINAL_ID unset) it does nothing.
# Usage: set-resume.sh [--kind claude|codex|agy] [session-id]
#   The command is the template's command (label work.template) plus the session id:
#     claude   <command> --resume <id>
#     codex    <command> resume <id>
#     agy      <command without its trailing -i> --resume <id>
#   The kind is found in the command: the first word that is claude, codex or agy (so `env X=1
#   codex ...` and `nice agy ...` work). For a launcher script that wraps the agent, the script's
#   text is searched for the first of those names. --kind (or $SET_RESUME_KIND) overrides both. A
#   wrapper is stored as `<wrapper> --resume <id>`, so it must pass its arguments on.
#   Without an id it is looked up for the current folder: the newest Codex rollout whose cwd is
#   this folder (~/.codex/sessions, or $CODEX_HOME), or agy's cache/last_conversations.json entry
#   for this folder (~/.gemini/antigravity-cli, or $AGY_HOME). Claude needs the id passed in.
# Prints the stored command.
set -euo pipefail
[[ -n ${HC_TERMINAL_ID:-} ]] || exit 0
kind=${SET_RESUME_KIND:-}
if [[ ${1:-} == --kind ]]; then kind=${2:?--kind needs claude, codex or agy}; shift 2; fi
id=${1:-}
tpl=$(hc get "$HC_TERMINAL_ID" --json | jq -r '.labels["work.template"] // empty')
cmd=""
[[ -z $tpl ]] || cmd=$(hc templates --json | jq -r --arg n "$tpl" '[.templates[] | select(.name == $n) | .command] | first // empty')
[[ -n $cmd ]] || { echo "no template command for this terminal (label work.template='$tpl')" >&2; exit 1; }
if [[ -z $kind ]]; then
  for w in $cmd; do # first word naming a known agent
    case ${w##*/} in claude | codex | agy) kind=${w##*/}; break ;; esac
  done
fi
if [[ -z $kind ]]; then # a wrapper script: look for the agent it starts
  for w in $cmd; do
    [[ $w == *=* || $w == -* ]] && continue
    f=$(command -v -- "$w" 2>/dev/null || true)
    if [[ -f $f && -r $f && $(head -c 2 "$f") == '#!' ]]; then # only scripts, never binaries
      kind=$(grep -oEw 'claude|codex|agy' "$f" 2>/dev/null | head -n 1 || true)
      [[ -z $kind ]] || break
    fi
  done
fi
[[ $kind == claude || $kind == codex || $kind == agy ]] ||
  { echo "cannot tell which agent the template command '$cmd' starts; pass --kind claude, codex or agy" >&2; exit 1; }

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
esac
hc label "$HC_TERMINAL_ID" "work.resume=$resume" >/dev/null
echo "$resume"
