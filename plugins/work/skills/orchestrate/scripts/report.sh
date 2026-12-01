#!/usr/bin/env bash
# Report from a worker to its master over the Herdr agent bus.
# Usage: report.sh [--file <path>] <message>
# Resolves the master by labels at the moment of sending (work.role=master, same work.project as
# this terminal), so a successor master after a handover receives it. A working master gets the
# message at once. A master that is blocked refuses it (exit 9), and during a handover no terminal
# holds the label for a moment, so the send is retried with a growing pause. When every try fails,
# the message is written to a report file, its path is sent once more, and this terminal is
# labelled work.state=reported so the master finds it when it unblocks. Never uses --force.
# Env:
#   REPORT_TRIES      sends before falling back (default: 6)
#   REPORT_PAUSE      first pause in seconds, doubled each try (default: 2)
#   REPORT_DIR        where the fallback file goes (default: ${TMPDIR:-/tmp})
# Exit: 0 delivered by message or path, 1 nothing delivered (file written, label set).
set -euo pipefail

file=""
if [[ ${1:-} == --file ]]; then file=${2:?--file needs a path}; shift 2; fi
[[ $# -eq 1 && -n $1 ]] || { echo "usage: $0 [--file <path>] <message>" >&2; exit 2; }
msg=$1
term=${HC_TERMINAL_ID:?not inside a Herdr terminal}
project=$(hc get "$term" --json | jq -r '.labels["work.project"] // empty')
tries=${REPORT_TRIES:-6} pause=${REPORT_PAUSE:-2}

find_master() {
  local q=(--label work.role=master)
  [[ -n $project ]] && q+=(--label "work.project=$project")
  hc ls --json "${q[@]}" | jq -r '.terminals[0].address // empty'
}
send() { # prints the exit code of the last attempt in $rc; empty target is rc 3
  local m
  m=$(find_master)
  if [[ -z $m ]]; then rc=3; return; fi
  set +e
  hc send "$m" "$1" >/dev/null 2>&1
  rc=$?
  set -e
}

# A path to a file the master can read replaces a long message; short ones go as they are.
if [[ -n $file ]]; then msg="$msg (details: $file)"; fi

rc=1
for ((i = 1; i <= tries; i++)); do
  send "$msg"
  [[ $rc -eq 0 ]] && { echo "delivered on try $i"; exit 0; }
  [[ $i -lt $tries ]] && sleep $((pause * (1 << (i - 1))))
done

out=${file:-${REPORT_DIR:-${TMPDIR:-/tmp}}/report-$term-$(date +%s).md}
[[ -n $file ]] || printf '%s\n' "$msg" >"$out"
hc label "$term" work.state=reported >/dev/null
send "Report file for $term: $out (the send of the message itself was refused or found no master, last exit $rc)"
[[ $rc -eq 0 ]] && { echo "master unreachable by message; delivered the path $out"; exit 0; }
echo "no delivery (last exit $rc); report in $out, work.state=reported set" >&2
exit 1
