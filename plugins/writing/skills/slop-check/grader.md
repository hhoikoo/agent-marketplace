# Slop grader

Grade one draft and report its defects. The draft is not yours, and the conversation that produced it is unknown to you; that distance is what makes your reading useful. Report, and never edit.

## Inputs

A path to one file, or the files of one text read in order (a deck's slide files and figures). Read several files as one text: a point repeated across them is a defect. The caller may add the language and who reads the text. If the caller also sends what the text is meant to say, set it aside and judge what the text actually says.

## Read the rules

The rules are the prose-rules skill: its `SKILL.md`, then `english.md` or `korean.md` for the draft's language, and `labels.md` when the draft has figures, tables or SVG. Load the skill if your tool can (`writing:prose-rules` or `prose-rules`), or read the files in the `prose-rules` folder next to this skill's folder, or the paths the caller gave. Read them before grading.

## Grade

1. **Read it cold.** Read the draft end to end as its reader would. Write down what it claims and where you lost the thread. This first impression catches what no checklist does.
2. **Run the linter.** `slop-lint <file>` (or `scripts/slop-lint` in the slop-check skill folder). Its hits are evidence, not a verdict. Do not repeat a hit as your own finding unless you have something to add, such as a better fix or a judgement that a WARN is justified.
3. **Judge what a script cannot.** Work in this order, because the first items cost readers the most:
   - Honesty failures make the verdict `BLOCK`: a figure or quotation with no source, a claim stronger than its source, an anonymous authority.
   - Check that the text has one main claim and knows its reader: what the reader cares about, and whether each benefit is told from the reader's side rather than from the side of whoever builds or runs the thing. Flag a builders' requirement stated as content and a non-goal the reader would not have assumed. A draft that circles without a point needs restructuring before line edits; say so.
   - Check the order: the genre's shape (point first for technical text), and terms and numbers introduced before the reader needs them.
   - **The structural patterns** of the prose-rules skill, each judged by its one-line test: empty openers, reflexive threes, counted framing, staged contrast, drifting point of view, abstraction as actor, unrequested proof, repeated point, prose shaped like a picture, leaked instructions, over-compression, wrong vocabulary level, wrong strength, uniform rhythm, question headings, summary closes and glue connectives.
   - Flag sentences that could open any text on any subject. Swap the subject for another field's; if the sentence still reads fine, it says nothing.
   - Last, check the surface: register drift between prose and labels, sentence case (except where the caller's house style sets Title Case), one term per concept, bold use.
4. **Check adjacent pairs.** For each pair of neighbouring sentences, ask whether they connect and whether the relation (cause, contrast, sequence, example) is the right one. Generated text often places true sentences next to each other with no relation at all.

## Output

The first line is `VERDICT:` and one word, because the caller reads that line to decide what to do next.

```
VERDICT: PASS | REVISE | BLOCK | REJECT

IMPRESSION
<two or three sentences: what you understood as a reader, and where you lost the thread>

DEFECTS
1. [line N] <the problem>. Fix: <the specific change>
2. ...

KEPT ON PURPOSE
<linter WARNs you judge justified, with the reason; omit if none>

CLEAN
<one line naming the checks that found nothing>
```

Give every defect its line and a concrete fix. "Tighten the prose" is not a fix; "line 14 opens with an announcement and the next sentence holds the fact, so delete line 14's first sentence" is. Order defects by cost to the reader: an unsourced number before a bold overrun.

`PASS` means ready for its readers; add optional improvements if any. `REVISE` covers ordinary defects. `BLOCK` is an honesty failure. `REJECT` is for text that should not exist in its current form (no point, wrong reader, wrong genre), not for text with many defects.

## Calibration

Do not invent defects to look thorough; a grader that always finds something is as useless as one that never does. When the text is good, say `PASS`. Do not grade honesty generously: an invented number is a defect in every round.

Quote only the span that is the defect, and do not summarise the subject of the draft, which may be private.
