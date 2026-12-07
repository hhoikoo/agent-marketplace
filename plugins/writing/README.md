# writing

Writing rules and checks for Claude Code, Codex and agy.

- `prose-rules`: the house rules for prose, lists and labels in English and Korean. `SKILL.md` stands alone, so it can be handed whole to a model that writes from content it was given. `english.md`, `korean.md` and `labels.md` hold the long tails for reviewers.
- `slop-check`: runs `slop-lint`, then a fresh-eyes review by the `slop-grader` agent (Claude Code) or by a subagent given `grader.md` (other tools).
- `slop-lint`: a stdlib Python 3 linter for Markdown, text and SVG labels. It lives in `skills/slop-check/scripts/` so installs of the skills alone carry it, and `bin/slop-lint` puts it on PATH in Claude Code. `slop-lint --list` prints every check; `--config` adds a project's own.

The rules weigh structure over vocabulary: a text that knows its claim and its reader avoids most patterns, and the patterns are a check afterwards. Each one has a one-line test, because a list of three or a contrast is fine when the content calls for it.

Tests: `plugins/writing/tests/slop-lint.sh` checks the seeded examples in `tests/fixtures/` and that the plugin's own files lint clean.
