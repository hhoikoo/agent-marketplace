---
name: motion
description: Render a Manim video in the house style of a page, from its theme CSS. Use for a transition between two states of a diagram that CSS steps cannot show well, or for continuous math such as vector spaces and fields, flows, plots, attention, elliptic curves and lattices. Not for drawing static boxes.
argument-hint: "<what should move> [figure.svg ...] --css <theme.css>"
---

# Motion

Make a short video that sits on a page or slide and looks like the rest of it: the same colours, fonts, stroke weights, type sizes and timing, all read from the page's theme CSS. The output is a transparent WebM and a last-frame PNG with alpha, which the page uses as the poster and the print still.

`$ARGUMENTS` says what should move, and may name figure SVGs and the theme CSS files.

Paths below are relative to this skill's folder, the one that holds this file. The diagram skill is its sibling, `../diagram`.

## When to use it

A diagram SVG with `data-at` steps (see the diagram skill) and the page's CSS already draw static boxes and step reveals. Use Manim only for the list below. `examples/README.md` lists a worked example for each technique, stepped SVG figures and Manim scenes.

Manim is for:

1. A transition between two states of a figure that CSS cannot do well: parts that move, resize or reshape while others stay.
2. Continuous or mathematical motion: vector spaces and fields, fluid flow, graphs and plots, transformer attention, elliptic curve point addition, lattice bases with short vectors and noise.

When the project has a motion guide (a slide engine keeps it at `docs/motion.md`), read it first. It owns which moments deserve motion, timing, easing and order; this file covers the tooling.

## Setup

Manim runs through `uvx`, so nothing is installed into the system Python:

```sh
uvx --from manim --with fonttools --with brotli --with uharfbuzz --with skia-pathops manim ...
```

`scripts/render.sh` and `scripts/mpython` build that command and check first for `uv` and for cairo, the one system library Manim needs. When cairo is missing they print the install command (`brew install cairo pkg-config` on macOS, `sudo apt install libcairo2-dev pkg-config` on Debian and Ubuntu). The first run downloads Manim and takes about half a minute.

The theme CSS is the only style input. Pass every file the page loads, base theme first: `--css base.css --css dark.css`. From them the scripts read the `:root` tokens (colours, and the timing tokens `--m-fade`, `--m-draw`, `--m-move`, `--m-stagger`, `--ease-fade`, `--ease-draw`, `--ease-move` when the theme defines them), the `@font-face` files, the figure colour map (rules such as `section svg [fill="#141110" i] { fill: var(--color-fg) }`) and the letter-spacing of the element that hosts figures (`--scope`, default `section`).

Fonts are cut into static weights and renamed in a local cache (`$XDG_CACHE_HOME/diagram-motion`, or `MOTION_CACHE`) at run time. Never commit or ship those cuts: some licences reserve the font name for unmodified files.

## Render

```sh
scripts/render.sh --css theme.css --size 1120x592 figure.svg                # Reveal: plays the data-at steps
scripts/render.sh --css theme.css --size 1120x592 state-a.svg state-b.svg   # Morph: moves from state to state
scripts/render.sh --css theme.css --size 1120x592 --scene my_scene.py --name MyScene
```

`--size` is the box the video fills on the page, in CSS px; 1 Manim unit is 100 px, so `stroke_width` equals CSS px. Output goes to `--out` (default `./motion-out`) as `<Scene>.webm` and `<Scene>.png`. The video is transparent because an opaque one shows as a slightly darker panel on the page, whatever its background colour; for the same reason a figure's full-size background rect is dropped. `--mp4` writes an opaque MP4 instead, for places that cannot play WebM.

**Morph** pairs parts across states by their SVG `id`. A part with the same id in both states moves and reshapes; a part in one state only fades out or in; unnamed parts are paired by tag, text and order, so unchanged parts hold still. Draw both states with the diagram skill and give every part that moves the same id in each.

## Write a scene

A scene imports `house_style` (render.sh puts `scripts` on the Python path):

```python
from manim import DOWN, Scene
import house_style as hs

S = hs.HouseStyle.from_env()   # reads --css, --size and --scope from render.sh
S.configure()

class Plot(Scene):
    def construct(self):
        ax = S.axes([-3, 3, 1], [-2, 2, 1], 720, 480)
        self.add(ax)
        self.play(S.draw(S.curve(ax, lambda x: x ** 3 / 9)))
        self.play(*S.fade_in(S.label("x³ / 9", 20).next_to(ax.c2p(2.5, 1.7), DOWN)))
```

The style object gives:

- Tokens: `S.color("fg")` (finds `--color-fg`) and the shortcuts `S.fg`, `S.muted`, `S.subtle`, `S.rule`, `S.accent`, `S.bg`; `S.fig(hex)` maps a figure colour the way the theme does; `S.motion` holds the durations and `S.ease_fade`, `S.ease_draw`, `S.ease_move` the easings.
- Motion: `S.fade_in(*mobs)` and `S.fade_out` (lists to unpack into `play`), `S.redraw_fade(factory)` for an `always_redraw` object (`FadeIn` on one fails: it returns `(mob, anim)`; `self.add(mob)`, then `self.play(anim)`; the engine lint accepts that add, and a `ValueTracker`, even after a play; each part ends on the fill and stroke opacity its factory gave it), `S.draw(line)` for a line or curve drawing itself, `S.text_in(text)`, and `run_time=S.motion["move"], rate_func=S.ease_move` for moves.
- Text: `S.label(text, size, weight, italic=...)` in the theme font at `size` CSS px; use the diagram type sizes.
- Math: `S.axes` (with 14 px tick numbers), `S.plain_axes` (axis lines and italic names only), `S.plane` and `S.grid` (1 px rule-coloured lines), `S.curve` (a graph on axes), `S.param_curve`, `S.vector` and `S.arrow_path` (the diagram skill's arrowhead), `S.point` (a named point: open ring, or filled), `S.dot` (a lattice or grid dot), `S.field` (a vector field), `S.dashed`, `S.clear_under(dots, *labels)`, which removes the dots a label would cover, and `S.clip_lines(lines, x_range, y_range)`, which clips a transformed grid to a region so no line runs past the frame.
- Figures: `S.load_figure(svg)`. `fig.steps()` groups parts by `data-at`, `fig.state(k)` is the figure at step k, `fig["id"]` is one part, `fig.point(x, y)` maps SVG coordinates into the scene. `S.morph(a, b)` and `hs.reveal(scene, fig)` are the built-in transitions.

`examples/README.md` lists a worked example for each technique, Manim scenes and stepped SVG figures. Scenes to start from: `ec_add.py` (elliptic curve point addition, then Q sliding along the curve), `lattice.py` (a long basis reduced to a short one, then a lattice point hidden under noise) and `field.py` (a vector field and a particle that follows it).

## Rules a scene keeps

- Text fades in. Figure text is one filled path per glyph, outlined from the page's own font files with overlapping contours merged; `Write`, `DrawBorderThenFill` and `Create` stroke those outlines and show crossing, half-drawn glyphs mid-animation, although the last frame looks right.
- Lines and curves draw in the direction they are built, and nothing that a line points at appears before the line's source exists.
- A part that moves is one live object (`always_redraw` from a `ValueTracker`), and a static copy swapped out for it is removed, or it stays on screen as a ghost.
- Labels never sit on a curve, a dot or another label: place them beside, and clear background dots under them. A label sits next to what it names and appears with it, never before it; a label of a removed object goes with it.
- Everything is on screen from the start or fades in: `self.add` after the first `self.play` pops an object in (a `ValueTracker` and the object `S.redraw_fade` returns are not drawn; mark any other deliberate add `# lint: ok`). A move starts inside the canvas.
- A change takes at most 1.6 s. A sweep that the argument needs may run longer, up to 6 s, marked `# lint: long`.
- The scene ends on the finished figure, not a fade out: the last frame is the poster and the print still, and shows every named object, apart from the others.
- One accent colour for what is named, the one the page's SVG steps use (`S.accent`, the theme's mark colour), and only theme greys. A scene never adds a highlight colour of its own.
- Exponents and indices are superscripts and subscripts in the label, not a caret or an underscore. Keep labelled points more than 60 px apart.
- Particles do not respawn at random. Fade them out and in, or keep a closed domain.
- An object whose position encodes a fixed value never moves: recolour it. A transform's output differs from its input in look as well as position. A reply is a new arrow in the reply direction. A flow plays layer by layer. State in one sentence what the motion shows, and cut it when you cannot. The slide engine's `docs/motion.md` has the full correctness list.

## Check

1. Look at the motion, not only the last frame, and look again after every rebuild. `scripts/mpython frames.py sheet <video> <sheet.png> --every 2 --bg <page colour>` lays out frames in a grid (`--crop x,y,w,h` zooms in, in video pixels); `dump --bg <page colour>` writes every frame flattened onto the page colour. Check every frame of a text or label animation: defects such as broken glyphs or parts popping behind others show only mid-motion. Make the tiles big enough to judge overlap: crop to the area in question rather than shrinking the whole frame.
2. The poster is a separate check. `scripts/mpython frames.py last <video> <poster.png>` exits 3 and warns when almost nothing is drawn in the last frame. Then open the PNG: every named object is there and none overlaps another.
3. For a figure scene, compare the last frame with the page:

   ```sh
   scripts/chrome-ref.sh --css theme.css --size 1120x592 figure.svg chrome.png
   scripts/mpython compare.py chrome.png motion-out/Reveal.png side-by-side.png
   ```

   Under 1 percent of pixels off by more than 32 of 255 is a match; outlines in the difference panel point to a wrong font, weight or position. A figure ported from another source is compared with that source, element by element, before it is cut into steps.
4. Lint the scene: the slide engine's `engine/motion-tools/lint.py scene.py poster.png` flags run times over 1.6 s, `self.add` after the first play, a last play that fades out everything drawn (fading a helper while the result stays passes) and an empty poster. Lint the figure SVGs with `diagram-lint --tokens <page>/diagram-tokens.json`: the palette check is static and needs the page's own tokens, and it needs no browser (`--no-layout`).
5. Embed the video with the PNG as its poster, so print and overview pages show the final state.

`tests/manim.sh` proves the helpers above in a real render when `uv` and cairo are present.
