"""Linear transformation: the grid follows the basis vectors."""
import numpy as np
from manim import Scene, VGroup, ValueTracker, always_redraw
import house_style as hs
from common import clipped_line

S = hs.HouseStyle.from_env()
S.configure()
U = 0.72
ORIGIN = np.array([-1.9, -0.05, 0.0])
RECT = (-5.45, 1.75, -2.85, 2.85)           # the grid lives in this box
A = np.array([[1.5, 0.5], [0.5, 1.0]])      # columns: where i-hat and j-hat land


def pt(M, x, y):
    v = M @ np.array([x, y])
    return ORIGIN + np.array([v[0] * U, v[1] * U, 0])


class LinTrans(Scene):
    def construct(self):
        t = ValueTracker(0.0)

        def M():
            return np.eye(2) * (1 - t.get_value()) + A * t.get_value()

        def grid():
            g = VGroup()
            for k in range(-16, 17):
                col, w = (S.muted, 2) if k == 0 else (S.rule, 1)
                for a, b in ((pt(M(), k, -16), pt(M(), k, 16)), (pt(M(), -16, k), pt(M(), 16, k))):
                    ln = clipped_line(a, b, RECT, col, w)
                    if ln is not None:
                        g.add(ln)
            return g

        g = always_redraw(grid)
        # both basis vectors are one redrawn group, faded in with S.redraw_fade (fade_in on an always_redraw crashes)
        vecs, vecs_fade = S.redraw_fade(lambda: VGroup(S.vector(ORIGIN, pt(M(), 1, 0), color=S.accent, width=3),
                                                      S.vector(ORIGIN, pt(M(), 0, 1), color=S.fg, width=3)))
        li = S.label("i", 22, italic=True, color=S.accent)
        lj = S.label("j", 22, italic=True, color=S.fg)
        li.move_to(pt(M(), 1, 0) + np.array([0.0, -0.3, 0]))
        lj.move_to(pt(M(), 0, 1) + np.array([-0.3, 0.0, 0]))
        self.add(g)
        self.wait(0.7)
        self.add(vecs)
        self.play(vecs_fade, *S.fade_in(li, lj))
        self.wait(0.7)
        # the labels follow the vectors only once they are on screen (fade_in refuses an object with an updater)
        li.add_updater(lambda m: m.move_to(pt(M(), 1, 0) + np.array([0.0, -0.3, 0])))
        lj.add_updater(lambda m: m.move_to(pt(M(), 0, 1) + np.array([-0.3, 0.0, 0])))
        self.play(t.animate.set_value(1.0), run_time=S.motion["move"] * 1.5, rate_func=S.ease_move)
        # matrix readout: first column in the colour of i, second in the colour of j
        vals = [["1.5", "0.5"], ["0.5", "1.0"]]
        cols = [S.accent, S.fg]
        # the readout sits 0.45 units left of the source position so the caption keeps a margin to the video edge
        DX = -0.45
        mat = VGroup()
        for r in range(2):
            for c in range(2):
                mat.add(S.label(vals[r][c], 32, color=cols[c]).move_to([3.75 + DX + c * 1.1, 0.45 - r * 0.7, 0]))
        br_l = S.label("[", 84, color=S.muted).move_to([3.1 + DX, 0.1, 0])
        br_r = S.label("]", 84, color=S.muted).move_to([5.45 + DX, 0.1, 0])
        cap = S.label("columns = where i and j land", 20, color=S.muted).move_to([4.28 + DX, -1.2, 0])
        self.play(*S.fade_in(mat, br_l, br_r, cap))
        self.wait(1.4)
