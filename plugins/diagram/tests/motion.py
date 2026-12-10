"""Unit checks for the motion skill's theme reader and SVG preparation.

Needs only the Python standard library: figures are prepared in pango mode
with a theme that has no font files, so nothing is shaped or rendered.

    python3 plugins/diagram/tests/motion.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "motion" / "scripts"))
import frames  # noqa: E402
import geometry  # noqa: E402
import svgprep  # noqa: E402
from theme import Theme  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f": {detail}"))
    if not cond:
        FAILS.append(name)


def theme(css):
    d = Path(tempfile.mkdtemp())
    (d / "t.css").write_text(css, encoding="utf-8")
    return Theme.load([d / "t.css"])


# ---------------------------------------------------------------- theme
t = theme("""
:root { --a: #112233; --b: var(--missing, var(--a)); --c: var(--none, rgb(1, 2, 3)); }
@media print { :root { --color-fg: #000000; } }
:root { --color-fg: #eeeeee; }
@media (prefers-color-scheme: light) { :root { --color-fg: #111111; } }
@supports (color: red) { :root { --a: #999999; } }
@layer base { :root { --d: var(--a); } }
@keyframes k { from { opacity: 0; } to { opacity: 1; } }
section svg [fill="#141110" i] { fill: var(--color-fg); }
""")
check("@media does not override root tokens", t.vars.get("--color-fg") == "#eeeeee", t.vars)
check("@supports is skipped", t.vars.get("--a") == "#112233", t.vars)
check("nested var() fallback resolves", t.vars.get("--b") == "#112233", t.vars)
check("fallback with parentheses resolves", t.vars.get("--c") == "rgb(1, 2, 3)", t.vars)
check("@layer rules apply", t.vars.get("--d") == "#112233", t.vars)
check("colour map still read", t.fig("#141110") == "#eeeeee", t.figure_map)

# ---------------------------------------------------------------- paths
check("bent connector keeps its corner",
      svgprep._shorten("M200,70 L300,70 300,150", 6, False) == "M200,70 L300 70 L300.000,144.000",
      svgprep._shorten("M200,70 L300,70 300,150", 6, False))
pts = svgprep.abs_points(svgprep._shorten("M200,70 l100,0 0,80", 6, False))
check("relative bent connector keeps its corner", pts == [(200, 70), (300, 70), (300, 144)], pts)
check("straight end shortens", svgprep._shorten("M0,0 L100,0", 10, False) == "M0,0 L90.000,0.000")
check("straight start shortens", svgprep._shorten("M0,0 L100,0", 10, True) == "M10.000,0.000 L100,0")
pts = svgprep.abs_points(svgprep._shorten("M0,0 l100,0", 10, True))
check("relative first segment keeps its far end", pts == [(10, 0), (100, 0)], pts)
pts = svgprep.abs_points(svgprep._shorten("M0,0 l100,0 0,80", 10, True))
check("relative bent start keeps later corners", pts == [(10, 0), (100, 0), (100, 80)], pts)
pts = svgprep.abs_points(svgprep._shorten("M0,0 v100", 10, True))
check("relative vertical start keeps its far end", pts == [(0, 10), (0, 100)], pts)
check("curve end keeps its shape", svgprep._shorten("M0,0 C50,0 100,50 100,100", 5, False)
      == "M0,0 C50,0 100,50 100,100")
tip, v = svgprep._end_direction("M0,0 C0,50 100,50 100,100", True)
check("cubic start follows the first control point", tip == (0, 0) and v[0] == 0 and v[1] < 0, (tip, v))
tip, v = svgprep._end_direction("M0,0 C0,50 100,50 100,100", False)
check("cubic end follows the second control point", tip == (100, 100) and v[0] == 0 and v[1] > 0, (tip, v))

# ---------------------------------------------------------------- figure
fig_theme = theme("""
:root { --color-fg: #eeeeee; --color-bg: #000000; --color-mark: #4499ff; }
section svg [fill="#141110" i] { fill: var(--color-fg); }
section svg [stroke="#141110" i] { stroke: var(--color-fg); }
section svg [fill="#0b62b0" i] { fill: var(--color-mark); }
""")
svg = Path(tempfile.mkdtemp()) / "group.svg"
svg.write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 200">
<defs><marker id="ah" viewBox="0 0 10 10" refX="7.5" refY="5" markerWidth="6" markerHeight="6"
 orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#141110"/></marker></defs>
<g id="box" fill="#0b62b0" stroke="#141110" stroke-width="2"><rect x="20" y="40" width="160" height="60"/></g>
<g fill="none" stroke="#141110" stroke-width="2"><path id="poly" d="M200,70 L300,70 300,150" marker-end="url(#ah)"/></g>
<text x="100" y="140" font-size="18" text-anchor="middle" fill="#141110">Group
  <tspan x="100" dy="22">two lines</tspan></text>
</svg>""", encoding="utf-8")
tree, side, texts, vb = svgprep.prepare(str(svg), fig_theme, text_mode="pango")
root = tree.getroot()
N = "{http://www.w3.org/2000/svg}"
rect = [r for r in root.iter(N + "rect") if r.get("id") != "motion-canvas"][0]
check("group fill reaches the rect, mapped", rect.get("fill") == "#4499ff", rect.attrib)
check("group stroke reaches the rect, mapped", rect.get("stroke") == "#eeeeee", rect.attrib)
check("group stroke-width reaches the rect", rect.get("stroke-width") == "2", rect.attrib)
box = next(g for g in root.iter(N + "g") if g.get("id") == "box")
check("group keeps no paint of its own", not any(box.get(a) for a in ("fill", "stroke", "stroke-width")), box.attrib)
path = next(p for p in root.iter(N + "path") if p.get("d", "").startswith("M200"))
check("connector keeps its corner after the head", "300 70" in path.get("d"), path.get("d"))
head = next(root.iter(N + "polygon"))
ys = sorted(float(p.split(",")[1]) for p in head.get("points").split())
check("head sized by inherited stroke-width", abs((ys[-1] - ys[0]) - 12) < 0.01, head.get("points"))
tip_pt = [float(v) for v in head.get("points").split()[0].split(",")]
check("head tip lies 1.5 stroke widths past the path end", abs(tip_pt[0] - 300) < 0.01 and abs(tip_pt[1] - 153) < 0.01, head.get("points"))
check("head colour mapped", head.get("fill") == "#eeeeee", head.attrib)
lines = texts[0]["lines"]
check("tspan with x and dy is its own line", [(ln["text"].strip(), ln["x"], ln["y"]) for ln in lines]
      == [("Group", 100.0, 140.0), ("two lines", 100.0, 162.0)], lines)

# ---------------------------------------------------------------- frames
clear = bytes([0, 0, 0, 0]) * 100
check("a transparent frame draws nothing", frames.drawn_share(clear, 10, 10) == 0.0)
half = bytes([255, 255, 255, 255]) * 50 + bytes([0, 0, 0, 0]) * 50
check("half-opaque frame draws half", frames.drawn_share(half, 10, 10) == 0.5)
flat = bytes([20, 20, 20, 255]) * 100
check("a flat opaque frame draws nothing", frames.drawn_share(flat, 10, 10) == 0.0)
dots = bytes([20, 20, 20, 255]) * 99 + bytes([250, 250, 250, 255])
check("one bright pixel in a flat frame is under the empty bound", frames.drawn_share(dots, 10, 10) < 0.02)

# ---------------------------------------------------------------- geometry
box = (0, 0, 10, 10)
check("a segment inside is kept", geometry.clip_segment((1, 1), (9, 9), box) == ((1, 1), (9, 9)))
check("a segment across is cut at the edges", geometry.clip_segment((-5, 5), (15, 5), box) == ((0, 5), (10, 5)))
check("a segment outside is dropped", geometry.clip_segment((-5, -5), (-1, 20), box) is None)
check("a segment along the edge outside is dropped", geometry.clip_segment((11, 0), (11, 10), box) is None)

print("motion tests:", "ok" if not FAILS else f"{len(FAILS)} failed")
sys.exit(1 if FAILS else 0)
