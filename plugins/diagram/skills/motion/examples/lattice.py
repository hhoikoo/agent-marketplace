"""A lattice, a long basis reduced to a short one, then noise.

The dots never move: every basis vector ends on a lattice point, and each
reduction step slides one tip along the other vector, so the viewer sees the
same lattice described by shorter and shorter vectors. The last phase hides a
lattice point under a small error, the picture behind lattice based
post-quantum schemes.

    render.sh --css theme.css --size 1120x592 --scene examples/lattice.py --name Lattice

Lessons kept in the code: no labels on lattice dots (clear_under removes the
dots a label would cover); a static copy swapped for an animated one is
removed, or it stays on screen as a ghost.
"""
import numpy as np
from manim import (
    BOLD, DOWN, DR, RIGHT, UL, FadeOut, Line, Scene, ValueTracker, VGroup, VMobject,
    always_redraw, config,
)

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()
MARK = S.accent
ACCENT = S.color("brand", S.accent)

U = 0.95                                   # Manim units per lattice unit
G1, G2 = np.array([1.0, 0.25]), np.array([0.35, 1.0])
O = np.array([-2.9, -1.7, 0])              # origin of the basis, lower left


def at(c):
    """Lattice coefficients (a, b) -> Manim point."""
    v = c[0] * G1 + c[1] * G2
    return O + np.array([v[0] * U, v[1] * U, 0])


class Lattice(Scene):
    def construct(self):
        W, H = config.frame_width / 2, config.frame_height / 2
        dots = VGroup(*[S.dot(at((a, b)), S.subtle, r=4)
                        for a in range(-12, 20) for b in range(-12, 20)
                        if abs(at((a, b))[0]) < W - 0.15 and abs(at((a, b))[1]) < H - 0.15])
        name = S.label("lattice", 20, italic=True, color=S.muted).to_corner(DR, buff=0.25)
        cap = S.label("long basis", 22, BOLD, color=MARK).to_corner(UL, buff=0.25)
        cap2 = S.label("same lattice, shorter basis", 22, BOLD, color=MARK).to_corner(UL, buff=0.25)
        hp, e = at((6, 1)), np.array([0.42, 0.3, 0])
        lshort = S.label("short vector", 20, BOLD, color=ACCENT).next_to(at((1, 0)), DOWN + RIGHT * 0.3, buff=0.12)
        lh = S.label("hidden lattice point", 20, BOLD, color=MARK).next_to(hp, DOWN, buff=0.14)
        ln = S.label("noisy point", 20, BOLD).next_to(hp + e, RIGHT, buff=0.14)
        S.clear_under(dots, name, cap, cap2, lshort, lh, ln)
        self.add(dots, name)
        self.wait(S.motion["hold"])

        # a long, nearly parallel basis, drawn tail to head
        tip1, tip2 = [at((2, 1))], [at((3, 2))]
        origin = S.point(O)
        s1, s2 = S.vector(O, tip1[0], MARK), S.vector(O, tip2[0], MARK)
        self.play(S.draw(s1[0]), S.draw(s2[0]), *S.fade_in(origin, cap))
        self.play(*S.fade_in(s1[1], s2[1], run_time=0.2))
        self.remove(s1, s2, *s1, *s2)       # swap the static copies for live ones
        v1 = always_redraw(lambda: S.vector(O, tip1[0], MARK))
        v2 = always_redraw(lambda: S.vector(O, tip2[0], MARK))
        self.add(v1, v2)
        self.bring_to_front(origin)
        self.wait(0.8)

        def slide(which, other, k):
            """One reduction step: tip `which` slides by -k times vector `other`."""
            tips = tip1 if which == 1 else tip2
            start = tips[0].copy()
            d = (tip2[0] if other == 2 else tip1[0]) - O
            trace = S.dashed(Line(start, start - k * d, stroke_width=2, color=S.subtle))
            s = ValueTracker(0)

            def update(_):
                tips[0] = start - s.get_value() * k * d
            holder = VMobject().add_updater(update)
            self.add(holder)
            self.play(S.draw(trace, run_time=0.5))
            self.play(s.animate.set_value(1), run_time=S.motion["move"], rate_func=S.ease_move)
            holder.clear_updaters()
            self.remove(holder)
            self.play(*S.fade_out(trace))
            self.wait(0.35)

        self.play(*S.fade_out(cap), *S.fade_in(cap2))
        slide(2, 1, 1)   # b2 <- b2 - b1 = (1, 1)
        slide(1, 2, 1)   # b1 <- b1 - b2 = (1, 0)
        slide(2, 1, 1)   # b2 <- b2 - b1 = (0, 1)

        short = S.vector(O, at((1, 0)), ACCENT, 4)
        self.play(*S.fade_in(short, lshort))
        self.wait(1.0)

        hidden = S.point(hp, filled=True, color=MARK)
        self.play(*S.fade_in(hidden, lh))
        err = S.vector(hp, hp + e, S.fg, 2)
        noisy = S.point(hp + e)
        self.play(S.draw(err[0], run_time=0.5), *S.fade_in(err[1]))
        self.play(*S.fade_in(noisy, ln))
        self.wait(2.0)
