#!/usr/bin/env bash
# Send one message to every Herdr terminal that matches a label selector, for example all workers of one project.
# Usage: broadcast.sh <label>[,<label>...] <message>   e.g. broadcast.sh work.role=worker,work.project=demo 'new instruction'
# The selector is one or more key=value labels joined by commas; a terminal must carry all of them. Terminals are resolved with hc ls --label and checked with hc get at send time. The message goes after --, so text that starts with dashes arrives as text. The wrapper never passes --force, never sends to the calling terminal, and refuses an empty match.
# Prints one line per target: <address> delivered, <address> blocked, or <address> failed (rc). Exit: 0 when all were delivered; 1 when any send failed; 9 when none failed but some were refused as blocked; 2 for a usage error or an attempt to force; 3 for an empty match.
set -uo pipefail

[[ $# -eq 2 && -n $1 && -n $2 ]] || { echo "usage: $0 <label>[,<label>...] <message> (no options; --force is refused)" >&2; exit 2; }
for a in "$@"; do
  [[ $a == --force || $a == -f ]] && { echo "broadcast.sh: --force is not allowed" >&2; exit 2; }
done
[[ $1 != -* ]] || { echo "broadcast.sh: the selector must be key=value labels, not an option" >&2; exit 2; }
q=()
IFS=, read -ra parts <<<"$1"
for p in "${parts[@]}"; do
  [[ $p == ?*=* ]] || { echo "broadcast.sh: '$p' is not a key=value label" >&2; exit 2; }
  q+=(--label "$p")
done

self=""
[[ -n ${HC_TERMINAL_ID:-} ]] && self=$(hc get "$HC_TERMINAL_ID" --json 2>/dev/null | jq -r '.address // empty')
found=$(hc ls --json "${q[@]}") || { echo "broadcast.sh: hc ls failed" >&2; exit 1; }
targets=()
while IFS= read -r addr; do
  [[ -n $addr && $addr != "$self" ]] || continue
  hc get "$addr" --json >/dev/null 2>&1 || continue # gone since the listing
  targets+=("$addr")
done < <(jq -r '.terminals[].address' <<<"$found")
[[ ${#targets[@]} -gt 0 ]] || { echo "broadcast.sh: no terminal matches $1${self:+ (the calling terminal is excluded)}" >&2; exit 3; }

delivered=0 blocked=0 failed=0
for addr in "${targets[@]}"; do
  hc send "$addr" -- "$2" >/dev/null 2>&1
  rc=$?
  case $rc in
    0) echo "$addr delivered"; delivered=$((delivered + 1)) ;;
    9) echo "$addr blocked"; blocked=$((blocked + 1)) ;;
    *) echo "$addr failed ($rc)"; failed=$((failed + 1)) ;;
  esac
done
echo "broadcast: $delivered delivered, $blocked blocked, $failed failed of ${#targets[@]}"
[[ $failed -eq 0 ]] || exit 1
[[ $blocked -eq 0 ]] || exit 9
