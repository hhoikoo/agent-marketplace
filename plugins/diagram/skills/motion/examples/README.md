# Motion examples

One line per example: the technique and the file to open first. Each folder holds the scripts and a `slide.md` with the technique, the files to copy and the rule it shows. Rule names such as "Order inside a step", "Correctness" and "Continuous motion" refer to the slide engine's `docs/motion.md`. Image paths in a `slide.md` are where a deck keeps its figures: copy the render from `out/` there.

## Manim scenes

Render each with `render.sh <theme.css>...` in its folder (base theme first). The `*.py` files at this level render with `scripts/render.sh --scene`.

- `ec_add.py`: elliptic curve point addition, then a point sliding along the curve.
- `lattice.py`: a long lattice basis reduced to a short one, then a lattice point hidden under noise.
- `field.py`: a vector field and a particle that follows it.
- `05-lintrans/lintrans.py`: a continuous transform; one `ValueTracker` blends the identity into a matrix, and the readout fades in after the move.
- `06-mm1/mm1.py`: a plot whose point and readout follow the curve; a long sweep marked `# lint: long`.
- `07-ring/ring.py`: a structure changing ownership; keys stay put and only the colour of the keys a new node takes over changes.
- `09-efield/efield.py`: field lines traced numerically, drawn in reading direction, arrowheads fading in once the lines arrive.
- `10-clt/clt.py`: a histogram converging to a curve, ending on the finished figure.
- `11-gradient/gradient.py`: a `TracedPath` trail behind a moving point, drawn twice with two step sizes.

## Stepped SVG figures

These are figure scripts that write one SVG per step and merge them with the slide engine's `merge_steps.py` (set `SLIDE_ENGINE` to that checkout). The step SVGs are in each folder (in `08-paged-kv/steps/` for that one) and the merged SVG is written to its `out/` folder.

- `01-pipe/fig_pipe.py`: caption replacement plus a move; 12 cells slide together, then the stall boxes fade in, then the caption arrives. `style.css` holds the move stubs.
- `02-cas/fig_cas.py`: choreographed moves over several steps; `DELAYS` staggers the start of each move.
- `03-vm/fig_vm.py`: a repaint that holds (`data-hold`), with `data-d` delays so later parts wait for an arrow to land.
- `04-transformer/f_transformer.py`: a flow sequenced layer by layer, each stage shown after the arrows into it.
- `08-paged-kv/paged_kv.py`: a figure whose used pages are repainted in place; `slide.css` times an HTML caption after the brace label.
- `12-replay/fig_replay.py`: a request sent twice with `g.tag(replay=2)`, so the old copy dims while the new draw sweeps over it.

The shared drawing helpers are `figlib.py` (01, 02, 03, 12), `fig.py` (04) and `svgkit.py` (08). `common.py` (05, 09, 10) holds the clipping and matrix readout helpers.
