#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

One square picture: a focused Shiba Inu barista in a teal apron,
tongue-tip out in concentration, pouring a thin stream of steamed
milk from a steel pitcher into a big ceramic cup, where a cream
heart blooms in the latte. Pure Python standard library only --
own canvas primitives, own PNG encoder (zlib/struct). Rendered at
2x and box-downsampled for clean anti-aliased edges.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)


def _span(y, x0, x1, color, alpha):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(color) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = color
        for k in range(i, i + n * 3, 3):
            buf[k] = int(r * a + buf[k] * ia)
            buf[k + 1] = int(g * a + buf[k + 1] * ia)
            buf[k + 2] = int(b * a + buf[k + 2] * ia)


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS)):
        _span(y, int(x0 * SS), int(x1 * SS) - 1, color, alpha)


def vgrad(x0, y0, x1, y1, top, bottom):
    rows = int((y1 - y0) * SS)
    for j in range(rows):
        t = j / max(1, rows - 1)
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        _span(int(y0 * SS) + j, int(x0 * SS), int(x1 * SS) - 1, c, 255)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, int(cx - dx), int(cx + dx), color, alpha)


def rellipse(cx, cy, rx, ry, deg, color, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    th = math.radians(deg)
    co, si = math.cos(th), math.sin(th)
    ext = math.sqrt(rx * rx + ry * ry)
    a = alpha / 255.0
    ia = 1.0 - a
    r, g, b = color
    for y in range(int(cy - ext), int(cy + ext) + 1):
        if y < 0 or y >= CH:
            continue
        dy = y - cy
        base = y * CW * 3
        for x in range(int(cx - ext), int(cx + ext) + 1):
            if x < 0 or x >= CW:
                continue
            dx = x - cx
            u = (dx * co + dy * si) / rx
            v = (-dx * si + dy * co) / ry
            if u * u + v * v <= 1.0:
                i = base + x * 3
                if alpha >= 255:
                    buf[i], buf[i + 1], buf[i + 2] = r, g, b
                else:
                    buf[i] = int(r * a + buf[i] * ia)
                    buf[i + 1] = int(g * a + buf[i + 1] * ia)
                    buf[i + 2] = int(b * a + buf[i + 2] * ia)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), color, alpha)


def capsule(x1, y1, x2, y2, rad, color, alpha=255):
    x1, y1, x2, y2, rad = x1 * SS, y1 * SS, x2 * SS, y2 * SS, rad * SS
    vx, vy = x2 - x1, y2 - y1
    ll = vx * vx + vy * vy or 1.0
    a = alpha / 255.0
    ia = 1.0 - a
    r, g, b = color
    for y in range(int(min(y1, y2) - rad), int(max(y1, y2) + rad) + 1):
        if y < 0 or y >= CH:
            continue
        base = y * CW * 3
        for x in range(int(min(x1, x2) - rad), int(max(x1, x2) + rad) + 1):
            if x < 0 or x >= CW:
                continue
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / ll))
            dx = x - (x1 + t * vx)
            dy = y - (y1 + t * vy)
            if dx * dx + dy * dy <= rad * rad:
                i = base + x * 3
                if alpha >= 255:
                    buf[i], buf[i + 1], buf[i + 2] = r, g, b
                else:
                    buf[i] = int(r * a + buf[i] * ia)
                    buf[i + 1] = int(g * a + buf[i + 1] * ia)
                    buf[i + 2] = int(b * a + buf[i + 2] * ia)


def ring(cx, cy, rx, ry, thick, color, alpha=255, a0=0, a1=360):
    steps = 220
    prev = None
    for s in range(steps + 1):
        ang = math.radians(a0 + (a1 - a0) * s / steps)
        p = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], thick, color, alpha)
        prev = p


# tiny 5x7 bitmap font, just the letters the café sign needs
FONT = {
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    " ": ["00000"] * 7,
}


def text(x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1,
                         color)
        cx += 6 * scale


# palette
CREAM = (250, 238, 214)
WALL_TOP = (246, 226, 196)
WALL_BOT = (238, 205, 164)
TEAL = (24, 116, 112)
TEAL_D = (16, 88, 86)
TEAL_L = (64, 160, 150)
WOOD = (146, 92, 52)
WOOD_D = (110, 66, 36)
WOOD_L = (178, 122, 74)
ORANGE = (222, 128, 52)
ORANGE_D = (196, 102, 38)
ORANGE_L = (240, 160, 84)
FUR_CREAM = (253, 240, 218)
INK = (52, 36, 28)
PINK = (244, 150, 150)
STEEL = (196, 206, 214)
STEEL_D = (140, 154, 166)
COFFEE = (122, 72, 38)
COFFEE_D = (92, 52, 28)
MILK = (255, 248, 232)
RED = (196, 62, 52)


def draw():
    # ---- café wall ----
    vgrad(0, 0, W, H, WALL_TOP, WALL_BOT)
    # arched window glow behind the barista
    ellipse(430, 400, 330, 350, (252, 240, 210))
    ellipse(430, 400, 300, 320, (248, 232, 196))
    # bunting across the top
    for i in range(9):
        x = 40 + i * 112
        y = 26 + 26 * math.sin(i / 8 * math.pi)
        col = [TEAL, RED, (240, 180, 70)][i % 3]
        polygon([(x, y), (x + 62, y + 6), (x + 30, y + 66)], col)
    capsule(0, 30, 512, 62, 3, WOOD_D)
    capsule(512, 62, 1024, 30, 3, WOOD_D)
    # hanging lamps
    for lx in (150, 880):
        capsule(lx, 60, lx, 150, 4, INK)
        polygon([(lx - 52, 205), (lx + 52, 205), (lx + 26, 148),
                 (lx - 26, 148)], TEAL_D)
        ellipse(lx, 212, 20, 14, (255, 214, 120))
        ellipse(lx, 235, 70, 46, (255, 220, 140), alpha=60)
    # menu board, top right
    rect(768, 250, 972, 420, WOOD_D)
    rect(782, 264, 958, 406, (44, 62, 60))
    text(800, 286, "SHIBA", 5, CREAM)
    text(806, 342, "CAFE", 5, (240, 200, 120))
    capsule(812, 388, 928, 388, 3, TEAL_L)
    # shelf with cups, left
    rect(52, 330, 262, 348, WOOD)
    for i, cx in enumerate((92, 152, 212)):
        col = [RED, TEAL_L, (240, 180, 70)][i]
        polygon([(cx - 24, 292), (cx + 24, 292), (cx + 18, 330),
                 (cx - 18, 330)], col)
        ring(cx + 30, 310, 12, 14, 5, col, a0=-80, a1=80)
    rect(52, 470, 262, 488, WOOD)
    for i, cx in enumerate((92, 152, 212)):
        ellipse(cx, 438, 22, 30, (120, 84, 52))
        capsule(cx, 412, cx, 464, 3, WOOD_D)

    # ---- Shiba body: shirt + apron (behind counter) ----
    ellipse(430, 760, 250, 240, (252, 248, 240))          # shirt
    polygon([(320, 600), (545, 600), (600, 1024), (262, 1024)], TEAL)
    rect(320, 560, 545, 612, TEAL_D)                            # apron bib top
    capsule(340, 600, 372, 520, 13, TEAL_D)                  # straps
    capsule(525, 600, 492, 520, 13, TEAL_D)
    rect(368, 820, 500, 930, TEAL_D)                         # apron pocket
    rect(368, 820, 500, 838, TEAL_L)
    # name tag with a paw
    rect(352, 648, 430, 694, CREAM)
    ellipse(391, 678, 13, 10, ORANGE_D)
    for dx, dy in ((-16, -12), (-6, -17), (6, -17), (16, -12)):
        ellipse(391 + dx, 678 + dy, 5, 7, ORANGE_D)
    # bow tie at the neck
    polygon([(430, 548), (372, 522), (372, 574)], RED)
    polygon([(430, 548), (488, 522), (488, 574)], RED)
    ellipse(430, 548, 15, 15, (164, 44, 38))

    # ---- tail curl peeking at the side ----

    # ---- head ----
    # ears
    polygon([(268, 300), (238, 108), (392, 196)], ORANGE_D)
    polygon([(592, 300), (622, 108), (468, 196)], ORANGE_D)
    polygon([(282, 272), (264, 152), (364, 208)], PINK)
    polygon([(578, 272), (596, 152), (496, 208)], PINK)
    # skull + cheeks
    ellipse(430, 372, 212, 192, ORANGE)
    ellipse(430, 330, 196, 160, ORANGE_L, alpha=120)
    ellipse(300, 452, 96, 92, FUR_CREAM)                     # cheek L
    ellipse(560, 452, 96, 92, FUR_CREAM)                     # cheek R
    ellipse(430, 492, 128, 96, FUR_CREAM)                    # muzzle field
    # cream brow spots (classic shiba)
    rellipse(352, 300, 34, 18, -18, FUR_CREAM)
    rellipse(508, 300, 34, 18, 18, FUR_CREAM)
    # focused eyes, glancing down-right at the cup
    for ex in (352, 508):
        ellipse(ex, 368, 30, 34, (255, 255, 255))
        ellipse(ex + 11, 380, 17, 20, INK)
        ellipse(ex + 17, 372, 6, 7, (255, 255, 255))
        capsule(ex - 34, 330, ex + 30, 322, 8, ORANGE_D)     # determined brow
    # nose + mouth + tongue-tip of concentration
    rellipse(452, 470, 34, 24, 0, INK)
    ellipse(440, 460, 12, 7, (120, 100, 92))
    capsule(452, 492, 452, 516, 5, INK)
    ring(428, 512, 26, 18, 5, INK, a0=20, a1=150)
    ring(478, 512, 26, 18, 5, INK, a0=30, a1=160)
    rellipse(492, 540, 17, 26, 24, PINK)                     # tongue tip
    capsule(486, 522, 498, 556, 3, (214, 110, 116))
    # blush
    ellipse(292, 486, 34, 18, PINK, alpha=110)
    ellipse(574, 486, 34, 18, PINK, alpha=110)
    # barista cap
    polygon([(300, 238), (560, 238), (520, 168), (340, 168)], TEAL)
    rect(288, 228, 572, 256, TEAL_D)
    ellipse(430, 168, 92, 26, TEAL)
    ellipse(430, 214, 16, 13, (240, 200, 120))               # cap badge bean
    capsule(430, 202, 430, 226, 3, WOOD_D)

    # ---- counter ----
    rect(0, 792, W, H, WOOD)
    rect(0, 792, W, 828, WOOD_L)
    for i in range(6):
        capsule(0, 880 + i * 26, W, 880 + i * 26, 2, WOOD_D, alpha=90)
    rect(0, 828, W, 840, WOOD_D, alpha=120)

    # ---- left paw steadying the saucer ----
    capsule(300, 700, 540, 838, 37, ORANGE)                  # arm
    capsule(300, 700, 372, 742, 42, (252, 248, 240))         # sleeve
    ellipse(556, 848, 52, 34, ORANGE)                        # paw
    ellipse(556, 858, 40, 24, FUR_CREAM)
    for dx in (-26, 0, 26):
        capsule(556 + dx, 828, 556 + dx, 848, 4, ORANGE_D)

    # ---- saucer + big ceramic cup (right of centre) ----
    ellipse(716, 912, 196, 40, (226, 232, 234))
    ellipse(716, 902, 196, 40, (248, 250, 250))
    ellipse(716, 900, 128, 26, (214, 222, 226))
    # cup body
    polygon([(576, 742), (856, 742), (822, 896), (610, 896)], (250, 252, 252))
    polygon([(576, 742), (640, 742), (634, 896), (610, 896)], (228, 238, 240))
    ring(716, 826, 96, 44, 7, TEAL_L, a0=15, a1=165)        # cup stripe
    # handle
    ring(878, 812, 52, 62, 17, (250, 252, 252), a0=-95, a1=95)
    ring(878, 812, 52, 62, 17, (214, 222, 226), a0=40, a1=95)
    # latte surface
    ellipse(716, 742, 140, 46, COFFEE_D)
    ellipse(716, 740, 132, 42, COFFEE)
    ellipse(716, 738, 118, 36, (146, 92, 52))
    # latte-art heart, cream on coffee
    rellipse(684, 726, 34, 19, -24, MILK)
    rellipse(748, 726, 34, 19, 24, MILK)
    polygon([(662, 730), (770, 730), (716, 774)], MILK)
    polygon([(698, 712), (734, 712), (716, 734)], COFFEE)  # heart cleft
    ellipse(716, 714, 10, 5, MILK)                       # heart top notch foam
    # rosetta leaves either side
    for sgn in (-1, 1):
        for i in range(3):
            rellipse(716 + sgn * (58 + i * 20), 724 + i * 9,
                     15 - i * 3, 7, sgn * 32, MILK, alpha=225)
    ellipse(716, 706, 12, 6, MILK)                           # pour point foam

    # ---- right arm + steel pitcher, tilted, pouring ----
    capsule(560, 668, 668, 596, 46, ORANGE)                  # arm
    capsule(560, 668, 606, 636, 52, (252, 248, 240))         # sleeve
    # pitcher body (tilted trapezoid) + spout toward cup
    polygon([(606, 514), (750, 552), (722, 684), (616, 654)], STEEL_D)
    polygon([(612, 520), (742, 556), (716, 676), (622, 648)], STEEL)
    polygon([(612, 520), (664, 534), (650, 660), (622, 648)], STEEL_D)
    polygon([(612, 520), (742, 556), (736, 584), (618, 550)], (226, 234, 240))
    polygon([(716, 640), (772, 622), (724, 676)], STEEL)     # spout lip
    ring(606, 584, 34, 52, 13, STEEL_D, a0=90, a1=270)       # handle
    ellipse(677, 538, 62, 17, MILK)                          # milk surface
    # paw gripping the handle
    ellipse(600, 600, 46, 40, ORANGE)
    ellipse(592, 612, 34, 27, FUR_CREAM)
    for dy in (-22, 0, 22):
        capsule(566, 600 + dy, 592, 600 + dy, 4, ORANGE_D)
    # the pour: thin milk stream spout -> cup foam point
    capsule(764, 630, 720, 706, 8, (210, 190, 160))
    capsule(764, 630, 720, 706, 6, MILK)
    capsule(764, 630, 720, 706, 2, (255, 255, 255))
    ellipse(720, 708, 16, 7, MILK, alpha=200)
    # steam curls
    for sx, ph in ((622, 0.0), (812, 3.1)):
        prev = None
        for s in range(41):
            t = s / 40
            p = (sx + 20 * math.sin(ph + t * 5.2), 700 - t * 120)
            if prev:
                capsule(prev[0], prev[1], p[0], p[1], 6, (255, 255, 255),
                        alpha=int(150 * (1 - t) + 30))
            prev = p

    # ---- counter dressing: beans, croissant plate, plant ----
    for bx, by, ang in ((150, 884, 30), (206, 916, -20), (116, 940, 60),
                        (262, 884, 10), (920, 952, 40), (966, 916, -30)):
        rellipse(bx, by, 22, 15, ang, (96, 58, 34))
        capsule(bx - 14 * math.cos(math.radians(ang)),
                by - 14 * math.sin(math.radians(ang)),
                bx + 14 * math.cos(math.radians(ang)),
                by + 14 * math.sin(math.radians(ang)), 3, (60, 36, 22))
    ellipse(150, 972, 96, 22, (248, 250, 250))               # plate
    rellipse(150, 948, 66, 30, 0, (226, 164, 92))            # croissant
    rellipse(150, 942, 44, 24, 0, (240, 186, 112))
    for dx in (-38, 0, 38):
        capsule(150 + dx, 926, 150 + dx - 8, 962, 4, (196, 128, 64))
    # little plant right
    polygon([(936, 856), (1004, 856), (992, 916), (948, 916)], RED)
    for ang in (-50, -22, 0, 22, 50):
        ex = 970 + 52 * math.sin(math.radians(ang))
        ey = 856 - 62 * math.cos(math.radians(ang))
        capsule(970, 856, ex, ey, 7, (62, 140, 84))
        rellipse(ex, ey, 20, 11, ang, (84, 168, 104))
    # warm vignette
    ring(512, 512, 700, 700, 90, (120, 70, 30), alpha=36)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = ((y * SS) * CW + x * SS) * 3
            j = (y * W + x) * 3
            for k in range(3):
                out[j + k] = (buf[i + k] + buf[i + 3 + k] +
                              buf[i + CW * 3 + k] +
                              buf[i + CW * 3 + 3 + k]) // 4
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    pixels = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        size = write_png(path, pixels)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        size = write_png(path, pixels)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
