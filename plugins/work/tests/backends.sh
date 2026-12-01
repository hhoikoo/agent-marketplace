#!/usr/bin/env bash
# Scripted launch, replace and close for both backends of the work skills, with a fake agent.
# Needs a scratch Herdr core and a scratch tmux server; it never touches the default ones:
#   export HC_SESSION=<scratch name> XDG_CONFIG_HOME=<short scratch dir>/config XDG_STATE_HOME=... XDG_DATA_HOME=... XDG_CACHE_HOME=...
#   env -u TMUX -u TMUX_PANE hc server start      # also unset CLAUDE_* and HC_* first
#   plugins/work/tests/backends.sh [herdr|tmux]   # default: both; tmux uses `tmux -L work-backends-test`
# The Herdr socket path must stay under 104 bytes, so keep the scratch directory short.
# Exit 0 when every check passes.
set -uo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
scripts=$here/../skills
spawn=$scripts/spawn/scripts/spawn.sh
fake=$here/fake-agent.sh
which_backend=${1:-both}
fails=0 total=0

check() { # check <name> <command...>: passes when the command exits 0
  local n=$1
  shift
  total=$((total + 1))
  if "$@" >/dev/null 2>&1; then echo "ok   $n"; else echo "FAIL $n"; fails=$((fails + 1)); fi
}
eq() { [[ $1 == "$2" ]]; }
tmp=$(cd "$(mktemp -d "${TMPDIR:-/tmp}/work-backends.XXXXXX")" && pwd -P)
prompt=$tmp/prompt.md
echo "do the unit" >"$prompt"

herdr_tests() {
  : "${HC_SESSION:?set HC_SESSION to a scratch core}" "${XDG_CONFIG_HOME:?set XDG_CONFIG_HOME to the scratch dir}"
  unset HC_TERMINAL_ID
  local tdir=$XDG_CONFIG_HOME/herdr-core/templates
  mkdir -p "$tdir"
  printf -- '---\nname: work-test-fake\ndescription: test double\ncommand: %s\n---\n' "$fake" >"$tdir/work-test-fake.md"

  # Backend check and preflight fallback.
  check "backend: HC_TERMINAL_ID selects herdr" eq "$(HC_TERMINAL_ID=t0 TMUX_PANE='' "$scripts/spawn/scripts/backend.sh" --template work-test-fake 2>/dev/null)" herdr
  check "backend: TMUX_PANE alone selects tmux" eq "$(env -u HC_TERMINAL_ID TMUX_PANE=%0 "$scripts/spawn/scripts/backend.sh" 2>/dev/null)" tmux
  check "backend: untested hc version falls back to tmux" eq "$(HC_TERMINAL_ID=t0 TMUX_PANE=%0 HC_TESTED=9.9.9 "$scripts/spawn/scripts/backend.sh" 2>/dev/null)" tmux
  check "backend: missing template falls back to tmux" eq "$(HC_TERMINAL_ID=t0 TMUX_PANE=%0 "$scripts/spawn/scripts/backend.sh" --template no-such-template 2>/dev/null)" tmux
  check "backend: neither variable exits 1" bash -c "! env -u HC_TERMINAL_ID -u TMUX_PANE '$scripts/spawn/scripts/backend.sh' 2>/dev/null"

  # A master terminal to spawn from.
  local m
  m=$(hc run --bg --name wb-master --keep -- cat | jq -r .address)
  hc label "$m" work.role=master work.project=wbt work.name=wbt-master >/dev/null
  export HC_TERMINAL_ID=$m

  # Launch.
  local out w
  out=$("$spawn" --template work-test-fake --name wbt-worker --role worker --project wbt --unit u1 --env HANDOVER_PERCENT=40 "$prompt" 2>&1)
  w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
  check "launch: spawn printed a target" test -n "$w"
  check "launch: labels name, role, project, unit, template" eq "$(hc get "$w" --json | jq -r '[.labels["work.name"], .labels["work.role"], .labels["work.project"], .labels["work.unit"], .labels["work.template"]] | join(",")')" "wbt-worker,worker,wbt,u1,work-test-fake"
  check "launch: worker outlives its parent and is kept" eq "$(hc get "$w" --json | jq -r '[.keep, .die_with_parent] | join(",")')" "true,false"
  sleep 1
  hc read "$w" --lines 0 >"$tmp/screen.txt" 2>&1
  check "launch: env reaches the agent" grep -q 'ORCH_ROLE=worker HANDOVER_PERCENT=40' "$tmp/screen.txt"
  check "launch: kickoff names the prompt file" grep -qF "Read $prompt and follow it exactly" "$tmp/screen.txt"

  # Report: the worker finds the master by label and the master receives it.
  HC_TERMINAL_ID=$w "$scripts/orchestrate/scripts/report.sh" "unit u1 done" >/dev/null 2>&1
  hc read "$m" --lines 20 >"$tmp/master.txt" 2>&1
  check "report: master receives the worker's message" grep -q 'unit u1 done' "$tmp/master.txt"

  # Replace: the old master gives up its role, the successor starts, claims it, the old one is killed.
  out=$("$spawn" --replace --template work-test-fake --name wbt-master --role master --project wbt "$prompt" 2>&1)
  local s
  s=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
  check "replace: successor started and close command printed" bash -c "[[ -n '$s' ]] && grep -qx 'close: hc kill $m' <<<'$out'"
  check "replace: no terminal holds work.role=master before the claim" eq "$(hc ls --json --label work.role=master --label work.project=wbt | jq '.terminals | length')" 0
  hc label "$s" work.role=master >/dev/null
  hc kill "$m" >/dev/null 2>&1
  check "replace: only the successor holds the role after the old one is killed" eq "$(hc ls --json --label work.role=master --label work.project=wbt | jq -r '[.terminals[].address] | join(",")')" "$s"

  # Close.
  hc kill "$w" >/dev/null 2>&1
  check "close: worker is finished" eq "$(hc get "$w" --json | jq -r .state)" finished
  hc kill "$s" >/dev/null 2>&1
  for t in "$w" "$s" "$m"; do hc rm "$t" >/dev/null 2>&1; done
  unset HC_TERMINAL_ID
}

tmux_tests() {
  local sock=work-backends-test
  tmux -L $sock kill-server 2>/dev/null
  tmux -L $sock new-session -d -s main -x 200 -y 50 "cat"
  mkdir -p "$tmp/cfg/agent-marketplace/spawn"
  printf '{"launchers":[{"name":"fake","command":"%s"}]}\n' "$fake" >"$tmp/cfg/agent-marketplace/spawn/launchers.json"
  local env_tmux
  env_tmux=$(tmux -L $sock display -p '#{socket_path},#{pid},0')
  tx() { env -u HC_TERMINAL_ID TMUX="$env_tmux" TMUX_PANE=%0 SPAWN_LAUNCHERS_FILE="$tmp/cfg/agent-marketplace/spawn/launchers.json" "$@"; }

  local out
  out=$(tx "$spawn" --launcher fake --name wbt-w --window-name wbt-w --cwd "$tmp" "$prompt" 2>&1)
  check "tmux launch: spawn printed a target" grep -q '^target=main:' <<<"$out"
  check "tmux launch: window exists" bash -c "tmux -L $sock list-windows -F '#{window_name}' | grep -qx wbt-w"
  out=$(tx "$spawn" --replace --launcher fake --name wbt-r --cwd "$tmp" "$prompt" 2>&1)
  local close
  close=$(sed -n 's/^close: //p' <<<"$out")
  check "tmux replace: close command printed" test -n "$close"
  tx bash -c "$close"
  check "tmux close: replaced pane is gone" bash -c "! tmux -L $sock list-panes -a -F '#{pane_id}' | grep -qx %0"
  tx tmux kill-window -t main:wbt-w 2>/dev/null
  check "tmux close: window is gone" bash -c "! tmux -L $sock list-windows -a -F '#{window_name}' | grep -qx wbt-w"
  tmux -L $sock kill-server 2>/dev/null
}

case $which_backend in
  herdr) herdr_tests ;;
  tmux) tmux_tests ;;
  *) herdr_tests; tmux_tests ;;
esac
rm -rf "${tmp:?}"
echo "$((total - fails)) of $total checks passed"
[[ $fails -eq 0 ]]
