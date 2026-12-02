#!/usr/bin/env bash
# Tests for the Herdr helper scripts of the work plugin: report.sh (retry, backoff, fallback, pending report), send.sh, broadcast.sh,
# set-resume.sh (plain and wrapper templates), the SessionStart hook (top level, nested, outside
# Herdr), workers.sh (found by label) and spawn-herdr.sh (names, quoting, remote kickoff).
# Needs a scratch Herdr core, set up as in backends.sh; it never touches the default one:
#   export HC_SESSION=<scratch name> XDG_CONFIG_HOME=<short scratch dir>/config XDG_STATE_HOME=... XDG_DATA_HOME=... XDG_CACHE_HOME=...
#   env -u TMUX -u TMUX_PANE hc server start      # also unset CLAUDE_* and HC_* first
#   plugins/work/tests/scripts.sh
# Exit 0 when every check passes. A few tests take several seconds because they wait out the
# backoff of report.sh with a short pause.
set -uo pipefail
: "${HC_SESSION:?set HC_SESSION to a scratch core}" "${XDG_CONFIG_HOME:?set XDG_CONFIG_HOME to the scratch dir}"
unset HC_TERMINAL_ID

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
skills=$here/../skills
hook=$here/../hooks/session-resume.sh
report=$skills/orchestrate/scripts/report.sh
setresume=$skills/orchestrate/scripts/set-resume.sh
workers=$skills/orchestrate/scripts/workers.sh
spawn=$skills/spawn/scripts/spawn.sh
fake=$here/fake-agent.sh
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

# Agents that show a status the way Claude Code does.
cat >"$tmp/blocked-master.sh" <<'EOS'
#!/usr/bin/env bash
# blocked at once; unblocks after $1 seconds (never when $1 is empty), then echoes what it gets
printf '\033]7501;state=blocked\007'
if [[ -n ${1:-} ]]; then sleep "$1"; fi
[[ -n ${1:-} ]] && printf '\033]7501;state=idle\007'
while IFS= read -r line; do printf 'got: %s\n' "$line"; done
EOS
chmod +x "$tmp/blocked-master.sh"

# ---- report.sh --------------------------------------------------------------------------------
rdir=$tmp/reports && mkdir -p "$rdir"
wk=$(mk tsw-worker work.role=worker work.project=tsr -- sleep 600)

# A master that stays blocked: retries back off (pauses 1 s and 2 s), then the fallback runs.
m=$(mk tsw-master work.role=master work.project=tsr -- "$tmp/blocked-master.sh")
sleep 1
t0=$SECONDS
out=$(HC_TERMINAL_ID=$wk REPORT_TRIES=3 REPORT_PAUSE=1 REPORT_DIR=$rdir "$report" "unit done" 2>&1)
rc=$? el=$((SECONDS - t0))
check "report blocked: exits 1 after the fallback" eq "$rc" 1
check "report blocked: backoff waited 1 s then 2 s (elapsed $el s)" bash -c "(( $el >= 3 && $el <= 8 ))"
check "report blocked: file written with the message" grep -qx 'unit done' "$rdir"/report-"$wk"-*.md
check "report blocked: worker labelled reported" eq "$(label "$wk" work.state)" reported
check "report blocked: nothing typed into the master" bash -c "! hc read $m --lines 0 | grep -q 'got:'"
check "report blocked: workers.sh --reported lists it" bash -c "[[ \$(HC_TERMINAL_ID=$m '$workers' tsr --reported | cut -f1) == $wk ]]"
hc kill "$m" >/dev/null 2>&1; hc rm "$m" >/dev/null 2>&1
hc label "$wk" work.state= >/dev/null

# A master that unblocks during the backoff gets the report on a later try and no label is set.
m=$(mk tsw-master2 work.role=master work.project=tsr -- "$tmp/blocked-master.sh" 3)
sleep 1
out=$(HC_TERMINAL_ID=$wk REPORT_TRIES=5 REPORT_PAUSE=1 REPORT_DIR=$rdir "$report" "second report" 2>&1)
rc=$?
check "report unblocks: delivered on a later try" bash -c "[[ $rc -eq 0 && '$out' =~ 'delivered on try '([2-5]) ]]"
sleep 1
check "report unblocks: master received it" bash -c "hc read $m --lines 0 | grep -q 'got: second report'"
check "report unblocks: no reported label" eq "$(label "$wk" work.state)" ""
hc kill "$m" >/dev/null 2>&1; hc rm "$m" >/dev/null 2>&1

# A message that starts with dashes is text, not an option.
m=$(mk tsw-master3 work.role=master work.project=tsr -- "$fake" task)
sleep 1.5
HC_TERMINAL_ID=$wk REPORT_TRIES=2 REPORT_PAUSE=1 "$report" "--- unit done --force" >/dev/null 2>&1
sleep 1
check "report: a message starting with dashes arrives as text" bash -c "hc read $m --lines 0 | grep -qF 'got: --- unit done --force'"
hc kill "$m" >/dev/null 2>&1; hc rm "$m" >/dev/null 2>&1

# Errors other than blocked are not retried. A stub hc makes send fail with exit 4 and counts calls.
stub=$tmp/stub && mkdir -p "$stub"
real_hc=$(command -v hc)
cat >"$stub/hc" <<EOS
#!/usr/bin/env bash
if [[ \$1 == send ]]; then
  echo "\$*" >>"$tmp/sends.log"
  n=\$(wc -l <"$tmp/sends.log")
  if [[ -n \${SEND_OK_FROM:-} && \$n -ge \$SEND_OK_FROM ]]; then exit 0; fi
  exit "\${SEND_RC:-4}"
fi
exec "$real_hc" "\$@"
EOS
chmod +x "$stub/hc"
m=$(mk tsw-master4 work.role=master work.project=tsr -- cat)
: >"$tmp/sends.log"
t0=$SECONDS
PATH=$stub:$PATH HC_TERMINAL_ID=$wk REPORT_TRIES=5 REPORT_PAUSE=5 REPORT_DIR=$rdir "$report" "will fail" >/dev/null 2>&1
rc=$? el=$((SECONDS - t0))
check "report error 4: no retry (1 message send, 1 path send, elapsed $el s)" bash -c "[[ $rc -eq 1 && $(wc -l <"$tmp/sends.log") -eq 2 && $el -lt 5 ]]"
check "report error 4: message went after --" bash -c "grep -q -- ' -- will fail' '$tmp/sends.log'"
hc label "$wk" work.state= >/dev/null

# A path sent after the fallback that succeeds clears the label again (first send blocked, second ok).
: >"$tmp/sends.log"
out=$(PATH=$stub:$PATH SEND_RC=9 SEND_OK_FROM=2 HC_TERMINAL_ID=$wk REPORT_TRIES=1 REPORT_DIR=$rdir "$report" "path only" 2>&1)
rc=$?
check "report path delivered: exit 0" eq "$rc" 0
check "report path delivered: reported label cleared" eq "$(label "$wk" work.state)" ""
check "report path delivered: pending path cleared" eq "$(label "$wk" work.report)" ""

hc kill "$m" >/dev/null 2>&1; hc rm "$m" >/dev/null 2>&1 # the stub tests are done with their master
# An undelivered report stays pending, and the next delivered message carries its path.
: >"$tmp/sends.log"
rm -f "$rdir"/*
PATH=$stub:$PATH SEND_RC=9 HC_TERMINAL_ID=$wk REPORT_TRIES=1 REPORT_DIR=$rdir "$report" "first report" >/dev/null 2>&1
pend=$(label "$wk" work.report)
check "report pending: label names the report file" bash -c "[[ $(label "$wk" work.state) == reported && -f '$pend' ]] && grep -qx 'first report' '$pend'"
PATH=$stub:$PATH SEND_RC=9 HC_TERMINAL_ID=$wk REPORT_TRIES=1 REPORT_DIR=$rdir "$report" "failed again" >/dev/null 2>&1
check "report pending: a failed send keeps the label and the pointer" bash -c "[[ $(label "$wk" work.state) == reported ]] && grep -q -- 'failed again' '$(label "$wk" work.report)' && grep -qF -- '$pend' '$(label "$wk" work.report)'"
pend=$(label "$wk" work.report)
m5=$(mk tsw-master5 work.role=master work.project=tsr -- "$fake" task)
sleep 1.5
HC_TERMINAL_ID=$wk REPORT_TRIES=2 REPORT_PAUSE=1 REPORT_DIR=$rdir "$report" "later report" >/dev/null 2>&1
rc=$?
sleep 1
check "report pending: delivered, exit 0" eq "$rc" 0
check "report pending: the message carries the earlier report path" bash -c "hc read $m5 --lines 0 | tr -d '\n' | grep -qF -- 'later report (earlier undelivered report: $pend'"
check "report pending: both labels cleared after delivery" bash -c "[[ -z '$(label "$wk" work.state)' && -z '$(label "$wk" work.report)' ]]"
hc kill "$m5" >/dev/null 2>&1; hc rm "$m5" >/dev/null 2>&1
m5=$(mk tsw-master6 work.role=master work.project=tsr -- "$fake" task)
sleep 1.5
HC_TERMINAL_ID=$wk REPORT_TRIES=2 REPORT_PAUSE=1 REPORT_DIR=$rdir "$report" "clean report" >/dev/null 2>&1
sleep 1
check "report without a pending one: message has no earlier path" bash -c "hc read $m5 --lines 0 | grep -q 'got: clean report' && ! hc read $m5 --lines 0 | grep -q 'earlier undelivered'"
hc kill "$m5" >/dev/null 2>&1; hc rm "$m5" >/dev/null 2>&1

# ---- send.sh ----------------------------------------------------------------------------------
send=$skills/orchestrate/scripts/send.sh
sm=$(mk tsw-smaster -- "$fake" task)
sleep 1.5
check "send.sh: delivers a message that starts with dashes as text" bash -c "'$send' $sm '--- hello --force' && sleep 1 && hc read $sm --lines 0 | grep -qF 'got: --- hello --force'"
: >"$tmp/sends.log"
check "send.sh: passes the target and the message after --" bash -c "PATH=$stub:\$PATH SEND_RC=0 '$send' tX 'hi there'; grep -qx 'send tX -- hi there' '$tmp/sends.log'"
check "send.sh: --force before the target is refused" bash -c "! '$send' --force $sm hi 2>/dev/null"
check "send.sh: --force as the target is refused" bash -c "[[ \$('$send' --force hi >/dev/null 2>&1; echo \$?) -eq 2 ]]"
check "send.sh: --force as the message is refused" bash -c "[[ \$('$send' $sm --force >/dev/null 2>&1; echo \$?) -eq 2 ]]"
check "send.sh: an extra option is refused" bash -c "[[ \$('$send' $sm hi -f >/dev/null 2>&1; echo \$?) -eq 2 ]]"
check "send.sh: no arguments is a usage error" bash -c "[[ \$('$send' >/dev/null 2>&1; echo \$?) -eq 2 ]]"
: >"$tmp/sends.log"
PATH=$stub:$PATH "$send" --force tY hi >/dev/null 2>&1
check "send.sh: a refused attempt never reaches hc" bash -c "[[ ! -s '$tmp/sends.log' ]]"
hc kill "$sm" >/dev/null 2>&1; hc rm "$sm" >/dev/null 2>&1
hc kill "$m" >/dev/null 2>&1; hc rm "$m" >/dev/null 2>&1
hc kill "$wk" >/dev/null 2>&1; hc rm "$wk" >/dev/null 2>&1

# ---- broadcast.sh -----------------------------------------------------------------------------
bc=$skills/orchestrate/scripts/broadcast.sh
b1=$(mk tsb-w1 work.role=worker work.project=tsb -- "$fake" task)
b2=$(mk tsb-w2 work.role=worker work.project=tsb -- "$fake" task)
b3=$(mk tsb-blocked work.role=worker work.project=tsb -- "$tmp/blocked-master.sh")
b4=$(mk tsb-other work.role=worker work.project=tsb-other -- "$fake" task)
bm=$(mk tsb-master work.role=master work.project=tsb -- "$fake" task)
sleep 1.5
out=$("$bc" work.role=worker,work.project=tsb '--- all hands --force' 2>&1)
rc=$?
sleep 1
check "broadcast: two workers delivered, one blocked: exit 9" eq "$rc" 9
check "broadcast: report names each target" bash -c "grep -qx '$b1 delivered' <<<'$out' && grep -qx '$b2 delivered' <<<'$out' && grep -qx '$b3 blocked' <<<'$out'"
check "broadcast: a message starting with dashes arrives as text in both workers" bash -c "hc read $b1 --lines 0 | grep -qF 'got: --- all hands --force' && hc read $b2 --lines 0 | grep -qF 'got: --- all hands --force'"
check "broadcast: other project and the master got nothing" bash -c "! hc read $b4 --lines 0 | grep -q 'got:' && ! hc read $bm --lines 0 | grep -q 'got:'"
check "broadcast: the blocked worker got nothing" bash -c "! hc read $b3 --lines 0 | grep -q 'got:'"
out=$(HC_TERMINAL_ID=$b1 "$bc" work.role=worker,work.project=tsb 'second' 2>&1)
sleep 1
check "broadcast: the caller is excluded" bash -c "! grep -q '$b1' <<<'$out' && grep -qx '$b2 delivered' <<<'$out' && ! hc read $b1 --lines 0 | grep -q 'got: second'"
out=$("$bc" work.role=worker,work.project=tsb,work.state=nothing 'x' 2>&1)
rc=$?
check "broadcast: an empty match is an error (exit 3, clear message)" bash -c "[[ $rc -eq 3 && '$out' == *'no terminal matches'* ]]"
out=$(HC_TERMINAL_ID=$bm "$bc" work.role=master,work.project=tsb 'x' 2>&1)
rc=$?
check "broadcast: matching only the caller is an empty match" eq "$rc" 3
hc kill "$b3" >/dev/null 2>&1; hc rm "$b3" >/dev/null 2>&1
out=$("$bc" work.role=worker,work.project=tsb 'all fine' 2>&1)
rc=$?
check "broadcast: all delivered: exit 0" eq "$rc" 0
: >"$tmp/sends.log"
PATH=$stub:$PATH SEND_RC=4 "$bc" work.role=worker,work.project=tsb 'will fail' >"$tmp/bc.out" 2>&1
rc=$?
check "broadcast: a failed send is reported and exits 1" bash -c "[[ $rc -eq 1 ]] && grep -q 'failed (4)' '$tmp/bc.out' && grep -q -- ' -- will fail' '$tmp/sends.log'"
for bad in "--force x" "x --force" "work.role=worker -f" "--label y"; do
  : >"$tmp/sends.log"
  # shellcheck disable=SC2086
  PATH=$stub:$PATH "$bc" $bad >/dev/null 2>&1
  rc=$?
  check "broadcast: refuses '$bad' with exit 2 and no send" bash -c "[[ $rc -eq 2 && ! -s '$tmp/sends.log' ]]"
done
check "broadcast: a selector without key=value is a usage error" bash -c "[[ \$('$bc' worker hi >/dev/null 2>&1; echo \$?) -eq 2 ]]"
check "broadcast: no arguments is a usage error" bash -c "[[ \$('$bc' >/dev/null 2>&1; echo \$?) -eq 2 ]]"
for t in "$b1" "$b2" "$b4" "$bm"; do hc kill "$t" >/dev/null 2>&1; hc rm "$t" >/dev/null 2>&1; done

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

# ---- workers.sh: found by label ---------------------------------------------------------------
a=$(mk tsl-a work.role=worker work.project=tsx work.name=tsx-a work.unit=u1 -- sleep 600)
b=$(mk tsl-b work.role=worker work.project=tsx work.name=tsx-b work.unit=u2 work.state=reported -- sleep 600)
c=$(mk tsl-c work.role=worker work.project=tsy work.name=tsy-c -- sleep 600)
mm=$(mk tsl-m work.role=master work.project=tsx work.name=tsx-master -- sleep 600)
check "workers: project filter lists its workers only, not the master" eq "$("$workers" tsx | cut -f1 | sort | tr '\n' ,)" "$(printf '%s\n' "$a" "$b" | sort | tr '\n' ,)"
check "workers: name, unit and state columns" eq "$("$workers" tsx | grep "^$b" | cut -f2-4)" "$(printf 'tsx-b\tu2\treported')"
check "workers: --reported lists only the reported one" eq "$("$workers" tsx --reported | cut -f1)" "$b"
check "workers: defaults to the caller's own project" eq "$(HC_TERMINAL_ID=$mm "$workers" | cut -f1 | sort | tr '\n' ,)" "$(printf '%s\n' "$a" "$b" | sort | tr '\n' ,)"
check "workers: another project is separate" eq "$("$workers" tsy | cut -f1)" "$c"

# ---- spawn-herdr.sh ---------------------------------------------------------------------------
# Names: ten live terminals already use the name, so the next free number is 11, not the old name.
for n in "" -2 -3 -4 -5 -6 -7 -8 -9 -10; do mk "tsn$n" -- sleep 600 >/dev/null; done
cat >"$tmp/env-dump.sh" <<'EOS'
#!/usr/bin/env bash
printf '%s' "$X" >"$OUTFILE"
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
unset HC_TERMINAL_ID

# Remote kickoff, with a stub hc that records what spawn-herdr.sh would run on another machine.
cat >"$stub/hc" <<EOS
#!/usr/bin/env bash
case \$1 in
  file) shift; echo "file \$*" >"$tmp/remote-call"; cat >"$tmp/remote-copy"; [[ -z \${COPY_FAILS:-} ]]; exit \$? ;;
  run) printf '%s\0' "\$@" >"$tmp/run-args"; echo '{"address":"t99"}' ;;
  get) echo '{"state":"live","status":{"state":"idle"},"labels":{}}' ;;
  label | keys) : ;;
  read) echo ;;
  *) exec "$real_hc" "\$@" ;;
esac
EOS
printf -- '---\nthis prompt starts with dashes\n' >"$tmp/dash.md"
last_arg() { tr '\0' '\n' <"$tmp/run-args" | tail -n 1; }
PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/dash.md" >/dev/null 2>&1
kick=$(last_arg)
check "remote: prompt copied to the machine with hc file write" bash -c "grep -q -- '--on box /tmp/work-prompt-' '$tmp/remote-call' && grep -qx -- '---' '$tmp/remote-copy'"
check "remote: kickoff names the copy and does not start with a dash" bash -c "[[ '$kick' == Read\ /tmp/work-prompt-*\ and\ follow\ it\ exactly. ]]"
COPY_FAILS=1 PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/dash.md" >/dev/null 2>&1
check "remote copy fails: inline prompt starts with a word, not dashes" bash -c "tr '\\0' '\\n' <'$tmp/run-args' | grep -qx 'Your task:'"
head -c 120000 /dev/zero | tr '\0' 'a' >"$tmp/big.md"
COPY_FAILS=1 PATH=$stub:$PATH "$here/../skills/spawn/scripts/spawn-herdr.sh" --template st-dump --name tsr --machine box "$tmp/big.md" >/dev/null 2>&1
rc=$?
check "remote copy fails and prompt too long: spawn refuses" eq "$rc" 1

# Codex startup dialogs: spawn answers hooks review and the update prompt with Esc and the model notice with "Use existing model", and answers nothing else; a start-up that never ends leaves the terminal with work.state=stalled and a non-zero exit.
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
unset HC_TERMINAL_ID

echo "$((total - fails)) of $total checks passed"
[[ $fails -eq 0 ]]
