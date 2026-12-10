"""A vector field and a particle that follows it.

    render.sh --css theme.css --size 1120x592 --scene examples/field.py --name Field

The field arrows use the diagram arrowhead in the muted colour; the
trajectory draws in the accent colour as the particle travels along it.
"""
import numpy as np
from manim import MoveAlongPath, Scene, VMobject, linear

import house_style as hs

S = hs.HouseStyle.from_env()
S.configure()


class Field(Scene):
    def construct(self):
        plane = S.plane([-5, 5, 1], [-3, 3, 1], 900, 540)
        self.add(plane)

        def flow(x, y):  # a vortex with a slight pull inward
            return -y - 0.15 * x, x - 0.15 * y

        unit = plane.x_axis.unit_size
        arrows = S.field(lambda x, y: tuple(v * unit for v in flow(*plane.p2c([x, y, 0]))),
                         [-4.4, 4.4], [-2.6, 2.6], step=0.6, length=0.4)
        self.play(*S.fade_in(arrows))
        p, pts = np.array([3.5, 0.0]), []
        for _ in range(400):  # integrate one trajectory
            pts.append(plane.c2p(*p))
            p = p + 0.03 * np.array(flow(*p))
        path = VMobject(stroke_color=S.accent, stroke_width=3)
        path.set_points_smoothly(pts)
        particle = S.point(pts[0], filled=True)
        self.play(*S.fade_in(particle))
        self.play(S.draw(path, run_time=3), MoveAlongPath(particle, path, run_time=3, rate_func=linear))
        self.wait(S.motion["hold"])
