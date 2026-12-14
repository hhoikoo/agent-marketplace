---
name: spawn
description: Starts a fresh agent session in Herdr (or in tmux when Herdr is absent) and hands it a prompt file, either as a new background tab or window or replacing this session in place (this session then closes its own terminal or pane). Handles how a session starts, not what it is told. Use when asked to spawn, start or relaunch a session from a prompt file, or when another skill (handover --continue, orchestrate) needs a session started.
argument-hint: "[--replace] [options] <prompt-file>"
compatibility: Claude Code with Herdr (hc, jq) or tmux
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/spawn.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/rename-self.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/label-self.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/backend.sh *) Bash(tmux display *) Bash(tmux capture-pane *) Bash(tmux kill-pane *) Bash(hc get *) Bash(hc read *) Bash(hc kill *) Bash(hc label *)
---

# Spawn

`${CLAUDE_SKILL_DIR}` below is this skill's directory. Where it appears unexpanded (for example in Codex), use the directory that holds this file.

Start a session with `${CLAUDE_SKILL_DIR}/scripts/spawn.sh` from `$ARGUMENTS`. The prompt file holds what the session should do; this skill only decides how it starts. It runs on one of two backends, chosen by `${CLAUDE_SKILL_DIR}/scripts/backend.sh`:

| backend | chosen when | needs |
|---|---|---|
| Herdr | `$HC_TERMINAL_ID` is set, `hc --version` is inside the tested range and the template exists | `hc`, `jq` |
| tmux | `$TMUX_PANE` is set and Herdr was not chosen | tmux; launchers other than `claude` also need `jq` |

When `$HC_TERMINAL_ID` is set but the preflight fails (untested `hc`, missing template), the script falls back to tmux and prints one line saying why; tell the user that line. With neither variable set the script exits non-zero. Everything below describes the tmux path unless it says Herdr; see **Herdr** for the other.

| mode | flag | what happens |
|---|---|---|
| new window | (default) | new window in the current tmux session (`--session`, `--window-name` to change) |
| replace | `--replace` | splits this pane (`$TMUX_PANE`, or `--pane`) and starts the new session there, which leaves this pane alone; this session closes the pane itself as its last step |

## Inheritance

The new session copies this one unless a flag overrides it:

| what | default | override |
|---|---|---|
| name (`-n`) | `$SPAWN_NAME`; pass `--name` from `ListAgents` (its first line names this session) when this session has a name | `--name` |
| model | `$SPAWN_MODEL`; if unset and the launcher is `claude`, pass your own model ID | `--model` |
| launcher | `$SPAWN_LAUNCHER`, else `claude` | `--launcher`, see [launchers.md](launchers.md) |
| start dir | this pane's directory | `--cwd` |
| env | `ORCH_ROLE`, `HANDOVER_PERCENT` when set | `--env K=V` (repeatable) |

The script exports `SPAWN_NAME`, `SPAWN_MODEL` and `SPAWN_LAUNCHER` to the new session, so its own successor inherits them. Pass a flag only for what the user asked to change.

## Steps

1. Work out the flags (above). Check that the prompt file exists and is self-contained, because the new session starts cold. In replace mode, first finish everything else this session still has to do: notes, messages, and background tasks (Bash `run_in_background`; wait for them or stop them).
2. Run the script. It passes the kickoff line ("Read <prompt-file> and follow it exactly.") as the launcher's positional prompt, so the session starts with it already submitted. It watches the pane until the session shows that prompt (up to `SPAWN_SETTLE` seconds), accepts the folder-trust dialog if one appears, and prints `target=<tmux target> pane=<pane id> session=<name> launcher=<name>`, and in replace mode a second line `close: tmux kill-pane -t <pane>`.
3. On a non-zero exit (unknown launcher, session exited at launch or never showed its prompt, trust dialog not accepted), report the message and stop. In replace mode, leave the replaced pane open and do not run a close command.
4. New window: confirm with `ListAgents` that the name is listed (a session held by a dialog never registers; if it is missing, look at the pane with `tmux capture-pane -p -t <pane>`), then tell the user the target. Replace: write one line saying the successor is taking over, then run the `close:` command as your final tool call, with nothing after it.

Closing the pane ends this session in the middle of its turn: anything still running is killed and this turn's Stop hooks do not run, while SessionEnd hooks still run to completion. With `--pane` naming another pane, the `close:` command closes that other pane: the caller runs it, and the session in that pane is cut off mid-turn.

Start-up check env: `SPAWN_SETTLE`, seconds to wait for the session to show its prompt (default 60); `SPAWN_TRUST_ACCEPT=0`, stop at the folder-trust dialog for the user to answer instead of accepting it.

## Rename this session

Sessions started here are named at launch. To rename the current session (for example one the user started), run `${CLAUDE_SKILL_DIR}/scripts/rename-self.sh <name>` with Bash `run_in_background: true`, then end your turn right away: it types `/rename <name>` into this pane after `SPAWN_RENAME_DELAY` seconds (default 8), which only lands while you are idle. When re-invoked, confirm the name with `ListAgents`. Do the renaming yourself instead of asking the user.

## Herdr

In a Herdr terminal the same `spawn.sh` command starts the session as a Herdr terminal (`spawn-herdr.sh`). The flags are the same except for these:

| flag | meaning |
|---|---|
| `--template <name>` | an `hc` template (`claude-opus`, `claude-sonnet`, `codex`, `agy`, or a host's own); the template's command fixes the model, so `--model` only picks the default (`sonnet` or `haiku` gives `claude-sonnet`, anything else `claude-opus`). `--launcher <name>` is accepted as the same thing. Pick one with `hc templates`, following its `use_for` and `avoid_for` |
| `--role`, `--project`, `--unit` | labels `work.role` (default `$ORCH_ROLE`), `work.project` (default: this terminal's label), `work.unit` |
| `--machine <name>` | run on a Herdr machine; default: the machine of the spawning session (`local` also means that machine). On another machine the prompt file is copied there with `hc file write` and the first task names the copy; if the copy fails, the prompt text itself is the first task (up to 100000 bytes) |
| `--tab-name <name>` | tab name (default: the session name) |
| `--visible` | keep a child's tab in the tab strip. Without it a child's tab is put away (a Herdr settled tab) once it is placed: its terminals keep running, it leaves the tab strip (the topbar counts it as "N away"), and Herdr brings it back by itself when an agent in it needs the person. Putting away acts only when the Herdr app is running and the tab exists, after the owner's space and tab are shown again; a stalled start is never put away, so the owner sees it. Use `--visible` when the owner will work in the session themselves. Bring a tab back with `tab.unsettle` (`herdr-app do tab.unsettle '{"id":"<tab>"}'`, the tab is the terminal's `herdr.tab` label). `--away` is accepted and is the default. tmux ignores both |
| `--independent` | start a session of its own instead of a child: no parent, and its tab stays visible. Use it when the user asks for a separate session that does not report back here |
| `--replace`, `--terminal <t>` | take over this terminal (or `<t>`) instead of opening a new tab |

How a Herdr session starts:
- The session is a kept terminal (`--keep`) started with `hc run --bg`, with the kickoff ("Read <prompt-file> and follow it exactly.") as its first task, and `--outlive-parent`, so it survives its parent's handover.
- The session is a child of this terminal unless `--independent` is given: hc records this terminal as its parent (fixed at start, and drawn as the agents-list tree) and the label `work.parent` names it too. hc cannot change a parent later, and hc types its blocked, error and exit notes only into the parent it recorded. So `work.parent` is the parent that counts: `work-msg parent` sends to it and spawn moves it to a successor, with a relay for the notes (see `--replace`).
- `ORCH_ROLE`, `HANDOVER_PERCENT`, `SPAWN_NAME`, `SPAWN_TEMPLATE`, `WORK_MSG` (the absolute path of the plugin's `work-msg`, for sessions on this machine) and any `--env K=V` travel as `env K=V` in the command. They are also labels: `work.parent`, `work.role`, `work.project`, `work.unit`, `work.name`, `work.template`, and `work.state` (`starting`, then `running`, or `stalled` after a start-up timeout).
- The script answers the folder-trust dialog (Claude: Down, then Enter once "Yes" is selected; Antigravity: Enter) unless `SPAWN_TRUST_ACCEPT=0`, and waits up to `SPAWN_SETTLE` seconds for the agent to report a status. For Claude the wait also answers two first-run dialogs that no settings key can pre-fill (Claude records them in its own state file): Esc for the autocompact notice, which keeps the current setting, and "No, keep ..." for the offer to make auto mode the default, which keeps the permission mode. Both can also appear when the first task ends, after the script has returned, so a detached watcher answers them then (`SPAWN_WATCH` seconds at most, default 86400). For Codex the wait also answers its startup dialogs, which show a null status: Enter on "Trust and continue" for the folder-trust dialog (SPAWN_TRUST_ACCEPT=0 stops there), Esc for "Hooks need review" (hooks stay untrusted and run without) and for the update prompt (never "Update now"), and "Use existing model" for the model notice; any other dialog is left alone. If the agent never reports a status within `SPAWN_SETTLE` seconds, the terminal is kept, gets its tab, is labelled `work.state=stalled`, the script prints the last lines of its screen and `target=... state=stalled`, and exits 1: look at it with `hc read <terminal>`, answer what it shows, and relabel it `work.state=running`.
- When the Herdr app is running, the terminal is given a background tab in this terminal's space, the tab is named and, for a child, put away. Without the app it stays a terminal that `hc` addresses.
- It prints `target=<address> terminal=<address> session=<name> template=<name>`.

`--replace` in Herdr:
1. The old terminal's `work.role` label is removed, so no lookup by label ever returns two masters. A failed start puts it back.
2. The successor starts in the same tab (it gets the old terminal's `herdr.space` and `herdr.tab` labels) with the old terminal's parent: its `work.parent` label, else hc's parent, when that terminal is live; otherwise with no parent, as for a top-level session. It keeps the old terminal's `work.name`, so a name given after launch survives. Its kickoff tells it to run `hc label $HC_TERMINAL_ID work.role=<role> >/dev/null` (without the redirect hc prints the whole terminal) before anything else.
3. The old terminal's live children (by `work.parent`, else hc's parent) get `work.parent=<successor>`, and the script prints `adopted: <address>...`. A child that was started without `--outlive-parent` still ends with the old terminal; the script warns about each one on stderr. The adopted children keep the old terminal as their hc parent, so the agents list draws them under it, `hc wait --children` on the successor skips them, and hc's own notes for them go to the closed terminal. When anything was adopted, the script also runs `${CLAUDE_SKILL_DIR}/scripts/ensure-relay.sh`, which starts one background terminal named `work-relay` (label `work.role=relay`, no parent, removed when it ends, with no `--keep` so a lost relay is not revived as a bare shell; started under a lock so two starts at once start one; run by `${CLAUDE_SKILL_DIR}/scripts/relay-notes.sh`). It polls the adopted children and types `<hc>tN name is blocked (relayed ...)</hc>` (or `hit an error`, `exited`) into the terminal in their `work.parent` label, once per event and target; an exit note also puts `work.relayed=exit` on the child, so a later relay does not repeat it. It does not relay a normal end of turn, and it ends by itself 30 seconds after the last adopted child is gone. Before it ends it takes the same lock and looks once more, so a child adopted during its last poll keeps it running; a relay that does end relabels itself `work.role=relay-ended` first. `ensure-relay.sh` skips the start only when a live terminal labelled `work.role=relay` runs `relay-notes.sh`. A relay does not survive an hc core restart, so the SessionStart hook and `work-msg report` and `work-msg parent` also run `ensure-relay.sh` in the background: the relay comes back when an adopted child or its parent next starts a session or sends a report.
4. The script prints `close: hc kill <old terminal>`. Run it as your final tool call, with nothing after it, once everything else is done. Between steps 1 and 2 a worker's report finds no master and is queued for the successor by `work-msg`; see `/work:orchestrate`. A child's `work-msg parent` sent meanwhile is queued too and reaches the successor once step 3 moves the label.

A parent can replace its child: `spawn.sh --replace --terminal <child> <prompt-file>` starts the successor as this terminal's child, in the child's tab, and the `close:` line ends the old child. This is how a child's handover runs (see **Handover from a child**).

### Handover from a child

A child does not replace itself: `/work:handover` sends its prompt path here with `work-msg parent`, as `handover prompt ready: start my successor with spawn --replace --terminal <child> (details: <path>)`. When such a message arrives, check that the file exists, run `${CLAUDE_SKILL_DIR}/scripts/spawn.sh --replace --terminal <child> --template <the child's work.template label> <path>`, and run its `close:` line once the successor is started. Any `adopted:` line lists the child's own children, which now belong to the successor.

Name this session in Herdr with `${CLAUDE_SKILL_DIR}/scripts/label-self.sh <name> [key=value ...]` instead of `rename-self.sh`: it sets `work.name` (and the extra labels) at once and renames the tab when the app runs. It needs no waiting, no end of turn and no restart: the agents list shows `work.name` when its mod reads that label. Rename a child the same way with `label-self.sh --terminal <child> <name>`. Read labels with `hc get <terminal>`, because `hc ls` does not print them.

Test both backends with `plugins/work/tests/backends.sh` (see the repo's AGENTS.md).
