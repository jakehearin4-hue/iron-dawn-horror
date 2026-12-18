"""Extra scenes: sea, sky, train, ruins, forest, hospital."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from art import W, H, INK, RED, DRED, CREAM, GREEN, STEEL, poster_bg, ground, scene_art as base_scene

EXTRA = {"sea", "sky", "train", "ruins", "forest", "hospital"}


def _vignette(img):
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse([-300, -250, W + 300, H + 250], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(220))
    return Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), v)


def scene_art(name, seed):
    if name not in EXTRA:
        return base_scene(name, seed)
    rnd = random.Random(seed)
    img, d, (cx, cy) = poster_bg(seed)
    if name == "sea":
        for k in range(9):
            y = 640 + k * 50
            pts = [(x, y + 14 * math.sin(x / (60 + k * 9) + k + seed)) for x in range(0, W + 20, 20)]
            d.line(pts, fill=(30 + k * 2, 14, 13), width=6)
        d.polygon([(0, 700)] + [(x, 690 + 8 * math.sin(x / 90)) for x in range(0, W + 1, 40)] + [(W, H), (0, H)], fill=INK)
        d.polygon([(700, 660), (840, 560), (1060, 575), (1240, 660)], fill=INK)  # island
        for x in [860, 940, 1020]:
            d.line([(x, 590), (x + 20, 470)], fill=INK, width=8)
            for a in range(5):
                d.line([(x + 20, 470), (x + 20 + 70 * math.cos(a * 1.1 + 3.6), 470 + 40 * math.sin(a * 1.1 + 3.6))], fill=INK, width=6)
    elif name == "sky":
        ground(d, 950, jag=15, seed=seed)
        d.ellipse([560, 300, 1360, 520], fill=INK)  # airship
        d.rectangle([860, 520, 1060, 570], fill=INK)
        d.polygon([(1340, 410), (1460, 320), (1460, 500)], fill=INK)
        for k in range(6):
            d.rectangle([880 + k * 30, 532, 896 + k * 30, 552], fill=(255, 200, 110))
        for _ in range(60):
            x, y = rnd.randint(0, W), rnd.randint(0, 260)
            d.ellipse([x, y, x + 4, y + 4], fill=CREAM)
    elif name == "train":
        ground(d, 820, jag=10, seed=seed)
        d.line([(0, 812), (W, 812)], fill=(60, 56, 52), width=8)
        for k in range(4):
            x0 = 120 + k * 440
            d.rectangle([x0, 560, x0 + 410, 790], fill=INK)
            for j in range(4):
                d.rectangle([x0 + 30 + j * 95, 600, x0 + 90 + j * 95, 660], fill=(255, 196, 100) if (k + j) % 3 else DRED)
            for wx in [x0 + 70, x0 + 340]:
                d.ellipse([wx - 36, 770, wx + 36, 842], fill=STEEL)
        for k in range(6):
            d.ellipse([140 - k * 10, 480 - k * 60, 240 + k * 30, 560 - k * 50], fill=(40, 34, 32))
    elif name == "ruins":
        ground(d, 860, jag=30, seed=seed)
        x = 80
        while x < W - 100:
            w, h = rnd.randint(140, 260), rnd.randint(250, 560)
            pts = [(x, 860), (x, 860 - h)]
            for s in range(4):
                pts.append((x + w * (s + 1) / 4, 860 - h + rnd.randint(-60, 80)))
            pts.append((x + w, 860))
            d.polygon(pts, fill=INK)
            for wy in range(860 - h + 80, 820, 90):
                for wx in range(x + 20, x + w - 40, 60):
                    if rnd.random() < 0.3:
                        d.rectangle([wx, wy, wx + 26, wy + 40], fill=(255, 190, 90) if rnd.random() < 0.3 else DRED)
            x += w + rnd.randint(20, 90)
    elif name == "forest":
        ground(d, 900, jag=10, seed=seed)
        for k in range(22):
            x = rnd.randint(-40, W)
            w = rnd.randint(18, 50)
            d.rectangle([x, 0, x + w, 910], fill=INK)
            for b in range(3):
                by = rnd.randint(150, 700)
                d.line([(x + w // 2, by), (x + w // 2 + rnd.choice([-1, 1]) * rnd.randint(80, 180), by - rnd.randint(40, 120))], fill=INK, width=8)
        d.ellipse([W // 2 - 14, 560, W // 2 - 2, 572], fill=RED)
        d.ellipse([W // 2 + 10, 560, W // 2 + 22, 572], fill=RED)
    elif name == "hospital":
        img = Image.new("RGB", (W, H), (18, 16, 15))
        d = ImageDraw.Draw(img)
        for k in range(5):
            x = 160 + k * 340
            d.rectangle([x, 640, x + 260, 700], fill=(200, 192, 170))
            d.rectangle([x, 700, x + 12, 820], fill=STEEL)
            d.rectangle([x + 248, 700, x + 260, 820], fill=STEEL)
            d.rectangle([x, 600, x + 20, 700], fill=STEEL)
        d.polygon([(W // 2 - 60, 0), (W // 2 + 60, 0), (W // 2 + 520, H), (W // 2 - 520, H)], fill=(36, 30, 26))
        d.ellipse([W // 2 - 40, 30, W // 2 + 40, 90], fill=(255, 220, 150))
        d.rectangle([880, 300, 1040, 360], fill=RED)
        d.rectangle([935, 245, 985, 415], fill=RED)
    return _vignette(img)
