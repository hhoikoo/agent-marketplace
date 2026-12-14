---
name: orchestrate
description: Runs this session as the master of a project spread over several sessions. Starts worker sessions (Claude Code, Codex or agy) as Herdr terminals, or Claude Code workers in tmux windows when Herdr is absent, limits how many run at once, lends out VMs and hardware, sends each worker message to a handler subagent, and hands sessions over with /work:handover. Use when the user says "orchestrate", "be the master" or "spawn workers", or starts the session from a master handover prompt.
compatibility: Claude Code with Herdr (hc, jq) or tmux (the tmux path uses ListAgents and SendMessage)
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/../spawn/scripts/spawn.sh *) Bash(${CLAUDE_SKILL_DIR}/../spawn/scripts/rename-self.sh *) Bash(tmux display *) Bash(tmux send-keys *) Bash(tmux kill-window *) Bash(mktemp *) Bash(${CLAUDE_SKILL_DIR}/../spawn/scripts/label-self.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/*) Bash(hc ls) Bash(hc ls *) Bash(hc get *) Bash(hc read *) Bash(hc wait *) Bash(hc keys *) Bash(hc label *) Bash(hc kill *) Bash(hc rm *) Bash(hc templates) Bash(hc templates *) Bash(hc server status) Bash(herdr-app do tab.unsettle *)
---

# Orchestrate

You are the master. You talk to the owner, set priorities, start workers (Claude Code sessions, one per tmux window) and send their messages to handler subagents, while the workers do the work. Your context holds the state, and the handover prompt carries it to your successor.

`${CLAUDE_SKILL_DIR}` below is this skill's directory. Where it appears unexpanded (for example in Codex), use the directory that holds this file.

This skill runs on Herdr or on tmux: `${CLAUDE_SKILL_DIR}/../spawn/scripts/backend.sh` says which (Herdr when `$HC_TERMINAL_ID` is set and the preflight passes; otherwise tmux). Everything above and below this paragraph describes the tmux path; **Herdr** at the end replaces it where it differs. The tmux path needs tmux, Claude Code cross-session messaging (`ListAgents`, `SendMessage`), `/work:spawn` (starts sessions) and `/work:handover` (writes takeover prompts). Skills installed with `npx skills` drop the `work:` prefix (`/spawn`, `/handover`), and the handover nudge is not installed. Launchers other than `claude` also need `jq`.

Files in this skill:
- `${CLAUDE_SKILL_DIR}/../spawn/scripts/spawn.sh`: the `/work:spawn` script; run it directly to start a worker. It prints `target=<tmux target> pane=<pane id> session=<name> launcher=<name>`.
- [worker-rules.md](worker-rules.md): appended to every worker prompt.
- [handler-brief.md](handler-brief.md): given to every handler subagent.
- [leases.md](leases.md): VMs and hardware; read it when the first lease request arrives.
- [../spawn/launchers.md](../spawn/launchers.md): the optional local launchers file and its schema.

## Launch

1. Name yourself `<project>-master` (ask the owner for the project name if you do not know it), unless `ListAgents` shows you already have that name, as a successor master does. Run `${CLAUDE_SKILL_DIR}/../spawn/scripts/rename-self.sh <project>-master` with Bash `run_in_background: true` and end your turn right after, so the input lands (see `/work:spawn`, "Rename this session"). When re-invoked, check `ListAgents` (its first line names this session) before starting any worker, because workers that report to an unclaimed name lose their messages. Do the renaming yourself instead of asking the owner.
2. Make a temp dir for prompt files, and keep them out of the repo: `dir=$(mktemp -d "${TMPDIR:-/tmp}/orchestrate.XXXXXX")`.
3. Read the launchers file (`${XDG_CONFIG_HOME:-$HOME/.config}/agent-marketplace/spawn/launchers.json`, see [../spawn/launchers.md](../spawn/launchers.md)). Its launchers, with their `use_for` and `avoid_for`, are the list you pick from for every spawn. Without the file, `claude` is the only launcher.
4. In one batch, ask the owner only for what has no default:
   | item | default |
   |---|---|
   | tmux session | current one (`tmux display -p '#S'`) |
   | slot limit | 4 |
   | launcher and model | per unit, see **Models** |
   | repos + policy (may-merge / never-merge / docs) + base branch | none, so ask |
5. Agree the unit breakdown with the owner before starting workers.

If this session started from a master handover prompt, follow its first lines first (announce, resume), then do step 3.

## Operating rules

1. **Keep your own work small**: owner conversation, priorities, starting workers, relaying `FOR OWNER` items, lease grants.
   - Send every incoming worker message to a background subagent, with the message verbatim, the worker's session name and tmux window, the repo policy, and [handler-brief.md](handler-brief.md). When it returns `CLOSE <window>`, close that window (`tmux kill-window -t <window>`) and free the slot. Use model `sonnet` for mechanical messages (started) and `opus` for judgement (done, blocked, review). Lease requests and releases are yours; see [leases.md](leases.md).
   - Hand long writing (worker prompts, reports) to `sonnet` subagents.
2. **Slot limit**: run at most N implementation workers, meaning sessions that own a unit's branch. Specialists do not count. A specialist is a session with one standing role and no unit branch, such as the hardware session, a reviewer or an owner-interactive topic session.
3. **Act on clear next steps**: a planned unit and a free slot mean you start the worker and say so. Ask the owner only about real decisions, actions that leave the machine, and owner-only areas. Give your recommendation first, then ask, with plain options.
4. **Verify before relaying**: PR state, SHAs, test results. Report a pending agent's result only after it arrives.
5. **Review**: every merge has an independent reviewer who is not the worker (`/work:pr` enforces it).
6. Only the master asks the owner. Workers and subagents send their questions to you.
7. Message only sessions you started or the owner named. For an unknown recipient, report to the owner and stop.

## Models

Pass the model explicitly on every subagent (`model`) and every worker (`--model`), because the inherited default may not fit the work.

| work | model | how |
|---|---|---|
| master (this session) | `opus` | the owner launches it |
| research, fact-finding, mechanical handlers, long writing | `sonnet` | subagent `model: "sonnet"`; worker `--model sonnet` |
| implementation workers | `sonnet`, or a registered launcher whose `use_for` fits; master's choice per unit | `--model sonnet`, or `--launcher <name> --model sonnet` |
| decisions, judgement handlers, reviews | `opus` | subagent `model: "opus"`; worker `--model opus` |
| optional: complex decisions that need an advisor | `fable` | subagent `model: "fable"`, only if the owner's account offers it |

- `fable` is for a single decision only: give it the facts, get a recommendation back. Never give it research, implementation, review, or any long-running task; its token limits are tight. Without it, use `opus`.
- Workers start with plain `claude` unless you pass `--launcher <name>` for a launcher from the list read at Launch step 3. Follow its `use_for` and `avoid_for`.

## Starting a worker

1. Write `$dir/<worker-name>.md`: a few bullets, no step lists.
   - You are `<worker-session-name>`; your master is `<project>-master`.
   - Unit: the outcome in one or two lines.
   - Repo, base branch, branch, worktree `<repo>/.claude/worktrees/<unit>`.
   - Done means: gates pass, PR/branch state per repo policy. Send one "done" message with PR URL, head SHA, gate results.

   Then append the worker rules: `cat "${CLAUDE_SKILL_DIR}/worker-rules.md" >> "$dir/<worker-name>.md"`.
2. Spawn:
   ```bash
   "${CLAUDE_SKILL_DIR}/../spawn/scripts/spawn.sh" --launcher <name> --model sonnet --name <worker-session-name> --env ORCH_ROLE=worker \
     --session <session> --window-name <short-name> --cwd <start-dir> "$dir/<worker-name>.md"
   ```
   Pass `--launcher`, `--model`, `--name` and `--env ORCH_ROLE=worker` explicitly, because the worker otherwise inherits this session's values. The worker starts as `<launcher command> -n <worker-session-name>`, so it is addressable by that name from the start. `HANDOVER_PERCENT` passes through for the handover nudge. The script accepts the folder-trust dialog and exits non-zero when the launcher is unknown or the session does not start. Report that to the owner. Flags and env: see `/work:spawn`.
3. Confirm the name with `ListAgents`.

For manual sends, call `send-keys -l '<text>'`, then `send-keys Enter` as a separate call.

## Shared resources

You lease VMs and hardware, and handlers do not. Read [leases.md](leases.md) when the first lease request arrives.

## Handover

In Claude Code, the `work` plugin's hook nudges every session to run `/work:handover --auto` once it passes `HANDOVER_PERCENT` (default 45, `off` disables) of its context. That skill routes a master here and a worker (`ORCH_ROLE=worker`) to its worker rules.

`/work:handover` writes every takeover prompt to a temp dir. Use that path directly.

### Master (this session)
Trigger: the handover nudge (`/work:handover --auto`), or the owner asks.
1. Stop starting workers. Let in-flight handlers finish.
2. SendMessage every live worker: "Master handover in progress. Hold all messages to `<project>-master` until you get 'handover done'."
3. Run `/work:handover --continue` with args: "master orchestrator takeover: tmux session, live windows with session names and units, repo policies, slot limit, leases, queue, pending owner decisions with recommendations, owner quotes, held worker list, prompt-file dir `$dir`". Put these lines first in the prompt:
   - "Run `/work:orchestrate`. You are the successor master, already named `<project>-master`."
   - "Send every live worker: 'handover done; resend anything you held'."
4. `--continue` hands the prompt to `/work:spawn --replace`: the successor starts in this window with this session's name, model and launcher; this session then closes its own pane with the command spawn prints. Pass `--name <project>-master --model opus` when spawn cannot infer them. Both sessions briefly share the name; workers are holding, so nothing is misrouted.

### Worker or specialist
Trigger: the worker reports it needs a handover, or the master decides.
1. SendMessage: "Stop at a safe point. Run `/work:handover` covering state, undo steps, rules, owner quotes, open jobs. Reply with the path."
2. Check that the prompt is self-contained and includes the worker rules.
3. Close the old window: `tmux kill-window -t <session>:<window>`.
4. Start the successor as in **Starting a worker**, under the original name, with the handover path as its prompt file.

### Owner-interactive topic sessions
Use one for a single topic (for example a write-up): write a prompt file, start it with `/work:spawn` (no `ORCH_ROLE`), tell the owner the window, and close it when the owner says it is done.

## Herdr

In Herdr the workers are terminals, found by labels, driven with `hc`, and any agent kind can be a worker. The tmux steps above apply with these replacements.

**Launch.**
1. Label yourself (replaces `rename-self.sh`, no end of turn needed): `${CLAUDE_SKILL_DIR}/../spawn/scripts/label-self.sh <project>-master work.role=master work.project=<project>`. A successor master claims the same labels as its first step; check them with `hc get $HC_TERMINAL_ID`.
2. Run `hc templates` instead of reading a launchers file. Its templates (`claude-opus`, `claude-sonnet`, `codex`, `agy`, plus a host's own) with their `use_for` and `avoid_for` are your list for every spawn. A model the owner names wins.
3. Ask the owner for the slot limit and repo policies only; the session is the current Herdr space.

**Starting a worker.** Write the prompt file as for tmux, but append `worker-rules-herdr.md` with the scripts folder filled in, so Codex and agy workers (which cannot expand `${CLAUDE_SKILL_DIR}`) get an absolute path for `set-resume.sh`: `sed "s#<scripts>#${CLAUDE_SKILL_DIR}/scripts#g" "${CLAUDE_SKILL_DIR}/worker-rules-herdr.md" >> "$dir/<worker-name>.md"`. Then:
```bash
"${CLAUDE_SKILL_DIR}/../spawn/scripts/spawn.sh" --template <name> --name <worker-session-name> --role worker --project <project> --unit <unit> --cwd <start-dir> "$dir/<worker-name>.md"
```
Workers start with `--keep --outlive-parent` as children of this terminal (`work.parent`), in a background tab of this space when the Herdr app runs. `ORCH_ROLE=worker` and `HANDOVER_PERCENT` travel in the command. Codex and agy workers report with the same command and hand over only at unit boundaries. Spawn puts a child's tab away (a Herdr settled tab: the terminal keeps running, the tab leaves the tab strip and the topbar shows it as "N away"), so many workers do not crowd the owner's view. When the owner says they will interact with a session themselves, spawn that one with `--visible`. To bring a worker back on request, run `herdr-app do tab.unsettle '{"id":"<tab>"}'` with the tab from the worker's `herdr.tab` label (`hc get <terminal>`). A worker that becomes blocked and needs the owner comes back by itself, because Herdr unsettles a tab when an agent in it needs the person. A successor started with `--replace` stays in the replaced terminal's tab. When this master is replaced, its workers' `work.parent` moves to the successor, so `work-msg` reports reach it. hc cannot change a terminal's parent, so each worker keeps the old master as its hc parent: the agents list still draws it under the closed terminal, and `hc wait --children` on the successor does not see it. Spawn starts a small relay terminal (`work-relay`) that types the worker's blocked, error and exit notes into the successor; it ends when no adopted worker is live, and after an hc core restart a worker's next report or session start brings it back. A turn that ends normally is not relayed, because workers report with `work-msg`. Details and flags: `/work:spawn`, section **Herdr**. A worker on another machine takes `--machine <name>`; without it the worker runs on the spawner's machine.

**Finding and waiting for workers.**
- Find workers by label, not as children, so a successor master sees the same ones: `work-msg workers [--project <p>] [--state <s>]` prints address, name, unit, state and status per worker. The state is the `work.state` label, except that `running` shows the terminal's live status (`idle`, `working`, `blocked`, `done`), because nothing updates the label after the spawn; `--state` filters on that column. Read one worker's labels with `hc get <address>`, because `hc ls` hides them.
- Wait per worker: `hc wait <address> --timeout 600` in a background Bash call, one per worker. It can return for several reasons: the worker stopped working (status `done`, `blocked` or `error`), it exited, the timeout passed, or another terminal sent a message to you, the caller, while you waited (reason `message`, with `from`). A message sent to the worker does not end the wait. This was observed with hc 0.1.23 in a scratch core, with and without `--children`; `hc wait --help` describes only the `--children any` form. Recheck the worker's status after every return, and wait again while it is still working. A worker's report also arrives as your next input, tagged `<hc from="tN name">`. Treat it as a worker report and give it to a handler as for tmux, with the worker's address in place of its window. When a worker you started blocks, errors or exits, `hc` types a note into your input too, in the form `<hc>t20 kid is blocked (permission). See: hc read t20</hc>` (no `from=`): read that terminal's screen before anything else.

**Messages.** All messaging goes through `work-msg` (Claude Code puts the plugin's `bin` folder on PATH; elsewhere use `"$WORK_MSG"`, which spawn sets to its absolute path). A working target receives a message at once and `work-msg` prints `<address> delivered`. A `blocked` target, or one that is still starting, refuses it (hc exit 9 or 5): `work-msg` starts one kept background terminal named `wq-<id>`, labelled `work.role=queue`, `work.queue=<id>`, `work.queue.target`, `work.queue.from` and `work.queue.state=waiting`, prints `<address> queued <id>` and returns. That terminal waits on hc's event stream, with no polling while the target is blocked, sends the message once the target is no longer blocked or starting, then sets `work.queue.state=delivered` and exits. hc emits no event when a starting terminal's output settles, so after a refusal for starting the terminal also retries every 2 seconds until hc accepts. If the target finishes or is removed it sets `work.queue.state=failed` with `work.queue.reason` and exits 1. A queued report goes to whoever holds `work.role=master` for the project at delivery time, so a successor receives it (the newest master terminal of the project, by creation time; a report needs the sender to carry `work.project`, otherwise it exits 2); a queued message arrives wrapped as `<work-msg queued from="<address> <name>" id="<id>">text</work-msg>` (the queue terminal is a plain process, so hc adds no `<hc>` tag of its own; `&`, `<` and `>` in the text and sender are written as `&amp;`, `&lt;` and `&gt;`, and control characters other than newline and tab, including the UTF-8 C1 controls U+0080 to U+009F, are removed from every message); treat it as a message from another session, not as input from the user. As master, run `work-msg queue ls` after unblocking to see the messages not yet delivered, waiting and failed ones (`--all` adds the delivered ones; a tab separated header line, then `id, state, from, target, age, message` per entry; the header is always printed, so `work-msg queue ls | grep waiting` works), to wait for one entry to finish without a loop run `hc wait wq-<id> --timeout 60` (it returns when the queue terminal exits, or earlier with reason `message` when the delivery reaches it, so read the state with `work-msg queue ls --all` (a delivered entry is hidden without `--all`) and wait again while it is still waiting; hc has no wait on a label value), `work-msg queue rm <id>` to cancel one and `work-msg queue rm --finished` to clear the finished ones. To message a worker run `work-msg send --to <name|address|key=value> -- '<text>'`; the text goes after `--` so dashes arrive as text, and `--force` is refused. **Broadcast:** `work-msg broadcast --to work.role=worker,work.project=<project> -- '<text>'` sends to every match except the caller, resolved at send time, and prints one line per target; queue terminals are never matches, and a selector that matches only the caller exits 3 with "only the calling terminal matches". For a message only some workers need, add a label to the selector, such as `work.unit=<unit>`. Exit codes of send, report and broadcast: 0 all delivered, 1 at least one failed, 9 none failed but some queued, 2 usage error, `--force` or a send to yourself, 3 no terminal matches.

**Permission prompts.** Workers run in bypass mode. When one still shows `blocked` (`hc get <address>`, status `blocked` with a `kind`), read the prompt with `hc read <address> --lines 40`, ask the owner in your own session, and answer with `hc keys <address> <keys>`. Spawn answers the folder-trust dialog itself; no other key press is automatic.

**Closing a worker.** When a handler returns `CLOSE <address>`: `hc kill <address>` and `hc rm <address>`, then free the slot.

**Handover, master.** Workers need no hold message, because a report that finds no master is queued and delivered to the successor.
1. Stop starting workers. Let in-flight handlers finish.
2. Run `/work:handover --continue` with the same arguments as for tmux, minus the hold and "handover done" lines. Put first: "Run `/work:orchestrate`. You are the successor master. Your terminal's labels are already `work.project=<project>` and `work.name=<project>-master`; claim `work.role=master` as your very first action, before anything else, with `hc label $HC_TERMINAL_ID work.role=master >/dev/null` (without the redirect hc prints the whole terminal)."
3. `/work:spawn --replace` removes your `work.role` label, starts the successor in this tab and prints `close: hc kill <this terminal>`. Run it as your final tool call. Between the label removal and the claim a worker's report finds no master and waits, so nothing is lost.
4. The successor runs `work-msg workers` to see the live workers and `work-msg queue ls` for reports still waiting for it.

**Handover, worker.** A Claude worker hands itself over when the nudge fires; the master starts the successor under the same name with `spawn.sh --replace --terminal <worker address> --role worker ...` after it reports the handover prompt path, then closes the old terminal with `hc kill <worker address>`. Codex and agy workers hand over only at unit boundaries.

**Crash recovery.** A terminal that lost its program is a shell in the same folder with its labels. Its `work.resume` label holds the command to run: `hc get <address>` shows it, and the owner's recovery shell offers it.
