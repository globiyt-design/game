"""Генератор новых ассетов для игры (спрайты, музыка, звуки).

Запуск (нужны Pillow и numpy):   python make_assets.py
Файлы уже сгенерированы и лежат в assets/, скрипт нужен только если хотите
перегенерировать или подправить ассеты.
"""
import math
import os
import wave

import numpy as np
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(BASE, "assets", "images")
SND = os.path.join(BASE, "assets", "sounds")
os.makedirs(IMG, exist_ok=True)
os.makedirs(SND, exist_ok=True)

OUT = (24, 22, 44, 255)  # цвет контура, как у старых спрайтов


# ----------------------------------------------------------------------------
# СПРАЙТЫ
# ----------------------------------------------------------------------------
def hexcol(c):
    return c if len(c) == 4 else (c[0], c[1], c[2], 255)


def from_map(rows, pal):
    w = max(len(r) for r in rows)
    img = Image.new("RGBA", (w, len(rows)), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        r = r.center(w, ".")
        for x, ch in enumerate(r):
            if ch != "." and ch in pal:
                img.putpixel((x, y), hexcol(pal[ch]))
    return img


def outline(img, col=OUT):
    w, h = img.size
    big = Image.new("RGBA", (w + 2, h + 2), (0, 0, 0, 0))
    big.paste(img, (1, 1))
    src = big.copy()
    for y in range(h + 2):
        for x in range(w + 2):
            if src.getpixel((x, y))[3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w + 2 and 0 <= ny < h + 2 and src.getpixel((nx, ny))[3] > 0:
                        big.putpixel((x, y), col)
                        break
    return big


def hstack(frames):
    w = sum(f.width for f in frames)
    h = max(f.height for f in frames)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x = 0
    for f in frames:
        out.paste(f, (x, 0))
        x += f.width
    return out


def make_ufo():
    pal = {"o": OUT, "g": (110, 225, 255), "G": (210, 250, 255), "b": (178, 188, 210),
           "d": (112, 122, 156), "y": (255, 225, 90), "r": (255, 90, 90)}
    rows = [
        "oooooooo",
        "ooggGGggggoo",
        "oggGGgggggggoo",
        "oooooooooooooooooo",
        "obbLbbbbLbbbbLbbbbbo",
        "oodddddddddddddddoo",
        "..oodddddddddddoo..",
    ]
    frames = []
    for c1, c2 in (("y", "r"), ("r", "y")):
        p = dict(pal)
        p["L"] = pal[c1]
        im = from_map(rows, p)
        # каждый второй огонёк — другого цвета
        for x in range(im.width):
            for y in range(im.height):
                if im.getpixel((x, y))[:3] == p["L"][:3] and (x // 4) % 2 == 0:
                    im.putpixel((x, y), hexcol(pal[c2]))
        frames.append(outline(im))
    hstack(frames).save(os.path.join(IMG, "ufo.png"))


def make_ghost():
    pal = {"w": (226, 236, 255), "s": (170, 188, 235), "E": (40, 30, 80), "m": (90, 60, 140)}
    top = [
        "..wwwwww..",
        ".wwwwwwwww",
        "wwwwwwwwww",
        "wwEEwwEEww",
        "wwEEwwEEww",
        "wwwwwwwwww",
        "wwwmmmmwww",
        "wwwwmmwwww",
        "swwwwwwwws",
        "swwwwwwwws",
    ]
    frames = []
    for bottom in (
        ["ww.ww.ww.w", "w...w...w."],
        [".ww.ww.ww.", ".w...w...w"],
    ):
        frames.append(outline(from_map(top + bottom, pal)))
    hstack(frames).save(os.path.join(IMG, "ghost.png"))


def make_saw():
    s = 26
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = (s - 1) / 2
    pts = []
    for i in range(16):
        ang = math.pi * 2 * i / 16
        r = 12.5 if i % 2 == 0 else 8.5
        pts.append((c + math.cos(ang) * r, c + math.sin(ang) * r))
    d.polygon(pts, fill=(196, 204, 220, 255))
    d.ellipse((c - 7, c - 7, c + 7, c + 7), fill=(150, 160, 185, 255))
    d.ellipse((c - 3, c - 3, c + 3, c + 3), fill=(60, 66, 90, 255))
    d.ellipse((c - 1, c - 1, c + 1, c + 1), fill=(230, 60, 60, 255))
    outline(img).save(os.path.join(IMG, "saw.png"))


def make_meteor():
    img = Image.new("RGBA", (14, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(2, 16), (11, 16), (7, 0)], fill=(230, 70, 40, 255))
    d.polygon([(4, 16), (9, 16), (7, 5)], fill=(255, 150, 40, 255))
    d.ellipse((1, 14, 12, 25), fill=(255, 140, 30, 255))
    d.ellipse((3, 16, 10, 23), fill=(255, 230, 110, 255))
    d.rectangle((5, 18, 6, 19), fill=(255, 255, 220, 255))
    outline(img).save(os.path.join(IMG, "meteor.png"))


def make_magnet():
    pal = {"r": (230, 60, 70), "R": (255, 120, 120), "w": (225, 230, 245), "g": (150, 160, 185)}
    rows = [
        "..rrrrrrrr..",
        ".rRRRrrrrrr.",
        "rrR......rrr",
        "rr........rr",
        "rr........rr",
        "rr........rr",
        "ww........ww",
        "gg........gg",
    ]
    outline(from_map(rows, pal)).save(os.path.join(IMG, "magnet.png"))


def make_platforms():
    # ЛЁД
    w, h = 120, 24
    ice = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ice)
    d.rectangle((0, 2, w - 1, 16), fill=(150, 214, 245, 255))
    d.rectangle((0, 2, w - 1, 5), fill=(236, 252, 255, 255))
    d.rectangle((0, 14, w - 1, 17), fill=(96, 160, 214, 255))
    for i in range(7):
        x = 6 + i * 17
        d.polygon([(x, 17), (x + 9, 17), (x + 4, 17 + 4 + (i * 5) % 4)], fill=(150, 214, 245, 255))
    for i in range(5):
        d.line([(14 + i * 24, 8), (22 + i * 24, 11)], fill=(255, 255, 255, 220), width=1)
    d.rectangle((0, 2, w - 1, 17), outline=(30, 60, 120, 255))
    ice.save(os.path.join(IMG, "plat_ice.png"))

    # ОБЛАКО
    cl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(cl)
    blobs = [(4, 8, 30, 22), (22, 2, 56, 20), (46, 0, 84, 20), (72, 4, 104, 20), (92, 8, 118, 22), (10, 10, 108, 23)]
    for b in blobs:
        d.ellipse(b, fill=(130, 160, 215, 255), outline=(60, 80, 140, 255))
    for b in blobs:
        d.ellipse((b[0] + 1, b[1] + 1, b[2] - 1, b[3] - 4), fill=(255, 255, 255, 255))
    d.rectangle((14, 14, 104, 19), fill=(255, 255, 255, 255))
    cl.save(os.path.join(IMG, "plat_cloud.png"))



def make_star():
    pal = {"y": (255, 214, 60), "Y": (255, 246, 170), "d": (240, 160, 30)}
    rows = [
        "....yy....",
        "....yy....",
        "...yYYy...",
        "yyyyYYyyyy",
        ".yyyYYyyy.",
        "..yyYYyy..",
        "...yyyy...",
        "..yyyyyy..",
        "..yyd.dyy.",
        ".yy....yy.",
    ]
    outline(from_map(rows, pal)).save(os.path.join(IMG, "star.png"))


def make_heart():
    pal = {"r": (232, 52, 78), "R": (255, 150, 170), "d": (170, 24, 52)}
    rows = [
        ".rrr..rrr.",
        "rRRrrrrrrr",
        "rRrrrrrrrr",
        "rrrrrrrrrd",
        ".rrrrrrrd.",
        "..rrrrrd..",
        "...rrrd...",
        "....rd....",
    ]
    outline(from_map(rows, pal)).save(os.path.join(IMG, "heart.png"))


def make_bee():
    pal = {"y": (255, 214, 60), "k": (40, 34, 50), "w": (215, 245, 255), "E": (20, 20, 30), "s": (120, 120, 140)}
    up = [
        "..wwww.....",
        ".wwwwww....",
        "..ykkyk....",
        ".ykkykkyE..",
        ".ykkykkyyy.",
        "..ykkykk.s.",
        "...yyyy....",
    ]
    down = [
        "...........",
        "...........",
        "..ykkyk....",
        ".ykkykkyE..",
        ".ykkykkyyy.",
        "..ykkykk.s.",
        "..wwwww....",
        ".wwwwwww...",
    ]
    hstack([outline(from_map(up, pal)), outline(from_map(down, pal))]).save(os.path.join(IMG, "bee.png"))


def make_sprites():
    make_ufo()
    make_ghost()
    make_saw()
    make_meteor()
    make_magnet()
    make_platforms()
    make_star()
    make_heart()
    make_bee()


# ----------------------------------------------------------------------------
# ЗВУК
# ----------------------------------------------------------------------------
SR = 22050
rng = np.random.default_rng(7)


def midi_f(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def wave_(kind, f, n, ph0=0.0):
    t = np.arange(n) / SR
    p = (f * t + ph0) % 1.0
    if kind == "sine":
        return np.sin(2 * np.pi * p)
    if kind == "square":
        return np.where(p < 0.5, 1.0, -1.0)
    if kind == "pulse":
        return np.where(p < 0.25, 1.0, -1.0)
    if kind == "tri":
        return 4 * np.abs(p - 0.5) - 1
    if kind == "saw":
        return 2 * p - 1
    return np.zeros(n)


def adsr(n, a=0.005, d=0.08, s=0.6, r=0.05):
    a_n, d_n, r_n = int(a * SR), int(d * SR), int(r * SR)
    e = np.ones(n) * s
    a_n = min(a_n, n)
    if a_n:
        e[:a_n] = np.linspace(0, 1, a_n)
    d_end = min(n, a_n + d_n)
    if d_end > a_n:
        e[a_n:d_end] = np.linspace(1, s, d_end - a_n)
    r_n = min(r_n, n)
    if r_n:
        e[n - r_n:] *= np.linspace(1, 0, r_n)
    return e


def put(buf, start_s, m, dur, kind, vol, **adsr_kw):
    n = int(dur * SR)
    st = int(start_s * SR)
    if st >= len(buf):
        return
    n = min(n, len(buf) - st)
    if n <= 0:
        return
    sig = wave_(kind, midi_f(m), n) * adsr(n, **adsr_kw) * vol
    buf[st:st + n] += sig


def drum_kick(buf, start_s, vol=0.6):
    n = int(0.18 * SR)
    t = np.arange(n) / SR
    f = 110 * np.exp(-t * 22) + 42
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18) * vol
    st = int(start_s * SR)
    n = min(n, len(buf) - st)
    if n > 0:
        buf[st:st + n] += sig[:n]


def drum_hat(buf, start_s, vol=0.15, open_=False):
    n = int((0.16 if open_ else 0.045) * SR)
    nz = rng.standard_normal(n)
    nz = np.diff(nz, prepend=0)  # грубый high-pass
    sig = nz * np.exp(-np.arange(n) / SR * (22 if open_ else 80)) * vol
    st = int(start_s * SR)
    n = min(n, len(buf) - st)
    if n > 0:
        buf[st:st + n] += sig[:n]


def drum_snare(buf, start_s, vol=0.3):
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n) * np.exp(-t * 26)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.5
    sig = (nz * 0.7 + tone) * vol
    st = int(start_s * SR)
    n = min(n, len(buf) - st)
    if n > 0:
        buf[st:st + n] += sig[:n]


CHORD = {"maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6)}
SCALES = {
    "major": (0, 2, 4, 7, 9),
    "minor": (0, 3, 5, 7, 10),
}


def make_track(name, bpm, tonic, mode, chords, cfg, seed):
    """8 тактов в размере 4/4, бесшовная петля."""
    r = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bar = beat * 4
    total = bar * 8
    L = int(total * SR)
    tail = SR
    music = np.zeros(L + tail)
    drums = np.zeros(L + tail)
    step = beat / 4  # шестнадцатая
    scale = [tonic + 12 + i for i in SCALES[mode]] + [tonic + 24 + i for i in SCALES[mode]]

    for b, (root, q) in enumerate(chords):
        t0 = b * bar
        tones = [root + i for i in CHORD[q]]

        # ПАД
        if cfg.get("pad"):
            for tn in tones:
                put(music, t0, tn, bar * 1.02, cfg["pad_kind"], cfg["pad"], a=0.25, d=0.4, s=0.7, r=0.3)

        # БАС
        bs = cfg["bass"]
        if bs == "root8":
            for k in range(8):
                put(music, t0 + k * beat / 2, root - 24, beat / 2 * 0.9, "tri", 0.30, a=0.004, d=0.06, s=0.7, r=0.04)
        elif bs == "root4":
            for k in range(4):
                put(music, t0 + k * beat, root - 24 + (12 if k == 3 else 0), beat * 0.85, "tri", 0.32, a=0.004, d=0.08, s=0.7, r=0.05)
        elif bs == "long":
            put(music, t0, root - 24, bar * 0.98, "sine", 0.34, a=0.05, d=0.2, s=0.8, r=0.2)
        elif bs == "drive":
            for k in range(16):
                m = root - 24 + (12 if k % 4 == 3 else 0)
                put(music, t0 + k * step * 1.0, m, step * 0.9, "saw", 0.16, a=0.003, d=0.04, s=0.6, r=0.02)
        elif bs == "octave":
            for k in range(8):
                put(music, t0 + k * beat / 2, root - 24 + (12 if k % 2 else 0), beat / 2 * 0.8, "square", 0.12, a=0.003, d=0.05, s=0.5, r=0.03)

        # АРПЕДЖИО
        ar = cfg["arp"]
        if ar:
            rate = cfg["arp_rate"]
            pattern = [0, 1, 2, 1] if cfg.get("arp_pat", "up") == "up" else [0, 2, 1, 2]
            n_steps = int(bar / rate)
            for k in range(n_steps):
                idx = pattern[k % 4] + (3 if (k // 4) % 2 and cfg.get("arp_hi") else 0)
                tn = tones[idx % 3] + 12 * (1 + idx // 3) + (12 if cfg.get("arp_hi") else 0)
                put(music, t0 + k * rate, tn, rate * 0.85, cfg["arp_kind"], ar, a=0.003, d=0.05, s=0.45, r=0.04)

        # МЕЛОДИЯ
        if cfg["lead"]:
            k = 0
            pos = 0.0
            while pos < bar - 1e-6:
                dur = beat * float(r.choice(cfg["lead_durs"]))
                dur = min(dur, bar - pos)
                if r.random() < cfg["lead_rest"]:
                    pos += dur
                    continue
                strong = abs((pos / beat) % 2) < 1e-6
                if strong:
                    cands = [t for t in scale if (t - root) % 12 in CHORD[q]] or scale
                else:
                    cands = scale
                m = int(r.choice(cands))
                put(music, t0 + pos, m + cfg.get("lead_oct", 0), dur * 0.92, cfg["lead_kind"], cfg["lead"], a=0.01, d=0.1, s=0.55, r=0.08)
                pos += dur

        # УДАРНЫЕ
        dr = cfg["drums"]
        if dr:
            for k in range(4):
                tb = t0 + k * beat
                if dr == 1 and k in (0, 2):
                    drum_kick(drums, tb, 0.55)
                if dr >= 2:
                    drum_kick(drums, tb, 0.6)
                if dr >= 1 and k in (1, 3) and cfg.get("snare", True):
                    drum_snare(drums, tb, 0.22)
                drum_hat(drums, tb + beat / 2, 0.13)
                if dr >= 2:
                    drum_hat(drums, tb, 0.08)
                    drum_hat(drums, tb + beat * 0.25, 0.06)
                    drum_hat(drums, tb + beat * 0.75, 0.06, open_=(k == 3))

    # эхо (делэй)
    if cfg.get("echo"):
        dly = int(beat * cfg["echo"] * SR)
        wet = np.zeros_like(music)
        for i in range(1, 4):
            sh = dly * i
            wet[sh:] += music[:-sh] * (0.38 ** i)
        music = music + wet

    mix = music + drums
    mix[:tail] += mix[L:L + tail]  # хвост загибаем в начало => бесшовность
    mix = mix[:L]
    mix = np.tanh(mix * 1.15)
    peak = np.max(np.abs(mix)) or 1
    mix = mix / peak * 0.8
    save_wav(os.path.join(SND, name), mix)


def save_wav(path, arr):
    data = np.clip(arr, -1, 1)
    pcm = (data * 32767).astype("<i2")
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def make_music():
    # 1. ЛУГА — бодрая мажорная
    make_track("zone_1.wav", 126, 60, "major",
               [(60, "maj"), (67, "maj"), (69, "min"), (65, "maj"), (60, "maj"), (67, "maj"), (65, "maj"), (67, "maj")],
               dict(pad=0.05, pad_kind="tri", bass="root8", arp=0.07, arp_rate=60 / 126 / 2, arp_kind="square",
                    lead=0.09, lead_kind="pulse", lead_durs=[0.5, 0.5, 1, 0.5], lead_rest=0.15, drums=1, echo=0.75), 11)
    # 2. ГОРЫ — величественная минорная
    make_track("zone_2.wav", 100, 62, "minor",
               [(62, "min"), (58, "maj"), (65, "maj"), (60, "maj"), (62, "min"), (58, "maj"), (60, "maj"), (62, "min")],
               dict(pad=0.07, pad_kind="saw", bass="long", arp=0.06, arp_rate=60 / 100 / 2, arp_kind="tri", arp_hi=True,
                    lead=0.10, lead_kind="tri", lead_durs=[1, 1, 2, 0.5, 0.5], lead_rest=0.2, drums=1, snare=False, echo=1.0), 22)
    # 3. НЕБО — лёгкая мечтательная
    make_track("zone_3.wav", 88, 67, "major",
               [(67, "maj"), (62, "maj"), (64, "min"), (60, "maj"), (67, "maj"), (62, "maj"), (60, "maj"), (62, "maj")],
               dict(pad=0.07, pad_kind="sine", bass="long", arp=0.08, arp_rate=60 / 88 / 2, arp_kind="sine", arp_hi=True,
                    lead=0.10, lead_kind="sine", lead_durs=[1, 1.5, 0.5, 2], lead_rest=0.25, lead_oct=0, drums=0, echo=1.5), 33)
    # 4. КОСМОС — пульсирующая, холодная
    make_track("zone_4.wav", 108, 57, "minor",
               [(57, "min"), (53, "maj"), (60, "maj"), (55, "maj"), (57, "min"), (53, "maj"), (55, "maj"), (52, "maj")],
               dict(pad=0.06, pad_kind="saw", bass="octave", arp=0.07, arp_rate=60 / 108 / 4, arp_kind="pulse", arp_pat="alt",
                    lead=0.08, lead_kind="saw", lead_durs=[0.5, 0.5, 1, 0.25, 0.25], lead_rest=0.3, drums=2, snare=True, echo=0.75), 44)
    # 5. ОРБИТА СОЛНЦА — напряжённая, быстрая
    make_track("zone_5.wav", 142, 64, "minor",
               [(64, "min"), (60, "maj"), (67, "maj"), (62, "maj"), (64, "min"), (60, "maj"), (62, "maj"), (59, "maj")],
               dict(pad=0.05, pad_kind="saw", bass="drive", arp=0.07, arp_rate=60 / 142 / 4, arp_kind="square", arp_pat="alt",
                    lead=0.10, lead_kind="pulse", lead_durs=[0.5, 0.25, 0.25, 1], lead_rest=0.12, lead_oct=0, drums=2, echo=0.5), 55)
    # МЕНЮ — спокойная
    make_track("menu.wav", 80, 60, "major",
               [(60, "maj"), (69, "min"), (65, "maj"), (67, "maj"), (60, "maj"), (69, "min"), (65, "maj"), (67, "maj")],
               dict(pad=0.08, pad_kind="tri", bass="long", arp=0.07, arp_rate=60 / 80 / 2, arp_kind="sine", arp_hi=True,
                    lead=0.09, lead_kind="tri", lead_durs=[1, 2, 1], lead_rest=0.3, drums=0, echo=1.0), 66)


# --- звуковые эффекты -------------------------------------------------------
def sweep(f0, f1, dur, kind="square", vol=0.5, decay=4.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * (t / dur)
    ph = np.cumsum(f) / SR
    p = ph % 1
    if kind == "square":
        w = np.where(p < 0.5, 1.0, -1.0)
    elif kind == "tri":
        w = 4 * np.abs(p - 0.5) - 1
    elif kind == "saw":
        w = 2 * p - 1
    else:
        w = np.sin(2 * np.pi * ph)
    return w * np.exp(-t * decay / dur) * vol


def noise(dur, vol=0.5, decay=5.0, smooth=0):
    n = int(dur * SR)
    nz = rng.standard_normal(n)
    if smooth:
        k = np.ones(smooth) / smooth
        nz = np.convolve(nz, k, mode="same") * 3
    return nz * np.exp(-np.arange(n) / n * decay) * vol


def concat(*parts, gap=0.0):
    g = np.zeros(int(gap * SR))
    out = []
    for p in parts:
        out.append(p)
        out.append(g)
    return np.concatenate(out)


def mix_at(*items):
    n = max(int(s * SR) + len(a) for s, a in items)
    out = np.zeros(n)
    for s, a in items:
        i = int(s * SR)
        out[i:i + len(a)] += a
    return out


def make_sfx():
    save_wav(os.path.join(SND, "djump.wav"), sweep(480, 1000, 0.16, "tri", 0.6, 5))
    save_wav(os.path.join(SND, "stomp.wav"), mix_at((0, noise(0.1, 0.5, 8)), (0, sweep(320, 90, 0.14, "square", 0.5, 5))))
    save_wav(os.path.join(SND, "gem.wav"), concat(sweep(1100, 1100, 0.07, "square", 0.4, 2), sweep(1650, 1650, 0.14, "square", 0.4, 4)))
    save_wav(os.path.join(SND, "magnet.wav"), sweep(300, 900, 0.35, "saw", 0.3, 2.5) * (0.6 + 0.4 * np.sin(np.arange(int(0.35 * SR)) / SR * 60)))
    save_wav(os.path.join(SND, "laser.wav"), sweep(1500, 160, 0.4, "saw", 0.45, 2.2))
    save_wav(os.path.join(SND, "warn.wav"), concat(sweep(880, 880, 0.07, "square", 0.3, 1.5), sweep(880, 880, 0.07, "square", 0.3, 1.5), gap=0.06))
    save_wav(os.path.join(SND, "meteor.wav"), noise(0.6, 0.6, 3, smooth=14))
    save_wav(os.path.join(SND, "rank.wav"), concat(*[sweep(midi_f(m), midi_f(m), 0.11, "square", 0.35, 2) for m in (72, 76, 79, 84)]))
    save_wav(os.path.join(SND, "win.wav"), concat(*[sweep(midi_f(m), midi_f(m), d, "square", 0.35, 1.5) for m, d in
                                                      ((72, 0.12), (72, 0.12), (72, 0.12), (76, 0.3), (74, 0.12), (79, 0.5))]))
    save_wav(os.path.join(SND, "gameover.wav"), concat(*[sweep(midi_f(m), midi_f(m) * 0.97, 0.2, "tri", 0.5, 2) for m in (67, 64, 60, 55)]))
    save_wav(os.path.join(SND, "star.wav"), concat(*[sweep(midi_f(m), midi_f(m), 0.07, "square", 0.3, 2) for m in (79, 83, 86, 91, 95)]))
    save_wav(os.path.join(SND, "heart.wav"), concat(sweep(midi_f(72), midi_f(72), 0.1, "tri", 0.5, 2), sweep(midi_f(79), midi_f(79), 0.22, "tri", 0.5, 3)))
    save_wav(os.path.join(SND, "pause.wav"), sweep(700, 500, 0.08, "square", 0.3, 3))


if __name__ == "__main__":
    make_sprites()
    make_sfx()
    make_music()
    print("OK: ассеты созданы в", os.path.join(BASE, "assets"))
