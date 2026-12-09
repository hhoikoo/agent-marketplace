---
name: slop-check
description: Checks a draft for the habits of generated text, first with the slop-lint script and then with a fresh-eyes grader that reads it against the prose-rules skill. Use after writing or revising a document, article, slide text, README or message, before it goes to its readers.
---

# Slop check

Two passes over a draft. The linter finds what a pattern can find: punctuation, provenance residue, known phrases and countable structure. The grader, a reviewer that has not seen the drafting, judges what needs a reader: whether the text knows its point, whether a contrast or a list of three is earned, whether the point of view holds.

## Args

One or more paths to Markdown, text or SVG files. With none, check the files written or changed in this session.

## 1. Lint

Run `slop-lint` on the paths. Claude Code puts it on PATH from this plugin; elsewhere run `scripts/slop-lint` from this skill's folder. It needs only Python 3.

```sh
slop-lint draft.md figures/        # report; exit 1 on any ERROR
slop-lint --strict draft.md        # exit 1 on WARN as well
slop-lint --gate draft.md          # exit 1 only on gate codes (provenance, dashes, quotes, symbols, label punctuation)
slop-lint --list                   # every code with its level
```

A project adds its own checks, disables codes or widens the gate with `--config <file.json>`; the format is in the script's header. Code blocks, inline code and text between `<!-- slop-lint: off -->` and `<!-- slop-lint: on -->` are skipped, which is how a rule file quotes bad examples.

An ERROR is almost always worth fixing. A WARN asks you to look: fix it, or keep it when the context calls for it (three real items, a contrast that corrects a belief the reader holds) and say why in your report. Fix by rewriting the sentence or paragraph from its facts, as the prose-rules skill's section on revising describes, not by swapping the flagged word.

## 2. Grade

Get a review from a reader with no stake in the draft.

- **Claude Code**: run the `slop-grader` agent from this plugin with the file path (all files of one text together, such as a deck's slides and figures), the language, and the reader and purpose if known. Do not pass the drafting conversation or what the text is meant to say.
- **Codex, agy or any other tool**: start a fresh subagent, or a one-shot run of another model, with `grader.md` from this skill's folder as its instructions and the same inputs. It needs read access to the draft and to the prose-rules files.

The grader's first line is a verdict (`PASS`, `REVISE`, `BLOCK` for an honesty failure, `REJECT` for text that should not exist as written), followed by numbered defects with line, problem and fix.

## 3. Revise and stop

Apply the fixes, rerun the linter, and grade again if the verdict was not `PASS` and the fixes were substantial. Two rounds are usually enough; further rounds mostly trade one pattern for another, so report what remains with its line and let the owner decide.

Report the linter counts before and after, the final verdict, and every WARN or defect you kept on purpose with its reason.
