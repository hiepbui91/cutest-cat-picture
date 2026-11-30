#!/usr/bin/env python3
"""Mochi asleep in a basket.

A tiny grey-blue kitten curled up fast asleep inside a round woven
basket, a toy fish tucked beside her, a butterfly resting on her nose,
and sleepy little Z's drifting up into a lavender dusk sky.

Pure standard library only. No files read, no network, no randomness:
running this twice produces byte-identical output. The program writes
exactly one file: $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png
when that variable is unset).
"""

import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024


# ---------------------------------------------------------------- colours
# A dusk-lavender palette: cool sky, warm basket, soft grey-blue fur.
SKY_TOP = (88, 84, 148)
SKY_MID = (168, 148, 196)
SKY_LOW = (248, 214, 178)
MOON = (255, 244, 214)
MOON_HALO = (255, 238, 200)
STAR = (255, 255, 240)
FUR = (168, 178, 198)
FUR_DARK = (132, 142, 168)
FUR_PALE = (206, 212, 226)
FUR_SHADOW = (110, 120, 148)
EAR_IN = (232, 164, 178)
NOSE = (228, 120, 138)
TONGUE = (240, 150, 164)
BASKET = (196, 146, 92)
BASKET_DARK = (150, 104, 58)
BASKET_LIGHT = (228, 182, 122)
BASKET_RIM = (122, 82, 44)
FISH = (255, 158, 110)
FISH_BELLY = (255, 214, 170)
BUTTERFLY_A = (255, 183, 213)
BUTTERFLY_B = (183, 214, 255)
LEAF = (126, 178, 132)
INK = (64, 58, 84)


def mix(a, b, t):
    """Blend two RGB triples; t=0 gives a, t=1 gives b."""
    return (round(a[0] + (b[0] - a[0]) * t),
            round(a[1] + (b[1] - a[1]) * t),
            round(a[2] + (b[2] - a[2]) * t))


def clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def smooth(t):
    t = clamp01(t)
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------ canvas
class Sheet:
    """A plain RGB pixel grid with soft-edged shape painters."""

    def __init__(self, width, height, base):
        self.w = width
        self.h = height
        self.px = bytearray(base * width * height)

    def put(self, x, y, colour, alpha=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if alpha >= 1.0:
            i = (y * self.w + x) * 3
            self.px[i] = colour[0]
            self.px[i + 1] = colour[1]
            self.px[i + 2] = colour[2]
            return
        if alpha <= 0.0:
            return
        i = (y * self.w + x) * 3
        self.px[i] = round(self.px[i] + (colour[0] - self.px[i]) * alpha)
        self.px[i + 1] = round(self.px[i + 1] + (colour[1] - self.px[i + 1]) * alpha)
        self.px[i + 2] = round(self.px[i + 2] + (colour[2] - self.px[i + 2]) * alpha)

    def dot(self, cx, cy, r, colour, alpha=1.0):
        """A filled disc, with a 1px feathered rim."""
        r0 = int(r) + 1
        for yy in range(int(cy) - r0, int(cy) + r0 + 1):
            for xx in range(int(cx) - r0, int(cx) + r0 + 1):
                d = math.hypot(xx - cx, yy - cy)
                if d <= r:
                    self.put(xx, yy, colour, alpha)
                elif d <= r + 1.0:
                    self.put(xx, yy, colour, alpha * (r + 1.0 - d))

    def oval(self, cx, cy, rx, ry, colour, alpha=1.0):
        """A filled ellipse with a feathered rim."""
        for yy in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for xx in range(int(cx - rx) - 1, int(cx + rx) + 2):
                nx = (xx - cx) / rx
                ny = (yy - cy) / ry
                d = nx * nx + ny * ny
                if d <= 1.0:
                    self.put(xx, yy, colour, alpha)
                elif d <= 1.21:
                    self.put(xx, yy, colour,
                             alpha * (1.1 - math.sqrt(d)) * 5.0 * 0.1)

    def poly(self, pts, colour, alpha=1.0):
        """Scanline fill of a simple polygon."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)) + 1)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            xs = []
            for k in range(n):
                x1, y1p = pts[k]
                x2, y2p = pts[(k + 1) % n]
                if (y1p <= yy < y2p) or (y2p <= yy < y1p):
                    t = (yy - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                for xx in range(int(xs[j]), int(xs[j + 1]) + 1):
                    self.put(xx, yy, colour, alpha)

    def band(self, x0, y0, x1, y1, r, colour, alpha=1.0):
        """A filled rounded rectangle."""
        self.poly([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
                   (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)],
                  colour, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.dot(cx, cy, r, colour, alpha)

    def stroke(self, x0, y0, x1, y1, width, colour, alpha=1.0):
        """A thick soft line drawn as a chain of discs."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / (width * 0.35)))
        for s in range(steps + 1):
            t = s / steps
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                     width / 2.0, colour, alpha)

    def curve(self, pts, width, colour, alpha=1.0):
        """A thick polyline through the given points."""
        for a, b in zip(pts, pts[1:]):
            self.stroke(a[0], a[1], b[0], b[1], width, colour, alpha)

    def heart(self, cx, cy, s, colour, alpha=1.0):
        self.dot(cx - s * 0.45, cy - s * 0.15, s * 0.5, colour, alpha)
        self.dot(cx + s * 0.45, cy - s * 0.15, s * 0.5, colour, alpha)
        self.poly([(cx - s * 0.9, cy - s * 0.05), (cx + s * 0.9, cy - s * 0.05),
                   (cx, cy + s * 1.0)], colour, alpha)


# -------------------------------------------------------------------- sky
def paint_dusk(sheet):
    for yy in range(H):
        t = yy / (H - 1)
        if t < 0.45:
            col = mix(SKY_TOP, SKY_MID, smooth(t / 0.45))
        else:
            col = mix(SKY_MID, SKY_LOW, smooth((t - 0.45) / 0.55))
        for xx in range(W):
            sheet.put(xx, yy, col)
    # Gentle warm glow low on the horizon.
    for yy in range(640, H):
        glow = 1.0 - (yy - 640) / (H - 640)
        for xx in range(W):
            d = abs(xx - 512) / 512.0
            a = 0.20 * glow * (1.0 - d * d)
            if a > 0.005:
                sheet.put(xx, yy, (255, 226, 180), a)


def paint_stars(sheet):
    # Fixed star field: hand-placed so the picture never changes.
    spots = [(70, 60, 3), (180, 110, 2), (300, 55, 3), (430, 90, 2),
             (620, 60, 3), (760, 100, 2), (880, 55, 3), (950, 140, 2),
             (120, 200, 2), (250, 170, 3), (700, 180, 2), (830, 220, 3),
             (60, 300, 2), (940, 300, 2), (380, 150, 2), (540, 130, 2),
             (150, 330, 2), (890, 360, 2), (40, 420, 2), (985, 430, 2)]
    for x, y, r in spots:
        sheet.dot(x, y, r, STAR, 0.95)
        sheet.dot(x, y, r + 3, STAR, 0.18)


def paint_moon(sheet):
    sheet.dot(836, 128, 92, MOON_HALO, 0.16)
    sheet.dot(836, 128, 66, MOON_HALO, 0.22)
    sheet.dot(836, 128, 54, MOON)
    sheet.dot(818, 112, 9, (238, 226, 196), 0.9)
    sheet.dot(852, 142, 7, (238, 226, 196), 0.9)
    sheet.dot(838, 152, 5, (240, 230, 202), 0.9)
    sheet.dot(824, 146, 4, (240, 230, 202), 0.8)


def paint_hills(sheet):
    sheet.oval(140, 1080, 560, 260, (146, 158, 120), 0.95)
    sheet.oval(920, 1100, 520, 240, (126, 142, 112), 0.95)
    # A few sleepy flowers on the grass.
    for x, y, c in [(110, 872, (255, 183, 213)), (210, 900, (255, 240, 170)),
                    (905, 880, (255, 183, 213)), (960, 912, (255, 240, 170)),
                    (60, 930, (183, 214, 255))]:
        sheet.dot(x, y - 8, 3, c, 0.95)
        sheet.dot(x - 6, y, 3, c, 0.95)
        sheet.dot(x + 6, y, 3, c, 0.95)
        sheet.dot(x, y + 6, 3, c, 0.95)
        sheet.dot(x, y, 4, (255, 220, 90), 0.95)
        sheet.stroke(x, y + 6, x, y + 22, 3, LEAF, 0.9)


# ------------------------------------------------------------------ basket
def paint_basket(sheet):
    # Soft shadow under the basket.
    sheet.oval(512, 948, 380, 42, (90, 70, 90), 0.28)
    # Basket body: a wide, slightly squashed bowl.
    sheet.oval(512, 780, 372, 210, BASKET_DARK)
    sheet.oval(512, 772, 360, 200, BASKET)
    # Horizontal weave bands.
    for k, yy in enumerate((668, 716, 764, 812, 860)):
        wide = 352 - abs(yy - 772) * 0.55
        sheet.oval(512, yy, wide, 26, BASKET_DARK if k % 2 else BASKET_LIGHT, 0.55)
    # Vertical weave strands.
    for k in range(-7, 8):
        x = 512 + k * 48
        sheet.stroke(x, 640, x + k * 6, 940, 13, BASKET_DARK, 0.35)
    # Thick rolled rim.
    sheet.oval(512, 648, 386, 62, BASKET_RIM)
    sheet.oval(512, 642, 372, 52, BASKET_LIGHT)
    sheet.oval(512, 646, 344, 40, (96, 64, 36))
    # Blanket edge peeking over the rim, left side.
    sheet.oval(330, 636, 120, 34, (255, 214, 226), 0.95)
    sheet.oval(330, 630, 120, 30, (255, 232, 238), 0.95)


# ------------------------------------------------------------------ kitten
def paint_kitten(sheet):
    # Tail curled around the right side of the basket rim.
    sheet.curve([(700, 700), (770, 660), (818, 600), (806, 540),
                 (760, 510), (716, 536)], 46, FUR, 1.0)
    for (x, y) in [(742, 676), (792, 636), (812, 578), (782, 528)]:
        sheet.stroke(x - 16, y - 10, x + 16, y + 10, 10, FUR_DARK, 0.55)
    sheet.dot(716, 536, 24, FUR, 1.0)
    # Body: one big sleepy ball of fur.
    sheet.oval(512, 742, 252, 158, FUR_SHADOW, 1.0)
    sheet.oval(506, 730, 240, 148, FUR, 1.0)
    # Back stripes, soft and few.
    for (x, y) in [(380, 640), (470, 612), (560, 614), (640, 646)]:
        sheet.stroke(x - 26, y + 14, x + 26, y - 14, 13, FUR_DARK, 0.5)
    # Belly patch, lighter and warmer.
    sheet.oval(512, 800, 150, 84, FUR_PALE, 0.9)
    # Head resting low on the rim, turned three-quarters to the viewer.
    sheet.oval(512, 590, 168, 128, FUR_SHADOW, 1.0)
    sheet.oval(508, 584, 160, 120, FUR, 1.0)
    # Ears, one flopped a little.
    sheet.poly([(372, 520), (398, 428), (462, 486)], FUR, 1.0)
    sheet.poly([(386, 506), (402, 452), (442, 486)], EAR_IN, 1.0)
    sheet.poly([(652, 520), (628, 424), (562, 482)], FUR, 1.0)
    sheet.poly([(640, 504), (624, 448), (582, 482)], EAR_IN, 1.0)
    sheet.dot(636, 446, 12, FUR_PALE, 0.8)
    # Cheek fluff.
    sheet.dot(372, 600, 30, FUR_PALE, 0.85)
    sheet.dot(646, 600, 30, FUR_PALE, 0.85)
    # Closed happy eyes: two downward curves.
    sheet.curve([(428, 566), (452, 584), (478, 566)], 8, INK, 1.0)
    sheet.curve([(544, 566), (570, 584), (596, 566)], 8, INK, 1.0)
    # Tiny lashes.
    for (x, y) in [(432, 572), (588, 572)]:
        sheet.stroke(x, y, x - 8, y + 10, 4, INK, 0.9)
    # Forehead stripes.
    for dx in (-46, 0, 46):
        sheet.stroke(512 + dx - 8, 500, 512 + dx + 8, 528, 9, FUR_DARK, 0.5)
    # Nose and sleepy mouth.
    sheet.poly([(500, 612), (524, 612), (512, 630)], NOSE, 1.0)
    sheet.dot(512, 610, 5, (255, 170, 180), 0.7)
    sheet.curve([(512, 630), (512, 644), (498, 652)], 5, INK, 0.9)
    sheet.curve([(512, 630), (512, 644), (526, 652)], 5, INK, 0.9)
    sheet.dot(512, 648, 12, TONGUE, 0.95)
    sheet.oval(512, 644, 14, 7, TONGUE, 0.95)
    # Rosy sleepy blush on both cheeks.
    sheet.dot(416, 636, 16, (255, 170, 190), 0.45)
    sheet.dot(608, 636, 16, (255, 170, 190), 0.45)
    # Whiskers, drooping with sleep.
    for (x0, y0, x1, y1) in [(392, 606, 300, 592), (394, 622, 308, 626),
                             (396, 636, 314, 656), (632, 606, 724, 592),
                             (630, 622, 716, 626), (628, 636, 710, 656)]:
        sheet.stroke(x0, y0, x1, y1, 3, (255, 250, 244), 0.75)
    # Front paws tucked together over the basket rim.
    sheet.oval(452, 700, 62, 40, FUR_SHADOW, 1.0)
    sheet.oval(448, 694, 58, 36, FUR, 1.0)
    sheet.oval(574, 700, 62, 40, FUR_SHADOW, 1.0)
    sheet.oval(570, 694, 58, 36, FUR, 1.0)
    for dx in (-14, 0, 14):
        sheet.stroke(448 + dx, 676, 448 + dx, 700, 4, FUR_DARK, 0.6)
        sheet.stroke(570 + dx, 676, 570 + dx, 700, 4, FUR_DARK, 0.6)
    # Pink toe beans peeking out.
    sheet.dot(448, 712, 7, NOSE, 0.9)
    sheet.dot(570, 712, 7, NOSE, 0.9)


# ------------------------------------------------------- toys and friends
def paint_yarn(sheet):
    # A little ball of yarn resting by the fish, string curling loose.
    sheet.dot(700, 930, 40, (228, 120, 150), 1.0)
    sheet.dot(700, 930, 34, (255, 150, 180), 1.0)
    for k in range(-2, 3):
        sheet.curve([(668 + k * 16, 906), (676 + k * 16, 930),
                     (668 + k * 16, 954)], 4, (228, 120, 150), 0.7)
    sheet.curve([(664, 946), (620, 962), (580, 946), (548, 958)], 4,
                (255, 150, 180), 0.9)


def paint_fish_toy(sheet):
    # A plush fish leaning on the basket's right side.
    sheet.oval(830, 872, 86, 52, (232, 120, 84), 1.0)
    sheet.oval(826, 868, 80, 46, FISH, 1.0)
    sheet.poly([(906, 872), (946, 836), (946, 908)], FISH, 1.0)
    sheet.poly([(906, 872), (934, 852), (934, 892)], (232, 120, 84), 1.0)
    sheet.oval(836, 888, 52, 22, FISH_BELLY, 0.95)
    sheet.dot(782, 856, 10, (40, 36, 56), 1.0)
    sheet.dot(779, 853, 3, (255, 255, 255), 1.0)
    sheet.curve([(800, 884), (812, 892), (824, 884)], 4, (232, 120, 84), 0.9)
    # Stitched seam along the fish.
    for k in range(6):
        x = 792 + k * 14
        sheet.stroke(x, 838 + (k % 2) * 4, x + 8, 846 + (k % 2) * 4, 3,
                     (255, 230, 200), 0.8)


def paint_butterfly(sheet):
    # A small butterfly asleep on the kitten's nose bridge.
    bx, by = 512, 486
    sheet.oval(bx - 26, by - 12, 30, 18, BUTTERFLY_A, 0.95)
    sheet.oval(bx + 26, by - 12, 30, 18, BUTTERFLY_A, 0.95)
    sheet.oval(bx - 24, by + 16, 20, 13, BUTTERFLY_B, 0.95)
    sheet.oval(bx + 24, by + 16, 20, 13, BUTTERFLY_B, 0.95)
    sheet.dot(bx - 26, by - 12, 7, (255, 255, 255), 0.8)
    sheet.dot(bx + 26, by - 12, 7, (255, 255, 255), 0.8)
    sheet.oval(bx, by, 6, 20, INK, 1.0)
    sheet.curve([(bx - 3, by - 18), (bx - 14, by - 36)], 3, INK, 0.9)
    sheet.curve([(bx + 3, by - 18), (bx + 14, by - 36)], 3, INK, 0.9)
    sheet.dot(bx - 14, by - 36, 4, INK, 0.9)
    sheet.dot(bx + 14, by - 36, 4, INK, 0.9)


def paint_zzz(sheet):
    # Sleepy Z's floating up from the kitten, growing as they rise.
    for (x, y, s, a) in [(640, 470, 26, 0.95), (690, 400, 36, 0.9),
                         (748, 322, 48, 0.85)]:
        col = (122, 104, 160)
        sheet.stroke(x, y, x + s, y, 7, col, a)
        sheet.stroke(x + s, y, x, y + s, 7, col, a)
        sheet.stroke(x, y + s, x + s, y + s, 7, col, a)


def paint_hearts(sheet):
    sheet.heart(250, 520, 16, (255, 150, 180), 0.9)
    sheet.heart(296, 470, 11, (255, 183, 213), 0.85)
    sheet.heart(790, 470, 13, (255, 150, 180), 0.85)
    sheet.heart(838, 420, 9, (255, 183, 213), 0.8)


def paint_frame(sheet):
    # A soft vignette so the eye lands on the basket.
    for yy in range(H):
        for xx in range(W):
            dx = (xx - 512) / 512.0
            dy = (yy - 512) / 512.0
            d = dx * dx + dy * dy
            if d > 0.72:
                sheet.put(xx, yy, (52, 44, 88), (d - 0.72) * 0.45)


# --------------------------------------------------------------------- png
def encode_png(sheet):
    raw = bytearray()
    stride = sheet.w * 3
    for yy in range(sheet.h):
        raw.append(0)
        raw.extend(sheet.px[yy * stride:(yy + 1) * stride])
    blob = zlib.compress(bytes(raw), 6)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", sheet.w, sheet.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", blob) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    sheet = Sheet(W, H, SKY_TOP)
    paint_dusk(sheet)
    paint_stars(sheet)
    paint_moon(sheet)
    paint_hills(sheet)
    paint_basket(sheet)
    paint_kitten(sheet)
    paint_fish_toy(sheet)
    paint_yarn(sheet)
    paint_butterfly(sheet)
    paint_zzz(sheet)
    paint_hearts(sheet)
    paint_frame(sheet)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png(sheet))
    return 0


if __name__ == "__main__":
    sys.exit(main())
