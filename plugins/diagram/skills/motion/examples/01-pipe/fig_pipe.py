from figlib import *

X0, CW, CHH = 280, 80, 52
Y0, PITCH = 64, 80
INSTR = ["lw  r1, 0(r2)", "add r3, r1, r4", "sub r5, r3, r6", "or  r7, r8, r9"]
ST = ["IF", "ID", "EX", "MEM", "WB"]
# without the stall instruction r starts IF at cycle r + 1
PRE_FIRST = {0: 1, 1: 2, 2: 3, 3: 4}
# with it: add waits in ID at cycle 4, sub waits in IF at cycle 4, and or is fetched at cycle 5 because IF is busy
FIRST = {0: 1, 1: 2, 2: 3, 3: 5}
REPEAT = {1: 1, 2: 0}   # row -> index of the stage it repeats (add repeats ID, sub repeats IF)


CAP_AT = {3: 0.7, 4: 2.3}   # seconds into the step


def cx(c):
    return X0 + (c - 1) * CW


def cell(g, c, row, label, dashed=False, key=None):
    x, y = cx(c), Y0 + row * PITCH
    if dashed:
        g.box(x, y, CW - 4, CHH, label, BG, ACC, 2, ACC, 17.78, 700, mono=True, dash="6 4")
    else:
        g.box(x, y, CW - 4, CHH, label, BG, INK, 2, INK, 17.78, 400, mono=True, key=key)


def final_cells(row):
    """(cycle, stage index, stage, is_stall_box) of one instruction in the finished pipeline."""
    c, out = FIRST[row], []
    for i, s in enumerate(ST):
        out.append((c, i, s, False)); c += 1
        if REPEAT.get(row) == i:
            out.append((c, i, s, True)); c += 1
    return out


def shift(row, i):
    """Cycles a cell moves to the right when the stall goes in."""
    return FIRST[row] + i + (1 if REPEAT.get(row, 9) < i else 0) - (PRE_FIRST[row] + i)


def build(k):
    g = Fig(1120, 440)
    for c in range(1, 10):
        g.text(cx(c) + (CW - 4) / 2, 28, str(c), 20, 400, MUTED, mono=True)
    g.text(X0 - 24, 28, "cycle", 20, 400, MUTED, "end", italic=True)
    for r, s in enumerate(INSTR):
        g.text(X0 - 24, Y0 + r * PITCH + CHH / 2, s, 20, 400, INK, "end", mono=True)
    # Every cell is drawn where it is in this step. The cells that the stall pushes sit one cycle to the left
    # before step 4 and have a key, so merge_steps.py sees each one travel on step 4 and prints the move stub.
    for r in range(4):
        if k < (1 if r == 0 else 2):
            continue
        for (c, i, s, stall) in final_cells(r):
            if stall:
                continue
            if shift(r, i):
                cell(g, c if k >= 4 else c - shift(r, i), r, s, key=f"p{r}{s}")
            else:
                cell(g, c, r, s)
    if k == 3:
        # the hazard: lw loads r1 in MEM at cycle 4, add needs it in EX at cycle 4
        g.line(cx(4) + (CW - 4) / 2, Y0 + CHH, cx(4) + (CW - 4) / 2, Y0 + PITCH, ACC, 3)
    if k >= 4:
        with g.after(1.75):
            for r in (1, 2):
                for (c, i, s, stall) in final_cells(r):
                    if stall:
                        cell(g, c, r, s, dashed=True)
    caps = {1: "five stages, one per cycle", 2: "each starts one cycle later",
            3: "add needs r1 too early",
            4: "add stalls; sub and or follow"}
    if k in caps:
        # a caption names what the step shows, so it arrives after that has landed:
        # step 3 after the hazard line has drawn, step 4 after the cells have slid and the stall boxes have faded in
        with maybe_after(g, CAP_AT.get(k)):
            g.text(560, 412, caps[k], 20, 400, ACC if k >= 3 else MUTED, italic=True, cls="cap")
    return g


if __name__ == "__main__":
    emit("pipe", 4, build)
