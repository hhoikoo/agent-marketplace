#!/usr/bin/env bash
# List the workers of a project with their labels and live status, found by label, not by parent,
# so a successor master sees the same workers.
# Usage: workers.sh [project] [--reported]
#   project     value of work.project (default: this terminal's own label)
#   --reported  only workers labelled work.state=reported (look for these when a master unblocks)
# Prints one tab-separated line per worker: address, work.name, work.unit, work.state, status.
set -euo pipefail
project="" only_reported=0
for a in "$@"; do
  case $a in
    --reported) only_reported=1 ;;
    *) project=$a ;;
  esac
done
if [[ -z $project && -n ${HC_TERMINAL_ID:-} ]]; then
  project=$(hc get "$HC_TERMINAL_ID" --json | jq -r '.labels["work.project"] // empty')
fi
q=(--label work.role=worker)
[[ -n $project ]] && q+=(--label "work.project=$project")
[[ $only_reported -eq 1 ]] && q+=(--label work.state=reported)
for addr in $(hc ls --json "${q[@]}" | jq -r '.terminals[].address'); do
  hc get "$addr" --json | jq -r '[.address, (.labels["work.name"] // ""), (.labels["work.unit"] // ""), (.labels["work.state"] // ""), ((.status | if type == "object" then .state else . end) // "none")] | @tsv'
done
