#!/usr/bin/env bash
# shellcheck disable=SC2016
# Test double for Claude Code on a fresh host (with FAKE_LATE=1 it takes the task first and shows only the auto-mode offer, after the task, as a real session does when it has one): shows the autocompact notice, then the offer to make auto mode the default, each with a blocked status and each waiting for the right key (Esc, then Down and Enter on "No, keep bypass permissions"), then goes idle and shows the task. A wrong key is recorded in $WRONGKEY_FILE.
stty raw -echo
key() { local c r=""; IFS= read -rsn1 c; if [[ $c == $'\033' ]]; then IFS= read -rsn2 -t 1 r || true; [[ -z $r ]] && { echo esc; return; }; [[ $r == '[B' ]] && { echo down; return; }; echo other; elif [[ -z $c || $c == $'\r' ]]; then echo enter; else echo other; fi; }
wrong() { echo "WRONG KEY $1" >"${WRONGKEY_FILE:-/dev/null}"; sleep 300; exit; }
if [[ ${FAKE_LATE:-} == 1 ]]; then
  printf '\033]7501;state=idle\007'
  printf '\033]7501;state=working\007'
  printf '❯ task: %s\r\n' "${!#}"
  sleep 3
  printf '\033]7501;state=blocked\007'
  printf '\033[2J\033[H\r\n  Make auto mode your default permission mode?\r\n\r\n  ❯ Yes, set auto mode as my default permission mode\r\n    No, keep bypass permissions\r\n'
  k=$(key); [[ $k == down ]] || wrong "$k"
  printf '\033[2J\033[H\r\n  Make auto mode your default permission mode?\r\n\r\n    Yes, set auto mode as my default permission mode\r\n  ❯ No, keep bypass permissions\r\n'
  k=$(key); [[ $k == enter ]] || wrong "$k"
  printf '\033[2J\033[H\r\n❯ answered, task: %s\r\n' "${!#}"
  printf '\033]7501;state=done\007'
  sleep 300
  exit
fi
printf '\033]7501;state=blocked\007'
printf '\r\n  Autocompact now defaults to 400k tokens\r\n\r\n  Auto will now compact near 400k tokens instead of 1M.\r\n\r\n  ❯ Apply (all models)\r\n    Apply (Sonnet 5.5 only)\r\n    Keep 1M\r\n\r\n  Enter to confirm · Esc to close\r\n'
k=$(key); [[ $k == esc ]] || wrong "$k"
printf '\033[2J\033[H\r\n  Make auto mode your default permission mode?\r\n\r\n  ❯ Yes, set auto mode as my default permission mode\r\n    No, keep bypass permissions\r\n'
k=$(key); [[ $k == down ]] || wrong "$k"
printf '\033[2J\033[H\r\n  Make auto mode your default permission mode?\r\n\r\n    Yes, set auto mode as my default permission mode\r\n  ❯ No, keep bypass permissions\r\n'
k=$(key); [[ $k == enter ]] || wrong "$k"
printf '\033[2J\033[H\r\n'
printf '\033]7501;state=idle\007'
printf '❯ task: %s\r\n' "${!#}"
printf '\033]7501;state=done\007'
sleep 300
