"""Elliptic curve point addition: y^2 = x^3 - 2x + 2.

Adds P and Q, draws the line through them to the third point, reflects that
point across the x axis to P + Q, then slides Q along the curve so the
construction is seen to hold for any Q. The last frame is the print still.

    render.sh --css theme.css --size 1120x592 --scene examples/ec_add.py --name ECAdd

Lessons kept in the code: named points are open rings, the sum is filled in
the accent colour; labels sit off the curve and never on it; lines draw in
the direction they are built; Q is moved with a ValueTracker and every
dependent part is redrawn from it, so nothing stale is left on screen.
"""
import numpy as np
from manim import (
    BOLD, LEFT, RIGHT, UL, UP, Line, Scene, ValueTracker, always_redraw,
)

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
ACCENT = S.color("brand", S.accent)

A, B = -2.0, 2.0
U = 0.82                              # Manim units per plot unit (82 px)
SHIFT = np.array([0.2, -0.15, 0])


def f(x):
    return x ** 3 + A * x + B


def to(x, y):
    return np.array([x * U, y * U, 0]) + SHIFT


def add(p, q):
    s = (q[1] - p[1]) / (q[0] - p[0])
    x3 = s * s - p[0] - q[0]
    y3 = s * (p[0] - x3) - p[1]
    return (x3, -y3), (x3, y3)        # the third point, then P + Q


class ECAdd(Scene):
    def construct(self):
        roots = np.roots([1, 0, A, B])
        x0 = roots.real[np.isreal(roots)].min()
        xmax = 2.4
        axes = S.plain_axes((-3.2, 3.6), (-3.35, 3.35), unit_px=U * 100).shift(SHIFT)

        def branch(t):  # lower half right to left, then upper half left to right
            x = x0 + (xmax - x0) * abs(t)
            y = np.sqrt(max(f(x), 0.0))
            return (x, y if t >= 0 else -y)

        curve = S.param_curve(branch, (-1, 1, 0.002), unit_px=U * 100, color=ACCENT).shift(SHIFT)
        eq = S.label("y² = x³ + ax + b", 24, BOLD, color=ACCENT).to_corner(UL, buff=0.2)
        self.add(axes, curve, eq)
        self.wait(S.motion["hold"])

        P = (-1.6, np.sqrt(f(-1.6)))
        qx = ValueTracker(0.5)

        def Q():
            x = qx.get_value()
            return (x, -np.sqrt(f(x)))

        pP = S.point(to(*P))
        # the line leaves P up and to the left and the curve runs up and to
        # the right, so the free side of P is its left
        lP = S.label("P", 22, BOLD).next_to(pP, LEFT, buff=0.12)
        pQ = always_redraw(lambda: S.point(to(*Q())))
        # the line runs up and to the left of Q and the curve runs below and
        # beside it, so the space straight above Q is the free side
        lQ = always_redraw(lambda: S.label("Q", 22, BOLD).next_to(to(*Q()), UP, buff=0.14))
        self.play(*S.fade_in(pP, lP, pQ, lQ))
        self.wait(0.3)

        def line_pts():  # from P, past Q, to beyond the third point
            R, _ = add(P, Q())
            a, b = to(*P), to(*R)
            d = (b - a) / np.linalg.norm(b - a)
            return a - d * 0.9, b + d * 0.6

        line = Line(*line_pts(), stroke_width=2, color=S.fg)
        # beyond the line's open end, clear of the axes and the curve, and
        # tied to that end while Q moves
        lline = S.label("line through P and Q", 20).next_to(line.get_start(), LEFT, buff=0.12)
        self.play(S.draw(line, run_time=0.9), *S.fade_in(lline))
        line.add_updater(lambda m: m.put_start_and_end_on(*line_pts()))
        lline.add_updater(lambda m: m.next_to(line.get_start(), LEFT, buff=0.12))
        self.bring_to_front(pP, pQ)

        pR = always_redraw(lambda: S.point(to(*add(P, Q())[0])))
        lR = always_redraw(lambda: S.label("third point", 20)
                           .next_to(to(*add(P, Q())[0]), RIGHT, buff=0.14))
        self.play(*S.fade_in(pR, lR))
        self.wait(0.4)

        def reflection():
            R, Sum = add(P, Q())
            return S.dashed(Line(to(*R), to(*Sum) + np.array([0, -0.09, 0]),
                                 stroke_width=2, color=ACCENT))

        flip = reflection()
        lflip = always_redraw(lambda: S.label("reflect", 20, italic=True, color=ACCENT)
                              .next_to(to(add(P, Q())[0][0], add(P, Q())[1][1] * 0.45), RIGHT, buff=0.14))
        self.play(S.draw(flip), *S.fade_in(lflip))
        flip.add_updater(lambda m: m.become(reflection()))
        pS = always_redraw(lambda: S.point(to(*add(P, Q())[1]), filled=True, color=ACCENT))
        lS = always_redraw(lambda: S.label("P + Q", 22, BOLD, color=ACCENT)
                           .next_to(to(*add(P, Q())[1]), RIGHT, buff=0.14))
        self.play(*S.fade_in(pS, lS))
        self.wait(1.0)

        for target in (0.95, 0.5):  # any Q: slide it along the curve and back
            self.play(qx.animate.set_value(target), run_time=S.motion["move"] * 1.4,
                      rate_func=S.ease_move)
            self.wait(0.25)
        self.wait(1.5)
