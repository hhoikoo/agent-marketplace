# Style tokens

The default look: flat, one ink, a blue-tinted neutral ramp, and colour spent on one meaning. A project overrides values by passing its own token file to the linter (`tokens.default.json` lists every key) and its own fonts through `--font-css`. The values below are the defaults; where the caller supplies a font, palette or canvas, use theirs and keep the rules that do not name a value.

## Canvas

`viewBox="0 0 1000 H"` with H at most 560, so one unit is one rendered pixel and the type scale stays true. A taller figure is scaled down by the page, and every size shrinks with it. Crop to 8 units of margin on every side. Start with a full-bleed white `rect`.

## Type

- Font family comes from the caller. The default is the system sans stack in `tokens.default.json`; mono is for literal identifiers only (config keys, ports, paths), at the same size as the text beside it.
- Size ladder: 13.33, 15.56, 17.78 (default), 20, 22.22, 26.67. Use three sizes per figure, four at most. Two sizes within one unit of each other (13, 13.5, 14) are the signature of generated output.
- Weights 400 and 700 only. Hierarchy comes from weight, colour and italic, not size. Bold names a thing, italic describes the picture (zones, roles, annotations). Size is never emphasis.
- Budget text width as `font-size x (0.55 x latin_chars + 0.88 x hangul_chars)`, mono as `0.50` and `1.00`. SVG text does not wrap; a box that is too narrow lets the text spill out of it. The formula runs wide on purpose.

## Colour

- Two inks: `#000000` for outlines and primary text, `#3a414a` for connectors.
- Neutral ramp (blue-tinted, not true grey): `#f2f3f5 #eef0f3 #dfe3e8 #ced4db #b4bdc8 #979ea8 #7d8998`, text greys `#4c535d #6f7681`.
- Accent hues come as pale (area fill), mid (stroke), dark (text): amber, blue, teal, green, pink. Red `#e81313` marks defects only. No yellow or cyan lines.
- Colour encodes exactly one variable per figure (ownership, tenant, layer, novelty, state). If you cannot name it in one word, use no colour.
- Two or three hues. More only when each hue is one member of a categorical set; declare it with `<!-- categorical: N -->`.
- Spend saturation on small things: a 2-unit stroke, one word. Saturated fills stay under 20% of the canvas; a matrix whose cell fill is the value declares `<!-- fill-as-value -->`.

## Geometry

- Stroke width 2 for outlines. A heavier 3 or 4 marks the one flow being argued. Round joins.
- Pick one corner register per file: `rx="6"` everywhere, or sharp everywhere. A stadium (`rx` = half the height) means an external system and nothing else.
- Dimensions in multiples of 4. Repeated siblings share width and pitch exactly. Box padding 16, container inset 12 to 16 with a 38 band on top for the container label, gutters 8 to 16 inside a container and 28 to 48 between.
- Relative geometry is exact; absolute position can float.

## Connectors

- One arrowhead everywhere: a filled triangle, `markerWidth` 6, `refX` 7.5 (copy it from `shapes.svg`). Define one marker per colour with an explicit fill, because `context-stroke` is not supported everywhere.
- Orthogonal routes with rounded elbows whose radius matches the box radius: `M650,325 H734 Q740,325 740,331 V419 Q740,425 746,425 H824` (radius 6 on `rx="6"` boxes). Curves are for leader lines only.
- The marker puts the tip 1.5 stroke widths past the path end, so the stem stops inside the head and never shows beside the point. End the path 1.5 x stroke width short of the target's border: 3 short at width 2, 4.5 at width 3, 6 at width 4. The tip then touches the border. The head base sits 4.5 x stroke width behind the path end, so keep the last straight run after an elbow at least 5 x stroke width plus the elbow radius (16 at width 2 and radius 6).
- Never set `stroke-linecap="round"` on a path with a marker. The cap bulges past the stem end by half the stroke width and would poke past the tip under any other `refX`; the marker already finishes the line.
- Line meaning: solid is real flow, dashed `6 4` is a logical link or a boundary, dotted is telemetry, `#dfe3e8` is the route not taken.

## Shapes

| shape | means |
|---|---|
| rounded rect | component |
| stadium | external system |
| dashed rect, no fill | boundary or zone |
| solid `#f2f3f5` band | grouping |
| diamond | decision |
| cylinder | datastore |
| card stack, offset 15 right and 8 down | "N of these" |

Markup for the cylinder, card stack, diamond, block arrow and per-colour markers is in `shapes.svg`. Draw three of a repeated thing plus `…` or `⋮`, never all N. A box inside a box means part of or runs on, so it needs no arrow. An architecture figure nests (component inside what runs it) rather than lining components up in rows; `archetypes.md` has the containment stack. Inactive or superseded is grey and dotted, or struck through.

## Text in a figure

- Two to four words per label, noun phrases for nodes, plain present verbs for arrows, sentence or lower case, no terminal period.
- No title and no caption: the page around the figure carries them. A multi-panel comparison gets short panel labels (`before`, `after`).
- No legend. Name a thing in place with an italic grey label on a hairline leader.
- Skip vague head nouns (layer, engine, platform, manager, handler) unless they are part of a real component's name.
- No em dash, en dash (except in numeric ranges), middle dot or emoji. The rule is for prose: a math label may use a middle dot between math operands (a letter, number or short parenthesised group, as in `q · k` or `a·b·c`), never between words or acronyms (`CPU · GPU` fails) and the minus sign `−` (U+2212).
- Korean: drop particles, no sentence endings inside a box, keep compounds closed, set annotations upright because the italic face has no Hangul.

## Forbidden

Gradients, shadows, filters, glow, left-border or top-band accents on a box, tinted rounded callout asides, pill badges, emoji, an in-canvas title, a legend, true grey, a colour that encodes nothing, a centred-everything layout.

## Emission order

SVG paints in document order, so a label emitted before an overlapping shape is hidden. Emit: background, `<defs>`, containers, boxes, connectors, all text last. A line drawn under a label can still cross the glyphs (a cylinder's cap arc is the usual case); move the label or resize the shape.
