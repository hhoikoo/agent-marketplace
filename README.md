# Agent plugins

Personal plugin marketplace for Claude Code, Codex, Antigravity (`agy`) and opencode 2.x.

| Plugin | Claude Code | Codex | agy | opencode | What it does |
|---|---|---|---|---|---|
| `work` | yes | skills only | skills only | all but `orchestrate` | Skills `grill` (interview the user until a plan has no open questions), `handover` (write a takeover prompt for a fresh session; `--continue` also starts that session in place), `spawn` (start an agent session from a prompt file, as a Herdr terminal or a tmux window, or replacing the current terminal or pane), `pr` (verify a finished PR, get it an independent review and land it per repo policy) and `orchestrate` (run a master session that drives worker sessions in Herdr, or in tmux when Herdr is absent). In Claude Code and opencode it also nudges every session to hand over (`/work:handover --auto`) once its context passes `HANDOVER_PERCENT`, default 45; set it to `off` to disable. |
| `diagram` | yes | skills only | skills only | yes | Skills `diagram` (draw a hand-built SVG figure with minimal text and optional `data-at` build steps, lint it with `diagram-lint`, render it and have a fresh agent grade it) and `motion` (render a Manim video in the page's house style, read from its theme CSS: transitions between figure states, and math such as plots, vector fields, elliptic curves and lattices), and agent `diagram-grader`. Style tokens and fonts come from the caller (`--tokens`, `--font-css`, `--css`); `tokens.default.json` is the neutral default. The layout check needs puppeteer and Chrome; `motion` needs `uv` and cairo. |
| `writing` | yes | skills only | skills only | yes | Skills `prose-rules` (house rules for prose, lists and labels in English and Korean, one file a writer model can be handed whole) and `slop-check` (run `slop-lint`, then a fresh-eyes review by the `slop-grader` agent). `slop-lint` is a stdlib Python linter for Markdown, text and SVG labels; projects add checks with `--config`. |
| `slash-menu` | yes | no | no | no | Replaces the `/` command list with a grouped menu above the prompt, with descriptions beside it. |

## Install

Claude Code:

```sh
claude plugin marketplace add hhoikoo/agent-marketplace
claude plugin install work@hhoikoo
claude plugin install slash-menu@hhoikoo
claude plugin install diagram@hhoikoo
claude plugin install writing@hhoikoo
```

Skills run as `/work:grill`, `/work:handover`, `/work:spawn`, `/work:pr` and `/work:orchestrate`.

Codex:

```sh
codex plugin marketplace add hhoikoo/agent-marketplace
codex plugin add work@hhoikoo
codex plugin add diagram@hhoikoo
codex plugin add writing@hhoikoo
```

Antigravity (`agy`) has no command that adds a third-party marketplace, so it installs the plugin from a local checkout of this repo:

```sh
git clone https://github.com/hhoikoo/agent-marketplace
agy plugin install ./agent-marketplace/plugins/work
```

Installing again from a newer checkout replaces the installed copy. `agy plugin validate ./agent-marketplace/plugins/work` checks the manifest; its "no version" warning is expected.

opencode 2.x loads the whole repo as one plugin package (`package.json` at the root, loader `opencode/server.ts`):

```sh
opencode plugin add 'github:hhoikoo/agent-marketplace#main'
```

opencode keeps its own copy and updates a branch install on startup and every 24 hours. The loader registers the skills of `work`, `writing` and `diagram` under their bare names, with `${CLAUDE_SKILL_DIR}` expanded and the `work:` style prefixes dropped, the graders as read-only subagents, a command for each skill that takes arguments (`/handover`, `/pr`, `/spawn`, `/grill`, `/diagram`, `/motion`), and the plugins' `bin/` folders on the shell PATH. Each plugin's `.opencode-plugin/plugin.json` lists the skills it leaves out, its commands and an optional server module (`work` runs the handover nudge from `opencode/nudge.ts`). An agent named in the plugin option `omitInstructions` runs without the global instructions (`AGENTS.md` and the `instructions` files), like Claude Code's `omitClaudeMd`, because opencode drops unknown keys from agent files: `{ "package": "github:hhoikoo/agent-marketplace#main", "options": { "omitInstructions": ["cold-reader"] } }`. `orchestrate` is left out, because it needs Claude Code's `ListAgents` and `SendMessage` and names Claude models. opencode runs plugins in its shared background service, so set `HANDOVER_PERCENT` there: `opencode service set env HANDOVER_PERCENT 60`.

Any agent supported by [`npx skills`](https://github.com/vercel-labs/skills) (skills only):

```sh
npx skills@latest add hhoikoo/agent-marketplace --skill '*' -g -a claude-code codex
```

Installed this way, the skills run without the `work:` prefix (`/spawn`, `/handover`, ...), and the hooks (handover nudge, `slash-menu`) are not installed. Install all skills together: `orchestrate` and `handover --continue` call `spawn`.

## Layout

```
.claude-plugin/marketplace.json     Claude Code catalog
.agents/plugins/marketplace.json    Codex catalog (work only; agy has no catalog file, see Install)
package.json                        opencode plugin package for the whole repo
opencode/                           opencode loader (server.ts, loader.ts, omit-instructions.ts) and its tests
plugins/work/
  .claude-plugin/plugin.json        Claude Code manifest
  .codex-plugin/plugin.json         Codex manifest
  .antigravity-plugin/plugin.json   agy manifest
  skills/                           shared by all three tools
  hooks/claude-hooks.json           Claude Code hooks module (not hooks.json, which Codex loads)
  .opencode-plugin/plugin.json      opencode manifest: skills left out, commands, server module
  opencode/nudge.ts                 opencode handover nudge
plugins/slash-menu/                 Claude Code hooks module
plugins/diagram/                    skills, agent and bin/diagram-lint, the same manifests as work
plugins/writing/                    skills, agent and bin/slop-lint, the same manifests as work
```

## Herdr and tmux

The `work` skills run on Herdr's agent bus (`hc`) when the session is a Herdr terminal (`$HC_TERMINAL_ID` is set), and on tmux otherwise. Tested with `hc` 0.1.22; the preflight falls back to tmux, with a one-line reason, for an `hc` outside 0.1.22 to the last 0.1 patch or a missing template. Herdr sessions start from `hc` templates (`claude-opus`, `claude-sonnet`, `codex`, `agy`) in `~/.config/herdr-core/templates`, and use the labels `work.role`, `work.project`, `work.unit`, `work.name`, `work.state`, `work.template` and `work.resume`. The skills message each other with `work-msg` (`plugins/work/bin/work-msg`), which Claude Code finds on PATH from the plugin and other agents run through `$WORK_MSG`. `jq` is required. A new session runs on the machine of the session that spawns it, unless `--machine <name>` names another Herdr machine.

## Spawn launchers

On tmux, `spawn` (and so `orchestrate` and `handover --continue`) starts sessions with `claude`. Other launchers, such as a wrapper that points Claude Code at another model provider, go in the optional, untracked `~/.config/agent-marketplace/spawn/launchers.json`. See `plugins/work/skills/spawn/launchers.md`.

## Development

```sh
claude plugin validate .
claude plugin test plugins/work
claude plugin test plugins/slash-menu
agy plugin validate plugins/work
node --test opencode/test/*.test.ts
opencode/test/load.sh
```

## License

Apache-2.0
