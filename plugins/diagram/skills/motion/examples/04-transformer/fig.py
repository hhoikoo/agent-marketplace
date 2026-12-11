"""Tiny SVG emitter for stepped figures: one element per line, light palette."""
import math, os, subprocess, sys
INK, MUTED, SUBTLE, BG, BGM, RULE = "#141110", "#66615e", "#a19c98", "#ffffff", "#f5f4f2", "#e4e1de"
MARK, GOOD, GOODP, BRAND, BRANDINK, BRANDP, BAD, BADP, VEND, VENDP = (
    "#0b62b0", "#0b6b4f", "#e6f7f0", "#ff8001", "#a14a00", "#fff1e0", "#9e1f26", "#fcefef", "#4a55c8", "#eceefc")
# SLIDE_ENGINE and AGENT_MARKETPLACE: the two checkouts (set them in the shell; no default)
ENGINE = os.environ["SLIDE_ENGINE"]
MERGE = ENGINE + "/engine/motion-tools/merge_steps.py"
HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.abspath(HERE + "/../../deck/images")
FIG = G + "/figures"
TOK = ENGINE + "/themes/minimal/diagram-tokens.json"
LINT = os.environ["AGENT_MARKETPLACE"] + "/plugins/diagram/bin/diagram-lint"


class F:
    def __init__(self, W=1000, H=430):
        self.W, self.H, self.o = W, H, []
        self.cols = set()

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=2, rx=6, dash=None, id=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        i = f' id="{id}"' if id else ""
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.o.append(f'<rect{i} x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}{d}/>')

    def text(self, x, y, s, size=17.78, anchor="middle", bold=False, fill=INK, italic=False, id=None):
        w = ' font-weight="700"' if bold else ""
        it = ' font-style="italic"' if italic else ""
        i = f' id="{id}"' if id else ""
        self.o.append(f'<text{i} x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{w}{it}>{s}</text>')

    def ctext(self, cx, cy, s, size=17.78, **k):
        self.text(cx, round(cy + size * 0.35, 1), s, size, **k)

    def arrow(self, pts, color=INK, sw=2, id=None, rounded=6):
        self.cols.add(color)
        pts = list(pts)
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        L = math.hypot(bx - ax, by - ay); sh = 1.5 * sw
        pts[-1] = (round(bx - (bx - ax) / L * sh, 2), round(by - (by - ay) / L * sh, 2))
        if len(pts) == 2 or not rounded:
            d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        else:
            d = f"M{pts[0][0]},{pts[0][1]}"
            for j in range(1, len(pts) - 1):
                (px, py), (cx, cy), (nx, ny) = pts[j - 1], pts[j], pts[j + 1]
                l1 = math.hypot(cx - px, cy - py); l2 = math.hypot(nx - cx, ny - cy)
                a = (round(cx - (cx - px) / l1 * rounded, 2), round(cy - (cy - py) / l1 * rounded, 2))
                b = (round(cx + (nx - cx) / l2 * rounded, 2), round(cy + (ny - cy) / l2 * rounded, 2))
                d += f" L{a[0]},{a[1]} Q{cx},{cy} {b[0]},{b[1]}"
            d += f" L{pts[-1][0]},{pts[-1][1]}"
        i = f' id="{id}"' if id else ""
        self.o.append(f'<path{i} d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" marker-end="url(#ah_{color[1:]})"/>')

    def line(self, x1, y1, x2, y2, color=SUBTLE, sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}/>')

    def circle(self, cx, cy, r, fill="none", stroke=INK, sw=2):
        self.o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def svg(self):
        marks = "".join(
            f'<marker id="ah_{c[1:]}" viewBox="0 0 10 10" refX="7.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for c in sorted(self.cols))
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}" '
                f'font-family="Pretendard, \'Apple SD Gothic Neo\', sans-serif">\n<defs>\n{marks}\n</defs>\n'
                f'<rect x="0" y="0" width="{self.W}" height="{self.H}" fill="{BG}"/>')
        return head + "\n" + "\n".join(self.o) + "\n</svg>\n"


def build(name, draw, n, W=1000, H=430):
    """draw(f, k) emits the figure at step k (0..n)."""
    src = HERE
    files = []
    scratch = F(W, H); draw(scratch, n)
    for k in range(n + 1):
        f = F(W, H); f.cols = set(scratch.cols); draw(f, k)
        p = os.path.join(src, f"{name}{chr(97 + k)}.svg")
        open(p, "w").write(f.svg()); files.append(p)
    os.makedirs(FIG, exist_ok=True)
    out = os.path.join(FIG, f"{name}.svg")
    subprocess.run([sys.executable, MERGE, out] + files, check=True)
    env = dict(os.environ, PUPPETEER_PATH=ENGINE + "/node_modules/puppeteer")
    for fl in files:
        r = subprocess.run([LINT, "--tokens", TOK, fl], capture_output=True, text=True, env=env)
        print(os.path.basename(fl), "exit", r.returncode, (r.stdout + r.stderr)[-900:])
