#!/usr/bin/env bash
# shellcheck disable=SC2016
# Test double for Codex: shows its startup dialogs one by one (folder trust when TRUST=1, hooks review, update prompt, model notice) and waits for the key that skips each, with a null status until all are answered; MODE=never prints nothing and never reports; MODE=unknown shows a prompt spawn must not answer. A wrong key is recorded in $WRONGKEY_FILE.
stty raw -echo
key() { local c r=""; IFS= read -rsn1 c; if [[ $c == $'\033' ]]; then IFS= read -rsn2 -t 1 r || true; [[ -z $r ]] && { echo esc; return; }; [[ $r == '[B' ]] && { echo down; return; }; echo other; elif [[ -z $c || $c == $'\r' ]]; then echo enter; else echo other; fi; }
if [[ ${MODE:-} == never ]]; then sleep 300; exit; fi
if [[ ${MODE:-} == unknown ]]; then printf '\r\n  Something else needs a decision\r\n› 1. Yes\r\n  2. No\r\n'; sleep 300; exit; fi
if [[ ${TRUST:-} == 1 ]]; then
  printf '\r\n  Folder access\r\n  /scratch\r\n  Trust this folder? Codex can read, edit, and run files here. Your trust decision will be saved.\r\n› 1. Trust and continue\r\n  2. Back to Agent Command Center\r\n\r\n  enter continue · esc back\r\n'
  k=$(key); [[ $k == enter ]] || { echo "WRONG KEY $k" >"${WRONGKEY_FILE:-/dev/null}"; sleep 300; }
  printf '\033[2J\033[H'
fi
printf '\r\n  Hooks need review\r\n  12 hooks are new or changed.\r\n\r\n› 1. Review hooks\r\n  2. Trust all and continue\r\n  3. Continue without trusting (hooks won'"'"'t run)\r\n\r\n  enter confirm · esc skip\r\n'
until [[ $(key) == esc ]]; do :; done
printf '\033[2J\033[H\r\n  Update available · 0.167.0 → 0.172.0\r\n› 1. Update now (runs `sh -c curl`)\r\n  2. Skip\r\n  3. Skip until next version\r\n\r\n  enter continue · esc skip\r\n'
until [[ $(key) == esc ]]; do :; done
printf '\033[2J\033[H\r\n  GPT-5.6 Terra retires on December 23, 2026.\r\n\r\n› 1. Try new model\r\n  2. Use existing model\r\n\r\n  enter/esc confirm · ⌃c quit\r\n'
k=$(key); [[ $k == down ]] || { echo "WRONG KEY $k" >"${WRONGKEY_FILE:-/dev/null}"; sleep 300; }
printf '\033[2J\033[H\r\n  GPT-5.6 Terra retires on December 23, 2026.\r\n\r\n  1. Try new model\r\n› 2. Use existing model\r\n'
k=$(key); [[ $k == enter ]] || { echo "WRONG KEY $k" >"${WRONGKEY_FILE:-/dev/null}"; sleep 300; }
printf '\033[2J\033[H\r\n  OpenAI Codex (fake)\r\n'
printf '\033]7501;state=idle\007'
printf '› task: %s\r\n' "${!#}"
printf '\033]7501;state=done\007'
sleep 300
