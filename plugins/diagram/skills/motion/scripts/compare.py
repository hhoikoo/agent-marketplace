"""Compare a Manim frame with the Chrome render of the same figure.

    compare.py <chrome.png> <frame.png> <side-by-side.png>

Writes Chrome | Manim | difference (x4) and prints the mean absolute
difference and the share of pixels off by more than 32 of 255. A figure that
matches the page well stays under 1 percent off; text drawn in the wrong
font, weight or position shows up as outlines in the difference panel.
"""
import sys

from PIL import Image, ImageChops, ImageDraw


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    ref, test, out = sys.argv[1:4]
    a = Image.open(ref).convert("RGB")
    b = Image.open(test)
    if b.mode in ("RGBA", "LA"):
        # a transparent poster sits on the page: composite it on the page colour
        page = Image.new("RGBA", b.size, a.getpixel((0, 0)))
        b = Image.alpha_composite(page, b.convert("RGBA"))
    b = b.convert("RGB")
    if b.size != a.size:
        b = b.resize(a.size, Image.LANCZOS)
    d = ImageChops.difference(a, b).convert("L")
    hist = d.histogram()
    n = sum(hist)
    mean = sum(i * h for i, h in enumerate(hist)) / n
    over = sum(hist[32:]) / n
    d = d.point(lambda v: min(255, v * 4))
    W, H = a.size
    canvas = Image.new("RGB", (W * 3 + 40, H + 40), "#808080")
    draw = ImageDraw.Draw(canvas)
    for i, (im, label) in enumerate([(a, "Chrome"), (b, "Manim"), (d.convert("RGB"), "difference x4")]):
        canvas.paste(im, (i * (W + 20), 40))
        draw.text((i * (W + 20) + 8, 12), label, fill="white")
    canvas.save(out)
    print(f"mean abs diff {mean:.2f}/255, pixels off by >32: {over * 100:.2f}%  ({out})")


if __name__ == "__main__":
    main()
