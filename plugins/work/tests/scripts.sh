#!/usr/bin/env bash
# Tests for the Herdr helper scripts of the work plugin: set-resume.sh (plain and wrapper templates), the SessionStart hook (top level, nested, outside
# Herdr) and spawn-herdr.sh (names, quoting, remote kickoff, WORK_MSG, put away by default, parents across a replace, Codex and Claude startup dialogs). work-msg has its own tests in work-msg.sh.
# Needs a scratch Herdr core, set up as in backends.sh; it never touches the default one:
#   export HC_SESSION=<scratch name> XDG_CONFIG_HOME=<short scratch dir>/config XDG_STATE_HOME=... XDG_DATA_HOME=... XDG_CACHE_HOME=...
#   env -u TMUX -u TMUX_PANE hc server start      # also unset CLAUDE_* and HC_* first
#   plugins/work/tests/scripts.sh
# Exit 0 when every check passes.
set -uo pipefail
: "${HC_SESSION:?set HC_SESSION to a scratch core}" "${XDG_CONFIG_HOME:?set XDG_CONFIG_HOME to the scratch dir}"
unset HC_TERMINAL_ID

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
skills=$here/../skills
hook=$here/../hooks/session-resume.sh
setresume=$skills/orchestrate/scripts/set-resume.sh
spawn=$skills/spawn/scripts/spawn.sh
fails=0 total=0
tmp=$(cd "$(mktemp -d "${TMPDIR:-/tmp}/work-scripts.XXXXXX")" && pwd -P)
tdir=$XDG_CONFIG_HOME/herdr-core/templates
mkdir -p "$tdir" "$tmp/bin"
made="$tmp/made" # file listing the terminals this run created
: >"$made"
mk() { # mk <name> [labels...] -- <command...>: a kept background terminal; prints its address
  local n=$1 a=() addr
  shift
  while [[ $1 != -- ]]; do a+=(--label "$1"); shift; done
  shift
  addr=$(hc run --bg --keep --name "$n" ${a[@]+"${a[@]}"} -- "$@" | jq -r .address)
  echo "$addr" | tee -a "$made"
}
check() { local n=$1; shift; total=$((total + 1)); if "$@" >/dev/null 2>&1; then echo "ok   $n"; else echo "FAIL $n"; fails=$((fails + 1)); fi; }
eq() { [[ $1 == "$2" ]]; }
label() { hc get "$1" --json | jq -r --arg k "$2" '.labels[$k] // ""'; }
template() { printf -- '---\nname: %s\ndescription: test double\ncommand: %s\n---\n' "$1" "$2" >"$tdir/$1.md"; }
cleanup() {
  while read -r t; do hc kill "$t" >/dev/null 2>&1; hc rm "$t" >/dev/null 2>&1; done <"$made"
  rm -f "$tdir"/st-*.md
  rm -rf "${tmp:?}"
}
trap cleanup EXIT

# A stub hc for the tests that replace parts of hc.
stub=$tmp/stub && mkdir -p "$stub"
real_hc=$(command -v hc)

# ---- set-resume.sh ----------------------------------------------------------------------------
cat >"$tmp/launcher" <<'EOS'
#!/bin/sh
# a local launcher that wraps the agent
exec claude --model haiku "$@"
EOS
chmod +x "$tmp/launcher"
printf '#!/bin/sh\nexec something-else "$@"\n' >"$tmp/opaque" && chmod +x "$tmp/opaque"
template st-plain "claude --model sonnet --permission-mode bypassPermissions"
template st-path "/usr/local/bin/claude --model sonnet"
template st-env "env FOO=1 codex --no-daemon --dangerously-bypass-approvals-and-sandbox"
template st-agy "agy --dangerously-skip-permissions -i"
template st-wrap "$tmp/launcher"
template st-wrapenv "env X=1 $tmp/launcher --flag"
template st-opaque "$tmp/opaque"
nres=0
resume() { # resume <template> [args...]: output and exit code of set-resume.sh in a terminal of that template
  local t a
  nres=$((nres + 1))
  t=$(mk "tsr-$1-$nres" "work.template=$1" -- sleep 600)
  shift
  RESUME_OUT=$(HC_TERMINAL_ID=$t "$setresume" "$@" 2>&1)
  RESUME_RC=$?
  RESUME_LABEL=$(label "$t" work.resume)
}
resume st-plain s1;   check "set-resume plain claude" eq "$RESUME_LABEL" "claude --model sonnet --permission-mode bypassPermissions --resume s1"
resume st-path s2;    check "set-resume claude given by path" eq "$RESUME_LABEL" "/usr/local/bin/claude --model sonnet --resume s2"
resume st-env s3;     check "set-resume codex behind env" eq "$RESUME_LABEL" "env FOO=1 codex --no-daemon --dangerously-bypass-approvals-and-sandbox resume s3"
resume st-agy s4;     check "set-resume agy drops the trailing -i" eq "$RESUME_LABEL" "agy --dangerously-skip-permissions --resume s4"
resume st-wrap s5;    check "set-resume wrapper script (kind found in the script)" eq "$RESUME_LABEL" "$tmp/launcher --resume s5"
resume st-wrapenv s6; check "set-resume env plus wrapper script" eq "$RESUME_LABEL" "env X=1 $tmp/launcher --flag --resume s6"
resume st-opaque s7;  check "set-resume unknown wrapper fails and names --kind" bash -c "[[ $RESUME_RC -eq 1 && '$RESUME_OUT' == *--kind* && -z '$RESUME_LABEL' ]]"
resume st-opaque --kind codex s8; check "set-resume --kind overrides detection" eq "$RESUME_LABEL" "$tmp/opaque resume s8"
check "set-resume outside Herdr does nothing" bash -c "out=\$(env -u HC_TERMINAL_ID '$setresume' x 2>&1); [[ \$? -eq 0 && -z \$out ]]"

# ---- SessionStart hook ------------------------------------------------------------------------
# A fake Claude: a script called claude that runs the hook the way Claude does (the hook is its
# child) and, when given "nest", starts a nested claude from a shell, like a tool call would.
cat >"$tmp/bin/claude" <<EOS
#!/usr/bin/env bash
echo "{\"session_id\":\"\$1\"}" | "$hook"
[[ \${2:-} == nest ]] && sh -c "'$tmp/bin/claude' nested-\$1"
exit 0
EOS
chmod +x "$tmp/bin/claude"
template st-hook "claude --model haiku"
t=$(mk tsh-top work.template=st-hook -- "$tmp/bin/claude" top-1 nest)
sleep 3
check "hook: top level session writes work.resume (nested one did not overwrite)" eq "$(label "$t" work.resume)" "claude --model haiku --resume top-1"
t2=$(mk tsh-nest-only work.template=st-hook -- sh -c "sh -c \"'$tmp/bin/claude' lone-1\"; sleep 600")
sleep 2
check "hook: a session with no Claude ancestor still writes" eq "$(label "$t2" work.resume)" "claude --model haiku --resume lone-1"
mkdir -p "$tmp/hcstub"
printf '#!/bin/sh\necho "hc called: $*" >>"%s/calls.log"\n' "$tmp" >"$tmp/hcstub/hc" && chmod +x "$tmp/hcstub/hc"
out=$(echo '{"session_id":"abc-123"}' | env -u HC_TERMINAL_ID PATH="$tmp/hcstub:$PATH" "$hook")
rc=$?
check "hook outside Herdr: exit 0, no output, hc never called" bash -c "[[ $rc -eq 0 && -z '$out' && ! -e '$tmp/calls.log' ]]"

# ---- a master for the spawn tests -------------------------------------------------------------
mm=$(mk tsl-m work.role=master work.project=tsx work.name=tsx-master -- sleep 600)

# ---- spawn-herdr.sh ---------------------------------------------------------------------------
# Names: ten live terminals already use the name, so the next free number is 11, not the old name.
for n in "" -2 -3 -4 -5 -6 -7 -8 -9 -10; do mk "tsn$n" -- sleep 600 >/dev/null; done
cat >"$tmp/env-dump.sh" <<'EOS'
#!/usr/bin/env bash
printf '%s' "$X" >"$OUTFILE"
printf '%s' "${WORK_MSG:-}" >"$OUTFILE.wm"
printf '\033]7501;state=idle\007'
printf '\033]7501;state=done\007'
exec cat
EOS
chmod +x "$tmp/env-dump.sh"
template st-dump "$tmp/env-dump.sh"
echo "do the unit" >"$tmp/prompt.md"
export HC_TERMINAL_ID=$mm
out=$("$spawn" --template st-dump --name tsn --role worker --project tsx --env "OUTFILE=$tmp/x.out" --env "X=it's a
two line value" "$tmp/prompt.md" 2>&1)
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
sleep 1
check "spawn: duplicate name beyond 9 gets -11" eq "$(hc get "$w" --json | jq -r .name)" tsn-11
check "spawn: env value with a quote and a newline reaches the agent unchanged" eq "$(cat "$tmp/x.out" 2>/dev/null)" "$(printf "it's a\ntwo line value")"
check "spawn: a local session gets WORK_MSG, the absolute path of an executable work-msg" bash -c "[[ \$(cat '$tmp/x.out.wm') == '$(cd "$here/../bin" && pwd -P)/work-msg' && -x \$(cat '$tmp/x.out.wm') ]]"
# A Codex shaped template (an env prefix before the agent) gets WORK_MSG too, because spawn puts its own env before the whole template command.
template st-dump-env "env FOO=1 $tmp/env-dump.sh"
rm -f "$tmp/y.out.wm"
out=$("$spawn" --template st-dump-env --name tsy --role worker --project tsx --env "OUTFILE=$tmp/y.out" --env "X=1" "$tmp/prompt.md" 2>&1)
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
sleep 1
check "spawn: a template with its own env prefix still gets WORK_MSG" bash -c "[[ \$(cat '$tmp/y.out.wm') == '$(cd "$here/../bin" && pwd -P)/work-msg' ]]"
unset HC_TERMINAL_ID

# Remote kickoff, with a stub hc that records what spawn-herdr.sh would run on another machine.
cat >"$stub/hc" <<EOS
#!/usr/bin/env bash
case \$1 in
  file) shift; echo "file \$*" >"$tmp/remote-call"; cat >"$tmp/remote-copy"; [[ -z \${COPY_FAILS:-} ]]; exit \$? ;;
  run) printf '%s\0' "\$@" >"$tmp/run-args"; echo '{"address":"t99"}' ;;
  get) echo '{"address":"'\$2'","state":"live","status":{"state":"idle"},"labels":{"herdr.tab":"'\${STUB_TAB:-}'"}}' ;;
  label | keys) : ;;
  read) echo ;;
  *) exec "$real_hc" "\$@" ;;
esac
EOS
chmod +x "$stub/hc"
printf -- '---\nthis prompt starts with dashes\n' >"$tmp/dash.md"
last_arg() { tr '\0' '\n' <"$tmp/run-args" | tail -n 1; }
PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/dash.md" >/dev/null 2>&1
kick=$(last_arg)
check "remote: prompt copied to the machine with hc file write" bash -c "grep -q -- '--on box /tmp/work-prompt-' '$tmp/remote-call' && grep -qx -- '---' '$tmp/remote-copy'"
check "remote: a session on another machine gets no WORK_MSG (the path would not exist there)" bash -c "! tr '\\0' '\\n' <'$tmp/run-args' | grep -q WORK_MSG"
check "remote: kickoff names the copy and does not start with a dash" bash -c "[[ '$kick' == Read\ /tmp/work-prompt-*\ and\ follow\ it\ exactly. ]]"
COPY_FAILS=1 PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/dash.md" >/dev/null 2>&1
check "remote copy fails: inline prompt starts with a word, not dashes" bash -c "tr '\\0' '\\n' <'$tmp/run-args' | grep -qx 'Your task:'"
head -c 120000 /dev/zero | tr '\0' 'a' >"$tmp/big.md"
COPY_FAILS=1 PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/big.md" >/dev/null 2>&1
rc=$?
check "remote copy fails and prompt too long: spawn refuses" eq "$rc" 1

# --away and putting the owner's view back: a stub herdr-app records its calls. The first status call is the owner's view (space s1, tab t1); later ones return $STUB_SPACE and $STUB_FRONT, what is on show after the spawn. The worker's terminal t99 is in tab tab9 of space s1, whose tab on show is t1.
cat >"$stub/herdr-app" <<EOS
#!/usr/bin/env bash
case \$1 in
  status)
    [[ -z \${APP_DOWN:-} ]] || exit 1
    if [[ -e "$tmp/status-seen" ]]; then echo "{\\"space\\":\\"\${STUB_SPACE:-s1}\\",\\"tab\\":\\"\${STUB_FRONT:-t1}\\"}"; else touch "$tmp/status-seen"; echo '{"space":"s1","tab":"t1"}'; fi ;;
  do) echo "\$2 \$3" >>"$tmp/app-calls" ;;
  ls) echo '{"spaces":[{"id":"s1","tabs":[{"id":"t1","active":true,"terminals":[]},{"id":"tab9","active":false,"settled":'"\${STUB_SETTLED:-false}"',"terminals":[{"terminal":"t99"}]}]}]}' ;;
esac
EOS
chmod +x "$stub/herdr-app"
away() { local f=(); [[ $1 == none ]] || read -ra f <<<"$1"; shift; : >"$tmp/app-calls"; rm -f "$tmp/status-seen"; away_out=$(env "$@" PATH="$stub:$PATH" "$here/../skills/spawn/scripts/spawn-herdr.sh" ${f[@]+"${f[@]}"} --template st-dump --name tsa "$tmp/prompt.md" 2>&1); away_rc=$?; }
away --away STUB_TAB=tab9
check "away: spawn with --away and the app present exits 0 and prints target=" bash -c "[[ $away_rc -eq 0 && '$away_out' == *target=* ]]"
check "away: a started worker's tab is renamed and settled by its id" bash -c "grep -q 'tab.rename .*tab9' '$tmp/app-calls' && grep -qx 'tab.settle {\"id\":\"tab9\"}' '$tmp/app-calls'"
check "away: the owner's view was not moved, so nothing is selected" bash -c "! grep -q 'select' '$tmp/app-calls'"
away none STUB_TAB=tab9
check "spawn without --away and the app present exits 0 and prints target=" bash -c "[[ $away_rc -eq 0 && '$away_out' == *target=* ]]"
check "away: without --away the tab is not settled" bash -c "! grep -q tab.settle '$tmp/app-calls'"
away none STUB_TAB=tab9 APP_DOWN=1
check "spawn without --away and the app absent exits 0 and prints target=" bash -c "[[ $away_rc -eq 0 && '$away_out' == *target=* ]]"
away --away STUB_TAB=tab9 APP_DOWN=1
check "spawn with --away and the app absent exits 0 and prints target=" bash -c "[[ $away_rc -eq 0 && '$away_out' == *target=* ]]"
check "away: without the Herdr app nothing is settled" bash -c "! grep -q tab.settle '$tmp/app-calls'"
away --away STUB_TAB=
check "spawn with --away and no tab id exits 0 and prints target=" bash -c "[[ $away_rc -eq 0 && '$away_out' == *target=* ]]"
check "away: no tab id, nothing is settled" bash -c "! grep -q tab.settle '$tmp/app-calls'"
away none STUB_TAB=tab9 STUB_FRONT=tab9
check "view: the new tab came to the front, so the tab that was in front is selected again" bash -c "grep -qx 'tab.select {\"id\":\"t1\"}' '$tmp/app-calls'"
away none STUB_TAB=tab9 STUB_FRONT=t1 STUB_SPACE=s2
check "view: the owner went to another space meanwhile, so nothing is put back" bash -c "! grep -q 'select' '$tmp/app-calls'"
away none STUB_TAB=tab9 STUB_FRONT=t5
check "view: the owner chose another tab meanwhile, so nothing is put back" bash -c "! grep -q 'select' '$tmp/app-calls'"

# Codex startup dialogs: spawn answers the folder-trust dialog with Enter on "Trust and continue" (not with SPAWN_TRUST_ACCEPT=0), hooks review and the update prompt with Esc and the model notice with "Use existing model", and answers nothing else; a start-up that never ends leaves the terminal with work.state=stalled and a non-zero exit.
fc=$here/fake-codex.sh
template st-codex "env WRONGKEY_FILE=$tmp/wrongkey $fc"
template st-codex-never "env MODE=never $fc"
template st-codex-unknown "env MODE=unknown WRONGKEY_FILE=$tmp/wrongkey $fc"
export HC_TERMINAL_ID=$mm
out=$(SPAWN_SETTLE=40 "$spawn" --template st-codex --name tcd --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "codex dialogs: spawn gets past all three and exits 0" eq "$rc" 0
check "codex dialogs: work.state is running and the first task arrived" bash -c "[[ \$(hc get '$w' --json | jq -r '.labels[\"work.state\"]') == running ]] && hc read '$w' --lines 0 | grep -q 'task: Read '"
check "codex dialogs: no wrong key was sent" bash -c "[[ ! -e '$tmp/wrongkey' ]]"
# Folder trust: Codex shows it with a null status. Spawn answers "Trust and continue" with Enter, and with SPAWN_TRUST_ACCEPT=0 sends nothing and exits 1.
template st-codex-trust "env TRUST=1 WRONGKEY_FILE=$tmp/wrongkey-trust $fc"
out=$(SPAWN_SETTLE=40 "$spawn" --template st-codex-trust --name tct --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "codex folder trust: spawn accepts it and exits 0" eq "$rc" 0
check "codex folder trust: work.state is running, the first task arrived and spawn said it accepted" bash -c "[[ \$(hc get '$w' --json | jq -r '.labels[\"work.state\"]') == running ]] && hc read '$w' --lines 0 | grep -q 'task: Read ' && grep -q 'accepted the folder-trust dialog' <<<'$out'"
check "codex folder trust: no wrong key was sent" bash -c "[[ ! -e '$tmp/wrongkey-trust' ]]"
out=$(SPAWN_SETTLE=20 SPAWN_TRUST_ACCEPT=0 "$spawn" --template st-codex-trust --name tcr --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(hc ls --json --label work.name=tcr 2>/dev/null | jq -r '.terminals[0].address // empty')
[[ -n $w ]] && echo "$w" >>"$made"
check "codex folder trust, SPAWN_TRUST_ACCEPT=0: exit 1 and the message names the setting" bash -c "[[ $rc -eq 1 ]] && grep -q 'SPAWN_TRUST_ACCEPT=0' <<<'$out'"
check "codex folder trust, SPAWN_TRUST_ACCEPT=0: the dialog is left unanswered" bash -c "[[ -n '$w' ]] && hc read '$w' --lines 0 | grep -q 'Trust and continue'"
out=$(SPAWN_SETTLE=4 "$spawn" --template st-codex-never --name tcn --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "codex never starts: exit 1" eq "$rc" 1
check "codex never starts: work.state is stalled, not starting" eq "$(label "$w" work.state)" stalled
check "codex never starts: the output says what was on screen" bash -c "grep -q 'screen of' <<<'$out'"
out=$(SPAWN_SETTLE=4 "$spawn" --template st-codex-unknown --name tcu --role worker --project tsx "$tmp/prompt.md" 2>&1)
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "codex unknown dialog: not answered, stalled, shown in the output" bash -c "[[ \$(hc get '$w' --json | jq -r '.labels[\"work.state\"]') == stalled ]] && grep -q 'Something else needs a decision' <<<'$out' && hc read '$w' --lines 0 | grep -q 'Something else'"
# Claude first-run dialogs: spawn answers the autocompact notice with Esc and the auto-mode offer with Down and Enter on "No, keep ...", and no other key.
template st-claude-fresh "env WRONGKEY_FILE=$tmp/wrongkey-claude $here/fake-claude.sh"
export HC_TERMINAL_ID=$mm
out=$(SPAWN_SETTLE=40 "$spawn" --template st-claude-fresh --name tcf --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "claude first-run dialogs: spawn gets past both and exits 0" eq "$rc" 0
check "claude first-run dialogs: work.state is running and the first task arrived" bash -c "[[ \$(hc get '$w' --json | jq -r '.labels[\"work.state\"]') == running ]] && hc read '$w' --lines 0 | grep -q 'task: Read '"
check "claude first-run dialogs: no wrong key was sent" bash -c "[[ ! -e '$tmp/wrongkey-claude' ]]"
unset HC_TERMINAL_ID

# The offer that comes after the first task: spawn has returned by then, and the detached watcher answers it.# A child (spawned from a terminal) is put away unless --visible; --independent has no parent and stays visible.
ra="$tmp/run-args.txt"
away none STUB_TAB=tab9 HC_TERMINAL_ID=tm1
tr '\0' '\n' <"$tmp/run-args" >"$ra"
check "child: spawned from a terminal, its tab is settled without --away" grep -qx 'tab.settle {"id":"tab9"}' "$tmp/app-calls"
check "child: hc gets --parent, the work.parent label and --outlive-parent" bash -c "grep -qx -- --outlive-parent '$ra' && grep -qx work.parent=tm1 '$ra' && grep -A1 -x -- --parent '$ra' | grep -qx tm1"
away --visible STUB_TAB=tab9 HC_TERMINAL_ID=tm1
check "child --visible: the tab is not settled" bash -c "! grep -q tab.settle '$tmp/app-calls'"
away --independent STUB_TAB=tab9 HC_TERMINAL_ID=tm1
tr '\0' '\n' <"$tmp/run-args" >"$ra"
check "independent: the tab is not settled" bash -c "! grep -q tab.settle '$tmp/app-calls'"
check "independent: --no-parent and no work.parent label" bash -c "grep -qx -- --no-parent '$ra' && ! grep -q work.parent '$ra'"
away "--replace --terminal t99" STUB_TAB=tab9 HC_TERMINAL_ID=tm1 STUB_SETTLED=true
check "replace: the replaced terminal's tab was put away, so it is put away again" grep -qx 'tab.settle {"id":"tab9"}' "$tmp/app-calls"
away "--replace --terminal t99" STUB_TAB=tab9 HC_TERMINAL_ID=tm1 STUB_SETTLED=false
check "replace: a visible tab stays visible" bash -c "! grep -q tab.settle '$tmp/app-calls'"
away "--independent --away" STUB_TAB=tab9 HC_TERMINAL_ID=tm1
check "independent --away: still visible (an independent session is the owner's)" bash -c "! grep -q tab.settle '$tmp/app-calls'"

# ---- parents across a replace (real core) -----------------------------------------------------
pid_of() { sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$1"; }
hcparent() { hc get "$1" --json | jq -r '.parent // ""'; }
pp=$(mk tsp-parent -- sleep 600)
export HC_TERMINAL_ID=$pp
out=$("$spawn" --template st-dump --name tsp-child --env "OUTFILE=$tmp/p.out" --env X=1 "$tmp/prompt.md" 2>&1)
pc=$(pid_of "$out"); [[ -n $pc ]] && echo "$pc" >>"$made"
check "child: hc records the spawning terminal as parent" eq "$(hcparent "$pc")" "$pp"
check "child: work.parent names the spawning terminal" eq "$(label "$pc" work.parent)" "$pp"
check "child: it outlives its parent" bash -c "hc get $pc --json | jq -e '.die_with_parent == false'"
# Grandchildren: one known to hc only, one known by label only, and one that dies with its parent.
g1=$(hc run --bg --keep --parent "$pc" --outlive-parent --name tsp-g1 -- sleep 600 | jq -r .address); echo "$g1" >>"$made"
g2=$(hc run --bg --keep --no-parent --name tsp-g2 --label "work.parent=$pc" -- sleep 600 | jq -r .address); echo "$g2" >>"$made"
g3=$(hc run --bg --keep --parent "$pc" --name tsp-g3 -- sleep 600 | jq -r .address); echo "$g3" >>"$made"
hc label "$pc" work.name=renamed-child >/dev/null
# The parent replaces its child, as it does when the child sends it a handover prompt.
out=$("$spawn" --replace --terminal "$pc" --template st-dump --env "OUTFILE=$tmp/p2.out" --env X=1 "$tmp/prompt.md" 2>"$tmp/replace.err")
pc2=$(pid_of "$out"); [[ -n $pc2 ]] && echo "$pc2" >>"$made"
check "replace by the parent: the successor's hc parent is the old one's parent" eq "$(hcparent "$pc2")" "$pp"
check "replace by the parent: the successor's work.parent is the old one's parent" eq "$(label "$pc2" work.parent)" "$pp"
check "replace: the successor keeps a name given after launch (work.name)" eq "$(label "$pc2" work.name)" renamed-child
check "replace: children known by hc or by label are adopted" bash -c "for g in $g1 $g2 $g3; do [[ \$(hc get \$g --json | jq -r '.labels[\"work.parent\"]') == $pc2 ]] || exit 1; done"
check "replace: an adopted line lists them, then the close line" bash -c "grep -q '^adopted: ' <<<'$out' && for g in $g1 $g2 $g3; do grep '^adopted: ' <<<'$out' | grep -qw \$g || exit 1; done && [[ \$(tail -n1 <<<'$out') == 'close: hc kill $pc' ]]"
check "replace: a child that dies with the replaced terminal is warned about" grep -q "warning: $g3 was started without --outlive-parent" "$tmp/replace.err"
hc kill "$pc" >/dev/null 2>&1
sleep 1
check "replace: after the close, children started with --outlive-parent keep running" bash -c "[[ \$(hc get $g1 --json | jq -r .state) == live && \$(hc get $g2 --json | jq -r .state) == live ]]"
# hc notes only the parent it recorded, so a relay terminal types an adopted child's blocked and exit notes into the successor.
cat >"$tmp/blocker.sh" <<'EOS'
#!/usr/bin/env bash
printf '\033]7501;state=idle\007'
sleep 4
printf '\033]7501;state=blocked\007'
exec sleep 600
EOS
chmod +x "$tmp/blocker.sh"
# A successor that shows each typed line once (st-dump runs cat, which echoes it a second time).
printf '#!/usr/bin/env bash\nprintf "\\033]7501;state=idle\\007"\nexec sleep 600\n' >"$tmp/sink.sh" && chmod +x "$tmp/sink.sh"
template st-sink "$tmp/sink.sh"
relays() { for t in $(hc ls --all --json | jq -r '.terminals[].address'); do hc get "$t" --json | jq -r 'select(.labels["work.role"] == "relay") | .address'; done | sort; }
notes() { hc read "$1" --lines 0 | grep -c "<hc>$2 $3 $4"; } # notes <terminal> <child> <name> <kind>: lines on its screen
rp=$(mk tsp-rparent -- sleep 600)
rc1=$(hc run --bg --keep --parent "$rp" --outlive-parent --label "work.parent=$rp" --name tsp-rchild -- "$tmp/blocker.sh" | jq -r .address); echo "$rc1" >>"$made"
for t in $(relays); do hc kill "$t" >/dev/null 2>&1; done # the earlier replace left a relay; this one must start its own
relays_before=$(relays)
out=$(HC_TERMINAL_ID=$rp "$spawn" --replace --template st-sink "$tmp/prompt.md" 2>&1)
rp2=$(pid_of "$out"); [[ -n $rp2 ]] && echo "$rp2" >>"$made"
hc kill "$rp" >/dev/null 2>&1
relay=$(comm -13 <(echo "$relays_before") <(relays) | head -n1)
[[ -n $relay ]] && echo "$relay" >>"$made"
check "replace: a new relay terminal is started when children were adopted" test -n "$relay"
check "replace: the relay runs relay-notes.sh and is removed when it ends" bash -c "hc get '$relay' --json | jq -e '.rm == true and .keep == false and (.argv | any(endswith(\"/relay-notes.sh\")))'"
sleep 9
check "replace: the blocked note of an adopted child reaches the successor once" eq "$(notes "$rp2" "$rc1" tsp-rchild 'is blocked')" 1
hc kill "$rc1" >/dev/null 2>&1
sleep 5
check "replace: the exit note of an adopted child reaches the successor once" eq "$(notes "$rp2" "$rc1" tsp-rchild exited)" 1
check "replace: the delivered exit note is recorded on the child (work.relayed)" bash -c "for _ in 1 2 3 4 5; do [[ \$(hc get $rc1 --json | jq -r '.labels[\"work.relayed\"] // empty') == exit ]] && exit 0; sleep 1; done; exit 1"
# A second replace while the child is finished and its first relay is still waiting out its idle time: a new relay must not send the exit note again.
rc2=$(hc run --bg --keep --parent "$rp2" --outlive-parent --label "work.parent=$rp2" --name tsp-rchild2 -- sleep 600 | jq -r .address); echo "$rc2" >>"$made"
out=$(HC_TERMINAL_ID=$rp2 "$spawn" --replace --template st-sink "$tmp/prompt.md" 2>&1)
rp3=$(pid_of "$out"); [[ -n $rp3 ]] && echo "$rp3" >>"$made"
hc kill "$rp2" >/dev/null 2>&1
sleep 5
check "second replace: the finished child's exit note is not sent again to the new successor" eq "$(notes "$rp3" "$rc1" tsp-rchild exited)" 0
# The relay starts only once for two replaces in a row, and a relay that lost its program is not mistaken for a live one.
check "second replace: at most one relay is live" bash -c "[[ \$(for t in \$(hc ls --json | jq -r '.terminals[].address'); do hc get \$t --json | jq -r 'select(.labels[\"work.role\"] == \"relay\") | .address'; done | wc -l) -le 1 ]]"
for t in $(relays); do hc kill "$t" >/dev/null 2>&1; done # the next checks run their own relays
# A successor change while a child stays blocked: the new successor hears about it too (the key includes the target).
rb=$(mk tsp-rb -- sleep 600)
rbs1=$(mk tsp-rbs1 -- sleep 600)
rbs2=$(mk tsp-rbs2 -- sleep 600)
rbw=$(hc run --bg --keep --parent "$rb" --outlive-parent --label "work.parent=$rbs1" --name tsp-rbw -- "$tmp/blocker.sh" | jq -r .address); echo "$rbw" >>"$made"
hc kill "$rb" >/dev/null 2>&1
rbr=$(hc run --bg --rm --no-parent --no-notify --outlive-parent --name tsp-rbrelay --label work.role=relay -- env RELAY_POLL=1 RELAY_IDLE=30 "$skills/spawn/scripts/relay-notes.sh" | jq -r .address); echo "$rbr" >>"$made"
sleep 8
check "successor change: the first target hears the blocked note" eq "$(notes "$rbs1" "$rbw" tsp-rbw 'is blocked')" 1
hc label "$rbw" "work.parent=$rbs2" >/dev/null
sleep 4
check "successor change: the second target hears it too" eq "$(notes "$rbs2" "$rbw" tsp-rbw 'is blocked')" 1
hc kill "$rbw" >/dev/null 2>&1
# A worker that blocks, works, then blocks again: the successor hears both blocks, and the relay screen shows no sed error.
hc kill "$rbr" >/dev/null 2>&1 # the earlier relay would also relay this worker; one relay at a time is the real setup
cat >"$tmp/reblocker.sh" <<'EOS'
#!/usr/bin/env bash
printf '\033]7501;state=idle\007'
sleep 4
printf '\033]7501;state=blocked\007'
sleep 8
printf '\033]7501;state=working\007'
sleep 16
printf '\033]7501;state=blocked\007'
exec sleep 600
EOS
chmod +x "$tmp/reblocker.sh"
rr=$(mk tsp-rr -- sleep 600)
rrs=$(mk tsp-rrs -- sleep 600)
rrw=$(hc run --bg --keep --parent "$rr" --outlive-parent --label "work.parent=$rrs" --name tsp-rrw -- "$tmp/reblocker.sh" | jq -r .address); echo "$rrw" >>"$made"
hc kill "$rr" >/dev/null 2>&1
rrr=$(hc run --bg --rm --no-parent --no-notify --outlive-parent --name tsp-rrrelay --label work.role=relay -- env RELAY_POLL=1 RELAY_IDLE=30 "$skills/spawn/scripts/relay-notes.sh" | jq -r .address); echo "$rrr" >>"$made"
sleep 40 # each relay poll walks every live terminal, so the working window must outlast a slow poll
check "re-block: the successor gets exactly 2 blocked notes for one worker" eq "$(notes "$rrs" "$rrw" tsp-rrw 'is blocked')" 2
check "re-block: the relay screen shows no sed error" bash -c "! hc read '$rrr' --lines 0 | grep -qi 'sed\\|unused label'"
hc kill "$rrw" >/dev/null 2>&1
hc kill "$rrr" >/dev/null 2>&1
# The relay ends by itself RELAY_IDLE seconds after the last adopted child is gone; the adopted children of the earlier checks go first.
for t in $g1 $g2 $rc2; do hc kill "$t" >/dev/null 2>&1; done
rbi=$(hc run --bg --rm --no-parent --no-notify --outlive-parent --name tsp-rbidle --label work.role=relay -- env RELAY_POLL=1 RELAY_IDLE=3 "$skills/spawn/scripts/relay-notes.sh" | jq -r .address); echo "$rbi" >>"$made"
check "relay: ends after RELAY_IDLE with no adopted child live (each poll walks every terminal, so allow time)" bash -c "for _ in \$(seq 1 90); do hc get '$rbi' --json 2>/dev/null | jq -e '.state == \"live\"' >/dev/null || exit 0; sleep 1; done; exit 1"
hc kill "$rbr" >/dev/null 2>&1
# ensure-relay.sh starts a relay when an adopted child is live and none is, so a relay lost to a core restart comes back.
er=$skills/spawn/scripts/ensure-relay.sh
for t in $(relays); do hc kill "$t" >/dev/null 2>&1; done
check "ensure-relay: starts nothing when no adopted child is live" eq "$("$er" 2>&1)" ""
ea=$(mk tsp-ea -- sleep 600)
es=$(mk tsp-es -- sleep 600)
ec=$(hc run --bg --keep --parent "$ea" --outlive-parent --label "work.parent=$es" --name tsp-ec -- sleep 600 | jq -r .address); echo "$ec" >>"$made"
out=$("$er" 2>&1); er1=${out#started }; echo "$er1" >>"$made"
check "ensure-relay: an adopted child with no relay live starts one" bash -c "[[ '$out' == 'started t'* ]] && hc get '$er1' --json | jq -e '.labels[\"work.role\"] == \"relay\" and .rm == true and .keep == false and (.argv | any(endswith(\"/relay-notes.sh\"))) and (.argv | any(startswith(\"RELAY_LOCK=\")))'"
check "ensure-relay: a second call starts none while that relay is live" eq "$("$er" 2>&1)" ""
waitgone() { for _ in $(seq 1 20); do [[ $(hc get "$1" --json 2>/dev/null | jq -r '.state // empty') == live ]] || return 0; sleep 0.5; done; return 1; }
newrelay() { for _ in $(seq 1 40); do r=$(relays | grep -vxF -f <(printf '%s\n' "$@") | head -n1); [[ -n $r ]] && { echo "$r" >>"$made"; echo "$r"; return 0; }; sleep 0.5; done; return 1; }
hc kill "$er1" >/dev/null 2>&1; waitgone "$er1"
HC_TERMINAL_ID=$ec "$here/../bin/work-msg" parent -- hello >/dev/null 2>&1
check "work-msg: a message from an adopted child starts a relay when none is live" newrelay "$er1"
for t in $(relays); do hc kill "$t" >/dev/null 2>&1; waitgone "$t"; done

hk=$(mk tsp-hk -- sh -c "echo '{\"session_id\":\"hk-1\"}' | '$hook'; exec sleep 600")
check "hook: a session start starts a relay when an adopted child is live and none is" newrelay "$er1"
for t in $(relays); do hc kill "$t" >/dev/null 2>&1; waitgone "$t"; done
hc kill "$hk" >/dev/null 2>&1
# A relay at its idle end takes the start lock and looks once more: a child adopted while it waits for the lock keeps it running.
hc kill "$ec" >/dev/null 2>&1
lk=$tmp/relay-lock && mkdir "$lk"
rl=$(hc run --bg --rm --no-parent --no-notify --outlive-parent --name tsp-rlock --label work.role=relay -- env RELAY_POLL=1 RELAY_IDLE=1 RELAY_LOCK="$lk" RELAY_LOCK_WAIT=600 "$skills/spawn/scripts/relay-notes.sh" | jq -r .address); echo "$rl" >>"$made"
sleep 10 # past its idle time, it now waits for the lock this test holds
check "relay end: an idle relay waits for the start lock" bash -c "hc get '$rl' --json | jq -e '.state == \"live\"'"
ec2=$(hc run --bg --keep --parent "$ea" --outlive-parent --label "work.parent=$es" --name tsp-ec2 -- sleep 600 | jq -r .address); echo "$ec2" >>"$made"
rmdir "$lk"
sleep 6
check "relay end: a child adopted while it waited keeps it running as the relay" bash -c "hc get '$rl' --json | jq -e '.state == \"live\" and .labels[\"work.role\"] == \"relay\"'"
check "relay end: the lock is released" test ! -e "$lk"
hc kill "$ec2" >/dev/null 2>&1
check "relay end: with no adopted child left it ends" waitgone "$rl"
hc kill "$rl" >/dev/null 2>&1
# A parent renames its child without a restart; the label is what the agents list and a successor read.
"$skills/spawn/scripts/label-self.sh" --terminal "$pc2" renamed-again >/dev/null 2>&1
check "label-self --terminal: renames another session's work.name" eq "$(label "$pc2" work.name)" renamed-again
# A top-level session replacing itself gets no parent; neither does one whose parent is gone.
tt=$(hc run --bg --keep --no-parent --name tsp-top -- sleep 600 | jq -r .address); echo "$tt" >>"$made"
out=$(HC_TERMINAL_ID=$tt "$spawn" --replace --template st-dump --env "OUTFILE=$tmp/p3.out" --env X=1 "$tmp/prompt.md" 2>&1)
t2=$(pid_of "$out"); [[ -n $t2 ]] && echo "$t2" >>"$made"
check "replace, top level: the successor has no parent" bash -c "[[ -z \$(hc get $t2 --json | jq -r '.parent // empty') && -z \$(hc get $t2 --json | jq -r '.labels[\"work.parent\"] // empty') ]]"
orph=$(hc run --bg --keep --no-parent --name tsp-orph --label work.parent=t-gone -- sleep 600 | jq -r .address); echo "$orph" >>"$made"
out=$(HC_TERMINAL_ID=$orph "$spawn" --replace --template st-dump --env "OUTFILE=$tmp/p4.out" --env X=1 "$tmp/prompt.md" 2>&1)
o2=$(pid_of "$out"); [[ -n $o2 ]] && echo "$o2" >>"$made"
check "replace, parent gone: the successor has no parent" bash -c "[[ -n '$o2' && -z \$(hc get $o2 --json | jq -r '.parent // empty') ]]"
unset HC_TERMINAL_ID

template st-claude-late "env FAKE_LATE=1 WRONGKEY_FILE=$tmp/wrongkey-late $here/fake-claude.sh"
export HC_TERMINAL_ID=$mm
out=$(SPAWN_SETTLE=40 "$spawn" --template st-claude-late --name tcl --role worker --project tsx "$tmp/prompt.md" 2>&1)
rc=$?
w=$(sed -n 's/^target=\([^ ]*\) .*/\1/p' <<<"$out")
[[ -n $w ]] && echo "$w" >>"$made"
check "claude offer after the first task: spawn exits 0 before the offer" eq "$rc" 0
for _ in $(seq 40); do grep -q 'answered, task' <<<"$(hc read "$w" --lines 0)" && break; sleep 0.5; done
check "claude offer after the first task: the watcher answers it with Down and Enter" bash -c "hc read '$w' --lines 0 | grep -q 'answered, task'"
check "claude offer after the first task: no wrong key was sent" bash -c "[[ ! -e '$tmp/wrongkey-late' ]]"
unset HC_TERMINAL_ID

echo "$((total - fails)) of $total checks passed"
[[ $fails -eq 0 ]]
