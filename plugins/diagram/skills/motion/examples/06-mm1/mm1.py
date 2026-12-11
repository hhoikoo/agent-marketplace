"""M/M/1 queue: mean latency against utilisation, the hockey stick."""
import numpy as np
from manim import DOWN, LEFT, RIGHT, UL, UP, Line, Scene, ValueTracker, VGroup, always_redraw, linear

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
CURVE = S.accent
Y_MAX = 24


def T(rho):
    return 1.0 / (1.0 - rho)


class MM1(Scene):
    def construct(self):
        ax = S.axes([0, 1, 0.2], [0, Y_MAX, 4], 900, 340)
        ax.move_to([0.0, 0.0, 0]).shift([-0.3, -0.02, 0])
        xl = S.label("load (utilisation)", 17.78, italic=True, color=S.muted).next_to(ax.c2p(1, 0), DOWN, buff=0.34).align_to(ax.c2p(1, 0), RIGHT)
        yl = S.label("mean latency, in service times", 17.78, italic=True, color=S.muted).next_to(ax.c2p(0, Y_MAX), UP, buff=0.1).align_to(ax.c2p(0, 0), LEFT)
        self.add(ax, xl, yl)
        self.wait(S.motion["hold"])

        cap = S.dashed(Line(ax.c2p(1, 0), ax.c2p(1, Y_MAX), stroke_width=2, color=S.subtle))
        capl = S.label("capacity", 17.78, color=S.muted).next_to(ax.c2p(1, 12), RIGHT, buff=0.15)
        self.play(S.draw(cap, run_time=0.9))
        self.play(*S.fade_in(capl))

        # one pass: a point leads the curve, so the curve is drawn by the sweep and nothing is retraced
        lo, hi = 0.03, 0.95
        rho = ValueTracker(lo)

        def factory():
            r = rho.get_value()
            curve = ax.plot(T, x_range=[0, r, 0.002], color=CURVE, stroke_width=3, use_smoothing=False)
            pt = S.point(ax.c2p(r, T(r)), filled=True, color=CURVE, r=8)
            a = S.label(f"load {r:.2f}", 17.78, color=S.muted)
            b = S.label(f"latency {T(r):.1f}x", 17.78, color=S.fg)
            tag = VGroup(a, b).arrange(DOWN, aligned_edge=LEFT, buff=0.06)
            tag.next_to(ax.c2p(r, T(r)), UL, buff=0.2)
            # keep the readout clear of the y axis and its ticks while the point is near the left edge
            tag.shift(RIGHT * max(0.0, ax.c2p(0, 0)[0] + 0.3 - tag.get_left()[0]))
            return VGroup(curve, pt, tag)

        mob, fade = S.redraw_fade(factory)
        self.add(mob)
        self.play(fade)
        self.wait(0.6)
        # constant speed along the curve on screen: map time to rho by arc length
        rs = np.linspace(lo, hi, 600)
        pts = np.array([ax.c2p(r, T(r))[:2] for r in rs])
        cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        frac = lambda t: float(np.interp(t * cum[-1], cum, (rs - lo) / (hi - lo)))
        self.play(rho.animate.set_value(hi), run_time=4.5, rate_func=frac)  # lint: long
        self.wait(S.motion["hold"] + 0.4)
