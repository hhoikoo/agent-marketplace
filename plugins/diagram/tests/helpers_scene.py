"""Scene for tests/manim.sh: the redraw-safe fade and the grid clipper."""
from manim import Scene, Line, VGroup, Circle, ValueTracker, always_redraw
import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()


class T(Scene):
    def construct(self):
        g = S.grid([-3, 3], [-2, 2])
        for ln in g:
            ln.rotate(0.4)
        c = S.clip_lines(g, [-2, 2], [-1, 1])
        self.add(c)
        m, a = S.redraw_fade(lambda: Circle(radius=0.5))
        self.add(m)
        self.play(a)
        try:
            S.fade_in(m)
            raise SystemExit("fade_in on a redrawn object did not raise")
        except ValueError as e:
            print("check redraw_fade ok; fade_in raised")
        self.wait(0.1)
        print("check clip_lines kept %d of %d lines" % (len(c), len(g)))
