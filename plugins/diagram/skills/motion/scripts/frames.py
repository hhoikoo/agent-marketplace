"""Frames out of a rendered video, for posters and for checking motion.

    frames.py last  <video> <out.png>                     the final frame (the poster;
                                                           keeps the alpha of a transparent WebM);
                                                           exits 3 when almost nothing is drawn in it
    frames.py sheet <video> <out.png> [--every N] [--crop x,y,w,h] [--cols C] [--bg #hex]
                                                           a contact sheet of every Nth frame
    frames.py dump  <video> <dir> [--crop x,y,w,h] [--bg #hex]   every frame as a PNG; --bg flattens
                                                           transparent frames onto that colour

Check a text or shape animation on the sheet or the dump, not on the last
frame alone: defects such as crossing glyph strokes show only mid-motion.
--crop is in video pixels.
"""
import argparse
from pathlib import Path

EMPTY_BELOW = 0.005  # share of drawn pixels under which a poster counts as empty


def drawn_share(rgba, width, height):
    """Share of pixels drawn in raw RGBA bytes: alpha above 16, or, for a frame
    with no transparency at all, a colour other than the first pixel's."""
    n = width * height
    if n == 0:
        return 0.0
    alphas = rgba[3::4]
    if min(alphas) < 255:
        return sum(1 for a in alphas if a > 16) / n
    first = rgba[0:3]
    return sum(1 for i in range(0, 4 * n, 4) if rgba[i:i + 3] != first) / n


def frames(path):
    """Decoded frames as PIL images; a VP9 WebM with alpha keeps its alpha
    (FFmpeg's own VP9 decoder drops it, libvpx keeps it)."""
    import av
    from PIL import Image
    with av.open(str(path)) as box:
        stream = box.streams.video[0]
        alpha = stream.codec_context.name == "vp9" and stream.metadata.get("alpha_mode") == "1"
        if not alpha:
            for frame in box.decode(stream):
                yield frame.to_image()
            return
        ctx = av.CodecContext.create("libvpx-vp9", "r")
        for packet in box.demux(stream):
            try:
                decoded = ctx.decode(packet)
            except av.error.EOFError:
                break
            for frame in decoded:
                yield Image.fromarray(frame.to_ndarray(format="rgba"), "RGBA")


def crop(img, spec):
    if not spec:
        return img
    x, y, w, h = (int(v) for v in spec.split(","))
    return img.crop((x, y, x + w, y + h))


def flatten(img, bg):
    from PIL import Image
    base = Image.new("RGBA", img.size, bg)
    base.alpha_composite(img.convert("RGBA"))
    return base.convert("RGB")


def main():
    from PIL import Image, ImageDraw
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("last", "sheet", "dump"))
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("--every", type=int, default=3)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--crop")
    ap.add_argument("--bg", help="colour behind transparent frames (sheet default #808080); use the page background")
    a = ap.parse_args()
    if a.mode == "last":
        last = None
        for last in frames(a.video):
            pass
        if last is None:
            raise SystemExit(f"{a.video} has no frames")
        img = crop(last, a.crop)
        img.save(a.out)
        print(a.out)
        rgba = img.convert("RGBA")
        share = drawn_share(rgba.tobytes(), *rgba.size)
        if share < EMPTY_BELOW:
            print(f"warning: the last frame is empty ({share:.2%} of pixels drawn); it is the poster and the print still", file=__import__("sys").stderr)
            raise SystemExit(3)
        return
    if a.mode == "dump":
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        n = 0
        for n, img in enumerate(frames(a.video), 1):
            img = crop(img, a.crop)
            (flatten(img, a.bg) if a.bg else img).save(out / f"f{n:04d}.png")
        print(f"{n} frames in {out}")
        return
    picked = [(i, crop(img, a.crop)) for i, img in enumerate(frames(a.video)) if i % a.every == 0]
    if not picked:
        raise SystemExit(f"{a.video} has no frames")
    w, h = picked[0][1].size
    scale = min(1.0, 2400 / (w * a.cols))
    tw, th = int(w * scale), int(h * scale)
    rows = (len(picked) + a.cols - 1) // a.cols
    bg = a.bg or "#808080"
    sheet = Image.new("RGB", (a.cols * tw, rows * (th + 18)), bg)
    draw = ImageDraw.Draw(sheet)
    for n, (i, img) in enumerate(picked):
        x, y = (n % a.cols) * tw, (n // a.cols) * (th + 18)
        tile = img.convert("RGBA").resize((tw, th))
        sheet.paste(tile, (x, y + 18), tile)
        draw.text((x + 4, y + 3), f"frame {i}", fill="white")
    sheet.save(a.out)
    print(f"{a.out}: {len(picked)} frames, every {a.every}")


if __name__ == "__main__":
    main()
