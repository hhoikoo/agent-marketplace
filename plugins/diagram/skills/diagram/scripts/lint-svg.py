#!/usr/bin/env python3
"""Static linter for hand-authored SVG diagrams.

Parses the SVG with the standard library only (no browser, no dependencies) and
checks it against the style tokens (tokens.default.json, or the file given with --tokens): type ladder, weight set, palette,
hue budget, stroke set, corner register, text budget, canvas size, the
paint-order trap, and step tags (data-at numbered 1, 2, 3 with no gaps, and no
step styling in the figure's own <style>).

Geometric questions that need real text layout (does this label fit its box?)
belong to check-svg.cjs, not here.

Usage:
  python3 lint-svg.py [--tokens tokens.json] [--canvas WIDTH] <file.svg> [more.svg ...]
  python3 lint-svg.py --dir <folder>        # every *.svg under folder, recursive
  python3 lint-svg.py --json <file.svg>     # machine-readable
  python3 lint-svg.py --quiet --dir <dir>   # one summary line per file

Exit: 0 clean, 1 at least one FAIL, 2 bad usage or unparseable input.

A file may declare intentional categorical colour with a comment:
  <!-- categorical: 6 -->
which raises the hue budget to that number. A matrix whose cell fill carries the
value declares:
  <!-- fill-as-value -->
which raises the saturated-area cap.
"""

import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict

# token spec

# Style tokens. These names are filled by load_tokens() from tokens.default.json,
# merged with the project's --tokens file.
CANVAS_WIDTH = CANVAS_MAX_HEIGHT = None
TYPE_LADDER = ()
MAX_DISTINCT_FONT_SIZES = MAX_HUES = None
ALLOWED_FONT_WEIGHTS = set()
STROKE_WIDTHS = set()
PRODUCT_RADIUS = None
MAX_SATURATED_AREA_SHARE = None
WORDS_PER_NODE_FAIL = WORDS_PER_NODE_WARN = TOTAL_WORDS_WARN = None
TOKEN_COLORS = {}

TYPE_LADDER_TOLERANCE = 0.06
SATURATION_FLOOR = 0.15

# Pale accent stops are area fills, so they must reach the saturated-area
# estimate. Pure white carries no saturation and is excluded by SATURATION_FLOOR.
LIGHTNESS_FLOOR = 0.06
LIGHTNESS_CEILING = 0.985

# Saturated area is measured by marking a grid rather than summing shape areas,
# so overlapping fills are charged once.
COVERAGE_CELL = 4

# A matrix that encodes its values as cell fill spends area on colour by design.
FILL_AS_VALUE_AREA_SHARE = 0.45

TITLE_SIZE_RATIO = 1.3
TITLE_BAND = 0.12

DEFAULT_TOKENS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tokens.default.json")


def load_tokens(path=None):
    """Merge the default tokens with a project file and publish them as globals."""
    global CANVAS_WIDTH, CANVAS_MAX_HEIGHT, TYPE_LADDER, MAX_DISTINCT_FONT_SIZES
    global ALLOWED_FONT_WEIGHTS, STROKE_WIDTHS, PRODUCT_RADIUS, MAX_HUES
    global MAX_SATURATED_AREA_SHARE, WORDS_PER_NODE_FAIL, WORDS_PER_NODE_WARN
    global TOTAL_WORDS_WARN, TOKEN_COLORS
    with open(DEFAULT_TOKENS, encoding="utf-8") as handle:
        cfg = json.load(handle)
    if path:
        with open(path, encoding="utf-8") as handle:
            mine = json.load(handle)
        for key, value in mine.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
    canvas = cfg["canvas"]
    CANVAS_WIDTH, CANVAS_MAX_HEIGHT = canvas.get("width"), canvas.get("maxHeight")
    TYPE_LADDER = tuple(cfg["typeLadder"])
    MAX_DISTINCT_FONT_SIZES = cfg["maxFontSizes"]
    ALLOWED_FONT_WEIGHTS = set(cfg["fontWeights"]) | {"normal", "bold"}
    STROKE_WIDTHS = {float(w) for w in cfg["strokeWidths"]}
    PRODUCT_RADIUS = cfg["radius"]
    MAX_HUES = cfg["maxHues"]
    MAX_SATURATED_AREA_SHARE = cfg["maxSaturatedAreaShare"]
    words = cfg["words"]
    WORDS_PER_NODE_FAIL = words["perLabelFail"]
    WORDS_PER_NODE_WARN = words["perLabelWarn"]
    TOTAL_WORDS_WARN = words["canvasWarn"]
    TOKEN_COLORS = {k.lower(): v for k, v in cfg["palette"].items()}


EM_DASH = "\u2014"
EN_DASH = "\u2013"
BANNED_PUNCTUATION = (
    (EM_DASH, "em dash"),
    (EN_DASH, "en dash"),
    ("\u00b7", "middle dot"),
    ("\u30fb", "katakana middle dot"),
)
EN_DASH_NUMERIC = re.compile(r"\d\s*%s\s*\d" % EN_DASH)
# The dash and dot rules are for prose. A middle dot between math operands
# is a product (q \u00b7 k, W\u00b7x, a\u00b7b\u00b7c); the minus sign U+2212 is not
# banned at all. An operand is one Latin or Greek letter (with up to two
# digits), a number, or a short parenthesised group, with primes, transpose
# and sub or superscripts after it. Up to two letters are one operand when a
# script mark follows them (QK\u1d40) or when a capital carries one lowercase
# letter as its subscript (Wq). A bare acronym is not: CPU \u00b7 GPU fails.
_MODS = r"\u2032\u1d40\u2070-\u209f\u00b2\u00b3\u00b9"
_LET = r"[A-Za-z\u0370-\u03ff]"
_OPERAND = (r"(?:" + _LET + r"\d{0,2}|\d+(?:\.\d+)?|\([^()\s]{1,6}\)"
            r"|" + _LET + r"{1,2}(?=[" + _MODS + r"])|[A-Z\u0391-\u03a9][a-z])"
            r"[" + _MODS + r"]*")
MATH_DOT = re.compile(r"(?<![\w])" + _OPERAND + r"(?:\s*\u00b7\s*" + _OPERAND + r")+(?![\w])")
EMOJI = re.compile(
    "["
    "\U0001f000-\U0001faff"   # emoticons, pictographs, transport, symbols
    "\u2600-\u27bf"           # misc symbols and dingbats
    "\u2b00-\u2bff"           # misc symbols and arrows
    "\ufe0f"                   # variation selector 16
    "]"
)
# Check marks are allowed as compact annotations.
CHECK_MARKS = re.compile("[\u2713\u2714]")
# Chat-window paste artifacts. Any hit is a defect.
PROVENANCE = (
    "oaicite", "oai_citation", "contentReference", "citeturn", "turn0search",
    "turn0image", "utm_source=chatgpt.com", "[cite:", "start_span", "end_span",
    "grok-card", "grok_render_citation", "ppl-ai-file-upload", "[attached_file:",
    "As an AI language model", "as of my last knowledge update", "[Your Name]",
)

SVG_NS = "http://www.w3.org/2000/svg"
CATEGORICAL = re.compile(r"<!--\s*categorical\s*:\s*(\d+)\s*-->", re.I)
FILL_AS_VALUE = re.compile(r"<!--\s*fill-as-value\s*-->", re.I)

NAMED_COLORS = {
    "white": "#ffffff", "black": "#000000", "red": "#ff0000", "grey": "#808080",
    "gray": "#808080", "none": None, "transparent": None, "currentcolor": None,
    "context-stroke": None, "context-fill": None, "inherit": None,
}

SHAPE_TAGS = ("rect", "circle", "ellipse", "path", "polygon", "polyline", "line")

# Path and points data pack numbers without separators ("12.258.001" is two).
NUMBER = re.compile(r"[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?")

# helpers


def local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def iter_all(root):
    yield root
    for child in root:
        yield from iter_all(child)


def to_float(value, default=None):
    if value is None:
        return default
    try:
        return float(re.sub(r"[^0-9.eE+-]", "", str(value)) or "nan")
    except ValueError:
        return default


def norm_color(value):
    if value is None:
        return None
    v = value.strip().lower()
    if v in NAMED_COLORS:
        return NAMED_COLORS[v]
    if v.startswith("url("):
        return None
    if re.fullmatch(r"#[0-9a-f]{3}", v):
        return "#" + "".join(c * 2 for c in v[1:])
    if re.fullmatch(r"#[0-9a-f]{6}", v):
        return v
    if re.fullmatch(r"#[0-9a-f]{8}", v):
        return v[:7]
    m = re.fullmatch(
        r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+[\d.%]+)?\s*\)", v)
    if m:
        return "#%02x%02x%02x" % tuple(int(float(x)) for x in m.groups())
    return v


def style_value(element, prop):
    style = element.get("style")
    if not style:
        return None
    m = re.search(r"(?:^|;)\s*%s\s*:\s*([^;]+)" % re.escape(prop), style)
    return m.group(1).strip() if m else None


def resolve(element, parents, prop):
    """Walk the ancestor chain for an SVG presentation attribute."""
    current = element
    while current is not None:
        value = current.get(prop) or style_value(current, prop)
        if value is not None:
            return value
        current = parents.get(id(current))
    return None


def hsl(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    hi, lo = max(r, g, b), min(r, g, b)
    lightness = (hi + lo) / 2
    if hi == lo:
        return 0.0, 0.0, lightness
    delta = hi - lo
    sat = delta / (2 - hi - lo) if lightness > 0.5 else delta / (hi + lo)
    if hi == r:
        hue = ((g - b) / delta) % 6
    elif hi == g:
        hue = (b - r) / delta + 2
    else:
        hue = (r - g) / delta + 4
    return hue * 60, sat, lightness


# Upper bound of each hue family, in degrees.
HUE_BINS = (
    (15, "red"), (45, "orange"), (70, "yellow"), (160, "green"),
    (200, "teal"), (250, "blue"), (290, "violet"), (345, "pink"),
)

# Palette roles that are neutral by definition. The default ramp is blue-tinted at
# hue 213, so saturation alone would misread it as a colour.
NEUTRAL_ROLES = ("ink/", "ramp/", "text/")


def coverage_share(boxes, canvas_w, canvas_h):
    """Fraction of the canvas any of `boxes` covers, counting overlap once.

    A card stack is three rects laid nearly on top of each other; summing their
    areas reports three times the colour a reader sees. Marking a grid instead
    charges each region once, whatever is stacked on it.
    """
    if not boxes or canvas_w <= 0 or canvas_h <= 0:
        return 0.0
    cols = int(math.ceil(canvas_w / COVERAGE_CELL))
    rows = int(math.ceil(canvas_h / COVERAGE_CELL))
    covered = set()
    for x0, y0, x1, y1 in boxes:
        c0 = max(0, int(math.floor(min(x0, x1) / COVERAGE_CELL)))
        c1 = min(cols, int(math.ceil(max(x0, x1) / COVERAGE_CELL)))
        r0 = max(0, int(math.floor(min(y0, y1) / COVERAGE_CELL)))
        r1 = min(rows, int(math.ceil(max(y0, y1) / COVERAGE_CELL)))
        for r in range(r0, r1):
            for c in range(c0, c1):
                covered.add((r, c))
    return len(covered) * COVERAGE_CELL ** 2 / (canvas_w * canvas_h)


def hue_name(hex_color, palette=None):
    """Hue family for a saturated colour, or None for neutrals and extremes."""
    role = (palette or {}).get(hex_color, "")
    if role.startswith(NEUTRAL_ROLES):
        return None
    hue, sat, lightness = hsl(hex_color)
    if sat < SATURATION_FLOOR or not LIGHTNESS_FLOOR <= lightness <= LIGHTNESS_CEILING:
        return None
    for upper, name in HUE_BINS:
        if hue < upper:
            return name
    return "red"


def shape_bbox(element, tag):
    """Static bounding box in user units. Transforms are ignored."""
    get = element.get
    if tag == "rect":
        x, y = to_float(get("x"), 0.0), to_float(get("y"), 0.0)
        w, h = to_float(get("width"), 0.0), to_float(get("height"), 0.0)
        if w is None or h is None:
            return None
        return (x, y, x + w, y + h)
    if tag == "circle":
        cx, cy, r = to_float(get("cx"), 0.0), to_float(get("cy"), 0.0), to_float(get("r"), 0.0)
        return (cx - r, cy - r, cx + r, cy + r)
    if tag == "ellipse":
        cx, cy = to_float(get("cx"), 0.0), to_float(get("cy"), 0.0)
        rx, ry = to_float(get("rx"), 0.0), to_float(get("ry"), 0.0)
        return (cx - rx, cy - ry, cx + rx, cy + ry)
    if tag in ("polygon", "polyline"):
        nums = [float(n) for n in NUMBER.findall(get("points") or "")]
        pts = list(zip(nums[0::2], nums[1::2]))
        if not pts:
            return None
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))
    if tag == "path":
        return path_bbox(get("d") or "")
    return None


# Parameter count per path command. Arc takes seven, three of which are radii and
# flags, so treating a path's numbers as alternating x/y coordinates inflates the
# box by whatever the radii happen to be.
PATH_ARITY = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7, "z": 0}
PATH_TOKEN = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")


def arc_extremes(x0, y0, rx, ry, rot, large_arc, sweep, x1, y1):
    """Endpoints plus whichever axis extremes the arc actually sweeps through.

    Unrotated arcs are solved exactly via the SVG endpoint-to-centre conversion.
    A rotated arc falls back to the endpoints padded by the radii, which contains
    the true curve.
    """
    if rx == 0 or ry == 0:
        return [(x0, y0), (x1, y1)]
    if rot % 180 != 0:
        return [(x0 - rx, y0 - ry), (x0 + rx, y0 + ry),
                (x1 - rx, y1 - ry), (x1 + rx, y1 + ry)]

    hx, hy = (x0 - x1) / 2.0, (y0 - y1) / 2.0
    scale = (hx * hx) / (rx * rx) + (hy * hy) / (ry * ry)
    if scale > 1:
        root = math.sqrt(scale)
        rx, ry = rx * root, ry * root

    denom = rx * rx * hy * hy + ry * ry * hx * hx
    if denom == 0:
        return [(x0, y0), (x1, y1)]
    num = max(0.0, rx * rx * ry * ry - denom)
    coef = math.sqrt(num / denom)
    if large_arc == sweep:
        coef = -coef
    ccx = coef * rx * hy / ry + (x0 + x1) / 2.0
    ccy = -coef * ry * hx / rx + (y0 + y1) / 2.0

    t0 = math.atan2((y0 - ccy) / ry, (x0 - ccx) / rx)
    t1 = math.atan2((y1 - ccy) / ry, (x1 - ccx) / rx)
    delta = t1 - t0
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi

    points = [(x0, y0), (x1, y1)]
    for k in range(-2, 3):
        for base in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
            t = base + k * 2 * math.pi
            step = t - t0
            if (0 <= step <= delta) if delta >= 0 else (delta <= step <= 0):
                points.append((ccx + rx * math.cos(t), ccy + ry * math.sin(t)))
    return points


def path_bbox(d):
    """Conservative bounding box for path data, tracking the current point.

    Curves are bounded by their control-point hull and arcs by the endpoint plus
    radii, both of which contain the true curve.
    """
    tokens = [(c, n) for c, n in PATH_TOKEN.findall(d)]
    xs, ys, args = [], [], []
    cmd = None
    cx = cy = 0.0
    start_x = start_y = 0.0

    def flush():
        nonlocal cmd, cx, cy, start_x, start_y, args
        if cmd is None:
            return
        low = cmd.lower()
        rel = cmd.islower()
        arity = PATH_ARITY[low]
        if arity == 0:
            cx, cy = start_x, start_y
            xs.append(cx); ys.append(cy)
            args = []
            return
        while len(args) >= arity:
            chunk, args = args[:arity], args[arity:]
            if low == "h":
                cx = cx + chunk[0] if rel else chunk[0]
            elif low == "v":
                cy = cy + chunk[0] if rel else chunk[0]
            elif low == "a":
                rx, ry, rot, laf, sf = abs(chunk[0]), abs(chunk[1]), chunk[2], chunk[3], chunk[4]
                ex, ey = chunk[5], chunk[6]
                nx, ny = (cx + ex, cy + ey) if rel else (ex, ey)
                for px, py in arc_extremes(cx, cy, rx, ry, rot, laf, sf, nx, ny):
                    xs.append(px); ys.append(py)
                cx, cy = nx, ny
            else:
                pts = list(zip(chunk[0::2], chunk[1::2]))
                for px, py in pts:
                    ax, ay = (cx + px, cy + py) if rel else (px, py)
                    xs.append(ax); ys.append(ay)
                lx, ly = pts[-1]
                cx, cy = (cx + lx, cy + ly) if rel else (lx, ly)
            xs.append(cx); ys.append(cy)
            if low == "m":
                start_x, start_y = cx, cy
                cmd = "l" if rel else "L"
                low = "l"
        args = []

    for char, num in tokens:
        if char:
            flush()
            cmd = char
            if char.lower() == "z":
                flush()
                cmd = None
        else:
            args.append(float(num))
    flush()
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def shape_area(element, tag, bbox):
    if tag == "rect":
        return (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
    if tag == "circle":
        r = to_float(element.get("r"), 0.0)
        return math.pi * r * r
    if tag == "ellipse":
        return math.pi * to_float(element.get("rx"), 0.0) * to_float(element.get("ry"), 0.0)
    if tag == "polygon":
        nums = [float(n) for n in NUMBER.findall(element.get("points") or "")]
        pts = list(zip(nums[0::2], nums[1::2]))
        if len(pts) < 3:
            return 0.0
        acc = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                  for i in range(len(pts)))
        return abs(acc) / 2
    # Path fills are irregular; half the bbox is the working estimate.
    return (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) * 0.5


def is_opaque(element, parents):
    fill = norm_color(resolve(element, parents, "fill"))
    if not fill or not fill.startswith("#"):
        return False
    for prop in ("fill-opacity", "opacity"):
        value = to_float(resolve(element, parents, prop), 1.0)
        if value is not None and value < 0.95:
            return False
    return True


# analysis


class Report:
    def __init__(self, path):
        self.path = path
        self.checks = []
        self.facts = OrderedDict()

    def add(self, level, code, message):
        self.checks.append({"level": level, "code": code, "message": message})

    def fail(self, code, message):
        self.add("fail", code, message)

    def warn(self, code, message):
        self.add("warn", code, message)

    @property
    def fails(self):
        return [c for c in self.checks if c["level"] == "fail"]

    @property
    def warns(self):
        return [c for c in self.checks if c["level"] == "warn"]

    def as_dict(self):
        data = OrderedDict()
        data["file"] = self.path
        data["result"] = "fail" if self.fails else "pass"
        data["fail_count"] = len(self.fails)
        data["warn_count"] = len(self.warns)
        data.update(self.facts)
        data["checks"] = self.checks
        return data


def collect(root, raw):
    """Flatten the tree into the records every check reads."""
    parents = {}
    for parent in iter_all(root):
        for child in parent:
            parents[id(child)] = parent

    order = {}
    elements = []
    for index, element in enumerate(iter_all(root)):
        order[id(element)] = index
        elements.append(element)

    data = {
        "parents": parents, "order": order, "elements": elements,
        "tags": Counter(), "fills": Counter(), "strokes": Counter(),
        "stroke_widths": Counter(), "font_sizes": Counter(), "font_weights": Counter(),
        "radii": Counter(), "stadium_radii": 0, "texts": [], "shapes": [],
        "raw": raw,
    }

    for element in elements:
        tag = local(element.tag)
        data["tags"][tag] += 1

        width = element.get("stroke-width") or style_value(element, "stroke-width")
        if width:
            value = to_float(width)
            if value is not None:
                data["stroke_widths"][value] += 1

        if tag in SHAPE_TAGS:
            fill = norm_color(resolve(element, parents, "fill"))
            stroke = norm_color(resolve(element, parents, "stroke"))
            if fill and fill.startswith("#"):
                data["fills"][fill] += 1
            if stroke and stroke.startswith("#"):
                data["strokes"][stroke] += 1
            bbox = shape_bbox(element, tag)
            if bbox:
                data["shapes"].append({
                    "el": element, "tag": tag, "bbox": bbox,
                    "index": order[id(element)],
                    "opaque": is_opaque(element, parents),
                    "fill": fill,
                    "area": shape_area(element, tag, bbox),
                })

        if tag == "rect":
            rx = to_float(element.get("rx"))
            ry = to_float(element.get("ry"))
            radius = rx if rx is not None else ry
            height = to_float(element.get("height"), 0.0) or 0.0
            if radius:
                if abs(radius - height / 2) < 0.6:
                    data["stadium_radii"] += 1
                else:
                    data["radii"][round(radius, 2)] += 1

        if tag in ("text", "tspan"):
            size = to_float(resolve(element, parents, "font-size"))
            if size is not None:
                data["font_sizes"][round(size, 2)] += 1
            weight = resolve(element, parents, "font-weight")
            if weight:
                data["font_weights"][weight.strip()] += 1

        if tag == "text":
            content = re.sub(r"\s+", " ", "".join(element.itertext())).strip()
            if not content:
                continue
            x = to_float(element.get("x"))
            y = to_float(element.get("y"))
            if x is None or y is None:
                child = next((c for c in element if local(c.tag) == "tspan"), None)
                if child is not None:
                    x = to_float(child.get("x"), x)
                    y = to_float(child.get("y"), y)
            data["texts"].append({
                "el": element, "text": content, "x": x, "y": y,
                "size": to_float(resolve(element, parents, "font-size"), 0.0),
                "index": order[id(element)],
            })

    return data


def check_canvas(report, root, data):
    view_box = root.get("viewBox")
    width = height = None
    if view_box:
        parts = re.split(r"[\s,]+", view_box.strip())
        if len(parts) == 4:
            width, height = to_float(parts[2]), to_float(parts[3])
    if width is None:
        width, height = to_float(root.get("width")), to_float(root.get("height"))

    report.facts["viewBox"] = view_box or "(none)"
    report.facts["size"] = [width, height]

    if not view_box:
        report.fail("CANVAS", "no viewBox; the figure cannot scale")
        return width, height
    if CANVAS_WIDTH is not None and width != CANVAS_WIDTH:
        report.fail("CANVAS", "viewBox width %g, expected %g so one unit is one rendered pixel"
                    % (width, CANVAS_WIDTH))
    if CANVAS_MAX_HEIGHT is not None and height is not None and height > CANVAS_MAX_HEIGHT:
        report.fail("CANVAS", "viewBox height %g > %g; the figure will be scaled down and the type scale stops being true"
                    % (height, CANVAS_MAX_HEIGHT))
    return width, height


def check_type(report, data):
    sizes = sorted(data["font_sizes"], reverse=True)
    report.facts["font_sizes"] = sizes
    report.facts["distinct_font_sizes"] = len(sizes)

    if len(sizes) > MAX_DISTINCT_FONT_SIZES:
        report.fail("TYPE_COUNT", "%d distinct font sizes (max %d): %s"
                    % (len(sizes), MAX_DISTINCT_FONT_SIZES,
                       ", ".join("%g" % s for s in sizes)))

    off_ladder = [s for s in sizes
                  if not any(abs(s - rung) <= TYPE_LADDER_TOLERANCE for rung in TYPE_LADDER)]
    if off_ladder:
        report.warn("TYPE_LADDER", "off-ladder sizes %s; ladder is %s"
                    % (", ".join("%g" % s for s in off_ladder),
                       "/".join("%g" % r for r in TYPE_LADDER)))

    weights = sorted(data["font_weights"])
    report.facts["font_weights"] = weights
    bad = [w for w in weights if w not in ALLOWED_FONT_WEIGHTS]
    if bad:
        report.fail("TYPE_WEIGHT", "font-weight %s; allowed %s"
                    % (", ".join(bad), ", ".join(sorted(ALLOWED_FONT_WEIGHTS - {"normal", "bold"}))))


def check_palette(report, data, palette, height):
    colors = Counter()
    colors.update(data["fills"])
    colors.update(data["strokes"])
    report.facts["distinct_colors"] = len(colors)

    off = [c for c in colors if c not in palette]
    report.facts["off_palette"] = sorted(off)
    if off:
        hint = ""
        if not os.environ.get("DIAGRAM_TOKENS") and "--tokens" not in sys.argv:
            hint = "; the page's own palette needs --tokens <its diagram-tokens.json>"
        report.fail("PALETTE", "%d colour%s outside the token palette: %s%s"
                    % (len(off), "" if len(off) == 1 else "s", ", ".join(sorted(off)), hint))

    hues = sorted({h for h in (hue_name(c, palette) for c in colors) if h})
    report.facts["hues"] = hues
    declared = CATEGORICAL.search(data["raw"])
    budget = int(declared.group(1)) if declared else MAX_HUES
    report.facts["hue_budget"] = budget
    if len(hues) > budget:
        detail = "declared categorical: %d" % budget if declared else "budget %d" % MAX_HUES
        report.fail("HUE_BUDGET", "%d hues (%s), %s"
                    % (len(hues), ", ".join(hues), detail))

    canvas_h = height or CANVAS_MAX_HEIGHT or 560
    canvas_w = CANVAS_WIDTH or 1000
    tinted = [s["bbox"] for s in data["shapes"]
              if s["fill"] and s["fill"].startswith("#") and hue_name(s["fill"], palette)]
    share = coverage_share(tinted, canvas_w, canvas_h)
    report.facts["saturated_area_share"] = round(share, 3)
    cap = MAX_SATURATED_AREA_SHARE
    fill_as_value = FILL_AS_VALUE.search(data["raw"])
    if fill_as_value:
        cap = FILL_AS_VALUE_AREA_SHARE
        report.facts["saturated_area_cap"] = cap
    if share > cap:
        detail = "declared fill-as-value" if fill_as_value else "the budget"
        report.warn("SATURATION", "saturated fills cover an estimated %.0f%% of the canvas, over %s of %.0f%%"
                    % (share * 100, detail, cap * 100))


def check_strokes(report, data):
    widths = sorted(data["stroke_widths"])
    report.facts["stroke_widths"] = widths
    bad = [w for w in widths if w not in STROKE_WIDTHS]
    if bad:
        report.fail("STROKE_WIDTH", "stroke-width %s; allowed %s"
                    % (", ".join("%g" % w for w in bad),
                       "/".join("%g" % w for w in sorted(STROKE_WIDTHS))))


def check_corners(report, data):
    radii = sorted(data["radii"])
    report.facts["corner_radii"] = radii
    report.facts["stadium_rects"] = data["stadium_radii"]
    if PRODUCT_RADIUS is None:
        return
    if PRODUCT_RADIUS in radii and len(radii) > 1:
        others = [r for r in radii if r != PRODUCT_RADIUS]
        report.fail("CORNER_REGISTER",
                    "rx=%g mixed with %s; a file is either all rx=%g or all sharp"
                    % (PRODUCT_RADIUS, ", ".join("rx=%g" % r for r in others), PRODUCT_RADIUS))
    elif radii and PRODUCT_RADIUS not in radii:
        report.warn("CORNER_REGISTER",
                    "rounded corners at %s; the token radius is rx=%g"
                    % (", ".join("rx=%g" % r for r in radii), PRODUCT_RADIUS))


def check_text(report, data):
    texts = data["texts"]
    report.facts["text_nodes"] = len(texts)
    total_words = 0
    for node in texts:
        words = node["text"].split()
        total_words += len(words)
        if len(words) > WORDS_PER_NODE_FAIL:
            report.fail("TEXT_BUDGET", "%d words in one label: %r"
                        % (len(words), node["text"]))
        elif len(words) > WORDS_PER_NODE_WARN:
            report.warn("TEXT_BUDGET", "%d words in one label: %r"
                        % (len(words), node["text"]))
        stripped = node["text"].rstrip()
        if stripped.endswith(".") and not stripped.endswith("..."):
            report.fail("TERMINAL_PERIOD", "label ends in a period: %r" % node["text"])

        prose = MATH_DOT.sub(" ", node["text"])
        for char, name in BANNED_PUNCTUATION:
            if char in prose:
                if char == EN_DASH and EN_DASH_NUMERIC.search(node["text"]):
                    continue
                report.fail("PUNCTUATION", "%s in label: %r" % (name, node["text"]))
        if "--" in node["text"]:
            report.fail("PUNCTUATION", "double hyphen in label: %r" % node["text"])
        if EMOJI.search(CHECK_MARKS.sub("", node["text"])):
            report.fail("PUNCTUATION", "emoji in label: %r" % node["text"])

    report.facts["word_count"] = total_words
    if total_words > TOTAL_WORDS_WARN:
        report.warn("TEXT_BUDGET", "%d words on the canvas (soft cap %d); move prose to the surrounding text"
                    % (total_words, TOTAL_WORDS_WARN))


def check_title(report, data, height):
    sizes = [n["size"] for n in data["texts"] if n["size"]]
    if not sizes or height is None:
        return
    modal = Counter(sizes).most_common(1)[0][0]
    largest = max(sizes)
    if largest < modal * TITLE_SIZE_RATIO:
        return
    band = height * TITLE_BAND
    top = [n for n in data["texts"]
           if n["size"] == largest and n["y"] is not None and n["y"] <= band]
    if top:
        report.warn("IN_CANVAS_TITLE",
                    "%r is %.1fx the modal size at y=%g; the surrounding page carries the title"
                    % (top[0]["text"], largest / modal, top[0]["y"]))


def check_effects(report, data):
    banned = {
        "linearGradient": "gradient", "radialGradient": "gradient",
        "filter": "filter", "feDropShadow": "drop shadow",
        "feGaussianBlur": "blur", "feOffset": "offset shadow",
    }
    found = sorted({label for tag, label in banned.items() if data["tags"].get(tag)})
    if re.search(r'\bfilter\s*[=:]\s*["\']?\s*(url|drop-shadow|blur)', data["raw"], re.I):
        found.append("filter reference")
    if found:
        report.fail("EFFECTS", "%s present, which the style forbids"
                    % ", ".join(sorted(set(found))))


def check_provenance(report, data):
    hits = [marker for marker in PROVENANCE if marker.lower() in data["raw"].lower()]
    if hits:
        report.fail("PROVENANCE", "generation artifact in the file: %s" % ", ".join(hits))


def check_arrowheads(report, data):
    """A round linecap bulges past the stem end by half the stroke width. Under
    the house marker (refX 7.5) the head hides it, but under any other refX it
    can poke past the tip as a visible nub, and the marker already finishes the
    line. Round caps belong on open-ended lines only."""
    bad = []
    for element in data["elements"]:
        attrib = element.attrib
        if not any(key.startswith("marker-") for key in attrib):
            continue
        if attrib.get("stroke-linecap") == "round":
            bad.append(local(element.tag))
    if bad:
        report.fail("ARROW_CAP",
                    "%d marker-terminated path(s) also set stroke-linecap=\"round\"; "
                    "the cap bulges past the stem end and can poke past the tip under "
                    "another refX. Drop the linecap on any path carrying a marker "
                    "(keep stroke-linejoin=\"round\" for elbows)"
                    % len(bad))


def check_arrow_stems(report, data):
    """A stem of width w stays inside the head only where the head is at least
    w wide. The head narrows to a point at its tip, so the path must end behind
    the tip: the marker's tip has to lie at least one stroke width past the path
    end. With markerWidth 6 on a 10 unit viewBox that means refX <= 8.3; the
    house marker uses 7.5, so the stem stops 1.5 stroke widths short of the
    tip."""
    markers = {}
    for element in data["elements"]:
        if local(element.tag) != "marker":
            continue
        try:
            width = float(element.get("markerWidth", 3))
            box = (element.get("viewBox") or "").replace(",", " ").split()
            vbw = float(box[2]) if len(box) == 4 else width
            ahead = (vbw - float(element.get("refX", 0))) / vbw * width
        except ValueError:
            continue
        if element.get("markerUnits") == "userSpaceOnUse":
            continue
        markers[element.get("id")] = ahead
    used = set()
    for element in data["elements"]:
        for key in ("marker-end", "marker-start"):
            value = element.get(key) or ""
            if value.startswith("url(#") and value.endswith(")"):
                used.add(value[5:-1])
    bad = sorted(i for i in used if i in markers and markers[i] < 1.0 - 1e-6)
    if bad:
        report.fail("ARROW_STEM",
                    "marker %s puts the arrowhead tip %.2g stroke widths past the path end; "
                    "the stem then reaches the tip and shows beside the narrow point. "
                    "Use refX=\"7.5\" (tip 1.5 stroke widths past the end) and end the path "
                    "1.5 x stroke width short of the target border"
                    % (", ".join(bad), min(markers[i] for i in bad)))


def check_paint_order(report, data):
    for node in data["texts"]:
        if node["x"] is None or node["y"] is None:
            continue
        for shape in data["shapes"]:
            if shape["index"] <= node["index"] or not shape["opaque"]:
                continue
            x0, y0, x1, y1 = shape["bbox"]
            if (x1 - x0) * (y1 - y0) > (CANVAS_WIDTH or 1000) * (CANVAS_MAX_HEIGHT or 560) * 0.98:
                continue
            if x0 <= node["x"] <= x1 and y0 - node["size"] <= node["y"] <= y1:
                report.warn("PAINT_ORDER",
                            "%r is emitted before an opaque <%s> at (%g,%g %gx%g) that covers it; "
                            "move all text last"
                            % (node["text"], shape["tag"], x0, y0, x1 - x0, y1 - y0))
                break


# Step tags. A figure that builds up in steps tags each group with data-at="k"
# (k = 1, 2, ...); the page or the motion scene decides how a step looks. The
# page build scopes and renames a figure's own classes and ids in <style>, but
# never rewrites data-at, so step styling inside the figure breaks on the page.
STEP_CLASS = re.compile(r"^(?:s|step|at|frag|fragment)-?\d+$|^(?:shown|visible|hidden-step|current-step)$")
STEP_SELECTOR = re.compile(r"\[\s*data-(?:at|step)\b|\.(?:s|step|at|frag|fragment)-?\d+\b|\.(?:shown|visible|current-step)\b")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def dy_values(raw):
    """The numbers of a dy attribute (one per glyph, or one for the run), as (value, unit)."""
    out = []
    for token in re.split(r"[\s,]+", (raw or "").strip()):
        match = re.fullmatch(r"(-?\d*\.?\d+)(em|px)?", token)
        if match:
            out.append((float(match.group(1)), match.group(2) or "px"))
    return out


def check_inline_shift(report, root):
    """A tspan that moves the baseline (subscript, superscript) must move it back.

    dy is relative to the previous glyph, so text after a subscript with dy=4
    keeps sitting 4 units low until later dy values add up to zero. The dy of the
    text element itself, and of a tspan before any inline text, only places the
    line, so they are not counted. A tspan with x or y starts a new line. A run
    that follows a shifted run is flagged when it has no dy of its own (plain
    text, or a tspan without dy) while the baseline is still shifted, or when it
    is the last run of the line and still ends shifted. A run with its own dy
    may move the baseline further, as a superscript after a subscript does.
    """
    for text in root.iter():
        if local(text.tag) != "text":
            continue
        runs = []  # (dy values or None, new line) for each run with content
        inline = bool(text.text and text.text.strip())
        if inline:
            runs.append((None, False))
        for child in text:
            if local(child.tag) == "tspan":
                newline = child.get("x") is not None or child.get("y") is not None
                if newline:
                    inline = False
                dys = dy_values(child.get("dy")) if (inline or newline) and child.get("dy") is not None and inline else None
                if "".join(child.itertext()).strip():
                    runs.append((dys if dys is not None else None, newline))
                    inline = True
            if child.tail and child.tail.strip():
                runs.append((None, False))
                inline = True
        shift = {"px": 0.0, "em": 0.0}
        prev_open = False
        flagged = False
        for i, (dys, newline) in enumerate(runs):
            if newline:
                shift = {"px": 0.0, "em": 0.0}
                prev_open = False
            for value, unit in dys or []:
                shift[unit] += value
            is_open = abs(shift["px"]) > 1e-6 or abs(shift["em"]) > 1e-6
            if prev_open and is_open and not dys:
                flagged = True
            if prev_open and is_open and i == len(runs) - 1:
                flagged = True
            prev_open = is_open
        if flagged:
            report.fail("SUBSCRIPT_DY",
                        "text %r: a tspan shifts the baseline with dy and later text on the same line "
                        "still sits shifted; the dy values of the line must add up to zero"
                        % "".join(text.itertext()).strip()[:40])


def check_steps(report, data):
    tagged = [el for el in data["elements"] if el.get("data-at") is not None]
    values, bad = set(), []
    for el in tagged:
        raw = el.get("data-at").strip()
        if re.fullmatch(r"[1-9]\d*", raw):
            values.add(int(raw))
        else:
            bad.append(raw)
    if bad:
        report.fail("STEP_ORDER", "data-at must be a whole number from 1; found %s"
                    % ", ".join(repr(b) for b in sorted(set(bad))))
    if values:
        missing = sorted(set(range(1, max(values) + 1)) - values)
        if missing:
            report.fail("STEP_ORDER", "data-at steps skip %s; number steps 1, 2, 3 with no gaps"
                        % ", ".join(str(m) for m in missing))
        report.facts["steps"] = max(values)
    unnamed = [local(el.tag) for el in tagged if not el.get("id")]
    if unnamed:
        report.warn("STEP_ID", "%d element(s) with data-at have no id; give each animatable "
                    "part a stable id so scenes and page CSS can address it" % len(unnamed))

    selectors = []
    for el in data["elements"]:
        if local(el.tag) != "style":
            continue
        css = re.sub(r"/\*.*?\*/", "", "".join(el.itertext()), flags=re.S)
        for sel in re.findall(r"([^{}]+)\{", css):
            sel = sel.split(";")[-1].strip()
            if STEP_SELECTOR.search(sel):
                selectors.append(sel)
    if selectors:
        report.fail("STEP_STYLE", "the figure's own <style> styles steps (%s); the page build "
                    "renames those classes. Tag steps with data-at and leave their look to the "
                    "page or the motion scene" % "; ".join(selectors[:3]))
    classed = sorted({tok for el in data["elements"] for tok in (el.get("class") or "").split()
                      if STEP_CLASS.match(tok)})
    if classed:
        report.warn("STEP_CLASS", "step-like class(es) %s; mark steps with data-at=\"k\" instead"
                    % ", ".join(classed))


def analyze(path, palette):
    report = Report(path)
    try:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
    except OSError as error:
        report.fail("READ", str(error))
        return report
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        report.fail("PARSE", "XML parse error: %s" % error)
        return report

    try:
        data = collect(root, raw)
        width, height = check_canvas(report, root, data)
        check_type(report, data)
        check_palette(report, data, palette, height)
        check_strokes(report, data)
        check_corners(report, data)
        check_text(report, data)
        check_title(report, data, height)
        check_effects(report, data)
        check_provenance(report, data)
        check_arrowheads(report, data)
        check_arrow_stems(report, data)
        check_paint_order(report, data)
        check_steps(report, data)
        check_inline_shift(report, root)
    except Exception as error:
        report.fail("LINTER", "%s while linting %s; the file may use SVG syntax the linter "
                              "cannot read" % (error.__class__.__name__, path))
    return report


# output


def format_report(report):
    lines = ["", "=== %s ===" % report.path]
    facts = report.facts
    if "viewBox" in facts:
        lines.append("  canvas    viewBox %s" % facts["viewBox"])
    if "distinct_font_sizes" in facts:
        lines.append("  type      %d sizes: %s | weights: %s"
                     % (facts["distinct_font_sizes"],
                        ", ".join("%g" % s for s in facts["font_sizes"]) or "-",
                        ", ".join(facts["font_weights"]) or "-"))
    if "distinct_colors" in facts:
        lines.append("  colour    %d colours, %d off-palette | hues: %s | saturated area ~%.0f%%"
                     % (facts["distinct_colors"], len(facts["off_palette"]),
                        ", ".join(facts["hues"]) or "none",
                        facts["saturated_area_share"] * 100))
    if "stroke_widths" in facts:
        lines.append("  geometry  stroke-widths %s | radii %s | stadium %d"
                     % (", ".join("%g" % w for w in facts["stroke_widths"]) or "-",
                        ", ".join("%g" % r for r in facts["corner_radii"]) or "sharp",
                        facts["stadium_rects"]))
    if "text_nodes" in facts:
        lines.append("  text      %d nodes, %d words"
                     % (facts["text_nodes"], facts["word_count"]))

    if not report.checks:
        lines.append("  PASS      no findings")
        return "\n".join(lines)

    for check in sorted(report.checks, key=lambda c: (c["level"] != "fail", c["code"])):
        lines.append("  [%s] %-16s %s"
                     % ("FAIL" if check["level"] == "fail" else "warn",
                        check["code"], check["message"]))
    lines.append("  %s      %d fail, %d warn"
                 % ("FAIL" if report.fails else "PASS", len(report.fails), len(report.warns)))
    return "\n".join(lines)


def collect_files(args):
    files = list(args.files)
    if args.dir:
        for base, _, names in os.walk(args.dir):
            files += sorted(os.path.join(base, n) for n in names if n.lower().endswith(".svg"))
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*", help="SVG files to lint")
    parser.add_argument("--dir", help="lint every *.svg under this folder, recursively")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--quiet", action="store_true", help="one summary line per file")
    parser.add_argument("--canvas", type=float, metavar="WIDTH",
                        help="viewBox width to accept instead of the tokens' canvas.width, "
                             "for example 1120 for a figure that fills a slide")
    parser.add_argument("--tokens", default=os.environ.get("DIAGRAM_TOKENS"),
                        help="JSON file of style tokens that override tokens.default.json "
                             "(also read from DIAGRAM_TOKENS)")
    args = parser.parse_args()

    files = collect_files(args)
    if not files:
        parser.error("give at least one .svg or --dir")

    try:
        load_tokens(args.tokens)
    except (OSError, ValueError, KeyError) as error:
        parser.error("cannot read tokens: %s" % error)
    if args.canvas:
        global CANVAS_WIDTH
        CANVAS_WIDTH = args.canvas
    palette = dict(TOKEN_COLORS)

    reports = [analyze(path, palette) for path in files]
    failed = sum(1 for r in reports if r.fails)

    if args.json:
        print(json.dumps([r.as_dict() for r in reports], indent=1, ensure_ascii=False))
    elif args.quiet:
        for report in reports:
            print("%-4s %-3d fail %-3d warn  %s"
                  % ("FAIL" if report.fails else "PASS",
                     len(report.fails), len(report.warns), report.path))
        print("\n%d files, %d failing" % (len(reports), failed))
    else:
        for report in reports:
            print(format_report(report))
        print("\n%d files, %d failing\n" % (len(reports), failed))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
