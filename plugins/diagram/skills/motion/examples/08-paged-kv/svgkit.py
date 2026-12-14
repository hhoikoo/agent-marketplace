"""Small SVG kit for the gallery's stepped figures.

A figure is a list of items. Each item has a step range (at, until), so
build(k) returns the whole figure as it stands at step k, one element per
line. write_series() writes fNNa.svg, fNNb.svg ... and calls merge_steps.py,
which is how the slide engine makes stepped figures.

Colours are the diagram-tokens palette of the minimal theme, so minimal-dark
maps each onto its dark token. Nothing here uses another colour.
"""
import re
import subprocess
import sys
from pathlib import Path

# Figures are laid out on a 1120 wide grid and emitted on the diagram skill's 1000 wide canvas: every helper
# scales coordinates by K; type sizes and stroke widths stay as they are.
K = 1000 / 1120
W, H = 1000, 430


def n(v):
    return f"{v * K:.1f}".rstrip("0").rstrip(".")
FONT = "Pretendard, 'Apple SD Gothic Neo', sans-serif"
MONO = "D2Coding, Consolas, monospace"

INK, MUTED, SUBTLE = "#141110", "#66615e", "#a19c98"
BG, PANEL, RULE = "#ffffff", "#f5f4f2", "#e4e1de"
MARK = "#0b62b0"
BAD, BAD_BG = "#9e1f26", "#fcefef"
GOOD, GOOD_BG = "#0b6b4f", "#e6f7f0"
BRAND, BRAND_BG, BRAND_INK = "#ff8001", "#fff1e0", "#a14a00"
VENDOR, VENDOR_BG = "#4a55c8", "#eceefc"

MARKERS = [INK, MUTED, MARK, BAD, GOOD, BRAND_INK, VENDOR]

import os
# SLIDE_ENGINE: the slide-engine checkout (set it in the shell; no default)
MERGE = Path(os.environ["SLIDE_ENGINE"]) / "engine/motion-tools/merge_steps.py"


def mid(c):
    return "a" + c[1:]


SM, MD, LG, XL = 17.78, 20, 22.22, 26.67   # the diagram type ladder


NAMED = {}   # arrowheads a deck recolours on its own (id -> colour), see arrow(mk=...)


def defs(used):
    """One arrowhead per colour: markerWidth 6, refX 7.5, in stroke-width units (the diagram skill's marker)."""
    def mk(i, c):
        return (f'<marker id="{i}" viewBox="0 0 10 10" refX="7.5" refY="5" '
                f'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
    ms = "".join(mk(mid(c), c) for c in MARKERS if mid(c) in used)
    ms += "".join(mk(i, c) for i, c in NAMED.items() if i in used)
    return f"<defs>{ms}</defs>"


class Item:
    def __init__(self, svg, at=0, until=None):
        self.svg, self.at, self.until = svg, at, until

    def shown(self, k):
        return self.at <= k and (self.until is None or k < self.until)


class Fig:
    def __init__(self, w=W, h=H, bg=True):
        self.w, self.h, self.items, self.bg = w, h, [], bg

    def add(self, svg, at=0, until=None):
        self.items.append(Item(svg, at, until))

    def steps(self):
        return max([i.at for i in self.items] + [(i.until or 0) for i in self.items]) + 1

    def build(self, k):
        used = {m for i in self.items for m in re.findall(r"url\(#(a[0-9a-z]+)\)", i.svg)}
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
               f'width="{self.w}" height="{self.h}" font-family="{FONT}">', defs(used)]
        if self.bg:
            out.append(f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="{BG}"/>')
        out += [i.svg for i in self.items if i.shown(k)]
        out.append("</svg>")
        return "\n".join(out) + "\n"

    def write_series(self, outdir, name):
        outdir = Path(outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        files = []
        for k in range(self.steps()):
            p = outdir / f"{name}{chr(97 + k)}.svg"
            p.write_text(self.build(k), encoding="utf-8")
            files.append(str(p))
        merged = outdir.parent / "out"
        merged.mkdir(parents=True, exist_ok=True)
        out = merged / f"{name}.svg"
        subprocess.run([sys.executable, str(MERGE), str(out), *files], check=True)
        return out


# ---- element helpers: every one returns exactly one line --------------------
def box(x, y, w, h, fill=BG, stroke=INK, rx=6, sw=2, dash=None, extra=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"{d}{extra}/>')


def zone(x, y, w, h, stroke=SUBTLE, extra=""):
    return box(x, y, w, h, fill="none", stroke=stroke, dash="6 4", extra=extra)


def text(x, y, s, size=20, bold=False, fill=INK, anchor="middle", italic=False, mono=False, extra=""):
    fam = f' font-family="{MONO}"' if mono else ""
    wt = ' font-weight="700"' if bold else ""
    it = ' font-style="italic"' if italic else ""
    return (f'<text x="{n(x)}" y="{n(y)}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"'
            f'{wt}{it}{fam}{extra}>{s}</text>')


def route(pts, r=6, trim=0.0):
    """Path through waypoints with rounded elbows; the last point is the target's border and the
    path ends `trim` short of it, along the last segment."""
    pts = [(p[0] * K, p[1] * K) for p in pts]
    if trim:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5
        pts[-1] = (x1 - (x1 - x0) / L * trim, y1 - (y1 - y0) / L * trim)

    def f(v):
        return f"{v:.1f}".rstrip("0").rstrip(".")
    d = [f"M{f(pts[0][0])},{f(pts[0][1])}"]
    for i in range(1, len(pts) - 1):
        (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
        l1 = ((bx - ax) ** 2 + (by - ay) ** 2) ** .5
        l2 = ((cx - bx) ** 2 + (cy - by) ** 2) ** .5
        rr = min(r, l1 / 2, l2 / 2)
        px, py = bx - (bx - ax) / l1 * rr, by - (by - ay) / l1 * rr
        qx, qy = bx + (cx - bx) / l2 * rr, by + (cy - by) / l2 * rr
        d.append(f"L{f(px)},{f(py)} Q{f(bx)},{f(by)} {f(qx)},{f(qy)}")
    d.append(f"L{f(pts[-1][0])},{f(pts[-1][1])}")
    return " ".join(d)


def arrow(pts, color=INK, sw=2, extra="", head=True, dash=None, mk=None):
    """pts: waypoints from tail to the target's border. The stem stops 1.5 x sw short of the border.
    mk: give this arrow its own arrowhead (id "ak<mk>") so page CSS can recolour it with the line."""
    if mk:
        NAMED["ak" + mk] = color
    m = f' marker-end="url(#{"ak" + mk if mk else mid(color)})"' if head else ""
    da = f' stroke-dasharray="{dash}"' if dash else ""
    d = route(pts, trim=1.5 * sw if head else 0)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linejoin="round"{m}{da}{extra}/>')


def line(x1, y1, x2, y2, color=INK, sw=2, dash=None, extra=""):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<path d="M{n(x1)},{n(y1)} L{n(x2)},{n(y2)}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linejoin="round"{da}{extra}/>')


def circle(cx, cy, r, fill=BG, stroke=INK, sw=2, extra=""):
    return (f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{sw}"{extra}/>')


def cylinder(x, y, w, h, ry=12, fill=PANEL, stroke=INK, sw=2):
    """A database drum: top ellipse of half-width w/2 and half-height ry, straight sides, curved bottom."""
    rx = w / 2
    return (f'<path d="M{n(x)},{n(y + ry)} a{n(rx)},{n(ry)} 0 0 1 {n(w)},0 v{n(h - 2 * ry)} '
            f'a{n(rx)},{n(ry)} 0 0 1 -{n(w)},0 z" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>')
