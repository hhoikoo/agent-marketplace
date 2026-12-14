# Agent plugins

Personal plugin marketplace for Claude Code, Codex, Antigravity (`agy`) and opencode 2.x; the skills also install with `npx skills`. Public repo: github.com/hhoikoo/agent-marketplace. See README.md for the layout and install commands.

## Commands

```sh
claude plugin validate .                 # manifests and catalog; "no version" warnings are expected
claude plugin test plugins/work          # hook tests (nudge)
claude plugin test plugins/slash-menu
agy plugin validate plugins/work         # agy manifest; "no version" and "no logo" notes are expected
shellcheck plugins/*/skills/*/scripts/*.sh plugins/diagram/skills/motion/scripts/mpython plugins/work/hooks/*.sh plugins/work/tests/*.sh plugins/work/bin/work-msg plugins/diagram/bin/diagram-lint plugins/diagram/tests/lint.sh plugins/writing/bin/slop-lint plugins/writing/tests/slop-lint.sh
plugins/work/tests/backends.sh           # scripted launch, replace and close per backend; needs the scratch setup below
plugins/work/tests/scripts.sh            # set-resume.sh, the SessionStart hook, spawn-herdr.sh; same scratch setup
plugins/work/tests/work-msg.sh           # work-msg: delivery, queue, broadcast, targets; same scratch setup
plugins/diagram/tests/lint.sh           # diagram-lint passes the sample SVG and catches the seeded defects; layout part needs PUPPETEER_PATH and Chrome
agy plugin validate plugins/diagram
python3 plugins/diagram/tests/motion.py   # motion theme reader and SVG preparation; standard library only
plugins/diagram/skills/motion/scripts/render.sh --css <theme.css> --out /tmp/motion plugins/diagram/tests/steps-ok.svg   # motion smoke render; needs uv and cairo
plugins/writing/tests/slop-lint.sh       # slop-lint catches the seeded examples and the plugin's own files lint clean
agy plugin validate plugins/writing
npx skills@latest add . --list           # skills discovery as npx skills sees it
node --test opencode/test/*.test.ts   # opencode loader and nudge; Node 23.6 or later runs .ts directly
opencode/test/load.sh                    # loads the repo into opencode 2.x in a scratch home with a fake model server; needs opencode and python3
```

## Rules

- Never set `version` in any manifest. With no version, the commit hash is the version, so every push is an update.
- The repo is public: no secrets, tokens, internal hostnames, or employer, team or product names. Machine-specific settings (like launchers) live in untracked files under `~/.config/agent-marketplace/`.
- Edit sources here, never the installed copies under `~/.claude/plugins/cache/`.
- One signed commit per topic, plain imperative subject. Never squash or force-push.
- Skill files follow the Agent Skills spec (https://agentskills.io/specification): frontmatter `name` matches the directory, `description` says what it does and when to use it.
- Skills that call each other use the plugin names (`/work:spawn`) and must keep working with the bare names `npx skills` installs (`/spawn`). Cross-skill files are referenced as siblings: `${CLAUDE_SKILL_DIR}/../<skill>/...`.
- Plugin descriptions stay generic; don't list skills in them.
- Each tool has its own manifest in `plugins/work` (`.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`) and all three share `skills/`; never copy a `SKILL.md`. agy has no custom marketplace (its catalogs are fixed archive lists), so it installs with `agy plugin install ./plugins/work`; check it with `agy plugin validate plugins/work` (the "no version" warning is expected). `slash-menu` has no skills, so it stays Claude only.
- opencode loads the repo root as one plugin package (`package.json`, `opencode/server.ts`). The loader reads each plugin that has `.opencode-plugin/plugin.json` and registers its skills from the shared `skills/` at load time, so never copy a `SKILL.md` for opencode. opencode 2.x drops an agent file with a Claude `tools:` list and fails on a 1.x plugin, so write no agent files or 1.x plugin code for it. The handover nudge has two ports, `plugins/work/hooks/register.ts` and `plugins/work/opencode/nudge.ts`; change both together.
- opencode reads `~/.claude/skills` of the real home even when `HOME` points elsewhere, so `opencode/test/load.sh` sets `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1`.
- Codex auto-loads `hooks/hooks.json`, so Claude-only hooks go in `hooks/claude-hooks.json`.
- The handover nudge (`plugins/work/hooks/register.ts`) only decides when: past `HANDOVER_PERCENT` it submits "run /work:handover --auto". What to do lives in the skills: handover's **Auto** table routes by role (`ORCH_ROLE`, orchestrate's "Handover → Master (this session)" heading). Renaming that flag, env var or heading means updating the others, `plugins/work/opencode/nudge.ts` and both nudge tests.
- Test tmux behaviour in a separate server (`tmux -L <name>`), never on the default one.
- Test Herdr behaviour in a scratch core, never the default one: set `HC_SESSION=<name>` and `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME` to folders under one short directory (the core's socket path must stay under 104 bytes), put the templates in `$XDG_CONFIG_HOME/herdr-core/templates`, and start it with `hc server start` after unsetting every `CLAUDE_*`, `TMUX*` and `HC_*` variable (`env -u`), because the core passes its own environment to every terminal. Stop it with `hc server stop` when done. `plugins/work/tests/backends.sh` refuses to run without `HC_SESSION`.
- The Herdr path is chosen by `plugins/work/skills/spawn/scripts/backend.sh`: `$HC_TERMINAL_ID` set, `hc --version` inside the tested range (`HC_TESTED`, 0.1.22 up to the last 0.1 patch) and the template present, else tmux. Raise the tested version in that script and in the README only after rerunning the Herdr checks.
- Labels (`work.parent`, `work.role`, `work.project`, `work.unit`, `work.name`, `work.state`, `work.template`, `work.resume`, `work.relayed` (set on a finished child once its exit note is relayed), `work.role=relay-ended` (a relay that is ending), and on queue terminals `work.queue`, `work.queue.state`, `work.queue.target`, `work.queue.from`, `work.queue.reason`, `work.queue.to`) are the Herdr identity; `plugins/work/bin/work-msg`, `plugins/work/skills/orchestrate/scripts/set-resume.sh` and the hook `plugins/work/hooks/session-resume.sh` read and write them. Renaming a label means updating all of them and the skills' **Herdr** sections.
