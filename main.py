#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — entry program.

Draws one AI-generated picture of a kitten peeking out of a cardboard
box, with PIL only. Deterministic: no randomness, no network, no input
files. Writes a single 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png
(or /output/entry.png when the variable is unset).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

SIZE = 1024
SS = 2  # supersample factor; draw at 2048, downscale for smooth edges
W = SIZE * SS


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(draw, w, h, top, bottom):
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=lerp(top, bottom, y / max(h - 1, 1)))


def rounded_polygon(draw, points, radius, fill):
    # Simple rounded-corner polygon via thick joints: draw filled polygon
    # plus circles at vertices to soften corners.
    draw.polygon(points, fill=fill)
    for x, y in points:
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=fill)


def heart(draw, cx, cy, s, fill):
    # A small heart centred at (cx, cy), size s.
    pts = []
    for t in range(0, 361, 2):
        import math
        a = math.radians(t)
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((cx + x * s / 16.0, cy - y * s / 16.0))
    draw.polygon(pts, fill=fill)


def soft_ellipse(layer, box, fill, blur):
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=fill)
    return layer.filter(ImageFilter.GaussianBlur(blur))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    img = Image.new("RGB", (W, W), (255, 233, 214))
    d = ImageDraw.Draw(img, "RGBA")

    # Warm peach background, lighter at the top.
    vertical_gradient(d, W, W, (255, 238, 222), (255, 205, 178))

    # Soft sun glow behind the kitten: one big ellipse, blurred hard so
    # no edge shows (a light blur left a visible grey ring).
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.18, W * 0.06, W * 0.82, W * 0.70], fill=(255, 250, 235, 150))
    img.paste(Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(220))), (0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    # Gentle bokeh dots, low alpha.
    for (bx, by, br, alpha) in [
        (0.12, 0.18, 0.035, 46), (0.86, 0.14, 0.028, 40), (0.90, 0.42, 0.04, 34),
        (0.08, 0.55, 0.03, 38), (0.82, 0.78, 0.032, 30), (0.16, 0.82, 0.026, 36),
    ]:
        d.ellipse([W * (bx - br), W * (by - br), W * (bx + br), W * (by + br)],
                  fill=(255, 255, 255, alpha))

    # Floor shadow under the box.
    d.ellipse([W * 0.20, W * 0.86, W * 0.80, W * 0.93], fill=(190, 120, 80, 70))

    # ---- Cardboard box (open, kitten popping out) ----
    # Box body.
    d.rounded_rectangle([W * 0.20, W * 0.62, W * 0.80, W * 0.90], radius=W * 0.02,
                        fill=(198, 152, 102), outline=(150, 105, 62), width=4)
    # Box front shading + tape strip.
    d.rounded_rectangle([W * 0.20, W * 0.62, W * 0.80, W * 0.90], radius=W * 0.02,
                        outline=(120, 82, 46), width=6)
    d.rectangle([W * 0.475, W * 0.62, W * 0.525, W * 0.90], fill=(172, 128, 82))
    # Box top rim (opening) and side flaps.
    d.polygon([(W * 0.20, W * 0.62), (W * 0.13, W * 0.56), (W * 0.30, W * 0.60)],
              fill=(214, 172, 120), outline=(150, 105, 62))
    d.polygon([(W * 0.80, W * 0.62), (W * 0.87, W * 0.56), (W * 0.70, W * 0.60)],
              fill=(214, 172, 120), outline=(150, 105, 62))
    d.ellipse([W * 0.20, W * 0.585, W * 0.80, W * 0.645], fill=(90, 58, 32))

    # ---- Kitten ----
    fur = (255, 178, 102)
    fur_dark = (232, 138, 66)
    cream = (255, 236, 210)

    # Ears (behind head).
    d.polygon([(W * 0.30, W * 0.42), (W * 0.33, W * 0.20), (W * 0.44, W * 0.36)],
              fill=fur, outline=fur_dark, width=4)
    d.polygon([(W * 0.70, W * 0.42), (W * 0.67, W * 0.20), (W * 0.56, W * 0.36)],
              fill=fur, outline=fur_dark, width=4)
    d.polygon([(W * 0.335, W * 0.375), (W * 0.35, W * 0.25), (W * 0.415, W * 0.335)],
              fill=(255, 170, 175))
    d.polygon([(W * 0.665, W * 0.375), (W * 0.65, W * 0.25), (W * 0.585, W * 0.335)],
              fill=(255, 170, 175))

    # Head: big round face with cheek fluff.
    d.ellipse([W * 0.27, W * 0.28, W * 0.73, W * 0.68], fill=fur, outline=fur_dark, width=4)
    d.ellipse([W * 0.33, W * 0.52, W * 0.67, W * 0.70], fill=cream)  # muzzle patch
    # Forehead stripes.
    for x0, x1 in [(0.44, 0.47), (0.49, 0.51), (0.53, 0.56)]:
        d.arc([W * x0, W * 0.27, W * x1, W * 0.40], start=200, end=340,
              fill=fur_dark, width=8)

    # Eyes: huge, glossy, dark brown with sparkles.
    for ex in (0.385, 0.615):
        d.ellipse([W * (ex - 0.055), W * 0.40, W * (ex + 0.055), W * 0.52],
                  fill=(58, 38, 26), outline=(255, 255, 255), width=3)
        d.ellipse([W * (ex - 0.018), W * 0.415, W * (ex + 0.022), W * 0.455],
                  fill=(255, 255, 255))
        d.ellipse([W * (ex + 0.028), W * 0.475, W * (ex + 0.042), W * 0.489],
                  fill=(255, 255, 255))

    # Nose + mouth.
    d.polygon([(W * 0.485, W * 0.545), (W * 0.515, W * 0.545), (W * 0.50, W * 0.575)],
              fill=(255, 130, 150))
    d.arc([W * 0.465, W * 0.565, W * 0.50, W * 0.60], start=10, end=170,
          fill=(120, 70, 50), width=5)
    d.arc([W * 0.50, W * 0.565, W * 0.535, W * 0.60], start=10, end=170,
          fill=(120, 70, 50), width=5)

    # Blush.
    d.ellipse([W * 0.315, W * 0.525, W * 0.375, W * 0.56], fill=(255, 150, 150, 90))
    d.ellipse([W * 0.625, W * 0.525, W * 0.685, W * 0.56], fill=(255, 150, 150, 90))

    # Whiskers.
    for side in (-1, 1):
        for k, (y0, y1) in enumerate([(0.545, 0.52), (0.565, 0.565), (0.585, 0.61)]):
            x0 = W * (0.50 + side * 0.10)
            x1 = W * (0.50 + side * (0.20 + 0.01 * k))
            d.line([(x0, W * y0), (x1, W * y1)], fill=(120, 85, 60, 200), width=4)

    # Paws draped over the box edge.
    for px in (0.36, 0.64):
        d.ellipse([W * (px - 0.055), W * 0.60, W * (px + 0.055), W * 0.70],
                  fill=fur, outline=fur_dark, width=4)
        for toe in (-0.025, 0.0, 0.025):
            d.line([(W * (px + toe), W * 0.665), (W * (px + toe), W * 0.695)],
                   fill=fur_dark, width=4)

    # ---- Yarn ball beside the box ----
    yx, yy, yr = W * 0.855, W * 0.845, W * 0.055
    d.ellipse([yx - yr, yy - yr, yx + yr, yy + yr], fill=(214, 72, 92),
              outline=(160, 40, 60), width=4)
    for a in (20, 70, 120, 170):
        import math
        r = yr * 0.92
        x0 = yx + r * math.cos(math.radians(a))
        y0 = yy + r * math.sin(math.radians(a))
        x1 = yx - r * math.cos(math.radians(a + 55))
        y1 = yy - r * math.sin(math.radians(a + 55))
        d.arc([yx - r, yy - r, yx + r, yy + r], start=a, end=a + 55,
              fill=(160, 40, 60), width=4)
    # Loose thread curling from the ball to the box.
    d.arc([W * 0.76, W * 0.82, W * 0.86, W * 0.92], start=300, end=90,
          fill=(160, 40, 60), width=4)

    # ---- Floating heart above the kitten ----
    heart(d, W * 0.78, W * 0.17, W * 0.045, (255, 120, 140))
    heart(d, W * 0.20, W * 0.24, W * 0.028, (255, 150, 165))

    # ---- "meow!" speech bubble (wider, text clear of the edges) ----
    bx0, by0, bx1, by1 = W * 0.075, W * 0.30, W * 0.255, W * 0.415
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=W * 0.02,
                        fill=(255, 255, 255, 235), outline=(230, 180, 150), width=4)
    d.polygon([(W * 0.225, by1 - 4), (W * 0.275, by1 + W * 0.03), (W * 0.255, by1 - 4)],
              fill=(255, 255, 255, 235))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                                  int(W * 0.042))
    except OSError:
        font = ImageFont.load_default()
    d.text((W * 0.165, W * 0.345), "meow!", fill=(120, 70, 50), font=font, anchor="mm")

    # Downscale to 1024x1024 for clean anti-aliased edges.
    img = img.resize((SIZE, SIZE), Image.LANCZOS)
    img.save(out_path, format="PNG", optimize=True)
    print(f"wrote {out_path} ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()
