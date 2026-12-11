from figlib import *

SEGS = [("L1 index", 300, "0x03"), ("L2 index", 544, "0x1A"), ("offset", 788, "0x2F4")]
ROWH, CELLW, ENTW = 44, 56, 120
TY = 150                         # top of both tables
L1X, L2X = 250, 560
FRAME = (870, 232, 200, 144)     # physical frame, its left border at the height of the 1A row
HOT1, HOT2 = 3, 3                # hot rows: L1 row 3, L2 row "1A"


def table(g, x, title, rows, hot_row, hot, hot_delay=None):
    """hot: draw hot_row highlighted; hot_delay: seconds into the step that the highlight arrives."""
    for i, (idx, ent) in enumerate(rows):
        yy = TY + i * ROWH
        on = hot_row == i and hot
        with (maybe_after(g, hot_delay) if on else maybe_after(g, None)):
            for (cx_, w, txt, mono_col) in ((x, CELLW, idx, INK), (x + CELLW, ENTW, ent, MUTED)):
                g.rect(cx_, yy, w, ROWH, ACCBG if on else BG, ACC if on else INK, 2, 4)
                g.text(cx_ + w / 2, yy + ROWH / 2, txt, 20, 700 if on else 400, ACC if on else mono_col, mono=True)
    g.text(x, TY + 4 * ROWH + 22, title, 20, 400, MUTED, "start", italic=True)


CAPS = {1: "CR3 and L1 pick a row",
        2: "the L2 index picks a row",
        3: "that row holds the physical frame",
        4: "frame + offset = physical address"}


def seg(g, i, on):
    name, x, val = SEGS[i]
    g.rect(x, 20, 240, 52, ACCBG if on else BG, ACC if on else INK, 2, 6)
    g.text(x + 120, 46, f"{name}  {val}", 20, 700 if on else 400, ACC if on else INK, mono=True)


def build(k):
    g = Fig(1120, 480)
    g.text(24, 46, "virtual address", 20, 400, MUTED, "start", italic=True)
    seg(g, 0, k >= 1)
    seg(g, 1, k >= 2)
    seg(g, 2, k >= 4)
    g.box(24, 92, 150, 52, "CR3", PANEL, INK, 2, INK, 22.22, 700, mono=True)
    # CR3 holds the address of the top table: the arrow ends on the table's top border
    g.path([(174, 118), (L1X + 88, 118), (L1X + 88, TY)], INK, 2)
    # the L1 row lights up after the index segment that picks it
    table(g, L1X, "L1 table", [("0", "ptr"), ("1", "none"), ("2", "ptr"), ("3", "ptr")], HOT1, k >= 1, .8)
    if k >= 2:
        # the ptr in the hot L1 row points at the top of the second table
        with g.after(.6):
            g.path([(L1X + CELLW + ENTW, TY + HOT1 * ROWH + ROWH / 2), (480, TY + HOT1 * ROWH + ROWH / 2), (480, 108), (L2X + 88, 108), (L2X + 88, TY)], ACC, 3)
        with g.after(1.5):
            table(g, L2X, "L2 table", [("0", "none"), ("1", "ptr"), ("…", "…"), ("1A", "frame")], HOT2, True)
    if k >= 3:
        fx, fy, fw, fh = FRAME
        with g.after(.7):
            g.line(L2X + CELLW + ENTW, TY + HOT2 * ROWH + ROWH / 2, fx, TY + HOT2 * ROWH + ROWH / 2, ACC, 3)
        with g.after(1.5):
            g.rect(fx, fy, fw, fh, BG, ACC, 2, 6)
            g.text(fx + fw / 2 + 24, fy + 26, "frame 0x5A", 20, 700, ACC, mono=True)
    if k >= 4:
        fx, fy, fw, fh = FRAME
        with g.after(.6):
            g.line(898, 72, 898, fy, ACC, 3)
        with g.after(1.4):
            g.rect(880, fy + 10, 36, 26, ACCBG, ACC, 2, 4)
            g.text(884, fy + 56, "offset", 17.78, 400, ACC, "start", italic=True)
            g.text(fx + fw / 2, fy + fh - 28, "= 0x5A2F4", 20, 700, ACC, mono=True)
    if k in CAPS:
        g.text(560, 452, CAPS[k], 20, 400, ACC, italic=True, cls="cap")
    return g

if __name__ == "__main__":
    emit("vm", 4, build)
