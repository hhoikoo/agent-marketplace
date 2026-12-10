"""Prepare a diagram SVG for Manim's SVGMobject, so Manim draws what Chrome draws.

Manim's SVG reader drops <text>, ignores <marker> and knows nothing about the
page's theme. This module rewrites the figure:

1. colours mapped through the theme's figure colour map (theme.Theme.fig)
2. marker-end and marker-start expanded into filled triangles, with the line
   shortened so its butt end hides under the head
3. each <text> outlined with HarfBuzz from the font file the page loads, with
   the scope's letter-spacing, as one filled path per glyph with no stroke.
   Each glyph's contours are merged with skia-pathops, so overlapping strokes
   (common in variable fonts and Hangul) fill as one shape under any fill
   rule. In "pango" mode text is removed instead and returned as a spec for
   Manim Text
4. a rect covering the whole figure in the page colour dropped, so a
   transparent video lets the page show through
5. every drawable wrapped in <g id="..."> so Manim's id_to_vgroup_dict can
   address it, keeping the author's ids; each record in the sidecar carries
   the original tag, id, class, text and step (the nearest data-at)

Run it alone to inspect the result:
    python3 svgprep.py --css theme.css [--css more.css] in.svg out.svg
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from functools import lru_cache

from theme import Theme

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)


def Q(tag):
    return f"{{{NS}}}{tag}"


# Chrome draws a synthetic oblique for italic text in a family without an
# italic face, slanted by 1/4 of the height (Skia's fake-italic skew).
SYNTHETIC_OBLIQUE = 0.25
INHERITED = ("font-family", "font-size", "font-weight", "font-style", "fill",
             "text-anchor", "dominant-baseline", "letter-spacing")


# --------------------------------------------------------------- fonts
@lru_cache
def _hb_font(src: str, wght: int):
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    tt = TTFont(src)
    tt.flavor = None  # woff2 -> sfnt bytes HarfBuzz can read
    buf = io.BytesIO()
    tt.save(buf)
    face = hb.Face(buf.getvalue())
    font = hb.Font(face)
    if "fvar" in tt:
        axes = {a.axisTag: (a.minValue, a.maxValue) for a in tt["fvar"].axes}
        if "wght" in axes:
            lo, hi = axes["wght"]
            font.set_variations({"wght": min(max(wght, lo), hi)})
    return font, face.upem


def _weight(value) -> int:
    if value is None:
        return 400
    v = str(value).strip()
    if v == "bold":
        return 700
    if v in ("normal", ""):
        return 400
    try:
        return int(float(v))
    except ValueError:
        return 400


def shape(text, src, wght, size, letter_spacing_em):
    """Glyph ids and pen positions for one run; returns (font, scale, glyphs, advance)."""
    import uharfbuzz as hb
    font, upem = _hb_font(str(src), wght)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    s = size / upem
    ls = letter_spacing_em * size
    x, glyphs = 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        glyphs.append((info.codepoint, x + pos.x_offset * s, pos.y_offset * s))
        x += pos.x_advance * s + ls  # Chrome adds letter-spacing after every glyph
    return font, s, glyphs, x


@lru_cache(maxsize=4096)
def _glyph_outline(font, gid):
    """One glyph in font units with overlaps removed and winding fixed."""
    import pathops
    path = pathops.Path()
    font.draw_glyph_with_pen(gid, path.getPen())
    path.simplify(fix_winding=True, keep_starting_points=False)
    return path


def glyph_path(font, gid, s, ox, oy, skew):
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    pen = SVGPathPen(None)
    # font units, y up -> user units, y down; synthetic oblique as a skew
    _glyph_outline(font, gid).draw(TransformPen(pen, (s, 0, s * skew, -s, ox, oy)))
    return pen.getCommands()


def central_shift(src, size):
    """dominant-baseline central puts y at the middle of the em box; return
    how far below y the alphabetic baseline sits."""
    from fontTools.ttLib import TTFont
    f = TTFont(str(src), lazy=True)
    hh = f["hhea"]
    return (hh.ascent + hh.descent) / 2 / f["head"].unitsPerEm * size


# --------------------------------------------------------------- paths
def _tokens(d):
    return re.findall(r"[MLHVQCZmlhvqcz]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)


def abs_points(d):
    """Absolute on-curve points of a path made of M L H V Q C Z (absolute or
    relative), which is what the diagram skill emits."""
    toks = _tokens(d)
    i, cmd, x, y, sx, sy = 0, None, 0.0, 0.0, 0.0, 0.0
    pts = []
    while i < len(toks):
        if re.fullmatch(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                x, y = sx, sy
                pts.append((x, y))
            continue
        rel = cmd.islower()
        c = cmd.upper()
        n = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "C": 6}.get(c)
        if n is None:
            raise ValueError(f"path command {cmd} is not handled; draw connectors with M L H V Q C")
        v = [float(t) for t in toks[i:i + n]]
        i += n
        if c in ("M", "L"):
            x, y = (x + v[0], y + v[1]) if rel else (v[0], v[1])
            if c == "M":
                sx, sy = x, y
                cmd = "l" if rel else "L"
        elif c == "H":
            x = x + v[0] if rel else v[0]
        elif c == "V":
            y = y + v[0] if rel else v[0]
        else:
            if c == "Q":
                ctrl = (x + v[0], y + v[1]) if rel else (v[0], v[1])
            else:
                ctrl = (x + v[2], y + v[3]) if rel else (v[2], v[3])
            pts.append(("ctrl", ctrl))
            x, y = (x + v[-2], y + v[-1]) if rel else (v[-2], v[-1])
        pts.append((x, y))
    return pts


def _end_direction(d, at_start):
    """Tip point and the direction the path travels into it."""
    pts = abs_points(d)
    if at_start:
        tip = pts[0]
        nxt = pts[1][1] if pts[1][0] == "ctrl" else pts[1]
        return tip, (tip[0] - nxt[0], tip[1] - nxt[1])
    tip = pts[-1]
    prev = pts[-2][1] if pts[-2][0] == "ctrl" else pts[-2]
    return tip, (tip[0] - prev[0], tip[1] - prev[1])


def _shorten(d, by, at_start):
    """Pull a straight end segment back by `by`, so the butt end hides under the head."""
    tip, (dx, dy) = _end_direction(d, at_start)
    ln = math.hypot(dx, dy)
    if ln <= by:
        return d
    nx, ny = tip[0] - dx / ln * by, tip[1] - dy / ln * by
    d = d.strip()
    if at_start:
        return re.sub(r"^M\s*[-\d.eE]+[ ,]*[-\d.eE]+", f"M{nx:.3f},{ny:.3f}", d)
    last = re.search(r"[LHVQClhvqc][^A-Za-z]*$", d)
    if last and last.group(0)[0] in "LHVlhv":
        return d[:last.start()] + f"L{nx:.3f},{ny:.3f}"
    return d  # a curve end keeps its shape; the head covers the end


def _as_path(el, tag):
    """line and polyline become paths, so markers and shortening are uniform."""
    if tag == "line":
        d = "M{},{} L{},{}".format(*(el.get(a, "0") for a in ("x1", "y1", "x2", "y2")))
    else:
        nums = re.findall(r"-?[\d.]+(?:[eE][-+]?\d+)?", el.get("points", ""))
        pairs = [f"{nums[i]},{nums[i + 1]}" for i in range(0, len(nums) - 1, 2)]
        d = "M" + " L".join(pairs) + (" Z" if tag == "polygon" else "")
    new = ET.Element(Q("path"), {k: v for k, v in el.attrib.items()
                                 if k not in ("x1", "y1", "x2", "y2", "points")})
    new.set("d", d)
    if not new.get("fill"):
        new.set("fill", "none")
    return new


# ---------------------------------------------------------------- main
def _is_page_background(el, vb, theme):
    """A rect that covers the whole viewBox in the page colour."""
    try:
        box = [float(el.get(a, d)) for a, d in (("x", "0"), ("y", "0"), ("width", "0"), ("height", "0"))]
    except ValueError:
        return False
    if any(abs(a - b) > 0.5 for a, b in zip(box, vb)):
        return False
    page = theme.var("bg") if theme.has("bg") else "#ffffff"
    from theme import norm_color
    return norm_color(theme.fig(el.get("fill", "#000000"), "fill")) == norm_color(page)


def _style_attrs(el):
    """Fold style="a: b" declarations into presentation attributes."""
    style = el.attrib.pop("style", None)
    if style:
        for decl in style.split(";"):
            if ":" in decl:
                k, v = decl.split(":", 1)
                el.set(k.strip(), v.strip())


def prepare(svg_path, theme: Theme, text_mode="paths"):
    """Return (tree, sidecar, texts, viewBox) for one figure."""
    tree = ET.parse(svg_path)
    root = tree.getroot()
    if not root.get("viewBox"):
        raise ValueError(f"{svg_path} has no viewBox")
    vb = [float(v) for v in re.split(r"[\s,]+", root.get("viewBox").strip())]
    ls_em = theme.letter_spacing_em

    markers = {}
    for mk in root.iter(Q("marker")):
        shape_el = next((c for c in mk if isinstance(c.tag, str)), None)
        w = float(mk.get("markerWidth", 3))
        mvb = mk.get("viewBox")
        markers[mk.get("id")] = {
            "fill": shape_el.get("fill") if shape_el is not None else "#000000",
            "w": w, "user": mk.get("markerUnits") == "userSpaceOnUse",
            "refX": float(mk.get("refX", 0)),
            "vbw": float(re.split(r"[\s,]+", mvb.strip())[2]) if mvb else w,
            "reverse_start": mk.get("orient") == "auto-start-reverse",
        }

    sidecar, texts = [], []
    out = ET.Element(Q("svg"), {"viewBox": root.get("viewBox")})
    counter = [0]

    def new_id(prefix):
        counter[0] += 1
        return f"{prefix}{counter[0]:03d}"

    def record(meta, gid):
        meta["gid"] = gid
        sidecar.append(meta)

    def wrap(parent, el, meta):
        gid = meta.get("id") or new_id("e")
        g = ET.SubElement(parent, Q("g"), {"id": gid})
        g.append(el)
        record(meta, gid)
        return g

    def mapc(el):
        for attr in ("fill", "stroke"):
            value = el.get(attr)
            if value:
                el.set(attr, theme.fig(value, attr))

    def add_head(g, el, ref, at_start):
        mid = re.search(r"#([^)\s\"']+)", ref).group(1)
        mk = markers.get(mid)
        if mk is None:
            return
        sw = float(el.get("stroke-width", 1))
        length = mk["w"] if mk["user"] else mk["w"] * sw
        tip, (dx, dy) = _end_direction(el.get("d"), at_start)
        if at_start and not mk["reverse_start"]:
            dx, dy = -dx, -dy
        ln = math.hypot(dx, dy) or 1.0
        ux, uy = dx / ln, dy / ln
        back = length * mk["refX"] / mk["vbw"]
        bx, by = tip[0] - ux * back, tip[1] - uy * back
        nx, ny = -uy, ux
        pts = [(tip[0], tip[1]), (bx + nx * length / 2, by + ny * length / 2),
               (bx - nx * length / 2, by - ny * length / 2)]
        ET.SubElement(g, Q("polygon"), {
            "points": " ".join(f"{a:.3f},{b:.3f}" for a, b in pts),
            "fill": theme.fig(mk["fill"], "fill")})
        el.set("d", _shorten(el.get("d"), length * 0.5, at_start))

    def text_spec(el, inh, offset):
        runs = []

        def add_run(s, attrs):
            if s:
                runs.append({"text": s, **attrs})

        base = dict(inh)
        add_run(el.text, base)
        for ts in el:
            if not isinstance(ts.tag, str):
                continue
            _style_attrs(ts)
            here = dict(base)
            here.update({a: ts.get(a) for a in INHERITED if ts.get(a) is not None})
            add_run(ts.text, here)
            add_run(ts.tail, base)
        size = float(re.sub(r"px$", "", str(inh.get("font-size", "16"))))
        shaped, adv = [], 0.0
        for run in runs:
            wght = _weight(run.get("font-weight"))
            italic = run.get("font-style") in ("italic", "oblique")
            if not theme.faces:  # pango mode with system fonts: Pango measures
                shaped.append({"text": run["text"], "x": None, "fill": theme.fig(run.get("fill", "#000000"), "fill"),
                               "weight": wght, "italic": italic, "family": None, "src": None})
                continue
            face = theme.face_for(run.get("font-family"), wght, italic)
            font, s, glyphs, width = shape(run["text"], face.src, wght, size, ls_em)
            shaped.append({
                "text": run["text"], "x": adv, "font": font, "scale": s, "glyphs": glyphs,
                "skew": SYNTHETIC_OBLIQUE if italic and not face.italic else 0.0,
                "fill": theme.fig(run.get("fill", "#000000"), "fill"),
                "weight": wght, "italic": italic, "family": face.family, "src": str(face.src),
            })
            adv += width
        x = float(el.get("x", 0))
        y = float(el.get("y", 0))
        if not theme.faces:
            return {"text": "".join(r["text"] for r in runs), "x0": None, "x": x, "y": y, "size": size,
                    "anchor": inh.get("text-anchor", "start"), "advance": None, "runs": shaped,
                    "offset": offset}
        if inh.get("dominant-baseline") in ("central", "middle") and shaped:
            y += central_shift(shaped[0]["src"], size)
        anchor = inh.get("text-anchor", "start")
        x0 = x - {"start": 0.0, "middle": adv / 2, "end": adv}.get(anchor, 0.0)
        return {"text": "".join(r["text"] for r in runs), "x0": x0, "y": y, "size": size,
                "anchor": anchor, "advance": adv, "runs": shaped, "offset": offset}

    def walk(src_parent, out_parent, inh, offset, step):
        for el in list(src_parent):
            if not isinstance(el.tag, str):
                continue
            tag = el.tag.split("}")[-1]
            if tag in ("defs", "style", "title", "desc", "marker", "metadata"):
                continue
            _style_attrs(el)
            here = dict(inh)
            here.update({a: el.get(a) for a in INHERITED if el.get(a) is not None})
            at = el.get("data-at")
            here_step = int(at) if at and at.strip().isdigit() else step
            meta = {"tag": tag, "id": el.get("id"), "class": el.get("class"), "at": here_step}
            if tag == "g":
                tr = el.get("transform", "")
                m = re.fullmatch(r"\s*translate\(\s*([-\d.]+)(?:[ ,]+([-\d.]+))?\s*\)\s*", tr)
                if tr and not m:
                    raise ValueError(f"group transform {tr!r} is not handled; use translate() or bake it in")
                off = (offset[0] + float(m.group(1)), offset[1] + float(m.group(2) or 0)) if m else offset
                attrs = {k: v for k, v in el.attrib.items() if k not in INHERITED}
                gid = el.get("id") or new_id("g")
                attrs["id"] = gid
                g = ET.SubElement(out_parent, Q("g"), attrs)
                record(meta, gid)
                meta["leaf"] = False
                walk(el, g, here, off, here_step)
                continue
            meta["leaf"] = True
            if tag == "rect" and _is_page_background(el, vb, theme):
                continue  # the page shows through a transparent video
            if tag == "text":
                spec = text_spec(el, here, offset)
                meta["text"] = spec["text"]
                if text_mode == "pango":
                    record(meta, meta.get("id") or new_id("t"))
                    spec["gid"] = meta["gid"]
                    spec["at"] = here_step
                    for r in spec["runs"]:
                        for k in ("font", "glyphs"):
                            r.pop(k, None)
                    texts.append(spec)
                    continue
                # one filled path per glyph, no stroke: a scene can stagger
                # glyphs, and nothing invites stroke-drawing the outlines
                grp = ET.Element(Q("g"))
                for r in spec["runs"]:
                    for gid, gx, gy in r["glyphs"]:
                        d = glyph_path(r["font"], gid, r["scale"], spec["x0"] + r["x"] + gx,
                                       spec["y"] - gy, r["skew"])
                        if d.strip():
                            ET.SubElement(grp, Q("path"), {"d": d, "fill": r["fill"], "stroke": "none"})
                wrap(out_parent, grp, meta)
                continue
            if tag in ("line", "polyline", "polygon") and (el.get("marker-end") or el.get("marker-start")):
                el = _as_path(el, tag)
            mapc(el)
            if el.get("stroke-dasharray") and el.get("stroke-dasharray") != "none":
                meta["dash"] = [float(v) for v in re.split(r"[\s,]+", el.get("stroke-dasharray").strip())]
            end = el.attrib.pop("marker-end", None)
            start = el.attrib.pop("marker-start", None)
            g = wrap(out_parent, el, meta)
            if end and el.get("d"):
                add_head(g, el, end, at_start=False)
            if start and el.get("d"):
                add_head(g, el, start, at_start=True)

    # an invisible rect the size of the viewBox, so Manim fits the figure by
    # its canvas, as the page does, and not by the bounds of what is drawn
    ET.SubElement(out, Q("rect"), {"x": str(vb[0]), "y": str(vb[1]), "width": str(vb[2]),
                                   "height": str(vb[3]), "fill": "#000000", "fill-opacity": "0",
                                   "stroke": "none", "id": "motion-canvas"})
    inh0 = {a: root.get(a) for a in INHERITED if root.get(a) is not None}
    walk(root, out, inh0, (0.0, 0.0), 0)
    return ET.ElementTree(out), sidecar, texts, vb


def write(svg_path, out_path, theme: Theme, **kw):
    tree, sidecar, texts, vb = prepare(svg_path, theme, **kw)
    tree.write(out_path, encoding="unicode")
    return sidecar, texts, vb


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--css", action="append", required=True, help="theme CSS, base first; repeatable")
    ap.add_argument("--scope", default="section")
    ap.add_argument("--mode", choices=("paths", "pango"), default="paths")
    ap.add_argument("svg")
    ap.add_argument("out")
    a = ap.parse_args()
    side, texts, _ = write(a.svg, a.out, Theme.load(a.css, a.scope), text_mode=a.mode)
    print(json.dumps({"parts": side, "texts": texts}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
