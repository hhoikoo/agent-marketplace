import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig import *

RY = [150, 225, 300]
def draw(f, k):
    # tokens
    f.text(56, 104, "tokens", 15.56, italic=True, fill=MUTED)
    for y, w in zip(RY, ["The", "cat", "sat"]):
        f.rect(16, y - 26, 80, 52, fill=BG)
    for y, w in zip(RY, ["The", "cat", "sat"]):
        f.ctext(56, y, w)
    if k >= 1:
        for i, y in enumerate(RY):
            f.arrow([(96, y), (150, y)], MUTED)
        f.text(200, 104, "embedding", 15.56, italic=True, fill=MUTED)
        for i, y in enumerate(RY):
            f.rect(150, y - 26, 100, 52, fill=BG, stroke=SUBTLE)
            for c in range(4):
                f.rect(157 + c * 22, y - 10, 20, 20, fill=(SUBTLE if (c + i) % 3 == 0 else RULE), stroke=None, rx=6)
    if k >= 2:
        f.rect(300, 92, 328, 268, fill="none", stroke=SUBTLE, dash="6 4")
        for y in RY:
            f.arrow([(250, y), (316, y)], MUTED)
        f.rect(316, 124, 132, 204, fill=BG, stroke=INK)
        f.ctext(382, 214, "attention", bold=True)
        f.ctext(382, 240, "tokens mix", 13.33, italic=True, fill=MUTED)
        f.text(316, 114, "× N", 15.56, anchor="start", italic=True, fill=MUTED)
    if k >= 3:
        for y in RY:
            f.arrow([(448, y), (480, y)], MUTED)
        f.rect(480, 124, 132, 204, fill=BG)
        f.ctext(546, 214, "MLP", bold=True)
        f.ctext(546, 240, "per token", 13.33, italic=True, fill=MUTED)
    if k >= 4:
        f.arrow([(612, 300), (688, 300)], MUTED)
        f.rect(688, 274, 104, 52, fill=BG)
        f.ctext(740, 292, "unembed", 15.56, bold=True)
        f.ctext(740, 312, "softmax", 13.33, italic=True, fill=MUTED)
    if k >= 5:
        f.arrow([(792, 300), (834, 300)], MUTED)
        f.text(850, 244, "next token", 15.56, anchor="start", italic=True, fill=MUTED)
        for y, w, n in zip([270, 300, 330], ["on", "down", "up"], [96, 32, 16]):
            top = (w == "on")
            f.text(850, y + 5, w, 15.56, anchor="start", fill=MARK if top else INK, bold=top)
            f.rect(902, y - 8, n, 16, fill=(MARK if top else RULE), stroke=None, rx=6)

if __name__ == "__main__":
    build("transformer", draw, 5)
