---
name: diagram
description: Draw a hand-built SVG diagram for a document, article or slide, then lint, render and grade it. Use when a figure must show structure that prose cannot, in few words, and should speak for itself without a title.
argument-hint: "<what the diagram should show> [output path]"
---

# Diagram

Draw an SVG figure that a reader understands at a glance and again on a second look. A diagram carries structure; it does not repeat the text next to it. Unguided models make diagrams with too many words, no type hierarchy, colour that encodes nothing and a title that duplicates the page, and this skill steers away from those.

`$ARGUMENTS` is what the figure should show, in the author's words, and optionally where to save it. The caller can also pass a token file (canvas, fonts, palette) and a font stylesheet. Without them, use the defaults.

## Before drawing

`${CLAUDE_SKILL_DIR}` below is this skill's directory. Where it appears unexpanded (for example in Codex), use the directory that holds this file.

Read `${CLAUDE_SKILL_DIR}/references/style.md` for the values and `${CLAUDE_SKILL_DIR}/references/archetypes.md` to pick a shape. `${CLAUDE_SKILL_DIR}/references/example.svg` shows the result at small scale and `shapes.svg` has markup for the less common shapes.

Then settle these, in writing, before any markup:

1. What structure the figure carries that a sentence cannot. If you cannot say, recommend the sentence and stop. Two boxes and one arrow is a sentence.
2. The archetype. If none fits, say which you rejected and why, and compose from the style rules.
3. The one variable colour encodes, named in one word. If there is none, use the neutral ramp only. Any other channel in play (weight, dashing, shape) needs a job too, or it goes.
4. The words. Aim for the fewest that let the figure speak without a title: two to four per label, many labels left out entirely. The page around the figure owns the title and caption.
5. For a composition figure (what the system is made of, what runs where, where a part fits), the containment tree: for each component, what it runs on or is part of, and which stock part each of ours replaces. Take the scope (how many clusters, which layers exist) from the source, never from symmetry. Mark each layer the point needs; cut the rest. Then draw the tree as nested boxes (the containment stack archetype). If the plan is a row of boxes or a strip of arrows from one box to the next, the containment is missing: go back to the tree.

## Draw

Lay the figure out as a table first (every element with x, y, width, height, multiples of 4), then emit markup from the table. Computing coordinates while writing markup is where models go wrong. Emit in paint order: background, defs, containers, boxes, connectors, text last. Write labels with the width formula in `style.md`, because SVG text does not wrap.

## Steps

When the figure builds up on a slide, or will be animated, mark what appears when. The page or the motion scene decides how a step looks; the figure only says which parts belong to it.

- Wrap each part that appears at step k in `<g data-at="k">`. A shape and its label share one group. Number steps from 1 with no gaps; untagged parts show from the start.
- Give every part that appears or moves its own `id`, named for what it is (`id="api"`, `id="req-flow"`), and keep ids stable across revisions and across the states of one figure. Scenes and page CSS find parts by id.
- Never style steps inside the figure's own `<style>` (`.s1`, `.shown`, `[data-at]`): the page build renames a figure's classes, but leaves `data-at` alone.

For motion beyond steps, such as a part moving between two states of the figure, use the motion skill (`/diagram:motion`, or `/motion` when installed with `npx skills`).

## Check

Lint, then render and look at the image yourself:

```sh
diagram-lint <file.svg>
${CLAUDE_SKILL_DIR}/scripts/render-svg.sh <file.svg> <out.png> 1400
```

`diagram-lint` is the plugin's `bin` command (Claude Code puts it on PATH). Elsewhere run `${CLAUDE_SKILL_DIR}/../../bin/diagram-lint`, or call `scripts/lint-svg.py` and `node scripts/check-svg.cjs` directly. The static lint checks palette, type sizes, text budget, canvas, arrowhead caps and stems, forbidden effects, step tags and baseline shifts (a subscript or superscript `tspan` with `dy` that a later `dy` does not undo). A figure that fills a slide is wider than the default canvas: pass `--canvas 1120` (or the slide's width) so CANVAS accepts it. The layout check measures real text in Chrome for overflow, occlusion and clipping, and checks that arrowhead tips touch their targets. Pass `--font-css` with the project's `@font-face` rules (a deck's `theme.css` has them) so text is measured in the real font; when a font falls back, the text-width findings (TEXT_OVERFLOW, OUT_OF_VIEWBOX) are reduced to warnings marked "not verified", and FONT_FALLBACK says so. A label beside a circle or ellipse counts as inside it only when it lies within the curve. It needs puppeteer (or puppeteer-core with `CHROME` set); without it, run the lint with `--no-layout` and say the layout check did not run.

Pass the caller's files through: `--tokens tokens.json` for the linter (keys not listed keep their defaults) and `--font-css fonts.css` for the layout check and the render, so the figure is measured in the fonts the page will use. Fix every error before grading.

## Grade

Dispatch a fresh agent once, using the `diagram-grader` agent where the tool has subagents, or a new session handed `${CLAUDE_SKILL_DIR}/references/grader.md` where it does not. Give it the SVG path, the PNG path and one sentence on what the figure must communicate, counting any colours or panels exactly, because the grader holds you to that sentence. For an architecture figure, the sentence also states the scope (one cluster, which parts are ours and what they replace), so the grader can flag invented scope. Say nothing about how you drew it or what style you chose.

Apply the whole defect list. Grade again with a fresh agent only when the verdict was `REJECT`, `BLOCK` or a `REVISE` with structural defects; a short list of mechanical fixes needs no second pass. A `REJECT` is a Gate 0 finding: take it to the user with the reasoning and do not restyle.

## Save

Save the SVG where the caller said, or beside the document it belongs to, under a descriptive name, and print the reference to embed it. If the figure should be reused elsewhere, say which file is the source.
