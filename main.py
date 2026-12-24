#!/usr/bin/env python3
"""Original stdlib-only illustration: wordless cat crime scene.

Scene plan: a dark room lit by one interrogation-style spotlight cone. A
grey cat sits dead centre, chest out, eyes closed in smug pride, one paw
resting possessively on the overturned flowerpot beside it. Soil, leaves
and broken terracotta shards spill across the floor, ringed by blank
orange evidence cones, a chalk outline of a fish, a trail of muddy paw
prints and a dropped magnifying glass. Absolutely no lettering anywhere:
the gag is carried purely by staging and expression.

Revision note: the first render was too dark at the edges and the pot
read as a brown lump, so the spotlight pool was widened and warmed, the
pot gained a clear rim ellipse and a snapped plant stem, the evidence
cones were enlarged, and the chalk fish outline was moved into the light
where it reads instantly.
"""
import math, os, struct, zlib

S = 2
W = H = 1024
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)
_TABLES = {}

def C(h):
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

INK = C("1d2430"); WHITE = C("ffffff"); CREAM = C("fff6e8")

def blend(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))

def span(x0, x1, y, col, alpha=1.0):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    o = (y * SW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 1.0:
        buf[o:o + n * 3] = bytes(col) * n
    else:
        seg = bytes(buf[o:o + n * 3])
        out = bytearray(n * 3)
        key = (col, alpha)
        tables = _TABLES.get(key)
        if tables is None:
            tables = [bytes(int(v * (1 - alpha) + col[ch] * alpha)
                            for v in range(256)) for ch in range(3)]
            _TABLES[key] = tables
        for ch in range(3):
            out[ch::3] = seg[ch::3].translate(tables[ch])
        buf[o:o + n * 3] = out

def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(int(y * S), int((y + h) * S)):
        span(x * S, (x + w) * S - 1, yy, col, alpha)

def grad(y0, y1, top, bot):
    for y in range(int(y0), int(y1)):
        rect(0, y, W, 1, blend(top, bot, (y - y0) / max(1, y1 - y0)))

def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        dy = (yy / S - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(max(0.0, 1 - dy * dy))
        span((cx - dx) * S, (cx + dx) * S, yy, col, alpha)

def rellipse(cx, cy, rx, ry, deg, col, alpha=1.0):
    a = math.radians(deg); ca, sa = math.cos(a), math.sin(a)
    R = max(rx, ry)
    A = (ca / rx) ** 2 + (sa / ry) ** 2
    for yy in range(int((cy - R) * S), int((cy + R) * S) + 1):
        py = yy / S - cy
        B = 2 * py * ca * sa * (1 / rx**2 - 1 / ry**2)
        Cc = (py * sa / rx) ** 2 + (py * ca / ry) ** 2 - 1
        disc = B * B - 4 * A * Cc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        span((cx + (-B - root) / (2 * A)) * S,
             (cx + (-B + root) / (2 * A)) * S, yy, col, alpha)

def poly(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S; xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(xs[i] * S, xs[i + 1] * S, yy, col, alpha)

def line(x1, y1, x2, y2, w, col, alpha=1.0):
    d = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = -(y2 - y1) / d * w / 2, (x2 - x1) / d * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
    ellipse(x1, y1, w / 2, w / 2, col, alpha)
    ellipse(x2, y2, w / 2, w / 2, col, alpha)

def curve(pts, w, col, alpha=1.0):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], w, col, alpha)

def ring(cx, cy, r, w, col, alpha=1.0):
    for yy in range(int((cy - r - w) * S), int((cy + r + w) * S) + 1):
        dy = yy / S - cy
        if abs(dy) > r + w / 2:
            continue
        outer = math.sqrt(max(0.0, (r + w / 2) ** 2 - dy * dy))
        inner = math.sqrt(max(0.0, (r - w / 2) ** 2 - dy * dy)) \
            if abs(dy) < r - w / 2 else 0
        if inner:
            span((cx - outer) * S, (cx - inner) * S, yy, col, alpha)
            span((cx + inner) * S, (cx + outer) * S, yy, col, alpha)
        else:
            span((cx - outer) * S, (cx + outer) * S, yy, col, alpha)

def arc(cx, cy, r, a0, a1, w, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
            cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
           for i in range(steps + 1)]
    curve(pts, w, col, alpha)

def paw(x, y, s, col, alpha=1.0, deg=0):
    rellipse(x, y, 16 * s, 13 * s, deg, col, alpha)
    for dx, dy in [(-17, -11), (-6, -17), (6, -17), (17, -11)]:
        a = math.radians(deg)
        px = x + (dx * math.cos(a) - dy * math.sin(a)) * s
        py = y + (dx * math.sin(a) + dy * math.cos(a)) * s
        ellipse(px, py, 6.5 * s, 8 * s, col, alpha)

def cone(x, y, s=1.0):
    # blank evidence cone: orange tent shape, white band, no markings
    poly([(x - 42*s, y), (x, y - 92*s), (x + 42*s, y)], INK)
    poly([(x - 34*s, y - 4*s), (x, y - 82*s), (x + 34*s, y - 4*s)],
         C("ff8a1e"))
    poly([(x - 20*s, y - 34*s), (x + 20*s, y - 34*s),
          (x + 13*s, y - 56*s), (x - 13*s, y - 56*s)], WHITE)
    rect(x - 48*s, y - 4*s, 96*s, 10*s, INK)
    rect(x - 44*s, y - 4*s, 88*s, 6*s, C("e56f0d"))

def draw():
    # dark room, one spotlight cone from top centre
    grad(0, 1024, C("14202e"), C("0c141f"))
    poly([(430, 0), (594, 0), (960, 1024), (64, 1024)], C("ffe9b0"), 0.16)
    poly([(462, 0), (562, 0), (880, 1024), (144, 1024)], C("fff3cf"), 0.14)
    ellipse(512, 905, 470, 130, C("ffe9b0"), 0.20)      # pool of light
    ellipse(512, 895, 380, 100, C("fff3cf"), 0.16)
    arc(512, 895, 392, 12, 168, 6, C("ffe9b0"), 0.45)  # spotlight pool rim
    # floor boards
    rect(0, 780, W, 6, C("000000"), 0.35)
    for y in (860, 940):
        rect(0, y, W, 5, C("000000"), 0.30)
    # caution tape sagging across the top, striped, wordless
    pts_top = [(x, 96 + 46 * math.sin(math.pi * x / W)) for x in range(0, 1025, 64)]
    pts_bot = [(x, y + 44) for x, y in pts_top]
    poly(pts_top + pts_bot[::-1], C("ffd21f"))
    for i in range(14):
        x = i * 76 - 20
        y = 96 + 46 * math.sin(math.pi * (x + 30) / W)
        poly([(x, y + 44), (x + 34, y), (x + 62, y), (x + 28, y + 44)], INK)
    poly(pts_top + [(x, y + 6) for x, y in pts_top][::-1], INK, 0.85)

    soil = C("3d2817"); soil2 = C("57391f")
    # soil spill sweeping right from the pot
    ellipse(720, 862, 235, 58, soil)
    ellipse(640, 838, 140, 42, soil)
    ellipse(825, 892, 150, 44, soil2)
    ellipse(715, 850, 150, 34, soil2, 0.85)
    for x, y, r in [(520, 905, 12), (955, 845, 11), (880, 790, 9),
                    (600, 790, 8), (770, 930, 12), (985, 915, 8)]:
        ellipse(x, y, r, r * 0.55, soil)
    # scattered leaves + snapped stems
    for x, y, d in [(655, 815, -30), (745, 885, 20), (845, 825, -55),
                    (905, 885, 35), (600, 865, 60), (790, 790, -15)]:
        rellipse(x, y, 34, 15, d, C("3f9e4d"))
        rellipse(x, y, 26, 10, d, C("57c166"))
    curve([(700, 800), (760, 760), (830, 765)], 9, C("2e7d3a"))
    curve([(720, 845), (790, 825), (855, 845)], 8, C("2e7d3a"))
    # terracotta shards
    for pts in [[(560, 880), (615, 862), (625, 895), (575, 902)],
                [(880, 920), (935, 905), (945, 938), (895, 945)],
                [(650, 925), (695, 912), (700, 940), (660, 945)]]:
        poly(pts, INK)
        cx = sum(p[0] for p in pts) / 4; cy = sum(p[1] for p in pts) / 4
        poly([(cx + (p[0]-cx)*0.8, cy + (p[1]-cy)*0.8) for p in pts],
             C("c65b3a"))

    # chalk outline of a fish, front-left in the light
    chalk = WHITE
    pts = [(95 + 175 * (i/40), 938 - 46 * math.sin(math.pi * i/40))
           for i in range(41)]
    curve(pts, 7, chalk, 0.9)
    pts = [(95 + 175 * (i/40), 938 + 46 * math.sin(math.pi * i/40))
           for i in range(41)]
    curve(pts, 7, chalk, 0.9)
    line(270, 938, 332, 898, 7, chalk, 0.9)
    line(270, 938, 332, 978, 7, chalk, 0.9)
    line(332, 898, 332, 978, 7, chalk, 0.9)
    ring(132, 926, 9, 6, chalk, 0.9)                    # chalk eye
    arc(162, 938, 28, -60, 60, 6, chalk, 0.8)           # gill

    # muddy paw-print trail looping away from the scene
    paw(505, 945, 0.9, soil2, 0.95, -20)
    paw(425, 968, 0.9, soil2, 0.9, 18)
    paw(345, 945, 0.85, soil2, 0.8, -15)
    paw(575, 920, 0.9, soil2, 0.95, 25)

    # ---- the cat: proud, smug, utterly unbothered ----
    fur = C("8d99ae"); fur_d = C("6b768c"); stripe = C("4c5568")
    curve([(330, 845), (235, 880), (175, 825), (200, 745), (260, 712)], 52, INK)
    curve([(330, 845), (235, 880), (175, 825), (200, 745), (260, 712)], 40, fur)
    for x, y in [(192, 800), (212, 752)]:
        ellipse(x, y, 24, 13, stripe)
    ellipse(268, 706, 30, 24, CREAM)
    ellipse(375, 795, 150, 108, INK); ellipse(375, 795, 140, 99, fur)
    ellipse(545, 795, 122, 102, INK); ellipse(545, 795, 113, 93, fur)
    rellipse(460, 650, 158, 222, 0, INK)
    rellipse(460, 650, 148, 212, 0, fur)
    rellipse(460, 695, 94, 155, 0, C("e8edf5"))          # chest out
    for y in (555, 612, 668):
        arc(342, y, 42, -55, 55, 13, stripe)
        arc(578, y, 42, 125, 235, 13, stripe)
    line(418, 758, 413, 872, 62, INK); line(418, 758, 413, 872, 50, fur)
    ellipse(411, 882, 42, 24, INK); ellipse(411, 880, 36, 19, C("e8edf5"))
    for x in (399, 423):
        line(x, 868, x, 888, 5, INK)
    # right paw resting possessively on the overturned pot
    line(565, 635, 668, 690, 58, INK); line(565, 635, 668, 690, 46, fur)
    # ears
    poly([(348, 372), (322, 205), (376, 185), (468, 292)], INK)
    poly([(358, 354), (340, 226), (378, 208), (448, 292)], fur)
    poly([(368, 322), (360, 250), (382, 240), (424, 292)], C("ffb3c1"))
    poly([(572, 372), (598, 205), (544, 185), (452, 292)], INK)
    poly([(562, 354), (580, 226), (542, 208), (472, 292)], fur)
    poly([(552, 322), (560, 250), (538, 240), (496, 292)], C("ffb3c1"))
    # head held high
    ellipse(460, 408, 160, 142, INK)
    ellipse(460, 408, 150, 132, fur)
    for dx in (-46, 0, 46):
        line(460 + dx, 285, 460 + dx, 325, 12, stripe)
    ellipse(460, 472, 90, 58, C("e8edf5"))
    ellipse(352, 462, 36, 24, C("ffb3c1"), 0.75)
    ellipse(568, 462, 36, 24, C("ffb3c1"), 0.75)
    # smug closed eyes, chin up
    arc(392, 398, 34, 25, 155, 11, INK)
    arc(528, 398, 34, 25, 155, 11, INK)
    arc(392, 362, 30, 215, 325, 8, stripe)
    arc(528, 362, 30, 215, 325, 8, stripe)
    poly([(443, 455), (477, 455), (460, 473)], C("e56b8c"))
    arc(443, 476, 17, 15, 160, 6, INK)
    arc(477, 476, 17, 20, 165, 6, INK)
    ellipse(460, 508, 26, 12, C("ffb3c1"), 0.9)          # tiny tongue tip
    for sx in (-1, 1):
        for dy, tilt in [(-8, -14), (6, 0), (20, 14)]:
            line(460 + sx * 72, 462 + dy, 460 + sx * 168, 462 + dy + tilt,
                 5, C("c9d2e0"), 0.85)
    # gold medal of honour it awarded itself
    line(425, 545, 460, 612, 16, C("d63c30"))
    line(495, 545, 460, 612, 16, C("2f6fd0"))
    ellipse(460, 632, 30, 30, INK); ellipse(460, 632, 24, 24, C("ffd94d"))
    paw(460, 636, 0.62, C("d99a16"))
    ellipse(450, 620, 7, 7, WHITE, 0.9)                  # medal glint

    # ---- overturned flowerpot under the paw ----
    pot = C("c65b3a"); pot_d = C("9c4225")
    rellipse(745, 745, 122, 92, 18, INK)
    rellipse(745, 745, 112, 83, 18, pot)
    rellipse(718, 712, 84, 44, 18, C("dd7a52"))
    rellipse(838, 782, 38, 76, 18, INK)                  # open rim
    rellipse(838, 782, 30, 67, 18, C("e8b08c"))
    rellipse(843, 786, 22, 56, 18, soil)                 # soil inside
    rellipse(655, 712, 22, 68, 18, pot_d)                # base band
    curve([(845, 760), (905, 720), (955, 735)], 10, C("2e7d3a"))  # stem
    rellipse(962, 738, 36, 16, -25, C("3f9e4d"))
    rellipse(918, 705, 30, 14, 30, C("57c166"))
    ellipse(688, 688, 40, 36, INK); ellipse(688, 688, 33, 29, C("e8edf5"))
    for dx, dy in [(-20, -22), (0, -28), (20, -22)]:
        ellipse(688 + dx, 688 + dy, 11, 14, INK)
        ellipse(688 + dx, 688 + dy, 8, 11, C("ffb3c1"))
    ellipse(688, 696, 15, 12, C("ffb3c1"))
    ellipse(700, 672, 10, 8, soil)                       # soil on paw

    # evidence cones ringing the scene
    cone(88, 862, 0.95)
    cone(905, 905, 1.05)
    cone(640, 968, 0.9)
    cone(255, 700, 0.8)
    # dropped magnifying glass, front right
    ring(845, 950, 44, 13, INK)
    ellipse(845, 950, 38, 38, C("bfe3f2"), 0.45)
    arc(845, 950, 26, 140, 230, 9, WHITE, 0.8)
    line(878, 982, 935, 1010, 24, INK)
    line(878, 982, 935, 1010, 15, C("8a5527"))
    # dust motes in the spotlight
    seed = 11
    for i in range(46):
        seed = (seed * 1103515245 + 12345) % (2**31)
        x = 180 + seed % 660; y = 190 + (seed >> 9) % 560
        if abs(x - 512) < 90 + y * 0.34:
            ellipse(x, y, 3, 3, WHITE, 0.55)

def save(path):
    raw = bytearray()
    stride = SW * 3
    for y in range(H):
        raw.append(0)
        r0 = (y * S) * stride
        row0 = bytes(buf[r0:r0 + stride])
        row1 = bytes(buf[r0 + stride:r0 + 2 * stride])
        out = bytearray(W * 3)
        for ch in range(3):
            a = row0[ch::6]; b = row0[ch+3::6]
            c = row1[ch::6]; d = row1[ch+3::6]
            out[ch::3] = bytes((p + q + r + s) >> 2
                               for p, q, r, s in zip(a, b, c, d))
        raw += out
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    print(f"Wrote {path} {W}x{H} {len(png)} bytes")

def main():
    draw()
    out = os.environ.get("ENTRY_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    save(os.path.join(out, "entry.png"))

if __name__ == "__main__":
    main()
