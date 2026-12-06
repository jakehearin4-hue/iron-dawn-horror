#!/usr/bin/env python3
"""Iron Dawn Horror Stories - turn a story.txt into a narrated YouTube video + thumbnail.

story.txt format:
  TITLE: ...
  SUBTITLE: ...
  [scene]      (one of: bunker radio trench screen walker tunnel end)
  Paragraph lines...

Usage: python3 make_episode.py <episode_dir> [voice]
Outputs in <episode_dir>: video.mp4, thumbnail.jpg
"""
import os, re, sys, math, random, subprocess, shutil
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 30
SR = 24000
INK = (14, 12, 11)
RED = (168, 28, 22)
DRED = (92, 14, 12)
CREAM = (232, 220, 192)
GREEN = (96, 220, 140)
STEEL = (44, 42, 40)
FONTS = "/usr/share/fonts/truetype/google-fonts/ofl"
F_TITLE = f"{FONTS}/anton/Anton-Regular.ttf"
F_CAP = None
for c in [f"{FONTS}/firasans/FiraSans-Bold.ttf", f"{FONTS}/firasans/FiraSans-SemiBold.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
    if os.path.exists(c):
        F_CAP = c; break


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- parsing
def parse(path):
    title, sub, scene, items = "", "", "bunker", []
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("TITLE:"):
            title = line[6:].strip(); continue
        if line.startswith("SUBTITLE:"):
            sub = line[9:].strip(); continue
        m = re.fullmatch(r"\[(\w+)\]", line)
        if m:
            scene = m.group(1); items.append(("break", scene)); continue
        for s in re.split(r"(?<=[.!?])\s+", line):
            if s.strip():
                items.append(("say", scene, s.strip()))
        items.append(("para", scene))
    return title, sub, items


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


def wrap(text, f, maxw, draw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def caption_frame(bg, text):
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    f = font(F_CAP, 54)
    lines = wrap(text, f, 1500, d)
    lh = 70
    y0 = H - 110 - lh * len(lines)
    d.rectangle([0, y0 - 30, W, H], fill=(0, 0, 0, 170))
    d.rectangle([0, y0 - 30, W, y0 - 24], fill=RED + (255,))
    for i, ln in enumerate(lines):
        d.text((W // 2, y0 + i * lh + 30), ln, font=f, fill=CREAM, anchor="mm")
    return img


def title_card(title, sub, seed=7, thumb=False):
    img = scene_art("radio" if thumb else "bunker", seed)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 90 if thumb else 185))
    words = title.upper().split()
    f = font(F_TITLE, 190 if thumb else 150)
    lines = wrap(" ".join(words), f, 1700, d)
    lh = 200 if thumb else 160
    y0 = H // 2 - lh * len(lines) // 2 - (20 if thumb else 60)
    for i, ln in enumerate(lines):
        y = y0 + i * lh + lh // 2
        d.text((W // 2 + 8, y + 8), ln, font=f, fill=(0, 0, 0, 255), anchor="mm")
        d.text((W // 2, y), ln, font=f, fill=CREAM if i % 2 == 0 else RED, anchor="mm",
               stroke_width=6 if thumb else 0, stroke_fill=(0, 0, 0))
    if not thumb:
        d.rectangle([W // 2 - 520, y0 + lh * len(lines) + 30, W // 2 + 520, y0 + lh * len(lines) + 38], fill=RED)
        d.text((W // 2, y0 + lh * len(lines) + 90), sub.upper(), font=font(F_TITLE, 50), fill=CREAM, anchor="mm")
    else:
        d.rectangle([60, 60, 600, 150], fill=RED)
        d.text((330, 105), "IRON DAWN HORROR", font=font(F_TITLE, 56), fill=CREAM, anchor="mm")
    return img


# ---------------------------------------------------------------- audio
def ambience(n, seed=1):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    drone = 0.5 * np.sin(2 * np.pi * 55 * t) + 0.35 * np.sin(2 * np.pi * 82.4 * t + 1.3)
    drone *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t)
    noise = rng.standard_normal(n)
    brown = np.cumsum(noise); brown -= np.convolve(brown, np.ones(2400) / 2400, mode="same")
    brown /= (np.abs(brown).max() + 1e-9)
    crackle = np.zeros(n)
    idx = rng.choice(n, size=max(1, n // (SR * 2)), replace=False)
    crackle[idx] = rng.uniform(-1, 1, len(idx))
    crackle = np.convolve(crackle, np.exp(-np.arange(400) / 60), mode="same")
    amb = 0.55 * drone + 0.35 * brown + 0.25 * crackle
    return amb / (np.abs(amb).max() + 1e-9)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-2000:])


def encode_still(png, dur, out, fade_in=False, fade_out=False):
    vf = f"format=yuv420p,loop=-1:1,trim=duration={dur:.3f},noise=alls=6:allf=t"
    if fade_in:
        vf += ",fade=t=in:st=0:d=1.2"
    if fade_out:
        vf += f",fade=t=out:st={max(0, dur - 1.5):.3f}:d=1.5"
    tmp = out.replace(".mp4", ".tmp.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", png, "-vf", vf,
         "-c:v", "libx264", "-crf", "23", "-maxrate", "6M", "-bufsize", "12M", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp])
    os.replace(tmp, out)


VW, VH = 1080, 1920   # YouTube Shorts (vertical)
ART_Y = 330           # art square sits here
MAX_SECONDS = 175     # Shorts must be 3 minutes or less


def art_square(scene, seed):
    land = scene_art(scene, seed)
    return land.crop(((W - 1080) // 2, 0, (W - 1080) // 2 + 1080, 1080))


def vertical_base(art, title):
    img = Image.new("RGB", (VW, VH), INK)
    img.paste(art, (0, ART_Y))
    d = ImageDraw.Draw(img, "RGBA")
    # fade art edges into black
    for i in range(120):
        a = int(255 * (1 - i / 120))
        d.line([(0, ART_Y + i), (VW, ART_Y + i)], fill=(0, 0, 0, a))
        d.line([(0, ART_Y + 1079 - i), (VW, ART_Y + 1079 - i)], fill=(0, 0, 0, a))
    d.rectangle([90, 120, VW - 90, 210], fill=RED)
    d.text((VW // 2, 165), "THE NIGHT OPERATOR", font=font(F_TITLE, 62), fill=CREAM, anchor="mm")
    t = font(F_TITLE, 46)
    lines = wrap(title.upper(), t, 900, d)[:2]
    for i, ln in enumerate(lines):
        d.text((VW // 2, 255 + i * 52), ln, font=t, fill=(200, 190, 165), anchor="mm")
    return img


def vertical_caption(base, text):
    img = base.copy()
    d = ImageDraw.Draw(img, "RGBA")
    f = font(F_CAP, 66)
    lines = wrap(text, f, 900, d)
    lh = 84
    y0 = 1500 - lh * len(lines) // 2
    for i, ln in enumerate(lines):
        y = y0 + i * lh + lh // 2
        d.text((VW // 2 + 4, y + 4), ln, font=f, fill=(0, 0, 0, 255), anchor="mm")
        d.text((VW // 2, y), ln, font=f, fill=CREAM, anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    return img


def vertical_title(title, sub, art):
    img = vertical_base(art, "")
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, ART_Y, VW, ART_Y + 1080], fill=(0, 0, 0, 120))
    f = font(F_TITLE, 120)
    lines = wrap(title.upper(), f, 960, d)
    lh = 130
    y0 = 1450 - lh * len(lines) // 2
    for i, ln in enumerate(lines):
        y = y0 + i * lh + lh // 2
        d.text((VW // 2 + 6, y + 6), ln, font=f, fill=(0, 0, 0), anchor="mm")
        d.text((VW // 2, y), ln, font=f, fill=CREAM if i % 2 == 0 else RED, anchor="mm")
    if sub:
        d.text((VW // 2, y0 + lh * len(lines) + 60), sub.upper(), font=font(F_TITLE, 44), fill=CREAM, anchor="mm")
    return img


HOST_INTRO = [
    "This is the Night Operator.",
]
HOST_OUTRO = [
    "If your radio crackles after midnight... don't answer it.",
    "Night Operator. Signing off.",
]


def radio(a, work):
    """Old field-radio sound for the host segments."""
    src, dst = os.path.join(work, "r_in.wav"), os.path.join(work, "r_out.wav")
    sf.write(src, a, SR)
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
         "highpass=f=300,lowpass=f=3200,acrusher=bits=10:mix=0.25,volume=1.6", "-ar", str(SR), dst])
    b, _ = sf.read(dst, dtype="float32")
    return b.mean(axis=1) if b.ndim > 1 else b


# ---------------------------------------------------------------- main
def main():
    ep = os.path.abspath(sys.argv[1])
    voice = sys.argv[2] if len(sys.argv) > 2 else "am_fenrir"
    title, sub, items = parse(os.path.join(ep, "story.txt"))
    sys.path.insert(0, HERE)
    from voicefx import pace
    work = os.path.join(ep, "work"); os.makedirs(work, exist_ok=True)
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(HERE, "kokoro-v1.0.onnx"), os.path.join(HERE, "voices-v1.0.bin"))

    # timeline: list of (scene, caption_text or None, audio array)
    segs = []
    def speak(lines):
        out = []
        for ln in lines:
            sp, p = pace(ln)
            a, _ = k.create(ln, voice=voice, speed=sp, lang="en-us")
            out += [a, np.zeros(int(SR * p))]
        return np.concatenate(out)

    host_in = HOST_INTRO + [f"Tonight's broadcast... {title}."]
    segs.append(("TITLE", None, np.concatenate([np.zeros(int(SR * 0.3)), radio(speak(host_in), work), np.zeros(int(SR * 0.6))])))
    for it in items:
        if it[0] == "say":
            sp, p = pace(it[2])
            a, _ = k.create(it[2], voice=voice, speed=sp, lang="en-us")
            segs.append((it[1], it[2], np.concatenate([a, np.zeros(int(SR * p))])))
        elif it[0] == "para" and segs and segs[-1][1]:
            s = segs[-1]; segs[-1] = (s[0], s[1], np.concatenate([s[2], np.zeros(int(SR * 0.45))]))
        elif it[0] == "break" and len(segs) > 1:
            s = segs[-1]; segs[-1] = (s[0], s[1], np.concatenate([s[2], np.zeros(int(SR * 0.6))]))
    segs.append(("END", None, np.concatenate([np.zeros(int(SR * 0.6)), radio(speak(HOST_OUTRO), work), np.zeros(int(SR * 1.5))])))

    total = sum(len(x[2]) for x in segs) / SR
    if total > MAX_SECONDS:
        raise SystemExit(f"Too long for a Short: {total:.0f}s (max {MAX_SECONDS}s). Shorten the story.")
    # frame-accurate durations (round to frames, keep audio in sync)
    voice_track, files, bgs = [], [], {}
    for i, (scene, cap, a) in enumerate(segs):
        nf = max(1, round(len(a) / SR * FPS))
        n = int(nf * SR / FPS)
        a = np.pad(a, (0, max(0, n - len(a))))[:n]
        voice_track.append(a)
        png = os.path.join(work, f"f{i:03d}.png")
        if scene == "TITLE":
            vertical_title(title, "", art_square("radio", 3)).save(png)
        elif scene == "END":
            vertical_title("Signing off", "New broadcast every night", art_square("bunker", 7)).save(png)
        else:
            if scene not in bgs:
                bgs[scene] = vertical_base(art_square(scene, seed=len(bgs) * 13 + 5), title)
            vertical_caption(bgs[scene], cap).save(png)
        out = os.path.join(work, f"s{i:03d}.mp4")
        encode_still(png, nf / FPS, out, fade_in=(i == 0), fade_out=(i == len(segs) - 1))
        files.append(out)
        print(f"segment {i+1}/{len(segs)}", flush=True)

    voice_arr = np.concatenate(voice_track).astype(np.float32)
    if len(voice_arr) / SR > MAX_SECONDS:
        raise SystemExit(f"Too long for a Short: {len(voice_arr)/SR:.0f}s (max {MAX_SECONDS}s). Shorten the story.")
    amb = ambience(len(voice_arr)) * 0.09
    fade = np.minimum(1, np.arange(len(amb)) / (SR * 2)) * np.minimum(1, (len(amb) - np.arange(len(amb))) / (SR * 2))
    mix = voice_arr * 0.95 + amb * fade
    mix /= max(1.0, np.abs(mix).max() / 0.97)
    sf.write(os.path.join(work, "mix.wav"), mix, SR)

    with open(os.path.join(work, "list.txt"), "w") as fh:
        for f in files:
            fh.write(f"file '{f}'\n")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "list.txt"),
         "-c", "copy", os.path.join(work, "silent.mp4")])
    tmp = os.path.join(ep, "video.tmp.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(work, "silent.mp4"), "-i", os.path.join(work, "mix.wav"),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-shortest", "-movflags", "+faststart", tmp])
    os.replace(tmp, os.path.join(ep, "video.mp4"))
    vertical_title(title, "", art_square("radio", 3)).convert("RGB").save(
        os.path.join(ep, "thumbnail.jpg"), quality=90)
    print("DONE", len(mix) / SR, "seconds")


if __name__ == "__main__":
    main()
