from figlib import *

# A request sent twice: the client's timer expires with no reply, so it sends the same request again.
CX, SX, BW, BY, BH = 100, 840, 180, 120, 200        # client and server boxes
REQ_Y, REP_Y = 190, 290                               # request lane, reply lane
CAP_AT = {1: 1.6, 2: 0.5, 3: 1.6, 4: 1.6}             # seconds into the step: after the arrow has drawn and its label has arrived
CAPS = {1: "client sends a request", 2: "no reply before the timeout",
        3: "client sends the same request again", 4: "server replies once"}


def build(k):
    g = Fig(1120, 440)
    g.box(CX, BY, BW, BH, "client", PANEL, INK, 2, INK, 22.22, 700)
    g.box(SX, BY, BW, BH, "server", PANEL, INK, 2, INK, 22.22, 700)
    if k >= 1:
        # from step 3 the same arrow carries data-replay="2": it draws again over the old copy, which dims and then leaves
        with g.tag(replay=2 if k >= 3 else 1):
            g.line(CX + BW, REQ_Y, SX, REQ_Y, ACC, 3)
        g.text((CX + BW + SX) / 2, REQ_Y - 26, "request, id 7", 20, 400, ACC, mono=True)
    if k >= 3:
        g.text((CX + BW + SX) / 2, REQ_Y + 28, "sent again", 20, 400, ACC, italic=True)
    if k >= 4:
        g.line(SX, REP_Y, CX + BW, REP_Y, INK, 3)
        g.text((CX + BW + SX) / 2, REP_Y - 26, "reply, id 7", 20, 400, INK, mono=True)
    if k in CAPS:
        with g.after(CAP_AT[k]):
            g.text(560, 400, CAPS[k], 20, 400, ACC if k == 3 else MUTED, italic=True, cls="cap")
    return g


if __name__ == "__main__":
    emit("replay", 4, build)
