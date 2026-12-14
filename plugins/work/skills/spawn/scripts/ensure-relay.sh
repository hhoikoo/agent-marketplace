#!/usr/bin/env bash
# Start the note relay (relay-notes.sh) when an adopted child is live and no relay is.
# Usage: ensure-relay.sh        (spawn-herdr.sh runs it after a --replace that adopted children; the SessionStart hook and work-msg run it in the background, so a relay comes back after an hc core restart)
# An adopted child is a live terminal whose work.parent label names a different terminal than its hc parent. A live relay is a live terminal
# labelled work.role=relay whose argv runs relay-notes.sh. A lock directory makes the check and the start one step, so callers at the same
# moment start one relay; if the lock is not free after about 5 seconds the start goes ahead without it. The relay takes the same lock
# before it exits idle, so a start that waits on it sees the relay as gone, and a relay that sees a new adopted child stays.
# Without --keep a relay that loses its program (core restart, SIGTERM) finishes instead of coming back as a shell that still carries the label, and --rm clears it.
# Output: "started <address>" when it started a relay, else nothing. Exit 0, also when nothing was needed; 1 when hc could not start the relay.
set -uo pipefail
command -v hc >/dev/null 2>&1 && command -v jq >/dev/null 2>&1 || exit 0
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
lock=${TMPDIR:-/tmp}/work-relay-start.$(id -u).${HC_SESSION:-default}

records() { hc ls --json 2>/dev/null | jq -r '.terminals[].address' | while read -r t; do hc get "$t" --json 2>/dev/null; done; }
recs=$(records)
jq -se 'any(.[]; .state == "live" and ((.labels["work.role"] // "") | . != "queue" and (startswith("relay") | not)) and (.labels["work.parent"] // "") != "" and (.parent // "") != "" and .labels["work.parent"] != .parent)' <<<"$recs" >/dev/null 2>&1 || exit 0

for _ in $(seq 1 50); do mkdir "$lock" 2>/dev/null && break; sleep 0.1; done
trap 'rmdir "$lock" 2>/dev/null' EXIT
recs=$(records) # again under the lock: an exiting relay drops its label only while it holds the lock
if jq -se 'any(.[]; .state == "live" and .labels["work.role"] == "relay" and ((.argv // []) | any(endswith("/relay-notes.sh"))))' <<<"$recs" >/dev/null 2>&1; then
  exit 0
fi
out=$(hc run --bg --rm --no-parent --no-notify --outlive-parent --name work-relay --label work.role=relay -- env "RELAY_LOCK=$lock" "$here/relay-notes.sh" 2>&1) || {
  echo "warning: could not start the note relay; blocked and exit notes for adopted children will not arrive: $out" >&2
  exit 1
}
echo "started $(jq -r '.address // empty' <<<"$out" 2>/dev/null)"
