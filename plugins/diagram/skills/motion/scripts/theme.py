"""Theme tokens read from a page's CSS, with no Manim dependency.

A theme is one or more CSS files in cascade order (a base theme first, then
the files that override it). From them this module reads:

- custom properties in :root blocks, with var() references resolved
- @font-face rules (family, file, weight or weight range, style)
- the figure colour map: rules such as
      section svg [fill="#141110" i] { fill: var(--color-fg); }
  that recolour an inline SVG drawn in a light palette
- the letter-spacing of the element that hosts figures (the scope, by
  default `section`), because it reaches inline SVG text in the page
- the text colour inside figures (`<scope> svg { color: ... }`), for
  currentColor

Nothing here names a particular theme. Token names are given by the caller.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

NAMED = {"white": "#ffffff", "black": "#000000", "none": "none"}


def norm_color(value: str | None) -> str | None:
    if value is None:
        return None
    c = value.strip().lower()
    c = NAMED.get(c, c)
    if re.fullmatch(r"#[0-9a-f]{3}", c):
        c = "#" + "".join(ch * 2 for ch in c[1:])
    return c


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


# Block at-rules whose rules always apply. Conditional ones (@media,
# @supports, @container) and @keyframes are skipped: the page's base state is
# what a still or a video matches, and a print or colour-scheme override
# must not leak into the root tokens.
_TRANSPARENT_AT = ("@layer", "@scope")


def _rules(css: str):
    """Yield (selector, body) for every top-level rule, and for the rules
    inside @layer. Rules inside @media and other conditional blocks are
    skipped."""
    i, n, start = 0, len(css), 0
    while i < n:
        if css[i] != "{":
            if css[i] == "}":  # stray close brace: resync after it
                start = i + 1
            i += 1
            continue
        depth, j = 1, i + 1
        while j < n and depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        # drop statements such as @import "x"; that sit before the selector
        prelude = css[start:i].split(";")[-1].strip()
        body = css[i + 1:j - 1]
        if prelude.startswith("@") and "{" in body:
            if prelude.split()[0].lower() in _TRANSPARENT_AT:
                yield from _rules(body)
        else:
            yield prelude, body
        i = start = j


def _decls(body: str) -> dict[str, str]:
    out = {}
    for m in re.finditer(r"([\w-]+)\s*:\s*([^;]+)(?:;|$)", body):
        out[m.group(1).strip()] = m.group(2).strip()
    return out


@dataclass
class Face:
    family: str
    src: Path
    weight: tuple[int, int]  # a range; a static face has lo == hi
    italic: bool = False

    @property
    def variable(self) -> bool:
        return self.weight[0] != self.weight[1]


@dataclass
class Theme:
    css_paths: list[Path]
    scope: str = "section"
    vars: dict[str, str] = field(default_factory=dict)
    faces: list[Face] = field(default_factory=list)
    figure_map: dict[str, dict[str, str]] = field(default_factory=dict)
    letter_spacing_em: float = 0.0
    svg_color: str | None = None

    @classmethod
    def load(cls, css_paths, scope: str = "section") -> "Theme":
        paths = [Path(p).expanduser().resolve() for p in css_paths]
        if not paths:
            raise ValueError("no theme CSS given; pass at least one --css file")
        theme = cls(paths, scope)
        raw_map: dict[str, dict[str, str]] = {}
        color = None
        for path in paths:
            css = strip_comments(path.read_text(encoding="utf-8"))
            for sel, body in _rules(css):
                decls = _decls(body)
                if sel.startswith("@font-face"):
                    theme._add_face(path.parent, decls)
                    continue
                selectors = [s.strip() for s in sel.split(",")]
                if ":root" in selectors:
                    theme.vars.update({k: v for k, v in decls.items() if k.startswith("--")})
                if scope in selectors and "letter-spacing" in decls:
                    m = re.fullmatch(r"(-?[\d.]+)em", decls["letter-spacing"])
                    theme.letter_spacing_em = float(m.group(1)) if m else 0.0
                if f"{scope} svg" in selectors and "color" in decls:
                    color = decls["color"]
                for s in selectors:
                    for attr, val in re.findall(r"svg\s*\[(fill|stroke)=[\"']([^\"']+)[\"']", s):
                        if attr in decls:
                            raw_map.setdefault(norm_color(val), {})[attr] = decls[attr]
        theme.vars = {k: theme.resolve(v) for k, v in theme.vars.items()}
        theme.figure_map = {k: {a: theme.resolve(v) for a, v in d.items()} for k, d in raw_map.items()}
        theme.svg_color = theme.resolve(color) if color else None
        return theme

    def _add_face(self, base: Path, decls: dict[str, str]) -> None:
        family = decls.get("font-family", "").strip().strip("\"'")
        src = None
        for url in re.findall(r"url\(\s*[\"']?([^\"')]+)[\"']?\s*\)", decls.get("src", "")):
            candidate = (base / url).resolve() if not url.startswith("/") else Path(url)
            if candidate.exists():
                src = candidate
                break
        if not family or src is None:
            return
        nums = [int(float(n)) for n in re.findall(r"\d+(?:\.\d+)?", decls.get("font-weight", "400"))]
        if not nums:
            nums = [700] if "bold" in decls.get("font-weight", "") else [400]
        italic = decls.get("font-style", "normal").strip() in ("italic", "oblique")
        self.faces.append(Face(family, src, (min(nums), max(nums)), italic))

    def resolve(self, value: str, depth: int = 0) -> str:
        """Resolve var(--x[, fallback]) references against :root. Fallbacks
        may hold parentheses and further var() calls."""
        if depth > 20:
            raise ValueError(f"var() loop resolving {value!r}")
        out, i = [], 0
        for m in re.finditer(r"var\(", value):
            if m.start() < i:
                continue  # inside a var() already replaced
            j, level, comma = m.end(), 1, None
            while j < len(value) and level:
                ch = value[j]
                if ch == "(":
                    level += 1
                elif ch == ")":
                    level -= 1
                elif ch == "," and level == 1 and comma is None:
                    comma = j
                j += 1
            if level:
                raise ValueError(f"unbalanced var() in {value!r}")
            inner_end = j - 1
            name = value[m.end():comma if comma is not None else inner_end].strip()
            if name in self.vars:
                rep = self.resolve(self.vars[name], depth + 1)
            elif comma is not None:
                rep = self.resolve(value[comma + 1:inner_end].strip(), depth + 1)
            else:
                raise KeyError(f"CSS variable {name} is not defined in the theme")
            out.append(value[i:m.start()])
            out.append(rep)
            i = j
        out.append(value[i:])
        return "".join(out).strip()

    # colours ---------------------------------------------------------
    def var(self, name: str) -> str:
        """A token by name: '--color-fg', 'color-fg' or 'fg' (tried as --color-fg)."""
        for key in (name, f"--{name}", f"--color-{name}"):
            if key in self.vars:
                return self.vars[key]
        raise KeyError(f"theme has no token {name!r}")

    def has(self, name: str) -> bool:
        try:
            self.var(name)
            return True
        except KeyError:
            return False

    def fig(self, color: str | None, attr: str = "fill") -> str | None:
        """Map a figure colour the way the theme CSS maps inline SVG.
        Unmapped colours pass through; currentColor becomes the figure text colour."""
        c = norm_color(color)
        if c in (None, "none") or c.startswith("url("):
            return c
        if c == "currentcolor":
            return self.svg_color or (self.var("fg") if self.has("fg") else "#000000")
        return self.figure_map.get(c, {}).get(attr, c)

    # fonts -----------------------------------------------------------
    def face_for(self, family_list: str | None, weight: int = 400, italic: bool = False) -> Face:
        """The @font-face that the page would use for this font-family list.
        Falls back to the first face of the theme when no family matches."""
        if not self.faces:
            raise LookupError("the theme CSS declares no @font-face with a local file; "
                              "outline text needs the font files the page loads")
        names = [n.strip().strip("\"'") for n in (family_list or "").split(",") if n.strip()]
        for name in names:
            cands = [f for f in self.faces if f.family.lower() == name.lower()]
            if not cands:
                continue
            same_style = [f for f in cands if f.italic == italic] or cands

            def dist(f):
                lo, hi = f.weight
                return 0 if lo <= weight <= hi else min(abs(weight - lo), abs(weight - hi))

            return min(same_style, key=dist)
        return self.faces[0]
