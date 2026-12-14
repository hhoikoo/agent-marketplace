#!/usr/bin/env bash
# Relay hc's blocked, error and exit notes for adopted children to their current parent.
# Usage: relay-notes.sh        (spawn-herdr.sh starts it as a background terminal after a --replace that adopted children)
# hc types its notes into the parent it recorded at start, and cannot change it later. After a handover that terminal is gone,
# so the notes for an adopted child (one whose hc parent differs from its work.parent label) would be lost. This script polls
# the live children, and for each one whose work.parent names a live terminal other than its hc parent it types the same kind of
# note into that terminal with hc send: "<hc>tN name is blocked (relayed). See: hc read tN</hc>". A turn that ends normally is
# not relayed (workers report with work-msg). Once an exit note is delivered, the child gets the label work.relayed=exit, so a later
# relay (started by another replace) does not send it again. The script ends after RELAY_IDLE seconds with no adopted child live.
# Before it ends it takes the start lock of ensure-relay.sh (RELAY_LOCK) and looks once more, so a replace that adopts a child during its last
# poll either sees it as still live (and the relay stays for the new child) or sees it as gone (its work.role is relay-ended) and starts a new one.
# Env: RELAY_POLL seconds between polls (default 2), RELAY_IDLE seconds to keep running after the last adopted child is gone (default 30),
# RELAY_LOCK the lock directory ensure-relay.sh uses (set by it; without it the relay ends without the last look), RELAY_LOCK_WAIT tenths of a
# second to wait for that lock before looking without it (default 50).
set -uo pipefail
poll=${RELAY_POLL:-2} idle=${RELAY_IDLE:-30}
seen=" " # keys already relayed (bash 3.2 on macOS has no associative arrays)
waited=0
adopted_live() { # an adopted child is live: same test as ensure-relay.sh
  hc ls --json 2>/dev/null | jq -r '.terminals[].address' | while read -r t; do hc get "$t" --json 2>/dev/null; done |
    jq -se 'any(.[]; .state == "live" and ((.labels["work.role"] // "") | . != "queue" and (startswith("relay") | not)) and (.labels["work.parent"] // "") != "" and (.parent // "") != "" and .labels["work.parent"] != .parent)' >/dev/null 2>&1
}
end_idle() { # take the start lock, look once more, and end unless an adopted child turned up
  [[ -n ${RELAY_LOCK:-} ]] || exit 0
  for _ in $(seq 1 "${RELAY_LOCK_WAIT:-50}"); do mkdir "$RELAY_LOCK" 2>/dev/null && break; sleep 0.1; done
  if adopted_live; then
    rmdir "$RELAY_LOCK" 2>/dev/null
    waited=0
    return
  fi
  [[ -z ${HC_TERMINAL_ID:-} ]] || hc label "$HC_TERMINAL_ID" work.role=relay-ended >/dev/null 2>&1 # a start that waited on the lock no longer counts this relay
  rmdir "$RELAY_LOCK" 2>/dev/null
  exit 0
}
while :; do
  found=0
  for t in $(hc ls --all --json 2>/dev/null | jq -r '.terminals[].address'); do
    tj=$(hc get "$t" --json 2>/dev/null) || continue
    read -r state hp wp role st reason code name relayed < <(jq -r '[.state, (.parent // "-"), (.labels["work.parent"] // "-"), (.labels["work.role"] // "-"), (.status.state // "-"), (.reason // "-"), (.exit_code // "-"), (.name // "-"), (.labels["work.relayed"] | if . == null or . == "" then "-" else . end)] | @tsv' <<<"$tj")
    [[ $role != queue && $role != relay* && $wp != - && $hp != - && $wp != "$hp" ]] || continue
    [[ $state == live ]] && found=1
    case $state:$st in
      live:blocked) kind="is blocked" key="$t:blocked:$wp" ;;
      live:error) kind="hit an error" key="$t:error:$wp" ;;
      finished:*) [[ $relayed != exit ]] || continue; kind="exited ($reason, code $code)" key="$t:exit:$wp" ;;
      live:*) ns=" "; for k in $seen; do [[ $k == "$t:"* ]] || ns+="$k "; done; seen=$ns; continue ;; # it moved on: a later block is news again (plain bash: macOS sed reads a label after ":")
      *) continue ;;
    esac
    [[ $seen != *" $key "* ]] || continue
    [[ $(hc get "$wp" --json 2>/dev/null | jq -r '.state // empty') == live ]] || continue
    [[ $(hc get "$hp" --json 2>/dev/null | jq -r '.state // empty') != live ]] || continue # a live hc parent still gets its own notes
    [[ $state != finished ]] || hc label "$t" work.relayed=exit >/dev/null 2>&1 # before the send, so a relay started meanwhile skips it
    if hc send "$wp" "<hc>$t $name $kind (relayed: its hc parent $hp is gone). See: hc read $t</hc>" >/dev/null 2>&1; then
      seen+="$key "
    elif [[ $state == finished ]]; then
      hc label "$t" work.relayed= >/dev/null 2>&1 # not delivered: let the next poll try again
    fi
  done
  if [[ $found -eq 0 ]]; then
    waited=$((waited + poll))
    [[ $waited -lt $idle ]] || end_idle
  else
    waited=0
  fi
  sleep "$poll"
done
