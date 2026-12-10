"""Ready-made figure scenes. render.sh passes the inputs through the environment:

    MOTION_CSS    theme CSS files, base first, joined with ':'
    MOTION_SVG    the figure; for Morph, two or more figure states joined with ':'
    MOTION_SIZE   frame in CSS px, WxH (default: the page body the scene fills)
    MOTION_TEXT   paths (default: glyph outlines from the page's font files) or pango

Reveal  plays a figure's data-at steps in order, the base drawn from the start.
Morph   moves from each figure state to the next, matching parts by id.

For anything else, write a scene that imports house_style (see SKILL.md).
"""
import os

from manim import Scene

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
TEXT = os.environ.get("MOTION_TEXT", "paths")
SVGS = [p for p in os.environ.get("MOTION_SVG", "").split(os.pathsep) if p]


class Reveal(Scene):
    def construct(self):
        fig = S.load_figure(SVGS[0], TEXT)
        hs.reveal(self, fig)


class Morph(Scene):
    def construct(self):
        if len(SVGS) < 2:
            raise SystemExit("Morph needs two or more figure states in MOTION_SVG")
        figs = [S.load_figure(p, TEXT) for p in SVGS]
        self.add(figs[0].mob)
        self.wait(S.motion["hold"])
        for a, b in zip(figs, figs[1:]):
            self.play(S.morph(a, b))
            self.remove(*self.mobjects)
            self.add(b.mob)
            self.wait(S.motion["hold"])
