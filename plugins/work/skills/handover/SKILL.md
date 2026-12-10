---
name: handover
description: Writes a self-contained takeover prompt so a fresh Claude session can continue the current work. Use when the user asks to hand over, hand off, or continue in a new session, or when context is nearly full.
argument-hint: "[--continue | --auto] [task to hand over]"
allowed-tools: Bash(printenv ORCH_ROLE) Bash([ -n "${TMUX_PANE:-}${HC_TERMINAL_ID:-}" ] && echo yes || echo no) Bash(mktemp *) Bash(git status *) Bash(git log *) Bash(git branch *) Bash(git rev-parse *) Bash(tmux kill-pane *) Bash(hc kill *) Bash(work-msg report *) Bash(${CLAUDE_SKILL_DIR}/../../bin/work-msg report *) Bash(work-msg parent *) Bash(${CLAUDE_SKILL_DIR}/../../bin/work-msg parent *)
---

Write a takeover prompt for a fresh Claude session that has no access to this conversation. Scope: $ARGUMENTS, minus a leading `--continue` or `--auto` and minus any request for a fresh session (if empty, the current conversation's work). With `--auto`, start at **Auto** below.

1. Create the file. Use a directory with an explicit template, because `mktemp -t name.md` mangles the extension and `-t` without a template fails on Linux:
   `out="$(mktemp -d "${TMPDIR:-/tmp}/handover.XXXXXX")/handover.md"`
2. Write the prompt to `$out` with these sections:
   - `## Context`: the user's goal and why, not just the technical task; how they want to work (preferences, constraints, instructions they gave).
   - `## Done`: what is implemented, decided, or verified.
   - `## Remaining`: open work, in order.
   - `## Troubleshooting`: gotchas from this session that are non-obvious and likely to recur, including failed approaches and why they failed.
   - `## Pointers`: exact file paths, branch, commit SHAs, PR numbers, ticket IDs, design docs, sources.
   - `## Verification`: what was tested and how, what was not tested, and the commands to re-check.
3. In Herdr, a session with a parent leaves its successor to the parent, unless it is an orchestrate master or worker (those follow **Auto**). Run `work-msg parent --file <path> -- "handover prompt ready: start my successor with spawn --replace --terminal $HC_TERMINAL_ID"` (or `"$WORK_MSG" parent ...` when the shell does not find `work-msg`) once everything else is done (notes, messages, background tasks). Exit 0 (delivered) or 9 (queued, the parent is mid-handover) means the parent starts the successor and ends this terminal: say so in one line and end your turn, with no `close:` step. Exit 3 means there is no parent: go on below. Any other exit: report it and go on below.

   Otherwise, decide whether to continue. Continue when any of these holds, unless `ORCH_ROLE=worker` (a worker sends its path to the master instead):
   - the arguments start with `--continue`;
   - the user asked for a fresh or new session to take over (for example "hand over to a fresh session", "continue in a new session") and `$TMUX_PANE` or `$HC_TERMINAL_ID` is set.

   Check the two variables with exactly `[ -n "${TMUX_PANE:-}${HC_TERMINAL_ID:-}" ] && echo yes || echo no`, which works on macOS and Linux. Do not use `printenv` with several names: BSD `printenv` on macOS takes one name, so `printenv TMUX_PANE HC_TERMINAL_ID` prints nothing and exits 1 even when one is set.

   Otherwise print the path and suggest `claude "$(cat <path>)"` or pasting the file into a new session. When the user asked for a fresh session but neither is set, say that no tmux pane or Herdr terminal exists to replace.
4. To continue: first finish everything else, including notes, messages and background tasks (wait for them or stop them). Then run `/work:spawn --replace <path>` (`/spawn` when installed with `npx skills`) so a fresh session starts beside this pane (in Herdr, in this tab), and run the `close:` command it prints (`tmux kill-pane`, or `hc kill` in Herdr) as your final tool call, with nothing after it. That ends this session mid-turn: this turn's Stop hooks do not run, and SessionEnd hooks do. In Herdr, spawn removes this terminal's `work.role` label first and the successor claims it as its first step, so name the role in the prompt only if the successor needs it for its work. Leave pane-closing and terminal-closing steps out of the prompt, because the successor must leave this one alone.

The reader starts cold, so name things exactly ("`src/auth.ts`", "PR #412") instead of "the file we edited". Get SHAs and branch state from git rather than memory. Keep it short: facts and next steps, with no session narrative.

## Auto

`--auto` comes from the context nudge (the `work` plugin's hook, in Claude Code). Finish the current step and stop at a safe point first. Then act by role, checking `printenv ORCH_ROLE` when unsure:

| role | action |
|---|---|
| orchestrate master (you ran `/work:orchestrate`, or `ORCH_ROLE=master`) | follow `/work:orchestrate`'s "Handover → Master (this session)" steps instead of this skill |
| orchestrate worker (`ORCH_ROLE=worker`) | write the prompt (steps 1 and 2, including your worker rules), then send its path to your master (SendMessage in tmux; in Herdr `work-msg report --file <path> -- "handover prompt ready"`, or `"$WORK_MSG" report ...` when the shell does not find `work-msg`); leave the successor to the master |
| a Herdr session with a parent | as without flags: step 3 sends the path to the parent |
| any other session inside tmux or Herdr (the step 3 check prints `yes`) | as `--continue` |
| any other session | as without flags, and tell the user context is at the threshold |
