#!/usr/bin/env bash
# Herdr replacement for rename-self.sh: name this session with labels and rename its tab.
# Usage: label-self.sh <name> [key=value ...]
#   Sets work.name=<name> on this terminal ($HC_TERMINAL_ID), plus any extra key=value labels
#   (for example work.role=master work.project=<project>), then renames the tab to <name> when
#   the Herdr app is running. Without the app only the labels are set.
# Terminal names are fixed at launch, so labels carry the name. Read labels with `hc get`,
# since `hc ls` does not print them.
set -euo pipefail
[[ $# -ge 1 && -n $1 ]] || { echo "usage: $0 <name> [key=value ...]" >&2; exit 2; }
term=${HC_TERMINAL_ID:?not inside a Herdr terminal}
name=$1
shift
hc label "$term" "work.name=$name" "$@" >/dev/null
if command -v herdr-app >/dev/null 2>&1 && herdr-app status >/dev/null 2>&1; then
  tab=$(hc get "$term" --json | jq -r '.labels["herdr.tab"] // empty')
  if [[ -n $tab ]]; then
    herdr-app 'do' tab.rename "$(jq -nc --arg n "$name" --arg t "$tab" '{id:$t,name:$n}')" >/dev/null ||
      echo "tab rename failed; labels are set" >&2
  fi
fi
echo "labelled $term: work.name=$name"
