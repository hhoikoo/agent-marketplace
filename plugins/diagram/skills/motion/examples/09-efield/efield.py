"""Electric field lines of a positive and a negative charge: lines leave +, end on -."""
import numpy as np
from manim import Scene, VGroup, VMobject, Polygon, Line, LaggedStart
import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
QP, QN = np.array([-1.7, 0.0]), np.array([1.7, 0.0])
R_CLIP = 2.8   # lines end on a circle of this radius, so no straight edge shows at the frame


def E(p):
    out = np.zeros(2)
    for q, c in ((1.0, QP), (-1.0, QN)):
        d = p - c
        out += q * d / (np.dot(d, d) ** 1.5 + 1e-9)
    return out


def trace(start):
    """Follow E from `start` until the line reaches the negative charge or leaves the circle R_CLIP."""
    p, pts = np.array(start, float), []
    for _ in range(3000):
        pts.append(np.array([p[0], p[1], 0.0]))
        e = E(p)
        p = p + 0.04 * e / np.linalg.norm(e)
        if np.linalg.norm(p - QN) < 0.2 or np.linalg.norm(p) > R_CLIP:
            pts.append(np.array([p[0], p[1], 0.0]))
            break
    return pts


def head_at(pts, frac):
    i = max(1, min(len(pts) - 2, int(len(pts) * frac)))
    d = pts[i + 1] - pts[i - 1]
    d = d / np.linalg.norm(d)
    perp = np.array([-d[1], d[0], 0])
    L = 0.14
    c = pts[i]
    return Polygon(c + d * L * 0.6, c - d * L * 0.4 + perp * L * 0.5, c - d * L * 0.4 - perp * L * 0.5,
                   stroke_width=0, fill_color=S.fg, fill_opacity=1)


def line_of(pts):
    m = VMobject(stroke_color=S.muted, stroke_width=2)
    m.set_points_smoothly(pts[::3] + [pts[-1]])
    return m


class EField(Scene):
    def construct(self):
        out_lines, out_heads, in_lines, in_heads = VGroup(), VGroup(), VGroup(), VGroup()
        # the set of lines is mirror symmetric: a line that leaves + and runs off to the left has a
        # mirror twin that comes in from the right and ends on -, travelling toward it
        degs = [0, 15, 45, 75, 105, 135, 165, 180, -15, -45, -75, -105, -135, -165]
        for d in degs:
            a = np.radians(d)
            pts = trace(QP + 0.22 * np.array([np.cos(a), np.sin(a)]))
            if len(pts) < 8:
                continue
            reaches_neg = np.linalg.norm(pts[-1][:2] - QN) < 0.3
            out_lines.add(line_of(pts))
            out_heads.add(head_at(pts, 0.5))
            if not reaches_neg:
                twin = [np.array([-p[0], p[1], 0.0]) for p in reversed(pts)]
                in_lines.add(line_of(twin))
                in_heads.add(head_at(twin, 0.5))
        qp = S.point(np.append(QP, 0), filled=True, color=S.accent, r=14)
        qn = S.point(np.append(QN, 0), filled=True, color=S.fg, r=14)
        sp = VGroup(Line([-0.1, 0, 0], [0.1, 0, 0]), Line([0, -0.1, 0], [0, 0.1, 0])).set_stroke(S.bg, 3).move_to(qp)
        sn = Line([-0.1, 0, 0], [0.1, 0, 0]).set_stroke(S.bg, 3).move_to(qn)
        self.play(*S.fade_in(qp, qn, sp, sn))
        self.wait(0.7)
        self.play(LaggedStart(*[S.draw(m, run_time=S.motion["draw"] * 2) for m in out_lines], lag_ratio=0.1))
        self.play(*S.fade_in(out_heads))
        self.wait(0.3)
        self.play(LaggedStart(*[S.draw(m, run_time=S.motion["draw"] * 2) for m in in_lines], lag_ratio=0.1))
        self.play(*S.fade_in(in_heads))
        self.wait(1.2)
