#!/usr/bin/env bash
# Herdr backend of spawn.sh: start an agent as a Herdr terminal and hand it a prompt file.
# Run it through spawn.sh, which picks the backend; the options are spawn.sh's.
# Usage: spawn-herdr.sh [options] <prompt-file>
#   --replace           the new session takes over this terminal ($HC_TERMINAL_ID, or --terminal);
#                       the caller ends the old one afterwards with the printed close command
#   --terminal <t>      terminal to replace (implies --replace; default $HC_TERMINAL_ID)
#   --template <t>      Herdr template to run (default: claude-sonnet for --model sonnet or haiku,
#                       else claude-opus; --launcher <t> is accepted as the same thing)
#   --name <n>          session name (default: $SPAWN_NAME); stored as label work.name
#                       (with --replace, name, role, project and unit default to the old terminal's labels)
#   --model <m>         only picks the default template: the template's command fixes the model
#                       (not inherited from $SPAWN_MODEL)
#   --cwd <dir>         start directory (default: $PWD)
#   --env K=V           extra env for the new session; repeatable
#   --role <r>          label work.role (default: $ORCH_ROLE); master or worker
#   --project <p>       label work.project (default: this terminal's label)
#   --unit <u>          label work.unit
#   --machine <m>       run on this Herdr machine; default: the machine this script runs on
#   --tab-name <n>      name for the new tab (default: the session name)
#   --away              put the new tab away (Herdr settled tab: its terminals keep running, it leaves the tab strip, Herdr brings it back when an agent in it needs the person); only when the Herdr app runs and the tab exists, never for a stalled start; the default for a child, so only needed to override --visible; with --replace the tab stays away when the replaced terminal's tab was away
#   --visible           keep the new child's tab in the tab strip instead of putting it away
#   --independent       start a session of its own: no parent, its tab stays visible
#   --window-name, --session   accepted and ignored (tmux options)
# For Claude the wait also answers two first-run dialogs: Esc for the autocompact notice (keeps the current setting) and "No, keep ..." for the offer to make auto mode the default (keeps the permission mode), so that a fresh host does not stall; both are recorded in Claude's own state file, which no settings key can pre-fill. The offer also appears when the first task ends, after this script has returned, so a detached watcher answers it then (SPAWN_WATCH).
# For Codex the wait also answers its startup dialogs: "Trust and continue" for the folder-trust dialog (also stopped by SPAWN_TRUST_ACCEPT=0), Esc for hooks review and the update prompt (hooks are never trusted, the update never chosen), "Use existing model" for the model notice.
# Parents: a new session is the child of the terminal that runs this script, unless --independent
# or --machine. Its parent is recorded both by hc (fixed at start) and in the label work.parent,
# which can change later, and it starts put away. With --replace the successor gets the replaced
# terminal's parent (its work.parent label, else hc's parent) when that one is live, and no parent
# otherwise; the replaced terminal's live children get work.parent set to the successor (adopted), and relay-notes.sh runs as a terminal named work-relay to type their blocked, error and exit notes into the successor, because hc only notes the parent it recorded at start.
# Every session starts with --keep and --outlive-parent, so a parent's handover never ends its
# children. Without --replace the terminal is also given a background tab in the spawning
# terminal's space when the Herdr app is running.
# Inherited by default: ORCH_ROLE and HANDOVER_PERCENT when set. A session on this machine also gets WORK_MSG, the absolute path of the plugin's work-msg command. The new session gets SPAWN_NAME,
# SPAWN_MODEL and SPAWN_TEMPLATE, so its own successor inherits them.
# Env:
#   SPAWN_SETTLE          seconds to wait for the session to get past start-up (default: 60); on a timeout the terminal still gets its tab, work.state=stalled, the screen is printed and the exit code is 1
#   SPAWN_WATCH           seconds the detached Claude watcher waits for the end of the first task (default: 86400)
#   SPAWN_TRUST_ACCEPT    0 stops at the folder-trust dialog instead of accepting it (default: 1)
# Prints: target=<address> terminal=<address> session=<name> template=<name>
#   with --replace, when children were adopted, adopted: <address>... (and a warning on stderr for
#   a child started without --outlive-parent, which still ends with the replaced terminal)
#   and with --replace a last line, close: hc kill <replaced terminal>, for the caller to run as
#   its very last step (the new session never touches the replaced terminal)
set -euo pipefail

usage() { sed -n '3,33p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
need() { [[ $1 -ge 2 ]] || usage; }
die() { echo "$*" >&2; exit 1; }

replace=0 old="" name="" model="" template=${SPAWN_TEMPLATE:-} cwd=""
role="" project="" unit="" machine="" tabname="" away=0 visible=0 independent=0
extra_env=()
while [[ $# -gt 0 ]]; do
  case $1 in
    --replace) replace=1; shift ;;
    --terminal) need $#; old=$2 replace=1; shift 2 ;;
    --template | --launcher) need $#; template=$2; shift 2 ;;
    --name) need $#; name=$2; shift 2 ;;
    --model) need $#; model=$2; shift 2 ;;
    --cwd) need $#; cwd=$2; shift 2 ;;
    --env) need $#; [[ $2 == *=* ]] || usage; extra_env+=("$2"); shift 2 ;;
    --role) need $#; role=$2; shift 2 ;;
    --project) need $#; project=$2; shift 2 ;;
    --unit) need $#; unit=$2; shift 2 ;;
    --machine) need $#; machine=$2; shift 2 ;;
    --tab-name) need $#; tabname=$2; shift 2 ;;
    --away) away=1 visible=0; shift ;;
    --visible) visible=1 away=0; shift ;;
    --independent) independent=1; shift ;;
    --window-name | --session | --pane) need $#; shift 2 ;;
    -h | --help) usage ;;
    -*) usage ;;
    *) break ;;
  esac
done
[[ $# -eq 1 ]] || usage
prompt_file=$1
[[ -f $prompt_file ]] || die "prompt file not found: $prompt_file"
prompt_file=$(cd "$(dirname "$prompt_file")" && pwd)/$(basename "$prompt_file")
command -v hc >/dev/null || die "hc is not installed"
command -v jq >/dev/null || die "jq is required to read hc's JSON"

cwd=${cwd:-$PWD}
[[ -d $cwd ]] || die "start dir not found: $cwd"

if [[ -z $template || $template == claude ]]; then
  case $model in sonnet | haiku) template=claude-sonnet ;; *) template=claude-opus ;; esac
fi
tpl_cmd=$(hc templates --json | jq -er --arg n "$template" '[.templates[] | select(.name == $n) | .command] | first // empty') ||
  die "hc has no template named $template (see: hc templates)"

if [[ $replace -eq 1 ]]; then
  old=${old:-${HC_TERMINAL_ID:-}}
  [[ -n $old ]] || die "--replace needs a terminal: run inside Herdr or pass --terminal"
  old_json=$(hc get "$old" --json) || die "terminal not found: $old"
  old=$(jq -r '.address' <<<"$old_json")
else
  old_json=$(hc get --json 2>/dev/null || echo '{}')
fi
label_of() { jq -r --arg k "$1" '.labels[$k] // empty' <<<"$old_json"; }
project=${project:-$(label_of work.project)}
if [[ $replace -eq 1 ]]; then # the successor keeps the old terminal's identity unless a flag says otherwise
  name=${name:-$(label_of work.name)} unit=${unit:-$(label_of work.unit)} role=${role:-$(label_of work.role)}
fi
name=${name:-${SPAWN_NAME:-}} role=${role:-${ORCH_ROLE:-}}

# The parent: see the header. Only a live terminal can be a parent.
parent=""
if [[ $replace -eq 1 ]]; then
  parent=$(label_of work.parent)
  [[ -n $parent ]] || parent=$(jq -r '.parent // empty' <<<"$old_json")
elif [[ $independent -eq 0 && -z $machine ]]; then
  parent=${HC_TERMINAL_ID:-}
fi
if [[ -n $parent ]]; then
  parent_json=$(hc get "$parent" --json 2>/dev/null || echo '{}')
  if [[ $(jq -r '.state // empty' <<<"$parent_json") == live ]]; then parent=$(jq -r '.address' <<<"$parent_json"); else parent=""; fi
fi
# A child starts put away unless --visible; a successor stays in the replaced terminal's tab.
# A spawn from a terminal is a child; one started from outside Herdr's terminals has no parent and stays visible.
if [[ $replace -eq 0 && $independent -eq 0 && $visible -eq 0 && -n ${HC_TERMINAL_ID:-} ]]; then away=1; fi
if [[ $independent -eq 1 && $visible -eq 0 ]]; then away=0; fi

# Where the new session runs: --machine, else the machine this script runs on.
[[ $machine == local ]] && machine=""

# Env travels in the command, because a template's command line is the only place it can go.
envs=("SPAWN_TEMPLATE=$template")
# One stable path to the messaging command for agents whose shell has no plugin bin folder on PATH (Codex, agy); only for a session on this machine, where the path exists.
work_msg=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../bin" 2>/dev/null && pwd -P)/work-msg
[[ -z $machine && -x $work_msg ]] && envs+=("WORK_MSG=$work_msg")
[[ -n $name ]] && envs+=("SPAWN_NAME=$name")
for v in ORCH_ROLE HANDOVER_PERCENT; do
  [[ -n ${!v:-} ]] && envs+=("$v=${!v}")
done
[[ -n $role ]] && envs+=("ORCH_ROLE=$role")
envs+=(${extra_env[@]+"${extra_env[@]}"})
# POSIX single quotes: the command runs under plain sh, which has no $'...' form for newlines.
shq() { local q="'"; printf "'%s'" "${1//$q/$q\\$q$q}"; }
envstr=""
for e in "${envs[@]}"; do envstr+=" $(shq "$e")"; done

kickoff="Read $prompt_file and follow it exactly."
if [[ -n $machine ]]; then
  # The prompt file is on this machine, not on the other one. Copy it over and name the copy, so
  # the kickoff stays short and can never start with a dash that the agent would read as an option.
  # If the copy fails, the prompt itself is the task, introduced by a word so it cannot start with
  # a dash, as long as it fits an argument.
  remote_file=/tmp/work-prompt-$$-$(date +%s).md
  if hc file write --on "$machine" "$remote_file" <"$prompt_file" >/dev/null 2>&1; then
    kickoff="Read $remote_file and follow it exactly."
  else
    [[ $(wc -c <"$prompt_file") -le 100000 ]] || die "could not copy $prompt_file to $machine and it is too long to pass as an argument"
    kickoff="Your task:"$'\n'"$(cat "$prompt_file")"
  fi
fi
if [[ $replace -eq 1 ]]; then
  claim=""
  [[ -n $role ]] && claim=" First, before anything else, run: hc label \$HC_TERMINAL_ID work.role=$role >/dev/null (it prints the whole terminal otherwise)"
  kickoff="You replace the session in terminal $old. The session that started you ends that terminal; leave it alone.$claim"$'\n'"$kickoff"
fi

hcname=""
if [[ -n $name ]]; then
  hcname=$(tr '[:upper:]' '[:lower:]' <<<"$name" | tr -c 'a-z0-9_\n-' '-' | cut -c1-32)
  # Names are unique among live terminals: add the next free number.
  taken=$(hc ls --json 2>/dev/null | jq -r '.terminals[].name // empty' 2>/dev/null || true)
  if grep -qxF -- "$hcname" <<<"$taken"; then
    base=$(cut -c1-28 <<<"$hcname")
    found=""
    for i in $(seq 2 99); do
      grep -qxF -- "$base-$i" <<<"$taken" || { found="$base-$i"; break; }
    done
    [[ -n $found ]] || die "99 live terminals already use the name $hcname; give --name a different one"
    hcname=$found
  fi
fi

args=(--bg --json --keep --cwd "$cwd")
[[ -n $hcname ]] && args+=(--name "$hcname")
[[ -n $machine ]] && args+=(--on "$machine")
args+=(--label "work.template=$template" --label "work.state=starting")
[[ -n $name ]] && args+=(--label "work.name=$name")
[[ -n $project ]] && args+=(--label "work.project=$project")
[[ -n $unit ]] && args+=(--label "work.unit=$unit")
# The old terminal's tab in the app: a terminal the app adopted has no herdr.tab label, and a terminal joining a put-away tab brings it back, so the successor puts it away again.
old_tab="" old_settled=false
if [[ $replace -eq 1 ]] && command -v herdr-app >/dev/null 2>&1 && ls_json=$(herdr-app ls 2>/dev/null); then
  read -r old_tab old_settled < <(jq -r --arg t "$old" '([.spaces[].tabs[] | select(any(.terminals[]; .terminal == $t))][0] // {}) | [(.id // "-"), (.settled // false)] | @tsv' <<<"$ls_json" 2>/dev/null) || true
  [[ ${old_tab:--} != - ]] || old_tab=""
fi
if [[ $replace -eq 1 ]]; then
  # Same tab as the old terminal. work.role is left off: the successor claims it as its first step.
  for k in herdr.space herdr.tab; do
    v=$(label_of "$k")
    [[ $k == herdr.tab && -z $v ]] && v=$old_tab
    [[ -n $v ]] && args+=(--label "$k=$v")
  done
else
  [[ -n $role ]] && args+=(--label "work.role=$role")
fi
if [[ -n $parent ]]; then
  args+=(--parent "$parent" --label "work.parent=$parent")
elif [[ $replace -eq 1 || $independent -eq 1 ]]; then
  args+=(--no-parent)
fi
args+=(--outlive-parent)

# The old terminal gives up its role label before the successor can claim it, so a lookup by label
# never returns two masters. A failed start puts it back.
old_role=""
if [[ $replace -eq 1 ]]; then
  old_role=$(label_of work.role)
  [[ -z $old_role ]] || hc label "$old" "work.role=" >/dev/null
fi
restore() { [[ -n $old_role ]] && hc label "$old" "work.role=$old_role" >/dev/null || true; }

# $@ is the kickoff, so no quoting of the task is needed. The template command is shell syntax.
if ! out=$(hc run "${args[@]}" -- sh -c "exec env$envstr $tpl_cmd \"\$@\"" sh "$kickoff"); then
  restore
  die "hc run failed for template $template"
fi
addr=$(jq -r '.address' <<<"$out")
[[ -n $addr && $addr != null ]] || { restore; die "hc run returned no address: $out"; }
[[ -n $machine ]] && addr="$machine/$addr"

# Background tab in the master's space, when the Herdr app is running; the terminal works without it.
place_tab() {
  local settle=${1:-0} app_status
  if [[ $replace -eq 0 ]] && command -v herdr-app >/dev/null 2>&1 && app_status=$(herdr-app status 2>/dev/null); then
    # The owner may be looking at another space than the master's, and both a new tab and terminal.keep bring themselves to the front; note the space and tab on show (one status call, so the pair is consistent) and put them back afterwards, so a worker opens in the background.
    local shown shown_space tab="" space="" space_prev="" i cur_space cur_tab new_space prev_tab ls_json
    read -r shown_space shown < <(jq -r '[.space // "-", .tab // "-"] | @tsv' <<<"$app_status" 2>/dev/null) || true
    [[ ${shown_space:--} != - ]] || shown_space=""
    [[ ${shown:--} != - ]] || shown=""
    # terminal.keep takes no space and puts the tab in the space on show. A terminal labelled herdr.space is adopted by the app into that space as a new tab, so the label is set to the spawning terminal's space (a terminal on another machine cannot take a local space id), then the tab is waited for. Without a space, or when the app has not adopted it in time, terminal.keep places it.
    [[ -z $machine && -n ${HC_TERMINAL_ID:-} ]] && space=$(hc get "$HC_TERMINAL_ID" --json 2>/dev/null | jq -r '.labels["herdr.space"] // empty')
    if [[ -n $space ]] && hc label "$addr" "herdr.space=$space" >/dev/null 2>&1; then
      # The tab the master's space has on show before the adoption, so it can be selected again if the adoption puts the new tab in front.
      space_prev=$(herdr-app ls 2>/dev/null | jq -r --arg s "$space" '[.spaces[] | select(.id == $s) | .tabs[] | select(.active) | .id][0] // empty')
      for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        tab=$(herdr-app ls 2>/dev/null | jq -r --arg t "$addr" '[.spaces[].tabs[] | select(any(.terminals[]; .terminal == $t)) | .id][0] // empty')
        [[ -n $tab ]] && break
        sleep 0.2
      done
      # Not adopted in time: take the label off, so a late adoption cannot add a second tab next to the one terminal.keep makes.
      [[ -n $tab ]] || hc label "$addr" "herdr.space=" >/dev/null 2>&1 || true
    fi
    if [[ -n $tab ]] || herdr-app 'do' terminal.keep "{\"terminal\":\"$addr\",\"place\":\"tab\"}" >/dev/null 2>&1; then
      # The tab id is the terminal's herdr.tab label; without it the tab keeps its number.
      [[ -n $tab ]] || tab=$(hc get "$addr" --json | jq -r '.labels["herdr.tab"] // empty')
      # Tab ids are global (checked in the app: tab.rename reaches a tab of a space that is not on show), so the rename needs no space on show.
      [[ -z $tab ]] || herdr-app 'do' tab.rename "$(jq -nc --arg n "${tabname:-${name:-$template}}" --arg t "$tab" '{id:$t,name:$n}')" >/dev/null 2>&1 || true
      # Put back only what this spawn moved: look at what is on show now. If the owner has gone to another space or tab meanwhile, leave it.
      ls_json=$(herdr-app ls 2>/dev/null || true)
      new_space=$(jq -r --arg t "$tab" '[.spaces[] | select(any(.tabs[]; .id == $t)) | .id][0] // empty' <<<"$ls_json" 2>/dev/null || true)
      read -r cur_space cur_tab < <(herdr-app status 2>/dev/null | jq -r '[.space // "-", .tab // "-"] | @tsv') || true
      if [[ -n $new_space && ${cur_space:--} == "$new_space" ]]; then
        # The space of the new tab is on show. If the new tab is in front, the tab that was in front there comes back first (a tab id works while its space is on show).
        if [[ ${cur_tab:--} == "$tab" ]]; then
          if [[ $new_space == "$shown_space" ]]; then prev_tab=$shown; else prev_tab=$space_prev; fi
          [[ -z $prev_tab ]] || herdr-app 'do' tab.select "$(jq -nc --arg t "$prev_tab" '{id:$t}')" >/dev/null 2>&1 || true
        fi
        # That space was not the owner's: go back to the owner's space, which shows the tab it had.
        if [[ -n $shown_space && $new_space != "$shown_space" ]]; then
          herdr-app 'do' space.select "$(jq -nc --arg s "$shown_space" '{id:$s}')" >/dev/null 2>&1 || true
        fi
      fi
      # Put away last, after the owner's view is back, so settling never moves what is shown. Only a tab that exists and only when asked; a stalled start never gets here with settle=1.
      if [[ $settle -eq 1 && $away -eq 1 && -n $tab ]]; then
        herdr-app 'do' tab.settle "$(jq -nc --arg t "$tab" '{id:$t}')" >/dev/null 2>&1 || true
      fi
    fi
  fi
}

# A start-up that does not finish: the terminal is still there, so it gets its tab and a truthful state, and the caller sees the screen and a non-zero exit.
stall() {
  restore
  hc label "$addr" "work.state=stalled" >/dev/null || true
  place_tab
  echo "$addr: $1" >&2
  echo "--- screen of $addr ---" >&2
  last_lines 25 >&2
  echo "--- end of screen ---" >&2
  echo "target=$addr terminal=$addr session=${name:-} template=$template state=stalled"
  exit 1
}

# After its first task a Claude session can stop on the auto-mode offer, when this script has long returned. A detached watcher answers it and the autocompact notice, which can follow it, and ends when the first task is done and no dialog is open, the terminal ends, or SPAWN_WATCH seconds (default 86400) pass. Codex has no such dialog.
watch_late() {
  local g st s idle=0 stop=$((SECONDS + ${SPAWN_WATCH:-86400}))
  while [[ $SECONDS -lt $stop ]]; do
    sleep 1
    g=$(hc get "$addr" --json 2>/dev/null) || return 0
    [[ $(jq -r '.state' <<<"$g") == live ]] || return 0
    st=$(jq -r '(.status | if type == "object" then .state else . end) // empty' <<<"$g" 2>/dev/null || true)
    case $st in
      blocked) idle=0; s=$(screen); claude_dialog "$s" || true ;;
      done) idle=$((idle + 1)); [[ $idle -lt 5 ]] || return 0 ;;
      *) idle=0 ;;
    esac
  done
}

# Wait until the agent is past start-up. Answer the folder-trust dialog on the way: Claude's
# default is "No, exit" and needs Down then Enter, Antigravity's default is "Yes" and needs Enter.
deadline=$((SECONDS + ${SPAWN_SETTLE:-60})) accepted=0
is_codex=0
if [[ $template == *codex* || $tpl_cmd =~ (^|[[:space:]/])codex([[:space:]]|$) ]]; then is_codex=1; fi
answered=0 answered_at=-10 dialog_at=-10
# Codex shows its startup dialogs with a null status, so the trust branch of the wait below never sees them. Answer only the four known ones, from the last lines of the screen: "Trust and continue" for the folder-trust dialog (unless SPAWN_TRUST_ACCEPT=0), Esc skips hooks review (stores nothing, trusts nothing) and the update prompt (never "Update now"); the model notice gets "Use existing model".
codex_dialog() {
  local s l
  s=$(last_lines)
  [[ $answered -lt 8 && $((SECONDS - answered_at)) -ge 2 ]] || return 0
  if grep -qF 'Trust this folder?' <<<"$s" && grep -qF 'Trust and continue' <<<"$s"; then
    if [[ ${SPAWN_TRUST_ACCEPT:-1} == 0 ]]; then
      restore
      die "$addr: '$cwd' is not a trusted folder and SPAWN_TRUST_ACCEPT=0; have the user accept the dialog in $addr"
    fi
    # "Trust and continue" is option 1 and normally selected; never send Enter on "Back to ...".
    if ! grep -qE '^ *[›❯>] +1\. Trust and continue' <<<"$s"; then
      hc keys "$addr" up >/dev/null || true
      for _ in 1 2 3 4 5 6 7 8 9 10; do
        sleep 0.2
        l=$(last_lines)
        grep -qE '^ *[›❯>] +1\. Trust and continue' <<<"$l" && break
      done
      grep -qE '^ *[›❯>] +1\. Trust and continue' <<<"$l" || return 0
    fi
    hc keys "$addr" enter >/dev/null || true
    accepted=1
  elif grep -qF 'Hooks need review' <<<"$s" || { grep -qF 'Update now' <<<"$s" && grep -qF 'Skip until next version' <<<"$s"; }; then
    hc keys "$addr" esc >/dev/null || true
  elif grep -qF 'Use existing model' <<<"$s" && grep -qF 'Try new model' <<<"$s"; then
    if ! grep -qE '^ *[›❯>] +2\. Use existing model' <<<"$s"; then
      hc keys "$addr" down >/dev/null || true
      for _ in 1 2 3 4 5 6 7 8 9 10; do
        sleep 0.2
        l=$(last_lines)
        grep -qE '^ *[›❯>] +2\. Use existing model' <<<"$l" && break
      done
      grep -qE '^ *[›❯>] +2\. Use existing model' <<<"$l" || return 0
    fi
    hc keys "$addr" enter >/dev/null || true
  else
    return 0
  fi
  answered=$((answered + 1)) answered_at=$SECONDS
}
screen() { hc read "$addr" --lines 0 2>/dev/null || true; }
last_lines() { screen | grep -v '^[[:space:]]*$' | tail -n "${1:-14}" || true; }
# Claude's two first-run dialogs, answered from the screen text in $1; returns 1 when the screen shows neither. Both are recorded in Claude's own state file, which no settings key can pre-fill, so a fresh host shows them once. Each answer is sent at most once every 2 s.
# The auto-mode offer appears as soon as the session is idle: at start-up when it has no task, and after its first task when it has one (the kickoff is a task). The wait below sees only the first case; watch_late sees the second.
claude_dialog() {
  local s=$1
  if grep -qF 'Autocompact now defaults to' <<<"$s"; then
    # No settings key turns it off, and Esc keeps the current compaction setting.
    if [[ $((SECONDS - dialog_at)) -ge 2 ]]; then hc keys "$addr" esc >/dev/null || true; dialog_at=$SECONDS; fi
  elif grep -qF 'Make auto mode your default permission mode?' <<<"$s"; then
    # Pick "No, keep ...": the session stays in the permission mode it started in, and no setting changes.
    if grep -qE '^ *[❯>] +No, keep' <<<"$s"; then
      if [[ $((SECONDS - dialog_at)) -ge 2 ]]; then hc keys "$addr" enter >/dev/null || true; dialog_at=$SECONDS; fi
    elif [[ $((SECONDS - dialog_at)) -ge 2 ]]; then
      hc keys "$addr" down >/dev/null || true; dialog_at=$SECONDS
    fi
  else
    return 1
  fi
}
while :; do
  sleep 0.5
  g=$(hc get "$addr" --json 2>/dev/null) || { restore; die "$addr: session exited right after launch"; }
  state=$(jq -r '.state' <<<"$g")
  [[ $state == live ]] || { restore; die "$addr: session exited right after launch (state $state, exit code $(jq -r '.exit_code' <<<"$g"))"; }
  st=$(jq -r '(.status | if type == "object" then .state else . end) // empty' <<<"$g" 2>/dev/null || true)
  case $st in
    idle | working | done) break ;;
    "" | null) [[ $is_codex -eq 0 ]] || codex_dialog ;;
    blocked)
      s=$(screen)
      if claude_dialog "$s"; then :
      elif grep -qiE 'trust (this|the contents)' <<<"$s"; then
        if [[ ${SPAWN_TRUST_ACCEPT:-1} == 0 ]]; then
          restore
          die "$addr: '$cwd' is not a trusted folder and SPAWN_TRUST_ACCEPT=0; have the user accept the dialog in $addr"
        fi
        if [[ $accepted -eq 0 ]]; then
          if grep -qE 'No, exit' <<<"$s" && ! grep -qE '^ *[❯>] +(1\. )?Yes' <<<"$s"; then
            hc keys "$addr" down >/dev/null
            for _ in 1 2 3 4 5 6 7 8 9 10; do
              sleep 0.2
              screen | grep -qE '^ *[❯>] +(1\. )?Yes' && break
            done
            screen | grep -qE '^ *[❯>] +(1\. )?Yes' || { restore; die "$addr: 'Yes' was not selected 2 s after one Down in the trust dialog; nothing was confirmed"; }
          fi
          hc keys "$addr" enter >/dev/null
          accepted=1 accepted_at=$SECONDS
        elif [[ $((SECONDS - accepted_at)) -ge 5 ]]; then
          restore
          die "$addr: the folder-trust dialog is still shown 5 s after accepting it"
        fi
      fi
      ;;
  esac
  [[ $SECONDS -lt $deadline ]] || stall "session did not get past start-up within ${SPAWN_SETTLE:-60} s; it is left running with work.state=stalled, look at it with hc read $addr"
done
[[ $accepted -eq 1 ]] && echo "accepted the folder-trust dialog for '$cwd' (SPAWN_TRUST_ACCEPT=0 turns this off)" >&2

hc label "$addr" "work.state=running" >/dev/null || true
place_tab 1
if [[ $replace -eq 1 && $old_settled == true ]]; then
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    new_tab=$(herdr-app ls 2>/dev/null | jq -r --arg t "$addr" '[.spaces[].tabs[] | select(any(.terminals[]; .terminal == $t)) | .id][0] // empty')
    [[ -n $new_tab ]] && break
    sleep 0.3
  done
  [[ -z $new_tab ]] || herdr-app 'do' tab.settle "$(jq -nc --arg t "$new_tab" '{id:$t}')" >/dev/null 2>&1 || true
fi
if [[ $is_codex -eq 0 ]]; then
  watch_late >/dev/null 2>&1 </dev/null &
fi

echo "target=$addr terminal=$addr session=${name:-} template=$template"
if [[ $replace -eq 1 ]]; then
  # The replaced terminal's live children now belong to the successor. hc's own parent cannot change, so work.parent carries it; a child started without --outlive-parent still ends with the replaced terminal.
  adopted=()
  if [[ -z $machine ]]; then
    for t in $(hc ls --json 2>/dev/null | jq -r '.terminals[].address'); do
      [[ $t == "$addr" || $t == "$old" ]] && continue
      tj=$(hc get "$t" --json 2>/dev/null) || continue
      jq -e --arg o "$old" '.state == "live" and (.labels["work.role"] // "") != "queue" and ((.labels["work.parent"] // .parent // "") == $o)' <<<"$tj" >/dev/null || continue
      hc label "$t" "work.parent=$addr" >/dev/null || continue
      adopted+=("$t")
      if jq -e --arg o "$old" '.parent == $o and .die_with_parent == true' <<<"$tj" >/dev/null; then
        echo "warning: $t was started without --outlive-parent and ends when $old is closed" >&2
      fi
    done
  fi
  if [[ ${#adopted[@]} -gt 0 ]]; then
    echo "adopted: ${adopted[*]}"
    # hc types a child's blocked, error and exit notes into the parent it recorded at start, which is the terminal about to close. One relay terminal types them into the new parent instead.
    # Without --keep a relay that loses its program (core restart, SIGTERM) finishes instead of coming back as a shell that still carries the label, and --rm clears it. The check matches the script in argv, not the label alone. A lock directory makes the check and the start one step, so two replaces at once start one relay; if the lock is not free after about 5 seconds the start goes ahead without it.
    lock=${TMPDIR:-/tmp}/work-relay-start.$(id -u).${HC_SESSION:-default}
    for _ in $(seq 1 50); do mkdir "$lock" 2>/dev/null && break; sleep 0.1; done
    if ! hc ls --json 2>/dev/null | jq -r '.terminals[].address' | while read -r t; do hc get "$t" --json 2>/dev/null; done | jq -e 'select(.state == "live" and .labels["work.role"] == "relay" and ((.argv // []) | any(endswith("/relay-notes.sh"))))' >/dev/null 2>&1; then
      hc run --bg --rm --no-parent --no-notify --outlive-parent --name work-relay --label work.role=relay -- "$(dirname "${BASH_SOURCE[0]}")/relay-notes.sh" >/dev/null 2>&1 || echo "warning: could not start the note relay; blocked and exit notes for adopted children will not arrive" >&2
    fi
    rmdir "$lock" 2>/dev/null
  fi
  echo "close: hc kill $old"
fi
