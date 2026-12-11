"""Paged KV cache, ported from an earlier figure. Tokens -> block table -> scattered pages -> one page -> one cell."""
from svgkit import *

f = Fig()
LATE = ' data-d="0.7"'   # the page text repaints with its box, one link draw (.7 s) after the step starts

# step 0: the request, cut into blocks of 16 tokens
for i, x in enumerate((16, 136)):
    f.add(box(x, 48, 112, 56, fill=PANEL))
    f.add(text(x + 56, 83, "16 tokens"))
f.add(text(284, 86, "…", LG, fill=MUTED))
f.add(text(16, 36, "request tokens", SM, fill=MUTED, anchor="start", italic=True))

# step 1: the block table, one entry per block
for x in (16, 136):
    f.add(box(x, 176, 112, 56, fill=PANEL), at=1)
f.add(text(284, 214, "…", LG, fill=MUTED), at=1)
f.add(text(212, 164, "block table", SM, fill=MUTED, anchor="start", italic=True), at=1)
f.add(arrow([(72,104),(72,176)]), at=1)
f.add(arrow([(192,104),(192,176)]), at=1)

# step 2: GPU memory, pages scattered
f.add(zone(376, 24, 272, 420), at=2)
f.add(text(392, 52, "GPU memory", SM, fill=MUTED, anchor="start", italic=True), at=2)
pages = {"c1": [76, 172, 268, 364], "c2": [124, 220, 316]}
USED = {("c1", 364): 1, ("c2", 220): 2}
for col, x in (("c1", 392), ("c2", 520)):
    for y in pages[col]:
        if (col, y) in USED:   # grey until the line arrives, then the same box and text in blue
            f.add(box(x, y, 112, 56, fill=BG, stroke=RULE), at=2, until=3)
            f.add(text(x + 56, y + 35, "page", fill=SUBTLE, extra=LATE), at=2, until=3)
            f.add(box(x, y, 112, 56, fill=PANEL, stroke=MARK), at=3)
            f.add(text(x + 56, y + 35, "page", fill=MARK, extra=LATE), at=3)
        else:
            f.add(box(x, y, 112, 56, fill=BG, stroke=RULE), at=2)
            f.add(text(x + 56, y + 35, "page", fill=SUBTLE), at=2)

# step 3: block table entries point at pages that are not next to each other; the two pages turn blue once the line arrives
f.add(arrow([(72,232),(72,392),(392,392)], color=MARK), at=3)
f.add(arrow([(192,232),(192,248),(520,248)], color=MARK), at=3)

# step 4: one page, head-major
f.add(arrow([(632,248),(700,248)], color=MARK, dash="6 4"), at=4)
f.add(zone(700, 24, 408, 364), at=4)
f.add(text(716, 52, "head-major page", SM, fill=MUTED, anchor="start", italic=True), at=4)
f.add(text(792, 92, "token", SM, fill=MUTED, anchor="end", italic=True), at=4)
cols = [(832, "0"), (888, "1"), (1000, "15")]
rows = [(100, "head 0"), (136, "head 1"), (220, "head 7")]
for y, lab in rows:
    for x, _ in cols:
        f.add(box(x, y, 56, 36, fill=PANEL, rx=0, sw=2), at=4)
for y, lab in rows:
    f.add(text(816, y + 25, lab, SM, anchor="end"), at=4)
for x, lab in cols:
    f.add(text(x + 28, 92, lab, SM, fill=MUTED), at=4)
f.add(text(972, 124, "…", LG, fill=MUTED), at=4)
f.add(text(972, 160, "…", LG, fill=MUTED), at=4)
f.add(text(972, 244, "…", LG, fill=MUTED), at=4)
f.add(text(860, 196, "⋮", LG, fill=MUTED), at=4)
f.add(text(916, 196, "⋮", LG, fill=MUTED), at=4)
f.add(text(1028, 196, "⋮", LG, fill=MUTED), at=4)
# the brace spans one head row: N tokens x 256 B (K and V, 128 B each) = 4 KiB at N = 16; the whole page is 8 heads, 32 KiB
f.add(arrow([(832,264),(832,270),(1056,270),(1056,264)], color=MUTED, head=False, extra=' data-d="1.2"'), at=4)
# the label is the source's three lines; the terms it uses are in the slide caption (slide.md)
f.add(text(944, 296, "N x 256 B", SM, fill=MUTED, italic=True, extra=' data-d="1.2"'), at=4)
f.add(text(944, 320, "= 4 KiB", SM, fill=MUTED, italic=True, extra=' data-d="1.2"'), at=4)
f.add(text(944, 344, "at N = 16", SM, fill=MUTED, italic=True, extra=' data-d="1.2"'), at=4)

# step 5: one cell is a key and a value
f.add(arrow([(1056,238),(1082,238),(1082,412)], color=MARK), at=5)
f.add(text(892, 448, "one cell", SM, fill=MUTED, anchor="end", italic=True), at=5)
f.add(box(904, 412, 96, 56, fill=PANEL, stroke=MARK), at=5)
f.add(text(952, 446, "K, 128 B", SM), at=5)
f.add(box(1008, 412, 96, 56, fill=PANEL, stroke=MARK), at=5)
f.add(text(1056, 446, "V, 128 B", SM), at=5)

if __name__ == "__main__":
    import sys
    print(f.write_series(sys.argv[1], "pagedkv"))
