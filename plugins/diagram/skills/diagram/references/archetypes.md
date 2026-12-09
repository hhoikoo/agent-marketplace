# Archetypes

Pick the shape before placing a box. Most bad diagrams are bad because no shape was chosen. Each entry gives what it is for, how to lay it out, and the failure it prevents.

| the question | archetype |
|---|---|
| what is the system made of, and where does a part fit? | containment stack |
| what runs where? | nested containers |
| what happens when a request arrives? | request flow |
| what sits on top of what, when every layer is uniform? | layered stack |
| which should we pick? | comparison matrix |
| what changes? | before and after |
| how do we get from here to there? | phase progression |
| where does it all end up? | roll-up |
| how do these compare on two axes? | quadrant map |
| how does it actually work? | whiteboard mechanism |
| what connects to what? | network topology |
| how does it correct itself? | feedback loop |
| where does each item sit on one scale, and how big is each gap? | paired-value scale |
| what is one node attached to at once? | oblique planes |

## Containment stack

For an architecture or overview: what a system is made of, what runs on what, and where one part fits or what it replaces. This is the default when the question is composition: what the system is made of, what runs where, or where a part fits. Request flow, phase progression, timeline and before and after keep their own archetype even when they name platform components; a before and after about composition draws each panel as a containment stack. Lay it out as containers, not rows:

- The infrastructure is the outermost container, at the bottom or wrapping everything. Each component sits inside what it runs on: a process inside its node, a node inside its cluster.
- Workloads sit above the platform that runs them, in their own container, not as one more band in a row.
- A part that replaces a stock part takes that part's slot, same size and position, in the accent hue. Name the replaced part only if the point needs it, as a grey dotted box beside the slot or not at all; never as a second full box elsewhere.
- Draw only the layers and components the point needs. A layer that holds one box and adds no contrast goes; its box joins the container below.
- Draw the scope the source states. One cluster is one box; do not draw two to look balanced or to suggest a scale nobody claimed. A repeated thing that really is N gets three plus `…` or a card stack.
- Our part is not the top of the stack by default. Place it where it runs.
- Border colour encodes ownership: stock parts in the neutral ramp, ours in the accent stroke. Boxes hold names only.

Arrows are rare here: containment says "runs on" and "part of". Keep a connector only for a runtime call the point depends on. Prevents the layer cake (a stack of full-width bands, one per abstraction, each with a row of boxes) and the one-to-one arrow strip, both of which hide what runs inside what. `containment.svg` beside this file is a worked example.

## Nested containers

For what runs inside what: deployment, process boundaries, ownership. Draw a dashed rect per boundary with an italic grey label top left, boxes inside it inset 12 to 16, two or three levels deep. A sub-component sits literally inside its parent, so no arrow says "part of". Add connectors only for real runtime relationships. Prevents a flat row of siblings joined by "contains" arrows.

## Request flow

For the path of one request. Left to right, entry point as a stadium on the left, orthogonal solid connectors, 2 to 4 word bold labels above the line where a label adds something. A branch is a diamond; a fan-out is three targets and `…`. Use a second line weight only for two real flow classes (thin grey for control, thick black for data). Prevents arrow soup where no path can be traced.

## Layered stack

For abstraction levels, and only when layers truly stack: every component spans its layer and nothing in one layer runs inside a part of another. A system whose components run on nodes, or whose parts replace stock ones, is a containment stack instead. Full-width bands with an 8 to 16 gutter, an italic grey label outside each band on the left, components inside. No arrows between adjacent layers; adjacency already says "sits on". Three or four bands at most. Prevents the seven-layer stack with invented middle layers.

## Comparison matrix

For N options against M attributes. Overlapping grouping frames: solid grey column frames crossed by dashed row frames, no cell borders, header rules or zebra striping, italic column heads. When a cell value is categorical, let the cell fill be the value and drop the text. Prevents a spreadsheet with rounded corners.

## Before and after

For one change. Two panels with identical internal geometry so the difference is the only thing that moves, short panel labels, one chunky filled block arrow between them (a line arrow means data flow). Grey out or strike through what the change removes and put the accent hue on what it adds. Prevents two unrelated pictures where the reader hunts for the difference.

## Phase progression

For three or more states over time. As before and after with N panels and a small italic tag over each. Accumulate: each panel adds to the last, so the reader tracks one moving part. Prevents N diagrams with no shared anchor.

## Roll-up

For many things feeding one: aggregation, collection, scheduling. A column of identical small sources on the left (three plus `⋮`), thin connectors converging on one larger box. Keep the sources identical; their sameness is the point. Prevents drawing all twelve and running out of canvas.

## Quadrant map

For position on two continuous dimensions. Two axis lines, no frame or gridlines, italic grey axis labels at the ends, items as small marks with labels on hairline leaders. Do not label the quadrants. Prevents the 2x2 with four tinted cells and a paragraph in each.

## Whiteboard mechanism

For how an algorithm or protocol works. Sharp corners, white fills, black lines, one row per step with identical geometry, `⋮` for elided steps, small inline marks (`✓`, `↺`) as annotations. Small multiples do the work. Prevents an architecture diagram pretending to explain a mechanism.

## Network topology

For physical or logical connectivity and fabrics. Vertical bus bars (5 to 7 wide) as the fabrics; nodes join them with 2-wide lines in the fabric's colour. Colour encodes fabric identity, which is the one place a higher hue count is fine (declare `<!-- categorical: N -->`). Node groups are dashed containers. Prevents a mesh of crossing lines with no spine.

## Feedback loop

For autoscaling, retries, reconciliation. A genuine cycle laid out as a rectangle so connectors stay orthogonal, each edge labelled with the signal it carries, the setpoint or threshold as a dashed line in the accent hue. Add a small inline plot when behaviour over time is the point. Prevents a ring of arrows that hides the mechanism.

## Paired-value scale

For N items that each carry two values on one scale, where both position and gap matter (current against limit, start against finish). One horizontal axis, no frame or gridlines, one row per item at a fixed pitch with names right-anchored outside the plot. Two filled dots joined by a 2-wide `#ced4db` rule (emit the rule first). Colour says which of the two values, one hue each, named once on the first row with italic leaders, never a legend. Use a log axis when values span more than one order of magnitude and say so at the axis end. Prevents a table of numbers that hides a 60x spread.

## Oblique planes

For one node attached to several planes at once, where objects rest on the planes. Each plane is a 45 degree oblique slab, `M{X},{Y} l{-D},{D} h{W} l{D},{-D} z`, with width to depth between 4:1 and 5:1, stacked by pure vertical translation at 40 to 45% of the depth, the top slab painted first. Fill at 0.16 to 0.21 opacity, outline 2 wide in the hue's dark stop. At most three slabs. Seat objects with their base line at the plane top plus half the depth, and paint objects after planes. If objects stand on different slabs, keep the base line at least 12 from every slab edge. Labels stay horizontal; cubes and cylinders are neutral, and colour is one hue per plane carried through its fill, outline, connector and label. Prevents decorative 3D on boxes that have no depth to show; if the planes are not simultaneous, use a layered stack and stay flat.

## When nothing fits

Say which archetypes you considered and why each fails, in one line each. Then check again that the figure should exist at all, because failing to fit is weak evidence the content is prose. Compose from the style rules anyway: a new composition is never a licence for new styling.
