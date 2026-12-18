#!/usr/bin/env python3
"""Iron Dawn Horror Stories - story.txt -> vertical YouTube Short (video.mp4) + thumbnail.jpg

Two steps when using an ElevenLabs voice:
  python3 make_episode.py <dir> --script
      writes <dir>/narration.txt (the exact text to send to ElevenLabs) and prints its length.
  (save the ElevenLabs audio as <dir>/narration.mp3 and its word timings as <dir>/words.json)
  python3 make_episode.py <dir>
      renders. Uses narration.mp3 + words.json when both exist, otherwise the local Kokoro voice.

words.json: the ElevenLabs "words" list ([{"text","start","end"}, ...]) or any JSON that contains it.
Options: --voice <kokoro voice> (default am_fenrir), --max <seconds> (default 70)
"""
import os, re, sys, json, math, random, subprocess, difflib
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from art import INK, RED, CREAM, F_TITLE, font            # noqa: E402
from art_extra import scene_art                              # noqa: E402

VW, VH, FPS, SR = 1080, 1920, 30, 24000
SCENES = {"bunker", "radio", "trench", "screen", "walker", "tunnel", "end",
          "sea", "sky", "train", "ruins", "forest", "hospital"}
OUTRO = "The Night Operator... signing off."
HARD_MAX = 175
HOT = (255, 72, 48)
ART_Y = 360


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-2000:])
    return r


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def strip_tags(s):
    return re.sub(r"\s*\[[^\]]*\]\s*", " ", s).strip()


# ---------------------------------------------------------------- story
def parse(path):
    title, scene, sents = "", "bunker", []   # sents: (scene, raw sentence, para_end)
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("TITLE:"):
            title = line[6:].strip(); continue
        if line.startswith("SUBTITLE:"):
            continue
        m = re.fullmatch(r"\[(\w+)\]", line)
        if m and m.group(1).lower() in SCENES:
            scene = m.group(1).lower(); continue
        parts = [s for s in re.split(r"(?<=[.!?])\s+", line) if strip_tags(s)]
        for i, s in enumerate(parts):
            sents.append((scene, s.strip(), i == len(parts) - 1))
    sents.append(("END", OUTRO, True))
    return title, sents


def narration_text(sents):
    out = []
    for _, s, pend in sents:
        out.append(s + ("\n\n" if pend else " "))
    return "".join(out).strip() + "\n"


def tokens_of(sents):
    toks = []   # (display word, scene, sentence idx)
    for i, (sc, s, _) in enumerate(sents):
        for w in strip_tags(s).split():
            toks.append([w, sc, i, None, None])
    return toks


# ---------------------------------------------------------------- voice
def find_words(obj):
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "start" in obj[0] and "text" in obj[0]:
        return obj
    if isinstance(obj, dict):
        for v in obj.values():
            r = find_words(v)
            if r:
                return r
    if isinstance(obj, list):
        for v in obj:
            r = find_words(v)
            if r:
                return r
    return None


def load_audio(path):
    wav = path + ".wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), wav])
    a, _ = sf.read(wav, dtype="float32")
    return a


def kokoro_voice(sents, voice):
    from voicefx import pace
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(HERE, "kokoro-v1.0.onnx"), os.path.join(HERE, "voices-v1.0.bin"))
    audio, words, t = [np.zeros(int(SR * 0.15))], [], 0.15
    for sc, s, pend in sents:
        clean = strip_tags(s)
        sp, pause = pace(clean)
        a, _ = k.create(clean, voice=voice, speed=sp, lang="en-us")
        nz = np.nonzero(np.abs(a) > 0.01)[0]
        lead = nz[0] / SR if len(nz) else 0
        dur = (nz[-1] / SR if len(nz) else len(a) / SR) - lead
        ws = clean.split()
        weights = np.array([len(w) + 2 for w in ws], float)
        edges = np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * dur
        for j, w in enumerate(ws):
            words.append({"text": w, "start": t + lead + edges[j], "end": t + lead + edges[j + 1]})
        if pend:
            pause += 0.25
        audio += [a, np.zeros(int(SR * pause))]
        t += len(a) / SR + int(SR * pause) / SR
    return np.concatenate(audio).astype(np.float32), words


def align(toks, words):
    words = [w for w in words if w.get("type", "word") == "word" and norm(w["text"])]
    a = [norm(t[0]) for t in toks]
    b = [norm(w["text"]) for w in words]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            toks[blk.a + k][3] = float(words[blk.b + k]["start"])
            toks[blk.a + k][4] = float(words[blk.b + k]["end"])
    # interpolate gaps
    known = [i for i, t in enumerate(toks) if t[3] is not None]
    if not known:
        raise SystemExit("Could not align word timings to the story text.")
    for i, t in enumerate(toks):
        if t[3] is None:
            prev = max([k for k in known if k < i], default=None)
            nxt = min([k for k in known if k > i], default=None)
            s = toks[prev][4] if prev is not None else 0.0
            e = toks[nxt][3] if nxt is not None else s + 0.4 * (i - (prev or 0) + 1)
            lo = prev if prev is not None else -1
            hi = nxt if nxt is not None else len(toks)
            f = (i - lo) / (hi - lo)
            t[3] = s + (e - s) * f
            t[4] = t[3] + max(0.15, (e - s) / (hi - lo))
    return toks


# ---------------------------------------------------------------- audio mix
def ambience(n, seed=1):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    drone = 0.5 * np.sin(2 * np.pi * 49 * t) + 0.35 * np.sin(2 * np.pi * 73.4 * t + 1.3) + 0.15 * np.sin(2 * np.pi * 51.3 * t)
    drone *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)
    brown = np.cumsum(rng.standard_normal(n)); brown -= np.convolve(brown, np.ones(2400) / 2400, mode="same")
    brown /= (np.abs(brown).max() + 1e-9)
    crackle = np.zeros(n)
    idx = rng.choice(n, size=max(1, n // (SR * 2)), replace=False)
    crackle[idx] = rng.uniform(-1, 1, len(idx))
    crackle = np.convolve(crackle, np.exp(-np.arange(400) / 60), mode="same")
    amb = 0.55 * drone + 0.35 * brown + 0.2 * crackle
    return amb / (np.abs(amb).max() + 1e-9)


def boom(dur=2.5):
    t = np.arange(int(SR * dur)) / SR
    f = 55 * np.exp(-t * 0.8) + 28
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    n = np.random.default_rng(3).standard_normal(len(t)) * np.exp(-t * 9) * 0.3
    return (s + n) / 1.3


def riser(dur=3.0):
    t = np.arange(int(SR * dur)) / SR
    f = 120 + 900 * (t / dur) ** 2
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / dur) ** 2 * 0.5
    n = np.random.default_rng(5).standard_normal(len(t)) * (t / dur) ** 3 * 0.25
    return s + n


def mix_audio(voice, scene_starts, outro_start, work):
    src = os.path.join(work, "v.wav"); dst = os.path.join(work, "v_fx.wav")
    sf.write(src, voice, SR)
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
         "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,aecho=0.8:0.7:45|90:0.18|0.10,volume=1.1",
         "-ar", str(SR), "-ac", "1", dst])
    v, _ = sf.read(dst, dtype="float32")
    n = len(v) + int(SR * 1.2)
    v = np.pad(v, (0, n - len(v)))
    out = v * 0.95 + ambience(n) * 0.075
    for s in scene_starts[1:]:
        b = boom(); i = int(s * SR); j = min(n, i + len(b))
        out[i:j] += b[: j - i] * 0.33
    r = riser(); i = max(0, int(outro_start * SR) - len(r)); out[i:i + len(r)] += r[: n - i] * 0.12
    b = boom(); i = int(outro_start * SR); j = min(n, i + len(b)); out[i:j] += b[: j - i] * 0.4
    fade = np.minimum(1, (n - np.arange(n)) / (SR * 0.8))
    out *= fade
    out /= max(1.0, np.abs(out).max() / 0.97)
    return out.astype(np.float32)


# ---------------------------------------------------------------- visuals
def prep_scene(name, seed):
    land = scene_art(name if name != "END" else "bunker", seed)
    sq = land.crop((420, 0, 1500, 1080)).resize((1300, 1300), Image.BICUBIC)
    bg = land.resize((int(1920 * 1.9), int(1080 * 1.9))).crop((int(1920 * 1.9 / 2 - 540), 0, int(1920 * 1.9 / 2 + 540), 1920))
    bg = bg.filter(ImageFilter.GaussianBlur(28))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    return sq, bg


def wrap(text, f, maxw, d):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def caption_groups(toks):
    groups, cur = [], []
    for i, t in enumerate(toks):
        if t[1] == "END":
            break
        cur.append(i)
        end_sent = i + 1 >= len(toks) or toks[i + 1][2] != t[2]
        if len(cur) >= 3 or end_sent or re.search(r"[,;:]$", t[0]):
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    return groups


def render_3d(spans, work, fps=FPS, w=720, h=1280):
    """Render the 3D scene frames with three.js in headless Chromium. Returns the frame folder or None."""
    out = os.path.join(work, "frames3d")
    job = {"fps": fps, "width": w, "height": h, "outDir": out,
           "scenes": [{"name": ("end" if n == "END" else n), "seed": i * 7 + 3, "start": s0, "end": s1} for n, s0, s1, i in spans]}
    import shutil
    shutil.rmtree(out, ignore_errors=True)
    jp = os.path.join(work, "job3d.json"); json.dump(job, open(jp, "w"))
    script = os.path.join(HERE, "render3d", "render.js")
    if not os.path.exists(os.path.join(HERE, "render3d", "node_modules", "three")):
        print("3D: three.js not installed (cd pipeline/render3d && npm install) - using 2D art")
        return None
    r = subprocess.run(["node", script, jp], cwd=os.path.join(HERE, "render3d"))
    if r.returncode != 0:
        print("3D render failed - using 2D art")
        return None
    return out


class Renderer:
    def __init__(self, title, toks, scene_spans, total, frames3d=None):
        self.title, self.toks, self.spans, self.total = title, toks, scene_spans, total
        self.f3d = frames3d
        g = np.zeros((VH, 1, 1), np.float32)
        ys = np.arange(VH)
        g[:, 0, 0] = np.clip((ys - 1180) / 500, 0, 1) * 0.72 + np.clip((330 - ys) / 330, 0, 1) * 0.55
        self.shade = 1 - g
        self.f_cap = font(F_TITLE, 118)
        self.f_top = font(F_TITLE, 58)
        self.f_ttl = font(F_TITLE, 44)
        self.cache = {}
        self.groups = caption_groups(toks)
        rng = np.random.default_rng(9)
        self.grain = [rng.integers(-7, 8, (VH // 2, VW // 2, 1), dtype=np.int16).repeat(2, 0).repeat(2, 1) for _ in range(6)]
        yy = np.linspace(-1, 1, VH)[:, None]; xx = np.linspace(-1, 1, VW)[None, :]
        self.vig = np.clip(1.2 - 0.5 * (xx ** 2 + (yy * 0.8) ** 2), 0.3, 1)[..., None].astype(np.float32)
        self.scan = (1 - 0.06 * ((np.arange(VH) // 3) % 2))[:, None, None].astype(np.float32)
        top = Image.new("RGBA", (VW, 330), (0, 0, 0, 0))
        d = ImageDraw.Draw(top)
        d.rectangle([110, 120, VW - 110, 205], fill=RED + (255,))
        d.text((VW // 2, 162), "THE NIGHT OPERATOR", font=self.f_top, fill=CREAM, anchor="mm")
        for i, ln in enumerate(wrap(title.upper(), self.f_ttl, 900, d)[:2]):
            d.text((VW // 2, 252 + i * 50), ln, font=self.f_ttl, fill=(215, 200, 170), anchor="mm",
                   stroke_width=3, stroke_fill=(0, 0, 0))
        self.top = top

    def scene_at(self, t):
        cur = self.spans[0]
        for sp in self.spans:
            if t >= sp[1]:
                cur = sp
        return cur

    def frame(self, t, fi):
        name, s0, s1, idx = self.scene_at(t)
        if self.f3d:
            return self.frame3d(t, fi, name, s0, idx)
        key = (name, idx)
        if key not in self.cache:
            self.cache = {k: v for k, v in self.cache.items() if k[1] >= idx - 1}
            self.cache[key] = prep_scene(name, idx * 13 + 5)
        sq, bg = self.cache[key]
        p = min(1.0, max(0.0, (t - s0) / max(0.5, s1 - s0)))
        zoom = 1.0 + 0.16 * (p * p * (3 - 2 * p))      # slow push-in
        size = 1300 / zoom / 1.04          # always leave a margin for drift and shake
        dx = math.sin(idx * 2.1) * (1300 - size) * 0.3 * p
        shake = 6 * math.sin(t * 37) * math.sin(t * 5.3) if (t - s0) < 0.6 and idx > 0 else 0
        half = size / 2
        cx = min(1300 - half, max(half, 650 + dx + shake))
        cy = min(1300 - half, max(half, 650 + math.sin(t * 0.9) * 6 + shake))
        box = (cx - half, cy - half, cx + half, cy + half)
        art = sq.resize((1080, 1080), Image.BILINEAR, box=box)
        img = bg.copy()
        # soft-edge the art square into the blurred background
        if not hasattr(self, "mask"):
            m = Image.new("L", (1080, 1080), 0)
            ImageDraw.Draw(m).rectangle([0, 70, 1080, 1010], fill=255)
            self.mask = m.filter(ImageFilter.GaussianBlur(45))
        img.paste(art, (0, ART_Y), self.mask)
        img.paste(self.top, (0, 0), self.top)
        d = ImageDraw.Draw(img)
        if name == "END":
            self.end_card(d, t - s0)
        else:
            self.caption(d, t)
        arr = np.asarray(img, dtype=np.float32)
        flick = 1.0 - (0.10 if random.Random(fi // 2).random() < 0.06 else 0) - 0.03 * math.sin(t * 11)
        if idx > 0 and 0 <= t - s0 < 0.12:
            arr = arr * 0.4 + np.array([255, 40, 30], np.float32) * 0.6 * (1 - (t - s0) / 0.12)
        arr = arr * self.vig * self.scan * flick
        arr = arr.astype(np.int16) + self.grain[fi % len(self.grain)]
        if idx > 0 and t - s0 < 0.25:           # RGB split glitch at cuts
            arr[..., 0] = np.roll(arr[..., 0], 14, axis=1)
            arr[..., 2] = np.roll(arr[..., 2], -14, axis=1)
        return np.clip(arr, 0, 255).astype(np.uint8)

    def frame3d(self, t, fi, name, s0, idx):
        fp = os.path.join(self.f3d, f"f{fi:05d}.jpg")
        if not os.path.exists(fp):
            fp = os.path.join(self.f3d, sorted(os.listdir(self.f3d))[-1])
        base = Image.open(fp).convert("RGB").resize((VW, VH), Image.BICUBIC)
        arr = np.asarray(base, dtype=np.float32) * self.shade
        img = Image.fromarray(arr.astype(np.uint8))
        img.paste(self.top, (0, 0), self.top)
        d = ImageDraw.Draw(img)
        if name == "END":
            self.end_card(d, t - s0)
        else:
            self.caption(d, t)
        arr = np.asarray(img, dtype=np.float32)
        flick = 1.0 - (0.08 if random.Random(fi // 2).random() < 0.05 else 0)
        if idx > 0 and 0 <= t - s0 < 0.1:
            arr = arr * 0.5 + np.array([255, 40, 30], np.float32) * 0.5 * (1 - (t - s0) / 0.1)
        arr = arr * self.vig * flick
        arr = arr.astype(np.int16) + self.grain[fi % len(self.grain)]
        if idx > 0 and t - s0 < 0.2:
            arr[..., 0] = np.roll(arr[..., 0], 12, axis=1)
            arr[..., 2] = np.roll(arr[..., 2], -12, axis=1)
        return np.clip(arr, 0, 255).astype(np.uint8)

    def caption(self, d, t):
        g = None
        for grp in self.groups:
            if self.toks[grp[0]][3] - 0.05 <= t:
                g = grp
        if g is None:
            return
        if t > self.toks[g[-1]][4] + 0.9:
            return
        words = [(self.toks[i][0].upper(), self.toks[i][3] <= t + 0.02 and t < (self.toks[i + 1][3] if i + 1 < len(self.toks) else 1e9)) for i in g]
        f = self.f_cap
        lines, cur = [], []
        for w in words:
            test = " ".join(x[0] for x in cur + [w])
            if cur and d.textlength(test, font=f) > 960:
                lines.append(cur); cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(cur)
        age = t - self.toks[g[0]][3]
        lift = int(max(0, 1 - age / 0.12) * 30)
        lh = 132
        y0 = 1560 - lh * len(lines) // 2 + lift
        for li, ln in enumerate(lines):
            full = " ".join(x[0] for x in ln)
            x = VW / 2 - d.textlength(full, font=f) / 2
            y = y0 + li * lh
            for w, hot in ln:
                d.text((x + 6, y + 8), w, font=f, fill=(0, 0, 0))
                d.text((x, y), w, font=f, fill=HOT if hot else CREAM, stroke_width=7, stroke_fill=(0, 0, 0))
                x += d.textlength(w + " ", font=f)

    def end_card(self, d, dt):
        a = min(1, dt / 0.4)
        f = font(F_TITLE, 150)
        col = tuple(int(c * a) for c in CREAM)
        d.text((VW // 2, 1470), "SIGNING OFF", font=f, fill=col, anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0))
        d.text((VW // 2, 1610), "NEW BROADCAST EVERY NIGHT", font=font(F_TITLE, 56),
               fill=tuple(int(c * a) for c in HOT), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))


def thumbnail(title, out, still=None):
    if still and os.path.exists(still):
        img = Image.open(still).convert("RGB").resize((VW, VH), Image.BICUBIC)
        img = ImageEnhance.Brightness(img).enhance(1.25)
    else:
        land = scene_art("radio", 3)
        sq = land.crop((420, 0, 1500, 1080))
        bg = land.resize((int(1920 * 1.9), int(1080 * 1.9))).crop((int(1920 * 1.9 / 2 - 540), 0, int(1920 * 1.9 / 2 + 540), 1920))
        img = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(28))).enhance(0.45)
        img.paste(sq, (0, 300))
    d = ImageDraw.Draw(img)
    d.rectangle([110, 120, VW - 110, 205], fill=RED)
    d.text((VW // 2, 162), "THE NIGHT OPERATOR", font=font(F_TITLE, 58), fill=CREAM, anchor="mm")
    f = font(F_TITLE, 150)
    lines = wrap(title.upper(), f, 980, d)
    y0 = 1500 - 160 * len(lines) // 2
    for i, ln in enumerate(lines):
        d.text((VW // 2, y0 + i * 160), ln, font=f, fill=CREAM if i % 2 == 0 else HOT, anchor="mm",
               stroke_width=8, stroke_fill=(0, 0, 0))
    img.convert("RGB").save(out, quality=90)


# ---------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    ep = os.path.abspath(args[0])
    voice = args[args.index("--voice") + 1] if "--voice" in args else "am_fenrir"
    soft_max = float(args[args.index("--max") + 1]) if "--max" in args else 70
    title, sents = parse(os.path.join(ep, "story.txt"))
    if "--script" in args:
        txt = narration_text(sents)
        open(os.path.join(ep, "narration.txt"), "w").write(txt)
        print(f"narration.txt written: {len(txt)} characters, {len(txt.split())} words")
        return
    work = os.path.join(ep, "work"); os.makedirs(work, exist_ok=True)
    mp3, wj = os.path.join(ep, "narration.mp3"), os.path.join(ep, "words.json")
    if os.path.exists(mp3) and os.path.exists(wj):
        print("voice: ElevenLabs narration.mp3")
        voice_arr = load_audio(mp3)
        words = find_words(json.load(open(wj)))
        if not words:
            raise SystemExit("words.json has no word timings")
    else:
        print(f"voice: Kokoro {voice}")
        voice_arr, words = kokoro_voice(sents, voice)
    toks = align(tokens_of(sents), words)
    total_voice = len(voice_arr) / SR
    if total_voice > HARD_MAX or total_voice > soft_max:
        raise SystemExit(f"Too long: {total_voice:.0f}s of narration (limit {min(HARD_MAX, soft_max):.0f}s). Shorten the story.")
    # scene spans
    spans, last = [], None
    for t in toks:
        if t[1] != last:
            spans.append([t[1], 0.0 if not spans else t[3] - 0.15, None, len(spans)])
            last = t[1]
    outro_start = spans[-1][1]
    audio = mix_audio(voice_arr, [s[1] for s in spans], outro_start, work)
    total = len(audio) / SR
    for i, s in enumerate(spans):
        s[2] = spans[i + 1][1] if i + 1 < len(spans) else total
    spans = [tuple(s) for s in spans]
    sf.write(os.path.join(work, "mix.wav"), audio, SR)

    frames3d = None if "--2d" in args else render_3d(spans, work)
    r = Renderer(title, toks, spans, total, frames3d)
    nframes = int(math.ceil(total * FPS))
    tmp = os.path.join(ep, "video.tmp.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VW}x{VH}",
                          "-r", str(FPS), "-i", "-", "-i", os.path.join(work, "mix.wav"),
                          "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                          "-maxrate", "5M", "-bufsize", "10M", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", tmp],
                         stdin=subprocess.PIPE)
    for fi in range(nframes):
        p.stdin.write(r.frame(fi / FPS, fi).tobytes())
        if fi % 300 == 0:
            print(f"frame {fi}/{nframes}", flush=True)
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg failed")
    os.replace(tmp, os.path.join(ep, "video.mp4"))
    still = None
    if frames3d:
        s0, s1 = spans[0][1], spans[0][2]
        still = os.path.join(frames3d, f"f{int((s0 + s1) / 2 * FPS):05d}.jpg")
    thumbnail(title, os.path.join(ep, "thumbnail.jpg"), still)
    print("DONE", round(total, 1), "seconds")


if __name__ == "__main__":
    main()
