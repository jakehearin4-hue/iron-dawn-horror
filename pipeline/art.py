"""Scene art for Iron Dawn Horror (procedural propaganda-poster style)."""
import math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
INK = (14, 12, 11)
RED = (168, 28, 22)
DRED = (92, 14, 12)
CREAM = (232, 220, 192)
GREEN = (96, 220, 140)
STEEL = (44, 42, 40)
F_TITLE = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- art
def poster_bg(seed):
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    # radial red glow ("war sun")
    cx, cy = W // 2 + rnd.randint(-200, 200), int(H * 0.42)
    for r in range(900, 0, -12):
        t = r / 900
        col = tuple(int(INK[i] * t + DRED[i] * (1 - t) * 0.9) for i in range(3))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    # propaganda rays
    for k in range(18):
        a0 = k * (2 * math.pi / 18)
        a1 = a0 + math.pi / 36
        pts = [(cx, cy), (cx + 2400 * math.cos(a0), cy + 2400 * math.sin(a0)),
               (cx + 2400 * math.cos(a1), cy + 2400 * math.sin(a1))]
        d.polygon(pts, fill=(30, 12, 11))
    d.ellipse([cx - 230, cy - 230, cx + 230, cy + 230], fill=RED)
    return img, d, (cx, cy)


def ground(d, y, jag=40, seed=0, col=INK):
    rnd = random.Random(seed)
    pts = [(0, H)]
    x = 0
    while x <= W:
        pts.append((x, y + rnd.randint(-jag, jag)))
        x += rnd.randint(40, 120)
    pts += [(W, y), (W, H)]
    d.polygon(pts, fill=col)


def wire(d, y, seed=0):
    rnd = random.Random(seed)
    xs = list(range(60, W, 210))
    for x in xs:
        d.line([(x, y + 60), (x + rnd.randint(-15, 15), y - 90)], fill=INK, width=10)
    for k in range(3):
        pts = [(x, y - 70 + k * 35 + rnd.randint(-12, 12)) for x in range(0, W + 40, 40)]
        d.line(pts, fill=INK, width=4)
        for (x, yy) in pts[::2]:
            d.line([(x - 10, yy - 10), (x + 10, yy + 10)], fill=INK, width=3)
            d.line([(x - 10, yy + 10), (x + 10, yy - 10)], fill=INK, width=3)


def scene_art(name, seed):
    img, d, (cx, cy) = poster_bg(seed)
    if name == "bunker":
        ground(d, 760, seed=seed)
        d.polygon([(560, 790), (700, 560), (1220, 560), (1360, 790)], fill=STEEL)
        d.rectangle([760, 630, 1160, 668], fill=(5, 5, 5))
        d.rectangle([760, 642, 1160, 656], fill=GREEN)
        d.text((W // 2, 740), "9", font=font(F_TITLE, 90), fill=RED, anchor="mm")
        d.line([(1250, 560), (1290, 330)], fill=INK, width=8)
        d.line([(1240, 380), (1340, 360)], fill=INK, width=6)
    elif name == "radio":
        d.rounded_rectangle([520, 330, 1400, 860], 30, fill=STEEL)
        d.rounded_rectangle([580, 390, 1340, 620], 16, fill=(6, 18, 10))
        pts = [(600 + x, 505 + 70 * math.sin(x / 23.0 + seed) * math.sin(x / 140.0)) for x in range(0, 720, 4)]
        d.line(pts, fill=GREEN, width=5)
        for i, x in enumerate([680, 960, 1240]):
            d.ellipse([x - 70, 660, x + 70, 800], fill=INK)
            d.ellipse([x - 52, 678, x + 52, 782], fill=(70, 66, 60))
            a = seed + i
            d.line([(x, 730), (x + 45 * math.cos(a), 730 + 45 * math.sin(a))], fill=RED, width=8)
        d.line([(1300, 330), (1420, 120)], fill=INK, width=10)
    elif name == "trench":
        ground(d, 640, jag=60, seed=seed)
        wire(d, 640, seed)
        for k, x in enumerate([340, 820, 1500]):
            d.rectangle([x, 520 - k * 20, x + 18, 650], fill=INK)
            d.rectangle([x - 40, 520 - k * 20, x + 58, 540 - k * 20], fill=INK)
    elif name == "screen":
        d.rounded_rectangle([560, 260, 1360, 880], 60, fill=STEEL)
        d.rounded_rectangle([620, 320, 1300, 760], 80, fill=(4, 16, 8))
        for k, y in enumerate(range(360, 740, 46)):
            ln = random.Random(seed + k).randint(180, 560)
            d.rectangle([680, y, 680 + ln, y + 16], fill=GREEN if k % 3 else RED)
        for x in [720, 960, 1200]:
            d.ellipse([x - 30, 790, x + 30, 850], fill=INK)
    elif name == "walker":
        ground(d, 860, jag=20, seed=seed)
        body = [(760, 360), (1160, 360), (1220, 470), (700, 470)]
        d.polygon(body, fill=INK)
        d.rectangle([900, 300, 1040, 360], fill=INK)
        d.ellipse([948, 318, 992, 352], fill=RED)
        d.line([(1150, 420), (1420, 380)], fill=INK, width=26)
        for (hx, kx, fx) in [(780, 640, 700), (900, 820, 860), (1040, 1120, 1080), (1160, 1300, 1240)]:
            d.line([(hx, 470), (kx, 650), (fx, 860)], fill=INK, width=30, joint="curve")
        for k in range(5):
            d.ellipse([1180 + k * 30, 250 - k * 50, 1240 + k * 50, 300 - k * 40], fill=(40, 34, 32))
    elif name == "tunnel":
        img = Image.new("RGB", (W, H), INK)
        d = ImageDraw.Draw(img)
        for k in range(14):
            t = k / 14
            w2, h2 = int(1100 * (1 - t) + 80), int(800 * (1 - t) + 60)
            c = tuple(int(STEEL[i] * (1 - t) + DRED[i] * t) for i in range(3))
            d.rectangle([W // 2 - w2 // 2, H // 2 - h2 // 2, W // 2 + w2 // 2, H // 2 + h2 // 2], outline=c, width=14)
        d.rectangle([W // 2 - 40, H // 2 - 30, W // 2 + 40, H // 2 + 30], fill=RED)
        d.ellipse([360, 120, 420, 180], fill=(255, 210, 120))
        d.line([(390, 0), (390, 120)], fill=(60, 56, 50), width=4)
    else:  # end / fallback
        ground(d, 820, seed=seed)
    # vignette
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse([-300, -250, W + 300, H + 250], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(220))
    img = Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), v)
    return img


