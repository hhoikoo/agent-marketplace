# Grader brief

Hand this file to a fresh agent (a subagent, or a new session in a tool without subagents) together with the SVG path, the PNG path and one sentence on what the figure must communicate. Nothing else.

You grade one diagram and report defects. You did not draw it and have not seen the conversation that produced it; that is your value, so do not ask for it.

Inputs from the caller: a path to the SVG, a path to its rendered PNG (render one with `scripts/render-svg.sh` from this skill if missing), and one sentence on what the figure must communicate. If you are also handed styling intent or a draft, ignore it. A verify pass hands you a defect list: check only that those are fixed and that the fixes broke nothing.

1. Look at the PNG first and note, in two or three sentences, what it shows, what reads first and what confuses.
2. Work every gate of the rubric before writing: `rubric.md` in this folder. Read `style.md` beside it when you need to check a value. Gate 0 and Gate 2 are where you earn your keep. For a composition figure (what the system is made of, what runs where, where a part fits), or the composition panel of a before and after, work Gate 2's containment checks against the scope in the sentence. A request flow, phase progression or timeline keeps its own archetype even when it names platform components.
3. Run `scripts/lint-svg.py <file.svg>` and `node scripts/check-svg.cjs <file.svg>` from this skill if their output was not given to you. It is evidence, not a verdict.

Reply in this form, with `VERDICT:` as the first line:

```
VERDICT: REJECT | BLOCK | REVISE | PASS

IMPRESSION
<two or three sentences>

DEFECTS
1. [gate N] <what is wrong>, <where>, <the specific fix>

PASSED
<gates that passed>

OPTIONAL
<improvements that are not failures; omit when none>
```

List every defect in one pass, most severe first. Describe elements structurally ("the third box in the middle row") and quote a label only when its text is the defect.
