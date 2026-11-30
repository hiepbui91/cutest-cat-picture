#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — entry program (pure stdlib only).

Draws one picture of an orange tabby kitten peeking out of a cardboard
box: big glossy eyes, front paws draped over the box edge, a "meow!"
speech bubble, floating hearts, a red yarn ball beside the box, warm
peach background with bokeh, and a little tail curling out of the box.

Only the standard library is used (os, math, struct, sys, zlib) so the
program runs in a stock python image with no site-packages at all.
The picture is drawn on a bytearray canvas and encoded as PNG by hand
(signature, IHDR, IDAT with zlib.compress, IEND). Deterministic: no
randomness, no network, no input files. Writes a single 1024x1024 PNG
to $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png when unset).
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024
W = SIZE
H = SIZE

canvas = bytearray(W * H * 3)


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def blend(fg, bg, alpha):
    """Blend fg colour over bg colour, alpha 0..255. Returns a tuple."""
    return tuple((fg[i] * alpha + bg[i] * (255 - alpha)) // 255 for i in range(3))


def grad_color(y):
    """Warm peach vertical-gradient colour at row y."""
    return lerp_color((255, 238, 222), (255, 205, 178), y / max(H - 1, 1))


def fill_span(y, x0, x1, color):
    """Fill canvas row y from x0 (incl.) to x1 (excl.) with an RGB tuple."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W, int(x1))
    if x1 <= x0:
        return
    row = bytes(color) * (x1 - x0)
    off = (y * W + x0) * 3
    canvas[off:off + len(row)] = row


def fill_rect(x0, y0, x1, y1, color):
    """Fill rectangle, x1/y1 exclusive, with an RGB tuple."""
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W, int(x1))
    y1 = min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        off = (y * W + x0) * 3
        canvas[off:off + len(row)] = row


def fill_ellipse(cx, cy, rx, ry, color):
    """Solid filled ellipse."""
    rx = float(rx)
    ry = float(ry)
    if rx <= 0 or ry <= 0:
        return
    for y in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        fill_span(y, cx - dx, cx + dx + 1, color)


def fill_ellipse_blend(cx, cy, rx, ry, fg, alpha, bg_fn):
    """Filled ellipse blended over the background colour bg_fn(y)."""
    rx = float(rx)
    ry = float(ry)
    if rx <= 0 or ry <= 0:
        return
    for y in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        fill_span(y, cx - dx, cx + dx + 1, blend(fg, bg_fn(y), alpha))


def fill_polygon(points, color):
    """Scanline-filled polygon from a list of (x, y) points."""
    pts = [(float(x), float(y)) for x, y in points]
    ymin = max(0, int(min(y for _, y in pts)))
    ymax = min(H - 1, int(max(y for _, y in pts)))
    n = len(pts)
    for y in range(ymin, ymax + 1):
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if y0 == y1:
                continue
            if min(y0, y1) <= y < max(y0, y1):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            fill_span(y, xs[k], xs[k + 1] + 1, color)


def thick_line(x0, y0, x1, y1, width, color):
    """A line drawn as a chain of filled discs (round caps)."""
    length = math.hypot(x1 - x0, y1 - y0)
    steps = int(length) + 1
    r = max(1.0, width / 2.0)
    for i in range(steps + 1):
        t = i / steps if steps else 0.0
        fill_ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, color)


def polyline(points, width, color):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color)


def arc(cx, cy, rx, ry, start_deg, end_deg, color, width=4):
    """Elliptical arc, angles in degrees, 0 = 3 o'clock, clockwise."""
    prev = None
    a = float(start_deg)
    while a <= end_deg:
        rad = math.radians(a)
        pt = (cx + rx * math.cos(rad), cy + ry * math.sin(rad))
        if prev is not None:
            thick_line(prev[0], prev[1], pt[0], pt[1], width, color)
        prev = pt
        a += 3.0


def rounded_rect(x0, y0, x1, y1, r, color):
    fill_rect(x0 + r, y0, x1 - r, y1, color)
    fill_rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        fill_ellipse(cx, cy, r, r, color)


def rounded_rect_outline(x0, y0, x1, y1, r, width, outline, fill):
    rounded_rect(x0, y0, x1, y1, r, outline)
    rounded_rect(x0 + width, y0 + width, x1 - width, y1 - width,
                 max(1, r - width), fill)


def heart(cx, cy, s, color):
    pts = []
    for t in range(0, 361, 2):
        a = math.radians(t)
        x = 16 * math.sin(a) ** 3
        y = (13 * math.cos(a) - 5 * math.cos(2 * a)
             - 2 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((cx + x * s / 16.0, cy - y * s / 16.0))
    fill_polygon(pts, color)


# 5x7 bitmap font for the characters used in "meow!".
FONT = {
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "w": ("00000", "00000", "10001", "10001", "10101", "10101", "01010"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
}


def draw_text(cx, cy, text, scale, color):
    """Draw text centred at (cx, cy) with the bitmap font."""
    total = len(text) * 6 * scale - scale
    x = int(cx - total // 2)
    y = int(cy - 7 * scale // 2)
    for ch in text:
        glyph = FONT.get(ch)
        if glyph:
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "1":
                        fill_rect(x + c * scale, y + r * scale,
                                  x + (c + 1) * scale, y + (r + 1) * scale,
                                  color)
        x += 6 * scale


def png_chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter type 0 (None) for every scanline
        raw += canvas[y * W * 3:(y + 1) * W * 3]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + png_chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    # Warm peach background, lighter at the top.
    for y in range(H):
        fill_span(y, 0, W, grad_color(y))

    # Soft sun glow behind the kitten: concentric ellipses, brighter
    # towards the centre, so no hard edge shows.
    for scale, alpha in ((1.00, 18), (0.85, 22), (0.70, 28),
                         (0.55, 34), (0.40, 40)):
        fill_ellipse_blend(W * 0.50, W * 0.38, W * 0.32 * scale,
                           W * 0.32 * scale, (255, 250, 235), alpha,
                           grad_color)

    # Gentle bokeh dots, low alpha.
    for bx, by, br, alpha in (
            (0.12, 0.18, 0.035, 46), (0.86, 0.14, 0.028, 40),
            (0.90, 0.42, 0.040, 34), (0.08, 0.55, 0.030, 38),
            (0.82, 0.78, 0.032, 30), (0.16, 0.82, 0.026, 36)):
        fill_ellipse_blend(W * bx, W * by, W * br, W * br,
                           (255, 255, 255), alpha, grad_color)

    # Floor shadow under the box.
    fill_ellipse_blend(W * 0.50, W * 0.895, W * 0.30, W * 0.035,
                       (190, 120, 80), 70, grad_color)

    # ---- Cardboard box (open, kitten popping out) ----
    box_fill = (198, 152, 102)
    box_edge = (150, 105, 62)
    rounded_rect_outline(W * 0.20, W * 0.62, W * 0.80, W * 0.90,
                         W * 0.02, 5, box_edge, box_fill)
    # Tape strip down the front.
    fill_rect(W * 0.475, W * 0.62, W * 0.525, W * 0.90, (172, 128, 82))
    # Side flaps.
    for flap in (((W * 0.20, W * 0.62), (W * 0.13, W * 0.56), (W * 0.30, W * 0.60)),
                 ((W * 0.80, W * 0.62), (W * 0.87, W * 0.56), (W * 0.70, W * 0.60))):
        fill_polygon(flap, (214, 172, 120))
        polyline(list(flap) + [flap[0]], 4, box_edge)
    # Dark opening of the box.
    fill_ellipse(W * 0.50, W * 0.615, W * 0.30, W * 0.03, (90, 58, 32))

    # Little striped tail curling out of the box on the right side.
    arc(W * 0.815, W * 0.70, W * 0.045, W * 0.075, 200, 380,
        (232, 138, 66), 16)
    arc(W * 0.815, W * 0.70, W * 0.045, W * 0.075, 200, 380,
        (255, 178, 102), 10)

    # ---- Kitten ----
    fur = (255, 178, 102)
    fur_dark = (232, 138, 66)
    cream = (255, 236, 210)

    # Ears (behind head), with pink inner ears and a dark tip tuft.
    for ear, inner in (
            (((W * 0.30, W * 0.42), (W * 0.33, W * 0.20), (W * 0.44, W * 0.36)),
             ((W * 0.335, W * 0.375), (W * 0.35, W * 0.25), (W * 0.415, W * 0.335))),
            (((W * 0.70, W * 0.42), (W * 0.67, W * 0.20), (W * 0.56, W * 0.36)),
             ((W * 0.665, W * 0.375), (W * 0.65, W * 0.25), (W * 0.585, W * 0.335)))):
        fill_polygon(ear, fur)
        polyline(list(ear) + [ear[0]], 4, fur_dark)
        fill_polygon(inner, (255, 170, 175))

    # Head: big round face with cheek fluff, plus muzzle patch.
    fill_ellipse(W * 0.50, W * 0.48, W * 0.235, W * 0.205, fur_dark)
    fill_ellipse(W * 0.50, W * 0.48, W * 0.225, W * 0.195, fur)
    fill_ellipse(W * 0.50, W * 0.61, W * 0.17, W * 0.09, cream)
    # Forehead stripes.
    for x0, x1 in ((0.44, 0.47), (0.49, 0.51), (0.53, 0.56)):
        arc(W * (x0 + x1) / 2, W * 0.335, W * (x1 - x0) / 2, W * 0.065,
            200, 340, fur_dark, 8)
    # Cheek stripes.
    for side in (-1, 1):
        arc(W * (0.50 + side * 0.175), W * 0.52, W * 0.02, W * 0.03,
            250, 430, fur_dark, 5)

    # Eyes: huge, glossy, dark brown with sparkles.
    for ex in (0.385, 0.615):
        fill_ellipse(W * ex, W * 0.46, W * 0.058, W * 0.062,
                     (255, 255, 255))
        fill_ellipse(W * ex, W * 0.46, W * 0.052, W * 0.056, (58, 38, 26))
        fill_ellipse(W * (ex - 0.005), W * 0.435, W * 0.020, W * 0.020,
                     (255, 255, 255))
        fill_ellipse(W * (ex + 0.035), W * 0.482, W * 0.007, W * 0.007,
                     (255, 255, 255))

    # Nose + mouth.
    fill_polygon(((W * 0.485, W * 0.545), (W * 0.515, W * 0.545),
                  (W * 0.50, W * 0.575)), (255, 130, 150))
    fill_ellipse(W * 0.494, W * 0.552, W * 0.005, W * 0.004,
                 (255, 200, 210))
    arc(W * 0.4825, W * 0.5825, W * 0.0175, W * 0.0175, 10, 170,
        (120, 70, 50), 5)
    arc(W * 0.5175, W * 0.5825, W * 0.0175, W * 0.0175, 10, 170,
        (120, 70, 50), 5)

    # Blush.
    for bx in (0.345, 0.655):
        fill_ellipse_blend(W * bx, W * 0.5425, W * 0.03, W * 0.0175,
                           (255, 150, 150), 90, lambda y: fur)

    # Whiskers.
    for side in (-1, 1):
        for k, (y0, y1) in enumerate(((0.545, 0.52), (0.565, 0.565),
                                      (0.585, 0.61))):
            thick_line(W * (0.50 + side * 0.10), W * y0,
                       W * (0.50 + side * (0.20 + 0.01 * k)), W * y1,
                       4, (120, 85, 60))

    # Paws draped over the box edge, with toe lines and pink pads.
    # Soft shadow of each paw on the box front, just below the paws.
    for px in (0.36, 0.64):
        fill_ellipse_blend(W * px, W * 0.715, W * 0.055, W * 0.018,
                           (150, 105, 62), 60, lambda y: box_fill)
    for px in (0.36, 0.64):
        fill_ellipse(W * px, W * 0.65, W * 0.058, W * 0.052, fur_dark)
        fill_ellipse(W * px, W * 0.65, W * 0.052, W * 0.046, fur)
        fill_ellipse(W * px, W * 0.685, W * 0.016, W * 0.011, (255, 170, 175))
        for toe in (-0.025, 0.0, 0.025):
            thick_line(W * (px + toe), W * 0.665, W * (px + toe), W * 0.695,
                       4, fur_dark)

    # ---- Yarn ball beside the box ----
    yx, yy, yr = W * 0.855, W * 0.845, W * 0.055
    fill_ellipse(yx, yy, yr + 4, yr + 4, (160, 40, 60))
    fill_ellipse(yx, yy, yr, yr, (214, 72, 92))
    fill_ellipse(yx - yr * 0.3, yy - yr * 0.35, yr * 0.28, yr * 0.20,
                 (240, 120, 135))
    for a in (20, 70, 120, 170):
        arc(yx, yy, yr * 0.92, yr * 0.92, a, a + 55, (160, 40, 60), 4)
    # Loose thread curling from the ball to the box.
    arc(W * 0.81, W * 0.87, W * 0.05, W * 0.05, 300, 450, (160, 40, 60), 4)

    # ---- Floating hearts above the kitten ----
    heart(W * 0.78, W * 0.17, W * 0.045, (255, 120, 140))
    heart(W * 0.20, W * 0.24, W * 0.028, (255, 150, 165))
    heart(W * 0.885, W * 0.30, W * 0.020, (255, 120, 140))

    # ---- "meow!" speech bubble ----
    bx0, by0, bx1, by1 = W * 0.075, W * 0.30, W * 0.255, W * 0.415
    rounded_rect_outline(bx0, by0, bx1, by1, W * 0.02, 4,
                         (230, 180, 150), (255, 255, 255))
    fill_polygon(((W * 0.225, by1 - 4), (W * 0.275, by1 + W * 0.03),
                  (W * 0.255, by1 - 4)), (255, 255, 255))
    draw_text(W * 0.165, W * 0.3575, "meow!", 5, (120, 70, 50))

    size = write_png(out_path)
    print(f"wrote {out_path} ({size} bytes)")


if __name__ == "__main__":
    main()
