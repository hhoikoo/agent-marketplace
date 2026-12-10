"""Plain geometry the scenes share; no Manim needed, so it can be tested alone."""


def clip_segment(p, q, box):
    """Clip the segment p-q to box = (x0, y0, x1, y1) (Liang-Barsky).
    Returns the clipped (p, q) as 2-tuples, or None when nothing is inside."""
    x0, y0, x1, y1 = box
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for d, lo in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if d == 0:
            if lo < 0:
                return None
            continue
        t = lo / d
        if d < 0:
            if t > t1:
                return None
            t0 = max(t0, t)
        else:
            if t < t0:
                return None
            t1 = min(t1, t)
    if t0 >= t1:
        return None
    return ((p[0] + t0 * dx, p[1] + t0 * dy), (p[0] + t1 * dx, p[1] + t1 * dy))
