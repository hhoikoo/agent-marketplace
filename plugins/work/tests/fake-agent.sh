#!/usr/bin/env bash
# Test double for an agent: reports its status over OSC 7501 like Claude Code does, shows the
# prompt it was given (the last argument) the way Claude Code shows a submitted prompt, prints the
# env the spawn scripts pass, and echoes every line sent to it.
task=${!#}
osc() { printf '\033]7501;state=%s\007' "$1"; }
osc idle
printf '❯ %s\n' "$task"
printf 'ORCH_ROLE=%s HANDOVER_PERCENT=%s SPAWN_NAME=%s\n' "${ORCH_ROLE:-}" "${HANDOVER_PERCENT:-}" "${SPAWN_NAME:-}"
osc working
sleep 0.3
osc 'done'
while IFS= read -r line; do
  osc working
  printf 'got: %s\n' "$line"
  osc 'done'
done
