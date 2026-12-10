# Diagram rubric

What a fresh reader judges that the linter cannot: whether the figure is worth looking at and whether it speaks for itself. Grade from the rendered image, and open the source only to explain a defect you already saw. `diagram-lint` covers the countable rules (palette, type sizes, text budget, canvas, overflow).

## Gate 0: should it exist

A failure here cannot be fixed by restyling.

- Does it show structure that prose cannot carry? Two boxes and one arrow is a sentence drawn as geometry.
- Is it more than decoration? Count structure, not words: relations, nesting, order or contrast that a reader could not get from a list. A small figure with five labels can pass; a large one that only spreads a list over a canvas cannot. Few words is a virtue.
- Does it reward a second look? A first read gives the shape and a second gives the detail.
- Does it speak for itself? A reader should get the point without a title or caption beside it. If the figure only works with an explanation next to it, the labels are wrong.

Reject a figure that fails, and say what to do instead: cut it, merge it with a neighbour, or write the sentence.

## Gate 1: legibility

Any miss here blocks.

- No text overlaps text, is painted over by a shape, sits on a line, overflows its box or is clipped.
- Text is readable at the size the figure is shown.
- Arrowhead tips touch the border of their targets and do not cross it. No stem shows beside an arrowhead's point: the path ends 1.5 stroke widths short of the border and the marker carries the tip the rest of the way. Nothing collides unintentionally.

## Gate 2: encoding

Be strict; this is where generated diagrams fail.

- Name the variable colour encodes in one word. "The important box is orange" is a fail, not a system.
- Each hue has one meaning and each meaning one hue.
- Saturation sits on small elements (strokes, one word), not large fills.
- Every other channel in play (line weight, dashing, shape, nesting) carries a meaning or is removed. A second weight, decorative dashes, or a box inside a box that is neither part of the outer one nor running on it are all noise.

### Containment (composition figures)

A figure whose question is composition (what the system is made of, what runs where, where a part fits) must show what runs on what. Each miss blocks. Request flow, phase progression, timeline and before and after keep their own archetype even when they name platform components, so these checks apply only to a composition figure or the composition panel of a before and after.

- Containment, not rows. A component sits inside what it runs on or is part of. A stack of full-width bands each holding a row of boxes, or a strip of arrows linking one box to the next, where the source has components running inside others, is flat: say which boxes belong inside which.
- Infrastructure below, workloads above. The platform's own components sit inside the infrastructure they run on, and workloads sit above in their own container. The subject of the figure is placed where it runs, not on top by default.
- Replacement in place. A part that swaps out a stock part occupies that part's slot. Drawing both side by side as peers, or the replacement in a separate band, is a defect.
- Only the layers the point needs. A layer holding one box with no contrast, or a layer the communication sentence never mentions, goes.
- No invented scope. Count every repeated container against the communication sentence: two clusters, regions or tenants where the sentence says one is a defect, and so is a box duplicated to balance the layout.

## Gate 3: hierarchy and text

- Three font sizes, four at most, none within one unit of another. Hierarchy comes from weight, colour and italic.
- Labels run two to four words, nouns for nodes and present verbs for arrows. No sentences, terminal periods, in-canvas title, caption, legend, vague head nouns or banned punctuation.
- Minimal text is the goal: if a label can go and the figure still reads, it should go.

## Gate 4: generated-output tells

Each is an immediate flag: left-border or top-band accent on a box, tinted rounded callout aside, gradient, shadow or glow, pill badge, emoji, every box a different colour, a colour that encodes nothing, an icon in a pastel square on every box, everything centred, true grey instead of the tinted ramp, two-line bold-plus-muted text in every box.

## Gate 5: craft

- One corner radius per file, one arrowhead, orthogonal routes with elbow radius matching the box radius.
- Repeated siblings share width and pitch exactly. Dimensions are multiples of 4. Alignment is deliberate.
- Tight crop with 8 units of margin. The viewBox matches the project's canvas.

## Verdicts

| verdict | when |
|---|---|
| `REJECT` | fails Gate 0; say what to do instead |
| `BLOCK` | fails Gate 1 or 2; list each defect with its element and fix |
| `REVISE` | fails a later gate; list every failure with its location |
| `PASS` | all gates; note optional improvements separately |

Give every defect three parts: what is wrong, where, and the specific fix. "Improve hierarchy" is useless; "the three container labels are 13, 13.5 and 14; set all three to 15.56 italic `#6f7681`" is actionable. Do not grade generously, and do not invent defects: if a gate passes, say so. Before returning PASS on a first draft, read Gates 0 and 2 again.
