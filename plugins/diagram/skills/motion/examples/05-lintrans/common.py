"""Shared helpers for the gallery scenes (clipping, matrix readout)."""
import numpy as np
from manim import Line, VGroup


def clip_segment(p, q, rect):
    """Liang-Barsky clip of segment p-q to rect=(x0, x1, y0, y1). None if outside."""
    x0, x1, y0, y1 = rect
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return None
            continue
        r = qq / pp
        if pp < 0:
            if r > t1:
                return None
            t0 = max(t0, r)
        else:
            if r < t0:
                return None
            t1 = min(t1, r)
    if t1 - t0 < 1e-9:
        return None
    return (np.array([p[0] + t0 * dx, p[1] + t0 * dy, 0.0]),
            np.array([p[0] + t1 * dx, p[1] + t1 * dy, 0.0]))


def clipped_line(p, q, rect, color, width):
    seg = clip_segment(p, q, rect)
    if seg is None:
        return None
    return Line(seg[0], seg[1], stroke_color=color, stroke_width=width)
