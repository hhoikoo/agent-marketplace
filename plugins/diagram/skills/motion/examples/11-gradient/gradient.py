"""Gradient descent on one bowl, drawn twice with the same start: a small step size glides, a large one zigzags."""
import numpy as np
from manim import *

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
A, B = 1.0, 8.0          # loss = (A x^2 + B y^2) / 2, minimum at the origin
SX = 0.62                # screen units per x unit (bowls are drawn narrower than the maths)
SY = 0.8                 # and flatter
CXS = (-2.7, 2.7)      # bowl centres
START = (2.8, 0.85)
RINGS = (0.5, 1.5, 3.0, 5.0, 6.8)    # 6.8 is the loss at START


def grad(p):
    return np.array([A * p[0], B * p[1]])


def run(start, lr, n):
    pts, p = [np.array(start, float)], np.array(start, float)
    for _ in range(n):
        p = p - lr * grad(p)
        pts.append(p.copy())
    return pts


def scr(cx, p):
    return np.array([cx + SX * p[0], SY * p[1], 0])


def bowl(cx):
    g = VGroup()
    for L in RINGS:
        rx, ry = np.sqrt(2 * L / A) * SX, np.sqrt(2 * L / B) * SY
        g.add(Ellipse(width=2 * rx, height=2 * ry, stroke_width=2, stroke_color=S.rule,
                      fill_opacity=0).move_to([cx, 0, 0]))
    return g


class Gradient(Scene):
    def construct(self):
        bowls = [bowl(c) for c in CXS]
        starts = [S.point(scr(c, START), filled=True, color=S.fg, r=6) for c in CXS]
        mins = [S.point(np.array([c, 0, 0]), filled=False, color=S.fg, r=6) for c in CXS]
        s_lab = [S.label("start", 20, color=S.muted).move_to(scr(c, START) + np.array([0.55, 0.0, 0])) for c in CXS]
        m_lab = [S.label("minimum", 20, color=S.muted).move_to([c, -1.45, 0]) for c in CXS]
        leaders = [Line([c, -0.1, 0], [c, -1.25, 0], stroke_width=1, color=S.subtle) for c in CXS]
        self.play(*S.fade_in(*bowls))
        self.play(*S.fade_in(*starts, *mins, *s_lab))
        self.play(*S.fade_in(*leaders, *m_lab))
        t1 = S.label("small step size", 22, color=S.accent).move_to([CXS[0], 1.6, 0])
        t2 = S.label("large step size", 22, color=S.fg).move_to([CXS[1], 1.6, 0])
        self.play(*S.fade_in(t1, t2))
        rule = S.label("next w = w − step size × slope", 20, color=S.muted).move_to([0, -2.3, 0])
        self.play(*S.fade_in(rule))
        self.wait(S.motion["hold"] + 0.3)

        pts1 = [scr(CXS[0], p) for p in run(START, 0.09, 80)]
        pts2 = [scr(CXS[1], p) for p in run(START, 0.22, 40)]
        path1 = VMobject()
        path1.set_points_as_corners(pts1)
        path2 = VMobject()
        path2.set_points_as_corners(pts2)
        d1 = S.point(pts1[0], filled=True, color=S.accent, r=6)
        d2 = S.point(pts2[0], filled=True, color=S.fg, r=6)
        # the trail is traced by the dot itself, so it never runs ahead of it
        trail1 = TracedPath(d1.get_center, stroke_color=S.accent, stroke_width=3)
        trail2 = TracedPath(d2.get_center, stroke_color=S.fg, stroke_width=3)
        self.add(trail1, trail2, d1, d2)  # lint: ok
        self.play(MoveAlongPath(d1, path1, run_time=1.6, rate_func=S.ease_draw),
                  MoveAlongPath(d2, path2, run_time=1.6, rate_func=S.ease_draw))
        self.wait(0.4)
        r1 = S.label("glides to the minimum", 20, color=S.accent).move_to([CXS[0], -1.9, 0])
        r2 = S.label("overshoots and zigzags", 20, color=S.fg).move_to([CXS[1], -1.9, 0])
        self.play(*S.fade_in(r1, r2))
        self.wait(2.2)
