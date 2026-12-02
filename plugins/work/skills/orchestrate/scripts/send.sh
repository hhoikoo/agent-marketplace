#!/usr/bin/env bash
# Send one message to a Herdr terminal: hc send <target> -- <message>.
# Usage: send.sh <target> <message>
# The message goes after --, so text that starts with dashes arrives as text. The wrapper takes exactly a target and a message, never passes --force, and refuses any attempt to give it.
# Exit: the exit code of hc send, 2 for a usage error or an attempt to force.
set -euo pipefail

[[ $# -eq 2 && -n $1 && -n $2 ]] || { echo "usage: $0 <target> <message> (no options; --force is refused)" >&2; exit 2; }
for a in "$@"; do
  [[ $a == --force || $a == -f ]] && { echo "send.sh: --force is not allowed" >&2; exit 2; }
done
[[ $1 != -* ]] || { echo "send.sh: the target must be a terminal address or name, not an option" >&2; exit 2; }
exec hc send "$1" -- "$2"
