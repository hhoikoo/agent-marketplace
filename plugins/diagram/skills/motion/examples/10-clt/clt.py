"""Central limit theorem: the mean of more samples forms a bell, on one fixed scale."""
import numpy as np
from manim import Scene, VGroup, Rectangle, ValueTracker, always_redraw, Line, ParametricFunction, UP, RIGHT
import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
NB = 32
X0, W = -4.0, 8.0          # histogram spans x in [X0, X0 + W], values in [0, 1]
BASE = -2.1
SC = 0.8                   # height in units per unit of density, the same for every stage
N = 4000
rng = np.random.default_rng(7)


def bars(counts):
    g = VGroup()
    bw = W / NB
    for i, c in enumerate(counts):
        h = c / N * NB * SC          # density estimate: count / (N * bin width in value)
        if h < 0.01:
            continue
        g.add(Rectangle(width=bw - 0.04, height=h, stroke_width=0, fill_color=S.accent,
                        fill_opacity=0.85).move_to([X0 + (i + 0.5) * bw, BASE + h / 2, 0]))
    return g


class CLT(Scene):
    def construct(self):
        axis = Line([X0 - 0.2, BASE, 0], [X0 + W + 0.2, BASE, 0], stroke_color=S.muted, stroke_width=2)
        ticks = VGroup(*[Line([X0 + W * f, BASE, 0], [X0 + W * f, BASE - 0.1, 0], stroke_color=S.muted, stroke_width=2)
                         for f in (0, 0.5, 1.0)])
        nums = VGroup(*[S.label(t, 14, color=S.muted).move_to([X0 + W * f, BASE - 0.28, 0])
                        for f, t in ((0, "0"), (0.5, "0.5"), (1.0, "1"))])
        self.add(axis, ticks, nums)           # the axis stays for all three stages
        lab = None
        for k, tag in ((1, "mean of 1 sample"), (2, "mean of 2 samples"), (8, "mean of 8 samples")):
            data = rng.random((N, k)).mean(axis=1)
            bins = np.minimum((data * NB).astype(int), NB - 1)
            cnt = ValueTracker(0)
            h = always_redraw(lambda bins=bins, cnt=cnt: bars(np.bincount(bins[:int(cnt.get_value())], minlength=NB)))
            nl = S.label(tag, 22, color=S.muted).move_to([X0 + 1.5, 2.55, 0])
            self.play(*S.fade_in(nl))
            self.add(h)   # lint: ok (zero count: nothing drawn until the tracker moves)
            self.play(cnt.animate.set_value(N), run_time=3.2, rate_func=lambda u: u ** 0.7)   # lint: long
            if k == 8:
                sd = np.sqrt(1 / 12 / 8)
                pdf = lambda x: np.exp(-((x - 0.5) ** 2) / (2 * sd ** 2)) / (sd * np.sqrt(2 * np.pi))
                curve = ParametricFunction(lambda u: np.array([X0 + W * u, BASE + pdf(u) * SC, 0]),
                                           t_range=[0.02, 0.98], stroke_color=S.fg, stroke_width=3)
                self.play(S.draw(curve, run_time=S.motion["draw"] * 1.6))
                cl = S.label("normal curve", 20, color=S.fg)
                cl.next_to(np.array([X0 + W * 0.70, BASE + pdf(0.70) * SC, 0]), UP + RIGHT, buff=0.1)
                self.play(*S.fade_in(cl))
                self.wait(1.5)
            else:
                self.wait(0.9)
                self.play(*S.fade_out(h, nl))
                self.remove(h)
