"""House style for Manim, read from the page's theme CSS.

Colours, fonts and letter-spacing come from the theme CSS files (theme.py), so
a scene and the page it sits in never drift apart. Nothing is copied by hand.

Units: 1 Manim unit is 100 CSS px. At that scale Manim's stroke_width equals
CSS px, and a figure's SVG user units map to CSS px by the figure's scale.

    import house_style as hs
    S = hs.HouseStyle.from_env()   # MOTION_CSS, MOTION_SIZE, MOTION_SCOPE
    S.configure()

Two kinds of scene use it:
- figure scenes: load_figure() turns a diagram SVG into mobjects addressed by
  the author's ids and data-at steps; morph() moves between two states
- math scenes: axes(), plane(), vector(), curve(), dot(), label() draw
  continuous structures in the same type, colours and stroke weights
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from manim import (
    BOLD, DOWN, ITALIC, LEFT, NORMAL, RIGHT, UP, AnimationGroup, Axes, Circle,
    Create, DashedVMobject, FadeIn, FadeOut, Line, NumberPlane, ParametricFunction,
    Polygon, SVGMobject, Text, Transform, VGroup, VMobject, config,
)
import manimpango

from theme import Theme
import svgprep
from geometry import clip_segment

logging.getLogger("fontTools").setLevel(logging.WARNING)

PX = 0.01  # Manim units per CSS px
HERE = Path(__file__).resolve().parent


def cache_dir() -> Path:
    base = os.environ.get("MOTION_CACHE") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "diagram-motion")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


# --------------------------------------------------------------- fonts
def _static_cut(face, wght: int, alias: str) -> Path:
    """A static TTF of one weight, overlaps removed, renamed to `alias`.

    Pango cannot pick a weight out of a variable woff2, and a font licensed
    with a reserved name (Pretendard, under the OFL) may not keep that name
    once modified. So the cut is renamed and lives only in the local cache;
    it is built at run time and never shipped.
    """
    from fontTools.ttLib import TTFont
    # keyed by the source file (path, size, mtime) and the face, so two faces
    # of one family, or one family name served from different files, never
    # share a cut
    st = face.src.stat()
    key = hashlib.sha1(f"{face.src.resolve()}|{st.st_size}|{st.st_mtime_ns}|"
                       f"{face.weight}|{face.italic}".encode()).hexdigest()[:10]
    out = cache_dir() / "fonts" / f"{alias.replace(' ', '')}-{wght}-{key}.ttf"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    f = TTFont(str(face.src))
    f.flavor = None
    if "fvar" in f:
        from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
        f = instantiateVariableFont(f, {"wght": wght}, overlap=OverlapMode.REMOVE,
                                    updateFontNames=False)
    elif "glyf" in f:
        from fontTools.ttLib.removeOverlaps import removeOverlaps
        removeOverlaps(f)
    bold = wght >= 600
    sub = {(False, False): "Regular", (True, False): "Bold",
           (False, True): "Italic", (True, True): "Bold Italic"}[(bold, face.italic)]
    name = f["name"]
    for rec in list(name.names):
        if rec.nameID in (1, 16):
            rec.string = alias
        elif rec.nameID in (2, 17):
            rec.string = sub
        elif rec.nameID == 4:
            rec.string = f"{alias} {sub}"
        elif rec.nameID in (3, 6):
            rec.string = f"{alias.replace(' ', '')}-{sub.replace(' ', '')}"
    f["OS/2"].usWeightClass = wght
    style_bits = (0b100000 if bold else 0) | (0b1 if face.italic else 0)
    f["OS/2"].fsSelection = (f["OS/2"].fsSelection & ~0b1100001) | (style_bits or 0b1000000)
    f["head"].macStyle = (1 if bold else 0) | (2 if face.italic else 0)
    f.save(str(out))
    return out


def register_fonts(theme: Theme) -> dict[str, str]:
    """Register the theme's faces with Pango under local aliases.
    Returns {css family: alias}. Weights 400 and 700 are the ones the
    diagram style allows; a static face registers its own weight."""
    aliases, cuts = {}, {}
    for face in theme.faces:
        alias = aliases.setdefault(
            face.family, "MF" + hashlib.sha1(face.family.encode()).hexdigest()[:8])
        weights = [w for w in (400, 700) if face.weight[0] <= w <= face.weight[1]] if face.variable \
            else [face.weight[0]]
        for w in weights or [face.weight[0]]:
            path = _static_cut(face, w, alias)
            manimpango.register_font(str(path))
            cuts.setdefault(alias, path)
    _CUTS.update(cuts)
    return aliases


_CUTS: dict[str, Path] = {}


@lru_cache
def _font_size_per_px(alias: str) -> float:
    """Manim font_size that renders one CSS px of em, measured from the cap
    height of 'H' against the cap height stored in the font file."""
    from fontTools.ttLib import TTFont
    probe = Text("H", font=alias, font_size=100)
    ft = TTFont(str(_CUTS[alias]))
    cap = ft["OS/2"].sCapHeight / ft["head"].unitsPerEm
    em_px = probe.height / cap / PX
    return 100 / em_px


# --------------------------------------------------------------- style
class HouseStyle:
    """Theme tokens, fonts and drawing primitives for one render size."""

    def __init__(self, css, size=None, scope="section", bg="bg", fg="fg", density=2):
        self.theme = Theme.load(css, scope)
        self.fonts = register_fonts(self.theme)
        self.size = size  # (width, height) in CSS px, or None to follow the figure
        self.density = density
        self.bg = self.color(bg, "#ffffff")
        self.fg = self.color(fg, "#000000")
        self.muted = self.color("fg-muted", self.fg)
        self.subtle = self.color("fg-subtle", self.muted)
        self.rule = self.color("rule", self.subtle)
        self.accent = self.color("mark", self.fg)
        self.motion = self._motion_tokens()
        self.ease_fade = cubic_bezier(*self._ease("--ease-fade", (.25, .1, .25, 1)))
        self.ease_draw = cubic_bezier(*self._ease("--ease-draw", (.4, 0, .2, 1)))
        self.ease_move = cubic_bezier(*self._ease("--ease-move", (.6, 0, .2, 1)))
        self.stroke = 2   # outlines; the argued flow takes 3 or 4
        self.marker = 6   # arrowhead length and width, in stroke widths
        self.radius = 6
        families = [f.family for f in self.theme.faces]
        self.sans = self.fonts.get(families[0]) if families else None

    @classmethod
    def from_env(cls, **kw):
        css = [p for p in os.environ.get("MOTION_CSS", "").split(os.pathsep) if p]
        size = os.environ.get("MOTION_SIZE")
        if size:
            w, h = (float(v) for v in size.lower().split("x"))
            kw.setdefault("size", (w, h))
        kw.setdefault("scope", os.environ.get("MOTION_SCOPE", "section"))
        kw.setdefault("density", float(os.environ.get("MOTION_DENSITY", "2")))
        return cls(css, **kw)

    # tokens ----------------------------------------------------------
    def color(self, name, default=None):
        try:
            return self.theme.var(name)
        except KeyError:
            if default is None:
                raise
            return default

    MOTION_DEFAULTS = {"fade": 0.45, "draw": 0.7, "move": 1.0, "emph": 0.4,
                       "stagger": 0.045, "after-link": 0.45, "hold": 0.6}

    def _motion_tokens(self):
        """Durations in seconds from the theme's --m-* tokens (the same ones
        the page's CSS steps use), with defaults for themes without them."""
        out = dict(self.MOTION_DEFAULTS)
        for key in out:
            raw = self.theme.vars.get(f"--m-{key}")
            if not raw:
                continue
            m = re.fullmatch(r"(-?[\d.]+)(ms|s)", raw.strip())
            if m:
                out[key] = float(m.group(1)) / (1000 if m.group(2) == "ms" else 1)
        return out

    def _ease(self, var, default):
        raw = self.theme.vars.get(var, "").strip()
        named = {"ease": (.25, .1, .25, 1), "linear": (0, 0, 1, 1), "ease-in": (.42, 0, 1, 1),
                 "ease-out": (0, 0, .58, 1), "ease-in-out": (.42, 0, .58, 1)}
        if raw in named:
            return named[raw]
        m = re.fullmatch(r"cubic-bezier\(([^)]*)\)", raw)
        if m:
            vals = [float(v) for v in m.group(1).split(",")]
            if len(vals) == 4:
                return tuple(vals)
        return default

    def fig(self, color, attr="fill"):
        return self.theme.fig(color, attr)

    def font(self, family=None):
        """Pango alias for a CSS font family (the theme's first face by default)."""
        if family is None:
            return self.sans
        return self.fonts.get(family, family)

    # frame -----------------------------------------------------------
    def configure(self, size=None):
        """Frame = size in CSS px (default: MOTION_SIZE, else 1280x720)."""
        w, h = size or self.size or (1280, 720)
        self.size = (w, h)
        config.background_color = self.bg
        config.pixel_width = int(round(w * self.density / 2)) * 2
        config.pixel_height = int(round(h * self.density / 2)) * 2
        config.frame_width = w * PX
        config.frame_height = h * PX
        if self.sans:
            Text.set_default(font=self.sans, color=self.fg)

    def px(self, n):
        return n * PX

    # text ------------------------------------------------------------
    def label(self, s, size=20, weight=NORMAL, slant=NORMAL, color=None, family=None, italic=False):
        """A text mobject at `size` CSS px in the theme font (or `family`, a
        CSS family from the theme). Place it with next_to / move_to. Type
        sizes follow the diagram type ladder. Bring it in with text_in."""
        alias = self.font(family)
        fs = size * _font_size_per_px(alias) if alias in _CUTS else size
        return Text(s, font=alias or "", weight=weight, slant=ITALIC if italic else slant,
                    color=color or self.fg, font_size=fs)

    # motion ----------------------------------------------------------
    def text_in(self, mob, lag=0.0):
        """The way text enters: a fade, glyph by glyph when lag > 0. Never
        Write, DrawBorderThenFill or Create on text: they stroke the glyph
        outlines and show half-drawn, crossing contours mid-animation."""
        from manim import LaggedStart
        rt = self.motion["fade"]
        glyphs = list(mob.family_members_with_points())
        if lag <= 0 or len(glyphs) < 2:
            return FadeIn(mob, rate_func=self.ease_fade, run_time=rt)
        return LaggedStart(*[FadeIn(g, rate_func=self.ease_fade) for g in glyphs],
                           lag_ratio=lag, run_time=rt * (1 + lag * (len(glyphs) - 1)))

    def fade_in(self, *mobs, run_time=None, lag=0.0):
        """Fades for marks and labels, at the theme's fade duration and easing.
        Returns a list to unpack into play(): self.play(*S.fade_in(a, b))."""
        from manim import LaggedStart
        for m in mobs:
            if m.get_updaters():
                raise ValueError("fade_in on a redrawn object (always_redraw) crashes in Manim; use S.redraw_fade(factory)")
        rt = run_time or self.motion["fade"]
        anims = [FadeIn(m, rate_func=self.ease_fade) for m in mobs]
        if lag and len(anims) > 1:
            return [LaggedStart(*anims, lag_ratio=lag, run_time=rt * (1 + lag * (len(anims) - 1)))]
        return [FadeIn(m, rate_func=self.ease_fade, run_time=rt) for m in mobs]

    def redraw_fade(self, factory, run_time=None):
        """A redrawn object that fades in. factory() builds the object afresh each
        frame (as always_redraw does); returns (mob, anim). Add mob to the scene
        and play anim: m, a = S.redraw_fade(f); self.add(m); self.play(a).
        FadeIn on an always_redraw group fails, because the group is rebuilt
        under it. Each frame scales the fill and stroke opacity the factory gave
        each part by the fade, so a part built at fill_opacity 0.2 ends at 0.2
        and an outline stays an outline."""
        from manim import ValueTracker, VMobject, always_redraw
        t = ValueTracker(0)

        def build():
            mob = factory()
            k = t.get_value()
            for part in mob.get_family():
                if isinstance(part, VMobject):
                    part.set_fill(opacity=part.get_fill_opacity() * k, family=False)
                    part.set_stroke(opacity=part.get_stroke_opacity() * k, family=False)
            return mob

        mob = always_redraw(build)
        anim = t.animate(run_time=run_time or self.motion["fade"], rate_func=self.ease_fade).set_value(1)
        return mob, anim

    def clip_lines(self, lines, x_range, y_range, unit_px=100):
        """Clip the straight lines of a group (a transformed grid) to the region
        x_range by y_range, in plot units, so none runs past a frame or an axis.
        Returns a new group with each surviving line's style; lines wholly
        outside are dropped."""
        from manim import Line, VGroup
        u = unit_px * PX
        box = (x_range[0] * u, y_range[0] * u, x_range[1] * u, y_range[1] * u)
        out = VGroup()
        for ln in lines:
            c = clip_segment(ln.get_start()[:2], ln.get_end()[:2], box)
            if c:
                new = Line([*c[0], 0], [*c[1], 0])
                new.match_style(ln)
                out.add(new)
        return out

    def fade_out(self, *mobs):
        return [FadeOut(m, rate_func=self.ease_fade, run_time=self.motion["fade"] * .6) for m in mobs]

    def draw(self, mob, run_time=None):
        """A line or curve drawing itself, in the direction it was built."""
        return Create(mob, rate_func=self.ease_draw, run_time=run_time or self.motion["draw"])

    def move(self, anim_or_mob, run_time=None):
        """Wrap a move (mob.animate...) with the theme's move duration and easing."""
        anim_or_mob.run_time = run_time or self.motion["move"]
        anim_or_mob.rate_func = self.ease_move
        return anim_or_mob

    # math primitives -------------------------------------------------
    def axes(self, x_range, y_range, width, height, numbers=True, tips=False, **kw):
        """Axes in house style: muted 2 px lines, small tick labels in the theme font.
        width and height are in CSS px."""
        ax = Axes(
            x_range=x_range, y_range=y_range, x_length=width * PX, y_length=height * PX,
            tips=tips,
            axis_config={"color": self.muted, "stroke_width": self.stroke,
                         "include_ticks": True, "tick_size": 4 * PX},
            **kw)
        if numbers:
            ax.add(self._tick_labels(ax, x_range, y_range))
        return ax

    def _tick_labels(self, ax, x_range, y_range):
        """Tick numbers at 14 px in the muted colour. Placed by hand, because
        Manim's add_coordinates resizes labels to its own font size."""
        labels = VGroup()
        for rng, axis in ((x_range, 0), (y_range, 1)):
            step = rng[2] if len(rng) > 2 else 1
            for v in np.arange(rng[0], rng[1] + step / 2, step):
                if abs(v) < 1e-9:
                    continue
                lab = self.label(f"{v:g}".replace("-", "\u2212"), size=14, color=self.muted)
                p = ax.c2p(v, 0) if axis == 0 else ax.c2p(0, v)
                lab.next_to(p, DOWN if axis == 0 else LEFT, buff=8 * PX)
                labels.add(lab)
        return labels

    def plane(self, x_range, y_range, width, height, **kw):
        """A coordinate grid: 1 px rule-coloured lines, muted axes, no labels."""
        return NumberPlane(
            x_range=x_range, y_range=y_range, x_length=width * PX, y_length=height * PX,
            background_line_style={"stroke_color": self.rule, "stroke_width": 1},
            axis_config={"stroke_color": self.muted, "stroke_width": self.stroke},
            faded_line_ratio=1, **kw)

    def vector(self, start, end, color=None, width=3):
        """A straight arrow with the diagram's head: a filled triangle six stroke
        widths long and wide, tip exactly on `end` (Manim points)."""
        return self.arrow_path([np.asarray(start, float), np.asarray(end, float)], color, width)

    def arrow_path(self, points, color=None, width=None, rounded=0):
        col = color or self.fg
        sw = width or self.stroke
        pts = [np.asarray(p, float) for p in points]
        d = pts[-1] - pts[-2]
        n = np.linalg.norm(d)
        if n < 1e-9:
            return VGroup()
        d /= n
        L = self.marker * sw * PX
        tip = pts[-1]
        base = tip - d * L
        line = VMobject(stroke_color=col, stroke_width=sw)
        line.set_points_as_corners(pts[:-1] + [tip - d * L * 0.5])
        if rounded and len(pts) > 2:
            line = _round_corners(line, rounded * PX)
        perp = np.array([-d[1], d[0], 0])
        head = Polygon(tip, base + perp * L / 2, base - perp * L / 2,
                       stroke_width=0, fill_color=col, fill_opacity=1)
        return VGroup(line, head)

    def curve(self, axes, fn, x_range=None, color=None, width=3, **kw):
        """A function graph on `axes`, 3 px, the accent colour by default."""
        return axes.plot(fn, x_range=x_range, color=color or self.accent,
                         stroke_width=width, **kw)

    def dot(self, point, color=None, r=5):
        """A filled dot of radius r CSS px, for lattice and grid points."""
        return Circle(radius=r * PX, stroke_width=0, fill_color=color or self.fg,
                      fill_opacity=1).move_to(point)

    def point(self, at, filled=False, color=None, r=7):
        """A named point: open (page-coloured fill, 3 px ring) or filled with
        a meaning colour. Use it for points a label names (P, Q)."""
        col = color or (self.accent if filled else self.fg)
        if filled:
            return Circle(radius=r * PX, stroke_width=2, stroke_color=self.fg,
                          fill_color=col, fill_opacity=1).move_to(at)
        return Circle(radius=r * PX, stroke_width=3, stroke_color=col,
                      fill_color=self.bg, fill_opacity=1).move_to(at)

    def plain_axes(self, x_range, y_range, unit_px=100, labels=("x", "y"), color=None):
        """Two axis lines through the origin, no ticks, italic names at the
        positive ends: a sketch of a plot, where the shape matters, not values."""
        u = unit_px * PX
        col = color or self.subtle
        xa = Line([x_range[0] * u, 0, 0], [x_range[1] * u, 0, 0], stroke_width=self.stroke, color=col)
        ya = Line([0, y_range[0] * u, 0], [0, y_range[1] * u, 0], stroke_width=self.stroke, color=col)
        g = VGroup(xa, ya)
        if labels:
            lx = self.label(labels[0], 20, italic=True, color=self.muted)
            lx.next_to(xa.get_end(), DOWN, buff=8 * PX).shift(LEFT * 10 * PX)
            ly = self.label(labels[1], 20, italic=True, color=self.muted)
            ly.next_to(ya.get_end(), RIGHT, buff=10 * PX).shift(DOWN * 10 * PX)
            g.add(lx, ly)
        g.unit = u
        return g

    def grid(self, x_range, y_range, step=1, unit_px=100):
        """Grid lines, 1 px in the rule colour."""
        u = unit_px * PX
        lines = VGroup()
        for x in np.arange(x_range[0], x_range[1] + 1e-9, step):
            lines.add(Line([x * u, y_range[0] * u, 0], [x * u, y_range[1] * u, 0]))
        for y in np.arange(y_range[0], y_range[1] + 1e-9, step):
            lines.add(Line([x_range[0] * u, y * u, 0], [x_range[1] * u, y * u, 0]))
        return lines.set_stroke(self.rule, width=1)

    def param_curve(self, fn, t_range, unit_px=100, color=None, width=3):
        """A parametric curve fn(t) -> (x, y) in plot units, drawn in t order."""
        u = unit_px * PX
        return ParametricFunction(lambda t: np.array([*np.asarray(fn(t), float) * u, 0]),
                                  t_range=t_range, color=color or self.accent, stroke_width=width)

    def dashed(self, mob, on=6, off=4):
        """A dashed copy of a line or curve: on and off lengths in CSS px."""
        n = max(1, round(mob.get_arc_length() / ((on + off) * PX)))
        return DashedVMobject(mob, num_dashes=n, dashed_ratio=on / (on + off))

    def clear_under(self, field, *mobs, pad=10):
        """Remove background marks (lattice dots, field arrows) that a label or
        point would cover, so text never sits on the field. Call it with
        every label the scene will show, before the first frame."""
        p = pad * PX
        boxes = [(m.get_left()[0] - p, m.get_right()[0] + p, m.get_bottom()[1] - p, m.get_top()[1] + p)
                 for m in mobs]
        for d in list(field.submobjects):
            x, y = d.get_center()[:2]
            if any(lo <= x <= hi and b <= y <= t for lo, hi, b, t in boxes):
                field.remove(d)
        return field

    def field(self, fn, x_range, y_range, step=1.0, length=None, color=None, width=2):
        """A vector field as house-style arrows. fn(x, y) -> (u, v) in Manim
        units; each arrow is scaled to at most `length` units (default 0.8 step)."""
        length = length or step * 0.8
        arrows = VGroup()
        for x in np.arange(x_range[0], x_range[1] + 1e-9, step):
            for y in np.arange(y_range[0], y_range[1] + 1e-9, step):
                u, v = fn(x, y)
                m = np.hypot(u, v)
                if m < 1e-9:
                    continue
                k = min(1.0, length / m)
                c = np.array([x, y, 0.0])
                dv = np.array([u * k, v * k, 0.0])
                arrows.add(self.vector(c - dv / 2, c + dv / 2, color or self.muted, width))
        return arrows

    # figures ---------------------------------------------------------
    def load_figure(self, svg_path, text_mode="paths", width=None):
        """A diagram SVG as a Figure, fitted into the frame (or `width` units)."""
        return Figure(self, svg_path, text_mode, width)

    def morph(self, a: "Figure", b: "Figure", run_time=None):
        """Animation from figure state a to state b. Parts with the same
        author id move and reshape; parts only in a fade out; parts only in b
        fade in. Parts without an id are paired by tag, text and order, so an
        unchanged part stays still instead of cross-fading. Give every part
        that moves a stable id."""
        anims = []
        ka, kb = a.keyed(), b.keyed()
        for key, mob in ka.items():
            if key in kb:
                anims.append(Transform(mob, kb[key]))
            else:
                anims.append(FadeOut(mob))
        for key, mob in kb.items():
            if key not in ka:
                anims.append(FadeIn(mob))
        return AnimationGroup(*anims, run_time=run_time or self.motion["move"],
                              rate_func=self.ease_move)


class Figure:
    """A prepared diagram: .mob (everything), .parts (gid -> VGroup) and
    .side (one record per element: tag, id, class, text, at, leaf)."""

    def __init__(self, S: HouseStyle, svg_path, text_mode="paths", width=None):
        self.S = S
        prep = cache_dir() / "prep" / (hashlib.sha1(str(Path(svg_path).resolve()).encode()).hexdigest()[:12]
                                      + f".{text_mode}.svg")
        prep.parent.mkdir(parents=True, exist_ok=True)
        if text_mode == "paths" and not S.theme.faces:
            import sys
            print("motion: the theme CSS has no @font-face with a local file, so figure text "
                  "is set by Pango in system fonts and will not match the page exactly",
                  file=sys.stderr)
            text_mode = "pango"
        side, texts, vb = svgprep.write(svg_path, str(prep), S.theme, text_mode=text_mode)
        fw, fh = config.frame_width, config.frame_height
        W = width if width is not None else min(fw, fh * vb[2] / vb[3])
        self.k = W / PX / vb[2]  # CSS px per SVG user unit
        self.vb = vb
        fig = SVGMobject(str(prep), width=W, stroke_width=None)
        for m in fig.family_members_with_points():
            m.set_stroke(width=m.get_stroke_width() * self.k)
        self.mob = fig
        self.parts = dict(fig.id_to_vgroup_dict)
        self.side = side
        self._dashes()
        if text_mode == "pango":
            self._pango_texts(texts)

    def _dashes(self):
        """Manim draws stroke-dasharray solid; swap in a dashed copy."""
        for meta in self.side:
            if "dash" not in meta or meta["gid"] not in self.parts:
                continue
            g = self.parts[meta["gid"]]
            src = g.submobjects[0]
            on, off = (meta["dash"] + meta["dash"])[:2]
            length = src.get_arc_length() / (self.k * PX)
            dashed = DashedVMobject(src.copy().set_fill(opacity=0),
                                    num_dashes=max(1, round(length / (on + off))),
                                    dashed_ratio=on / (on + off))
            src.set_stroke(opacity=0)
            g.add(dashed)

    def point(self, x, y):
        """SVG user units (y down) -> Manim point."""
        vbx, vby, vbw, vbh = self.vb
        c = self.mob.get_center()
        return np.array([(x - vbx - vbw / 2) * self.k * PX + c[0],
                         -(y - vby - vbh / 2) * self.k * PX + c[1], 0])

    def _pango_texts(self, texts):
        S = self.S
        for t in texts:
            group = VGroup()
            if t["x0"] is None:  # no theme fonts: one Text per line, placed by its anchor
                for r in t["lines"]:
                    mob = S.label(r["text"].strip(), size=t["size"] * self.k,
                                  weight=BOLD if r["weight"] >= 600 else NORMAL,
                                  slant=ITALIC if r["italic"] else NORMAL, color=r["fill"])
                    p = self.point(r["x"] + t["offset"][0], r["y"] + t["offset"][1])
                    edge = {"start": LEFT, "end": RIGHT}.get(t["anchor"])
                    if edge is None:
                        mob.set_x(p[0])
                    else:
                        mob.align_to(p, edge)
                    probe = S.label("H" + r["text"].strip(), size=t["size"] * self.k)
                    base = probe[0].get_bottom()[1] - probe.get_bottom()[1]
                    mob.shift(UP * (p[1] - (mob.get_bottom()[1] + base)))
                    group.add(mob)
                self.mob.add(group)
                self.parts[t["gid"]] = group
                continue
            for r in t["runs"]:
                if not r["text"].strip():
                    continue
                mob = S.label(r["text"].strip(), size=t["size"] * self.k,
                              weight=BOLD if r["weight"] >= 600 else NORMAL,
                              slant=ITALIC if r["italic"] else NORMAL,
                              color=r["fill"], family=r["family"])
                lead = len(r["text"]) - len(r["text"].lstrip())
                x = t["x0"] + t["offset"][0] + r["x"] + lead * t["size"] * 0.25
                p = self.point(x, t["y"] + r["dy"] + t["offset"][1])
                mob.align_to(p, LEFT)
                probe = S.label("H" + r["text"].strip(), size=t["size"] * self.k,
                                weight=BOLD if r["weight"] >= 600 else NORMAL,
                                family=r["family"])
                base = probe[0].get_bottom()[1] - probe.get_bottom()[1]
                mob.shift(UP * (p[1] - (mob.get_bottom()[1] + base)))
                group.add(mob)
            self.mob.add(group)
            self.parts[t["gid"]] = group

    # selection -------------------------------------------------------
    def leaves(self):
        return [(m, self.parts[m["gid"]]) for m in self.side if m.get("leaf") and m["gid"] in self.parts]

    def steps(self):
        """{k: VGroup} of leaves by data-at step; k 0 is the untagged base."""
        out: dict[int, VGroup] = {}
        for meta, mob in self.leaves():
            out.setdefault(meta["at"], VGroup()).add(mob)
        return dict(sorted(out.items()))

    def state(self, k):
        """Everything visible at step k (base plus steps 1..k)."""
        return VGroup(*[mob for meta, mob in self.leaves() if meta["at"] <= k])

    def by_id(self):
        """Author-named parts (ids from the SVG, not generated ones). A named
        part inside a named group moves with that group, so only the
        outermost named part is returned."""
        out, taken = {}, set()
        for m in self.side:  # document order: a group comes before its children
            if not m.get("id") or m["gid"] not in self.parts:
                continue
            mob = self.parts[m["gid"]]
            if id(mob) in taken:
                continue
            taken.update(id(x) for x in mob.get_family())
            out[m["id"]] = mob
        return out

    def keyed(self):
        """Every part under a key for morph(): author ids for named parts,
        (tag, text, n-th occurrence) for the rest. The dict is in paint
        order, because Scene.play re-adds animated parts on top in the order
        it gets them: out of order, a background would cover what moves."""
        by_id = self.by_id()
        named_root = {id(mob): key for key, mob in by_id.items()}
        named = set()
        for mob in by_id.values():
            named.update(id(x) for x in mob.get_family())
        out, seen = {}, {}
        for meta in self.side:
            mob = self.parts.get(meta["gid"])
            if mob is None:
                continue
            if id(mob) in named_root:
                out[named_root[id(mob)]] = mob
            elif meta.get("leaf") and id(mob) not in named:
                sig = (meta["tag"], meta.get("text"))
                n = seen.get(sig, 0)
                seen[sig] = n + 1
                out[("anon",) + sig + (n,)] = mob
        return out

    def __getitem__(self, key):
        return self.parts[key]


def cubic_bezier(x1, y1, x2, y2):
    """A CSS cubic-bezier() timing function as a Manim rate function."""
    def bez(t, a, b):
        return 3 * a * (1 - t) ** 2 * t + 3 * b * (1 - t) * t ** 2 + t ** 3

    def rate(x):
        lo, hi = 0.0, 1.0
        for _ in range(40):  # solve bez_x(t) = x by bisection
            mid = (lo + hi) / 2
            if bez(mid, x1, x2) < x:
                lo = mid
            else:
                hi = mid
        return bez((lo + hi) / 2, y1, y2)
    return rate


def _round_corners(path, r):
    pts = _dedupe([path.get_anchors()[0]] + list(path.get_anchors()[1::2]))
    out = VMobject(stroke_color=path.get_stroke_color(), stroke_width=path.get_stroke_width())
    out.start_new_path(pts[0])
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        u1 = (b - a) / np.linalg.norm(b - a)
        u2 = (c - b) / np.linalg.norm(c - b)
        out.add_line_to(b - u1 * r)
        out.add_quadratic_bezier_curve_to(b, b + u2 * r)
    out.add_line_to(pts[-1])
    return out


def _dedupe(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - out[-1]) > 1e-9:
            out.append(p)
    return out


def reveal(scene, fig: Figure):
    """Default figure motion: the base at once, then each data-at step fades
    in, its parts staggered, at the theme's fade, stagger and hold tokens."""
    S = fig.S
    steps = fig.steps()
    if 0 in steps:
        scene.add(steps.pop(0))
    scene.wait(S.motion["hold"])
    for _, group in steps.items():
        scene.play(*S.fade_in(*group, lag=S.motion["stagger"] / S.motion["fade"]))
        scene.wait(S.motion["hold"])
