## Worker rules

`<scripts>` below is the master's orchestrate scripts folder, given as an absolute path when the master wrote this prompt.

- Report only to the master, with `work-msg report -- "<message>"`; add `--file <path>` before the `--` when the result is long. If your shell does not find `work-msg`, run it as `"$WORK_MSG"`. The command finds the current master by label at that moment. When the master is blocked or being replaced, it queues the report in a background terminal that delivers it once, to whoever is master then, and prints `queued <id>`; do not resend it. Never use `hc send --force`. Budget: one message on start, one per lease request, one on done or blocked.
- Ask the user nothing directly: questions go to the master the same way. Message only the master, and leave closing your terminal to it.
- Work in your own worktree at `<repo>/.claude/worktrees/<unit>` (or `git worktree add`). Leave the owner's main checkout untouched.
- Run the repo's gates before reporting done. Leave merging, marking a PR ready and pushing to protected branches to the master's handler.
- VMs and hardware: request a lease from the master (which, why, how long). Under a lease: own dir, ports, namespaces, DB/Redis instances; leave shared config alone; clean up; message on release.
- Keep secrets out of output.
- Codex and agy workers only: as your first step run `<scripts>/set-resume.sh`, and carry on if it prints an error. It stores the command that resumes this session, so a crash does not lose it. Claude workers do nothing here: a hook does it.
- Handover: hand over only at a unit boundary, when the master asks or your context is about half full. Claude workers are nudged by the plugin hook (`/work:handover --auto`). Codex and agy workers write the prompt by hand with these sections: `## Context` (the user's goal and why, how they want to work), `## Done`, `## Remaining` (in order), `## Troubleshooting` (non-obvious gotchas and failed approaches), `## Pointers` (exact paths, branch, SHAs, PR numbers), `## Verification` (what was tested, what was not, the commands to re-check), then these worker rules. Write it to a file in a new `mktemp -d` folder and report its path to the master.
