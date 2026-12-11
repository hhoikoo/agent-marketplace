from figlib import *

NW, NH, Y = 96, 56, 170
XD, X1, XA, XB, XN = 130, 340, 550, 760, 980
BOT = 330
NULLW = 70
CAP_Y = 476
CAP_AT = {1: 1.3, 2: 3.2, 3: 2.5, 4: 3.5}   # seconds into the step


def node(g, x, y, label, key=None):
    g.box(x, y, NW, NH, label, BG, INK, 2, INK, 22.22, 400, mono=True, key=key)


def nullbox(g, x):
    g.box(x, Y, NULLW, NH, "null", BG, SUBTLE, 2, MUTED, 20, 400, mono=True, dash="6 4", key="null")


def ptr(g, x, label, key=None):
    g.box(x, 60, NW, 44, label, PANEL, INK, 2, INK, 20, 700, mono=True, key=key)


CAPS = {1: "both try to swing next",
        2: "A wins; B finds next changed",
        3: "tail moves, B retries on a",
        4: "B's retry succeeds: both linked"}


def build(k):
    g = Fig(1120, 520)
    # fixed parts
    node(g, XD, Y, "dummy")
    node(g, X1, Y, "n1")
    g.line(XD + NW, Y + NH / 2, X1, Y + NH / 2, INK, 2)
    ptr(g, XD, "head")
    # the parts that move are drawn where they are in this step; each has a key, so merge_steps.py follows it
    nullbox(g, {0: XA, 1: XA, 2: XB, 3: XB}.get(k, XN))
    tx = {0: X1, 1: X1, 2: X1, 3: XA}.get(k, XB)
    ptr(g, tx, "tail", key="tail")
    # the tail's line to its node draws once the pointer has landed (1.7 s into step 3, 3.9 s into step 4)
    with maybe_after(g, {3: 1.7, 4: 3.9}.get(k)):
        g.line(tx + NW / 2, 104, tx + NW / 2, Y, INK, 2)
    node(g, XA, Y if k >= 2 else BOT, "a", key="a")
    node(g, XB, Y if k >= 4 else BOT, "b", key="b")
    # links
    if k <= 1:
        g.line(X1 + NW, Y + NH / 2, XA, Y + NH / 2, INK, 2)               # n1 -> null
    if k >= 2:
        with g.after(2.2):
            g.line(X1 + NW, Y + NH / 2, XA, Y + NH / 2, ACC, 3)           # n1 -> a
    if 2 <= k <= 3:
        with g.after(2.2 if k == 2 else 2.2):
            g.line(XA + NW, Y + NH / 2, XB, Y + NH / 2, INK, 2)           # a -> null
    if k >= 4:
        with g.after(2.2):
            g.line(XA + NW, Y + NH / 2, XB, Y + NH / 2, ACC, 3)           # a -> b
            g.line(XB + NW, Y + NH / 2, XN, Y + NH / 2, INK, 2)           # b -> null
    # waiting threads
    if k <= 1:
        g.text(XA + NW / 2, BOT + NH + 24, "thread A", 20, 400, MUTED, italic=True)
    if k <= 3:
        g.text(XB + NW / 2, BOT + NH + 24, "thread B", 20, 400, MUTED, italic=True)
    if k == 1:
        with g.after(.3):
            g.line(XA + 20, BOT, XA + 20, Y + NH, ACC, 3)
            g.path([(XB + NW / 2, BOT), (XB + NW / 2, 290), (XA + 55, 290), (XA + 55, Y + NH)], ACC, 3)
        with g.after(.65):
            g.text(XA + NW / 2, 436, "CAS(next, null, a)", 17.78, 400, ACC, mono=True)
            g.text(XB + NW / 2, 436, "CAS(next, null, b)", 17.78, 400, ACC, mono=True)
    if k == 2:
        with g.after(2.9):
            g.text(XA + NW / 2, Y + NH + 34, "CAS ok", 20, 700, GOOD, mono=True)
            g.text(XB + NW / 2, 436, "CAS fails", 20, 700, BAD, mono=True)
    if k == 3:
        with g.after(1.8):
            g.line(XB + 35, BOT, XB + 35, Y + NH, ACC, 3)
        with g.after(2.15):
            g.text(XB + NW / 2, 436, "CAS(a.next, null, b)", 17.78, 400, ACC, mono=True)
    if k in CAPS:
        # the caption arrives after the move it describes has landed (a at 2.2 s in step 2, tail at 1.7 s in step 3, b at 2.2 s and the tail pointer at 3.9 s in step 4)
        with g.after(CAP_AT[k]):
            g.text(560, CAP_Y, CAPS[k], 20, 400, ACC, italic=True, cls="cap")
    return g


# when a move starts, in seconds into its step (the stub's default is .7): a rises after null has left its
# slot, b after the tail has moved on, and the tail pointer follows b's arrival
DELAYS = {("a", 2): "1.2s", ("b", 4): "1.2s", ("tail", 4): "calc(2 * var(--m-move) + var(--m-draw) + .2s)"}

if __name__ == "__main__":
    emit("cas", 4, build, DELAYS)
