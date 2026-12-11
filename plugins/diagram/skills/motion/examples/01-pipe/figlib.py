"""Step-series SVG helper. Each figure is a function build(step) -> Fig; emit()
writes one file per step (src/<name>/<name>a.svg ...) and merges them with the
engine's merge_steps.py into deck/images/<name>.svg. One element per line."""
import math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # the reference folder
# SLIDE_ENGINE: the slide-engine checkout (set it in the shell; no default)
MERGE = os.path.join(os.environ["SLIDE_ENGINE"], "engine/motion-tools/merge_steps.py")

# light-palette hex values; the minimal-dark theme remaps them to its tokens
INK, MUTED, SUBTLE, BG, PANEL, RULE = "#141110", "#66615e", "#a19c98", "#ffffff", "#f5f4f2", "#e4e1de"
BLUE = "#0b62b0"
BAD, BADBG = "#9e1f26", "#fcefef"
GOOD, GOODBG = "#0b6b4f", "#e6f7f0"
ORANGE, ORANGEBG, ORANGEINK = "#ff8001", "#fff1e0", "#a14a00"
ACC, ACCBG = BLUE, PANEL  # the one accent is the mark colour; a highlighted box keeps the panel fill
VEN, VENBG = "#4a55c8", "#eceefc"

MARKS = {"ink": INK, "orange": ORANGE, "bad": BAD, "good": GOOD, "muted": SUBTLE, "ven": VEN, "blue": BLUE}


def tw(s, size, mono=False):
    """Text width budget from the diagram skill (runs wide on purpose)."""
    lat = 0.50 if mono else 0.55
    han = 1.00 if mono else 0.88
    n = sum(han if ord(c) > 0x2E80 else lat for c in s)
    return size * n


def _short(x1, y1, x2, y2, d):
    """End point d short of (x2, y2) along the segment: the marker carries the tip the rest of the way."""
    L = math.hypot(x2 - x1, y2 - y1)
    return (x2 - (x2 - x1) / L * d, y2 - (y2 - y1) / L * d) if L else (x2, y2)


def f(v):
    return ("%.1f" % v).rstrip("0").rstrip(".")


class Fig:
    def __init__(self, w, h, font="Pretendard, 'Apple SD Gothic Neo', sans-serif"):
        self.w, self.h, self.font = w, h, font
        self.lines = []
        self.warn = []

    def add(self, s):
        if getattr(self, "_d", None) is not None:
            s = re.sub(r"^<(\w+)", rf'<\1 data-d="{self._d}"', s, count=1)
        if getattr(self, "_attrs", None):
            s = re.sub(r"^<(\w+)", rf"<\1 {self._attrs}", s, count=1)
        self.lines.append(s)

    def tag(self, **kw):
        """with g.tag(r=2): parts drawn inside carry data-r="2", so they differ from the same parts of other
        steps and are redrawn when the step changes (a new request's arrows and labels, not the old ones)."""
        fig = self

        class _Tag:
            def __enter__(self_):
                fig._attrs = " ".join(f'data-{k}="{v}"' for k, v in kw.items())

            def __exit__(self_, *a):
                fig._attrs = None
        return _Tag()

    def after(self, seconds):
        """with g.after(1.75): parts drawn inside arrive that many seconds into their step (data-d)."""
        fig = self

        class _After:
            def __enter__(self_):
                fig._d = f"{round(seconds, 2):g}"

            def __exit__(self_, *a):
                fig._d = None
        return _After()

    def rect(self, x, y, w, h, fill=BG, stroke=INK, sw=2, rx=6, dash=None, extra=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        rx = 6  # one corner register per file
        st = f'stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{rx}" fill="{fill}" {st}{d}{extra} stroke-linejoin="round"/>')

    def circle(self, cx, cy, r, fill=BG, stroke=INK, sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        st = f'stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.add(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{fill}" {st}{d}/>')

    def text(self, x, y, s, size=20, weight=400, fill=INK, anchor="middle", italic=False, mono=False, box=None, cls=None):
        fam = ' font-family="D2Coding, Consolas, monospace"' if mono else ""
        it = ' font-style="italic"' if italic else ""
        s_ = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text{c} x="{f(x)}" y="{f(y)}" font-size="{size}" font-weight="{weight}"{it}{fam} text-anchor="{anchor}" fill="{fill}" dominant-baseline="central">{s_}</text>')
        w = tw(s, size, mono)
        if box is not None and w > box:
            self.warn.append(f"text '{s}' needs {w:.0f} > {box:.0f}")

    def box(self, x, y, w, h, label, fill=BG, stroke=INK, sw=2, tcolor=INK, size=20, weight=400, mono=False, dash=None, rx=6, key=None):
        """key: data-key on the box. A box that moves between steps needs one, so merge_steps sees one object that travels."""
        self.rect(x, y, w, h, fill, stroke, sw, rx, dash, extra=f' data-key="{key}"' if key else "")
        self.text(x + w / 2, y + h / 2, label, size, weight, tcolor, mono=mono, box=w - 16)

    def line(self, x1, y1, x2, y2, color=INK, sw=2, head=True, dash=None):
        if head:
            x2, y2 = _short(x1, y1, x2, y2, 1.5 * sw)
        m = f' marker-end="url(#a-{self._m(color)})"' if head else ""
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="M{f(x1)},{f(y1)} L{f(x2)},{f(y2)}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round"{d}{m}/>')

    def path(self, pts, color=INK, sw=2, head=True, dash=None, r=6):
        """Orthogonal polyline with rounded elbows."""
        pts = list(pts)
        if head:
            pts[-1] = _short(*pts[-2], *pts[-1], 1.5 * sw)
        d = f"M{f(pts[0][0])},{f(pts[0][1])}"
        for i in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
            l1 = math.hypot(x1 - x0, y1 - y0); l2 = math.hypot(x2 - x1, y2 - y1)
            rr = min(r, l1 / 2, l2 / 2)
            ax, ay = x1 - (x1 - x0) / l1 * rr, y1 - (y1 - y0) / l1 * rr
            bx, by = x1 + (x2 - x1) / l2 * rr, y1 + (y2 - y1) / l2 * rr
            d += f" L{f(ax)},{f(ay)} Q{f(x1)},{f(y1)} {f(bx)},{f(by)}"
        d += f" L{f(pts[-1][0])},{f(pts[-1][1])}"
        m = f' marker-end="url(#a-{self._m(color)})"' if head else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round"{da}{m}/>')

    def arc(self, cx, cy, r, a0, a1, color=INK, sw=2, dash=None):
        """Circular arc from angle a0 to a1 (degrees, 0 = east, counter-clockwise on screen is negative)."""
        x0, y0 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
        x1, y1 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
        large = 1 if (a1 - a0) % 360 > 180 else 0
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="M{f(x0)},{f(y0)} A{f(r)},{f(r)} 0 {large} 1 {f(x1)},{f(y1)}" fill="none" stroke="{color}" stroke-width="{sw}"{d}/>')

    def _m(self, color):
        for k, v in MARKS.items():
            if v == color:
                self.used = getattr(self, "used", set()) | {k}
                return k
        raise ValueError("no marker for " + color)

    def svg(self):
        defs = "".join(
            f'<marker id="a-{k}" viewBox="0 0 10 10" refX="7.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{v}"/></marker>'
            for k, v in MARKS.items() if k in getattr(self, "used", set()))
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" font-family="{self.font}">',
               f"<defs>{defs}</defs>",
               f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="{BG}"/>']
        if getattr(self, "categorical", None):
            out.insert(1, f"<!-- categorical: {self.categorical} -->")
        out += self.lines
        out.append("</svg>")
        return "\n".join(out) + "\n"


class _Null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def maybe_after(g, seconds):
    """g.after(seconds) when seconds is not None, otherwise a no-op context."""
    return g.after(seconds) if seconds is not None else _Null()


def _bbox(chunk):
    xs, ys = [], []
    for m in re.finditer(r"<rect[^>]*?\bx=\"(-?[\d.]+)\"[^>]*?\by=\"(-?[\d.]+)\"[^>]*?\bwidth=\"([\d.]+)\"[^>]*?\bheight=\"([\d.]+)\"", chunk):
        x, y, w, h = map(float, m.groups()); xs += [x, x + w]; ys += [y, y + h]
    for m in re.finditer(r"<text[^>]*?\bx=\"(-?[\d.]+)\"[^>]*?\by=\"(-?[\d.]+)\"[^>]*?font-size=\"([\d.]+)\"[^>]*?text-anchor=\"(\w+)\"[^>]*>([^<]*)<", chunk):
        x, y, fs, anc, t = m.groups(); x, y, fs = float(x), float(y), float(fs)
        w = tw(t.replace("&amp;", "&"), fs, "monospace" in m.group(0))
        x0 = x - w / 2 if anc == "middle" else x if anc == "start" else x - w
        xs += [x0, x0 + w]; ys += [y - fs / 2, y + fs / 2]
    for m in re.finditer(r"<path[^>]*?\sd=\"([^\"]*)\"", chunk):
        n = [float(v) for v in re.findall(r"-?[\d.]+", m.group(1))]
        xs += n[0::2]; ys += n[1::2]
    for m in re.finditer(r"<circle[^>]*?cx=\"(-?[\d.]+)\"[^>]*?cy=\"(-?[\d.]+)\"[^>]*?r=\"([\d.]+)\"", chunk):
        x, y, r = map(float, m.groups()); xs += [x - r, x + r]; ys += [y - r, y + r]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _wait_for_leavers(path, name):
    """A new part that lands where a part is leaving waits for it to fade out first (--d .3s)."""
    lines = open(path).read().split("\n")
    # a group whose parts arrive at different times (data-d) is split, so each part keeps its own time
    out, i = [], 0
    while i < len(lines):
        m = re.match(r'(<g class="st (?:obj|link)"[^>]*>)$', lines[i])
        if not m:
            out.append(lines[i]); i += 1
            continue
        j = i + 1
        while lines[j] != "</g>":
            j += 1
        kids = lines[i + 1:j]
        parts = []
        for kd in kids:
            dm = re.search(r'data-d="([\d.]+)"', kd.split(">")[0])
            key = dm.group(1) if dm else None
            if parts and parts[-1][0] == key:
                parts[-1][1].append(kd)
            else:
                parts.append((key, [kd]))
        for key, ks in parts:
            out.append(lines[i]); out.extend(ks); out.append("</g>")
        i = j + 1
    lines = out
    vals = set()
    groups = []  # (start line, end line, at, until, bbox)
    i = 0
    while i < len(lines):
        m = re.match(r'<g class="st (obj|link)" data-at="(\d+)"(?: data-until="(\d+)")? data-tier="(\d)"', lines[i])
        if m:
            j = i
            while lines[j] != "</g>":
                j += 1
            groups.append((i, j, int(m.group(2)), int(m.group(3)) if m.group(3) else None, int(m.group(4)), _bbox("".join(lines[i + 1:j]))))
            i = j
        i += 1
    n = 0
    for (i, j, at, until, tier, bb) in groups:
        ds = [float(v) for v in re.findall(r'data-d="([\d.]+)"', "".join(lines[i + 1:j]))]
        if ds:
            lines[i] = lines[i].replace("<g ", f'<g data-d="{max(ds):g}" ', 1); vals.add(max(ds)); n += 1
            continue
        continue
    open(path, "w").write("\n".join(lines))
    return vals


def _delays_beyond_tiers(path):
    """g.after(t) says when a part should arrive, in seconds into its step. The theme already delays a part
    by its tier (--m-after-link per tier), and --d-extra is added to that, so subtract the tier delay."""
    def fix(m):
        d, tier = float(m.group(2)), float(m.group(1))
        return f'--d-extra:{max(0.0, round(d - 0.7 * tier, 3)):g}s'
    out = []
    for ln in open(path).read().split("\n"):
        if ln.startswith("<g class=\"st"):
            t = re.search(r'data-tier="(\d+)"', ln)
            if t and "--d-extra:" in ln:
                tier = t.group(1)
                ln = re.sub(r"--d-extra:([\d.]+)s", lambda m: f"--d-extra:{max(0.0, round(float(m.group(1)) - 0.7 * int(tier), 3)):g}s", ln)
            to = re.search(r"--to:(\d+)", ln)
            if to and "--to-extra:" in ln:
                ln = re.sub(r"--to-extra:([\d.]+)s", lambda m: f"--to-extra:{max(0.0, round(float(m.group(1)) - 0.7 * int(to.group(1)), 3)):g}s", ln)
        out.append(ln)
    open(path, "w").write("\n".join(out))


def emit(name, steps, build, delays=None):
    """build(k) -> Fig for k in 0..steps. Writes the series and merges it. A part that moves is drawn at its
    own place in every step (give its box a key=); merge_steps.py marks it data-move and prints the CSS stub for
    the move, which goes into src/<name>/style.css. delays = {(label, step): "1.2s"} replaces the .7s start delay
    of that move's animation, the only number changed; selectors stay as printed. No stub, no style.css."""
    d = HERE
    os.makedirs(d, exist_ok=True)
    files = []
    for k in range(steps + 1):
        fig = build(k)
        for w in fig.warn:
            print(f"[{name} step {k}] WARN {w}", file=sys.stderr)
        p = f"{d}/{name}{chr(97 + k)}.svg"
        open(p, "w").write(fig.svg())
        files.append(p)
    # an element must not leave and come back: merge_steps cannot represent it
    sets = []
    for p in files:
        sets.append({re.sub(r"\s+", " ", l.strip()) for l in open(p).read().splitlines()})
    allk = set().union(*sets)
    for kk in allk:
        pres = [i for i, st_ in enumerate(sets) if kk in st_]
        if pres != list(range(pres[0], pres[-1] + 1)):
            print(f"[{name}] REAPPEARS steps {pres}: {kk[:90]}", file=sys.stderr)
    out = f"{ROOT}/deck/images/{name}.svg"
    r = subprocess.run([sys.executable, MERGE, out] + files, check=True, capture_output=True, text=True)
    sys.stderr.write(r.stderr)
    _delays_beyond_tiers(out)
    stub, cur = [], None
    for ln in r.stdout.splitlines():
        if not ln.startswith(("/* move", "section[", "@keyframes")):
            continue
        m = re.match(r'/\* move \d+: "(.*)" at step (\d+);', ln)
        if m:
            cur = (m.group(1), int(m.group(2)))
        if "animation: move-" in ln and cur in (delays or {}):
            ln = ln.replace(" .7s both;", f" {delays[cur]} both;")
        stub.append(ln)
    css_path = f"{d}/style.css"
    if stub:
        open(css_path, "w").write("\n".join(stub) + "\n")
    elif os.path.exists(css_path):
        os.remove(css_path)
    print("wrote", out, f"({len(stub) // 4} moves)")


def clip(c1, c2, hw, hh, pad=0):
    """Point where the ray from centre c1 to c2 leaves a box of half sizes (hw, hh)."""
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    t = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    L = math.hypot(dx, dy)
    return (c1[0] + dx * t + dx / L * pad, c1[1] + dy * t + dy / L * pad)
