"""Consistent hashing: a fourth node joins. Keys stay where their hash puts them; ownership changes."""
import numpy as np
from manim import BOLD, DOWN, LEFT, RIGHT, UP, Arc, Circle, Scene, VGroup

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
R = 1.75
C = np.array([0.0, -0.05, 0.0])
# one accent, the mark colour, for what the slide names: node D and the keys it takes over
ACCENT = S.accent
NODES = {"A": 20, "B": 150, "C": 255}
D_AT = 98
# key angle (degrees clockwise from the top) = its hash, fixed; value = owner before D joins
KEYS = [(275, "A"), (300, "A"), (330, "A"), (350, "A"), (5, "A"),
        (26, "B"), (36, "B"), (45, "B"), (53, "B"), (61, "B"), (70, "B"), (110, "B"), (130, "B"),
        (165, "C"), (190, "C"), (215, "C"), (240, "C")]


def pos(deg, r=R):
    t = np.radians(deg)
    return C + r * np.array([np.sin(t), np.cos(t), 0.0])


class Ring(Scene):
    def construct(self):
        ring = Circle(radius=R, stroke_width=2, stroke_color=S.subtle).move_to(C)
        self.add(ring)
        for n, deg in NODES.items():
            p = S.point(pos(deg), filled=True, color=S.fg, r=12)
            lab = S.label(n, 20, BOLD).move_to(pos(deg, R + 0.5))
            self.add(p, lab)
        dots = []
        for deg, owner in KEYS:
            d = S.dot(pos(deg), S.muted, r=6).set_z_index(2)
            dots.append(d)
            self.add(d)
        note = VGroup(S.label("each key belongs to", 17.78, color=S.muted),
                      S.label("the next node clockwise", 17.78, color=S.muted)).arrange(DOWN, aligned_edge=LEFT, buff=0.08)
        note.move_to([-4.0, 1.0, 0]).align_to([-5.3, 0, 0], LEFT)
        self.add(note)
        self.wait(S.motion["hold"] + 0.4)

        # node D joins: the point and its label appear together, the label beside the point
        dp = S.point(pos(D_AT), filled=True, color=ACCENT, r=12)
        dl = S.label("node D joins", 20, BOLD, color=ACCENT).next_to(pos(D_AT, R + 0.3), RIGHT, buff=0.1)
        self.play(*S.fade_in(dp, dl))
        self.wait(0.7)

        # D takes the keys between the previous node (A at 20) and itself: that arc lights up first
        # the arc runs between the two discs: it starts at A's disc edge and ends at D's (disc radius 12 px plus a 2 px gap)
        gap = 2 * np.arcsin(0.14 / (2 * R))
        a0, a1 = np.radians(NODES["A"]) + gap, np.radians(D_AT) - gap
        arc = Arc(radius=R, start_angle=np.pi / 2 - a0, angle=-(a1 - a0),
                  arc_center=C, stroke_width=5, stroke_color=ACCENT)
        self.play(S.draw(arc, run_time=1.0))
        mine = [d for d, (deg, owner) in zip(dots, KEYS) if NODES["A"] < deg <= D_AT]
        tag = S.label("6 of 17 keys change owner", 17.78, color=S.fg).next_to(pos(59, R + 0.45), RIGHT, buff=0.08)
        self.wait(0.3)
        # the keys stay at their hash positions; only their colour changes to the new owner
        self.play(*[d.animate.set_fill(ACCENT).set_stroke(ACCENT) for d in mine], run_time=S.motion["emph"] + 0.2)
        self.play(*S.fade_in(tag))
        self.wait(S.motion["hold"] + 0.8)
