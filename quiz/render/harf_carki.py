"""Harf Çarkı — dikey Shorts/Reels (1080x1920, 30 fps), TV yarışması kalitesinde.
Çark döner → bir harfte durur → cevabı o harfle başlayan soru → cevap kutuları tek tek döner → cevap + bilgi.

Tur verisi: {"harf": "K", "soru": "...", "cevap": "KIZILIRMAK", "bilgi": "..."}
Kullanım: python quiz/render/harf_carki.py tur.json out.mp4 [--lang tr] [--kare 3,7,12]
Statik katmanlar bir kez, 2x çözünürlükte çizilip küçültülür; kare başına yalnızca döndürme/ölçekleme/bindirme (OpenCV, uint8).
"""
import json, math, os, random, subprocess, sys, wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda p: os.path.join(HERE, "..", "..", "assets", p)
W, H, FPS, SR = 1080, 1920, 30, 44100
F_BOLD, F_REG, F_ANTON = A("Outfit-Bold.ttf"), A("Outfit-Regular.ttf"), A("fonts/Anton-Regular.ttf")
NAVY = (16, 33, 92)
ORANGE, GOLD = (255, 107, 26), (255, 196, 61)
WHITE, SOFT = (255, 255, 255), (200, 210, 240)
LEVELS = {"kolay": ("KOLAY", "EASY", (34, 197, 94), 1), "orta": ("ORTA", "MEDIUM", (245, 180, 20), 2),
          "zor": ("ZOR", "HARD", (239, 68, 68), 3), "uzman": ("UZMAN", "EXPERT", (168, 85, 247), 4)}
REVEAL = {"kolay": (lambda n: n - 2, 1.0), "orta": (lambda n: round(n * 0.5), 1.3),
          "zor": (lambda n: round(n * 0.34), 1.5), "uzman": (lambda n: 1, 1.8)}   # (açılacak harf sayısı (ilk harf hariç), aralık)
PALETTE = [(255, 107, 26), (37, 84, 235), (16, 185, 160), (226, 52, 120), (245, 180, 20), (124, 58, 237)]
ALFABE = {"tr": list("ABCÇDEFGHIİJKLMNOÖPRSŞTUÜVYZ"), "en": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
TXT = {"tr": {"brand": "QUIZ MAKİNESİ", "title": "HARF ÇARKI", "hook": "Çark hangi harfte duracak?", "letter": "{h} harfi!",
              "chip": "{h} ile başlıyor", "think": "BİLDİN Mİ?", "last": "SON 3 SANİYE", "ans": "Cevap", "end": "Kaçıncı harfte bildin?", "end2": "Yorumlara yaz"},
       "en": {"brand": "QUIZ MACHINE", "title": "LETTER WHEEL", "hook": "Where will the wheel stop?", "letter": "Letter {h}!",
              "chip": "Starts with {h}", "think": "GOT IT?", "last": "LAST 3 SECONDS", "ans": "The answer is", "end": "How many letters did you need?",
              "end2": "Tell us in the comments"}}

D = 900                 # çark diski çapı
RIM = 56                # altın çerçeve kalınlığı
G = D + 2 * RIM + 40    # çark grubunun kare boyutu
SS = 2                  # statik çizimlerde süper örnekleme

_fc = {}
def font(p, s):
    k = (p, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(p, s)
    return _fc[k]


def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3
def ease_back(x, s=1.7):
    x = min(max(x, 0.0), 1.0) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def up(s, lang): return s.replace("i", "İ").replace("ı", "I").upper() if lang == "tr" else s.upper()


def wrap(d, text, f, maxw):
    out, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not line: line = t
        else: out.append(line); line = w
    if line: out.append(line)
    return out


def to_np(im):
    a = np.asarray(im.convert("RGBA")); return np.ascontiguousarray(a[:, :, [2, 1, 0, 3]])


def comp(frame, L, x, y, k=1.0):
    if k <= 0.003: return frame
    h, w = L.shape[:2]; x, y = int(x), int(y); FH, FW = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(FW, x + w), min(FH, y + h)
    if x1 <= x0 or y1 <= y0: return frame
    sub = L[y0 - y:y1 - y, x0 - x:x1 - x]
    al = sub[:, :, 3:4].astype(np.float32) * (min(k, 1.0) / 255.0)
    roi = frame[y0:y1, x0:x1]
    roi[:] = (roi * (1 - al) + sub[:, :, :3] * al).astype(np.uint8)
    return frame


def add_glow(frame, L, x, y):
    h, w = L.shape[:2]; x, y = int(x), int(y); FH, FW = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(FW, x + w), min(FH, y + h)
    if x1 <= x0 or y1 <= y0: return frame
    frame[y0:y1, x0:x1] = cv2.add(frame[y0:y1, x0:x1], np.ascontiguousarray(L[y0 - y:y1 - y, x0 - x:x1 - x]))
    return frame


def scaled(L, s):
    if abs(s - 1) < 1e-3: return L
    h, w = L.shape[:2]; nw, nh = max(1, int(w * s)), max(1, int(h * s))
    return cv2.resize(L, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)


def gradient_text(text, f, c_top, c_bot, stroke=0, glow=None):
    tmp = ImageDraw.Draw(Image.new("L", (1, 1))); l, t, r, b = tmp.textbbox((0, 0), text, font=f, stroke_width=stroke)
    pad = 40; w, h = r - l + 2 * pad, b - t + 2 * pad
    mask = Image.new("L", (w, h), 0); ImageDraw.Draw(mask).text((pad - l, pad - t), text, font=f, fill=255)
    g = np.linspace(0, 1, h)[:, None, None]; col = (np.array(c_top) * (1 - g) + np.array(c_bot) * g).repeat(w, 1)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if glow:
        gm = mask.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.75)); im.paste(Image.new("RGBA", (w, h), glow + (255,)), (0, 0), gm)
    if stroke:
        sm = Image.new("L", (w, h), 0); ImageDraw.Draw(sm).text((pad - l, pad - t), text, font=f, fill=255, stroke_width=stroke)
        im.paste(Image.new("RGBA", (w, h), (60, 20, 0, 255)), (0, 0), sm)
    im.paste(Image.fromarray(col.astype(np.uint8), "RGB").convert("RGBA"), (0, 0), mask)
    return im


# ---------- arka plan ----------
def make_bg(seed=3):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); g = yy / H
    top, bot = np.array((58, 16, 12), np.float32), np.array((24, 6, 5), np.float32)  # BGR
    img = top * (1 - g[..., None]) + bot * g[..., None]
    rr = np.hypot(xx - 540, (yy - 830) / 1.05)
    img += np.clip(1 - rr / 950, 0, 1)[..., None] ** 2 * np.array((130, 55, 30), np.float32)
    img += np.clip(1 - rr / 560, 0, 1)[..., None] ** 2 * np.array((25, 70, 135), np.float32)
    img += np.clip(1 - np.hypot(xx - 540, (yy - 1600) * 3.2) / 760, 0, 1)[..., None] ** 2 * np.array((95, 45, 25), np.float32)
    rng = np.random.default_rng(seed); bok = np.zeros((H // 2, W // 2, 3), np.float32)
    for _ in range(50):
        x, y, r = rng.uniform(0, W / 2), rng.uniform(0, H / 2), rng.uniform(6, 34)
        col = [(90, 170, 255), (255, 150, 90), (160, 220, 255)][rng.integers(3)]; a = rng.uniform(0.08, 0.3)
        cv2.circle(bok, (int(x), int(y)), int(r), tuple(float(c) * a for c in col), -1, cv2.LINE_AA)
    img += cv2.resize(cv2.GaussianBlur(bok, (0, 0), 5), (W, H))
    v = np.clip(1 - np.hypot((xx - 540) / 900, (yy - 960) / 1300), 0, 1); img *= (0.5 + 0.5 * v)[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def make_rays(n=18, size=420):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) - size / 2
    th = np.arctan2(xx, -yy); r = np.hypot(xx, yy) / (size / 2)
    w = (np.cos(th * n) * 0.5 + 0.5) ** 6 * np.clip(1 - r, 0, 1) ** 1.3
    return cv2.GaussianBlur(np.stack([w * 60, w * 52, w * 46], -1).astype(np.float32), (0, 0), 3)


# ---------- çark ----------
def make_disc(letters):
    S = D * SS; c = S / 2; R = S / 2 - 2; n = len(letters); step = 360 / n
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) - c
    th = (np.degrees(np.arctan2(xx, -yy)) + 360 + step / 2) % 360; idx = (th // step).astype(int)
    r = np.hypot(xx, yy) / R
    base = np.array(PALETTE, np.float32)[idx % len(PALETTE)]
    local = (th % step) / step
    shade = 1.2 - 0.45 * r ** 1.4 - 0.12 * np.abs(local - 0.5) * 2
    shade *= 1 - 0.35 * np.clip((r - 0.94) / 0.06, 0, 1)
    rgb = np.clip(base * shade[..., None], 0, 255); alpha = np.clip((1 - r) * R, 0, 1) * 255
    im = Image.fromarray(np.dstack([rgb, alpha]).astype(np.uint8), "RGBA"); d = ImageDraw.Draw(im)
    for i in range(n):
        a = math.radians(i * step - step / 2 - 90)
        d.line((c + R * 0.16 * math.cos(a), c + R * 0.16 * math.sin(a), c + R * 0.985 * math.cos(a), c + R * 0.985 * math.sin(a)),
               fill=(255, 226, 150, 255), width=3 * SS)
        px, py = c + R * 0.95 * math.cos(a), c + R * 0.95 * math.sin(a); pr = 7 * SS
        d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(255, 240, 200, 255), outline=(140, 90, 10, 255), width=2 * SS)
    f = font(F_ANTON, 64 * SS)
    for i, L in enumerate(letters):
        ang = i * step; a = math.radians(ang - 90); rr = R * 0.80
        t = Image.new("RGBA", (160 * SS, 160 * SS), (0, 0, 0, 0)); td = ImageDraw.Draw(t)
        td.text((83 * SS, 84 * SS), L, font=f, fill=(0, 0, 0, 110), anchor="mm"); td.text((80 * SS, 80 * SS), L, font=f, fill=WHITE, anchor="mm")
        t = t.rotate(-ang, resample=Image.BICUBIC)
        im.alpha_composite(t, (int(c + rr * math.cos(a) - t.width / 2), int(c + rr * math.sin(a) - t.height / 2)))
    return to_np(im.resize((D, D), Image.LANCZOS))


def make_frame_static():
    S = G * SS; c = S / 2; Ro = (D / 2 + RIM) * SS; Ri = D / 2 * SS
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) - c; r = np.hypot(xx, yy); th = np.arctan2(yy, xx)
    u = np.clip((r - Ri) / (Ro - Ri), 0, 1)
    metal = 0.62 + 0.38 * np.cos(th + 2.3) + 0.25 * np.sin(u * np.pi) - 0.18 * np.abs(u - 0.5) * 2
    rgba = np.zeros((S, S, 4), np.float32); rgba[..., :3] = np.clip(np.array(GOLD, np.float32) * np.clip(metal, 0.35, 1.35)[..., None], 0, 255)
    rgba[..., 3] = ((r >= Ri - SS) & (r <= Ro)) * 255 * np.clip((Ro - r) / SS, 0, 1)
    im = Image.fromarray(rgba.astype(np.uint8), "RGBA"); d = ImageDraw.Draw(im)
    for rr_, col, wdt in ((Ro - SS, (120, 70, 0, 255), 3), (Ri, (110, 60, 0, 255), 4)):
        d.ellipse((c - rr_, c - rr_, c + rr_, c + rr_), outline=col, width=wdt * SS)
    dm = Image.new("L", (S, S), 0); ImageDraw.Draw(dm).ellipse((c - Ri, c - Ri, c + Ri, c + Ri), fill=255); dma = np.asarray(dm, np.float32) / 255
    gl = Image.new("L", (S, S), 0); ImageDraw.Draw(gl).ellipse((c - Ri * 0.95, c - Ri * 1.05, c + Ri * 0.45, c - Ri * 0.05), fill=58)
    gl = Image.fromarray((np.asarray(gl.filter(ImageFilter.GaussianBlur(40 * SS)), np.float32) * dma).astype(np.uint8))
    im.alpha_composite(Image.merge("RGBA", (Image.new("L", (S, S), 255),) * 3 + (gl,)))
    sh = Image.new("L", (S, S), 0); ImageDraw.Draw(sh).ellipse((c - Ri, c - Ri, c + Ri, c + Ri), outline=150, width=22 * SS)
    sh = Image.fromarray((np.asarray(sh.filter(ImageFilter.GaussianBlur(10 * SS)), np.float32) * dma).astype(np.uint8))
    im.alpha_composite(Image.merge("RGBA", (Image.new("L", (S, S), 0),) * 3 + (sh,)))
    hr = int(D * 0.135 * SS); d = ImageDraw.Draw(im)
    d.ellipse((c - hr - 12 * SS, c - hr - 12 * SS, c + hr + 12 * SS, c + hr + 12 * SS), fill=(255, 210, 90, 255), outline=(130, 80, 0, 255), width=3 * SS)
    m = Image.open(A("mascot.png")).convert("RGBA").resize((2 * hr, 2 * hr), Image.LANCZOS); im.alpha_composite(m, (int(c - hr), int(c - hr)))
    return to_np(im.resize((G, G), Image.LANCZOS))


def make_shadow():
    S = G + 200; im = Image.new("L", (S, S), 0); c = S / 2; R = D / 2 + RIM
    ImageDraw.Draw(im).ellipse((c - R, c - R + 40, c + R, c + R + 40), fill=200)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(38))); return np.dstack([np.zeros_like(a)] * 3 + [a])


def bulb_sprites():
    def b(on):
        s = 90 * SS; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); c = s / 2
        if on:
            g = Image.new("L", (s, s), 0); ImageDraw.Draw(g).ellipse((c - 30 * SS, c - 30 * SS, c + 30 * SS, c + 30 * SS), fill=190)
            im.paste(Image.new("RGBA", (s, s), (255, 230, 150, 255)), (0, 0), g.filter(ImageFilter.GaussianBlur(12 * SS)))
        d = ImageDraw.Draw(im); r = 11 * SS
        d.ellipse((c - r, c - r, c + r, c + r), fill=(255, 252, 230, 255) if on else (150, 110, 50, 255), outline=(110, 70, 0, 255), width=SS)
        d.ellipse((c - r * 0.45, c - r * 0.6, c - r * 0.05, c - r * 0.2), fill=(255, 255, 255, 220 if on else 90))
        return to_np(im.resize((90, 90), Image.LANCZOS))
    return b(False), b(True)


def make_pointer():
    s = 170 * SS; im = Image.new("RGBA", (s, int(s * 1.25)), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = s / 2
    pts = [(c, 150 * SS), (c - 58 * SS, 30 * SS), (c, 6 * SS), (c + 58 * SS, 30 * SS)]
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).polygon([(x + 6 * SS, y + 10 * SS) for x, y in pts], fill=150)
    im.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(8 * SS)))
    d.polygon(pts, fill=(130, 80, 0, 255))
    d.polygon([(c, 136 * SS), (c - 46 * SS, 32 * SS), (c, 14 * SS), (c + 46 * SS, 32 * SS)], fill=GOLD + (255,))
    d.polygon([(c, 136 * SS), (c - 46 * SS, 32 * SS), (c, 14 * SS)], fill=(255, 226, 140, 255))
    d.ellipse((c - 18 * SS, 30 * SS, c + 18 * SS, 66 * SS), fill=(226, 52, 80, 255), outline=(255, 255, 255, 255), width=3 * SS)
    return to_np(im.resize((170, int(170 * 1.25)), Image.LANCZOS))


# ---------- kartlar ----------
def letter_card(h, size=300):
    s = size * SS; im = Image.new("RGBA", (s + 80 * SS, s + 80 * SS), (0, 0, 0, 0)); o = 40 * SS
    g = Image.new("L", im.size, 0); ImageDraw.Draw(g).rounded_rectangle((o, o, o + s, o + s), 46 * SS, fill=200)
    im.paste(Image.new("RGBA", im.size, (255, 170, 40, 255)), (0, 0), g.filter(ImageFilter.GaussianBlur(22 * SS)))
    yy = np.linspace(0, 1, s)[:, None, None]; col = (np.array((255, 222, 120)) * (1 - yy) + np.array((230, 140, 10)) * yy).repeat(s, 1)
    m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, s - 1, s - 1), 46 * SS, fill=255)
    im.paste(Image.fromarray(col.astype(np.uint8)).convert("RGBA"), (o, o), m); d = ImageDraw.Draw(im)
    d.rounded_rectangle((o + 10 * SS, o + 10 * SS, o + s - 10 * SS, o + s - 10 * SS), 38 * SS, outline=(255, 248, 220, 255), width=4 * SS)
    f = font(F_ANTON, int(s * 0.66))
    d.text((o + s / 2 + 4 * SS, o + s / 2 + 8 * SS), h, font=f, fill=(120, 50, 0, 150), anchor="mm")
    d.text((o + s / 2, o + s / 2), h, font=f, fill=WHITE, anchor="mm", stroke_width=3 * SS, stroke_fill=(150, 70, 0))
    return to_np(im.resize((im.width // SS, im.height // SS), Image.LANCZOS))


def glass_panel(w, h, accent=ORANGE):
    s = SS; im = Image.new("RGBA", ((w + 60) * s, (h + 60) * s), (0, 0, 0, 0)); o = 30 * s
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).rounded_rectangle((o, o + 14 * s, o + w * s, o + h * s + 14 * s), 38 * s, fill=170)
    im.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(18 * s)))
    yy = np.linspace(0, 1, h * s)[:, None, None]
    col = (np.array((36, 56, 150, 238)) * (1 - yy) + np.array((14, 22, 70, 238)) * yy).repeat(w * s, 1)
    m = Image.new("L", (w * s, h * s), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * s - 1, h * s - 1), 38 * s, fill=255)
    a = col.astype(np.uint8).copy(); a[..., 3] = np.minimum(a[..., 3], np.asarray(m))
    im.alpha_composite(Image.fromarray(a, "RGBA"), (o, o)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((o, o, o + w * s - 1, o + h * s - 1), 38 * s, outline=(255, 255, 255, 70), width=3 * s)
    d.rounded_rectangle((o + 70 * s, o + h * s - 5 * s, o + w * s - 70 * s, o + h * s + 3 * s), 4 * s, fill=accent + (255,))
    return im.resize((im.width // s, im.height // s), Image.LANCZOS)


def tile_faces(ch, size):
    s = SS; S = size * s; out = {}
    for kind in ("closed", "open", "done"):
        im = Image.new("RGBA", (S + 24 * s, S + 24 * s), (0, 0, 0, 0)); o = 12 * s
        sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).rounded_rectangle((o, o + 8 * s, o + S, o + S + 8 * s), 18 * s, fill=150)
        im.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(6 * s)))
        top = bot = {"closed": (30, 56, 160), "open": (255, 255, 255), "done": (34, 185, 94)}[kind]  # tek renk
        yy = np.linspace(0, 1, S)[:, None, None]; col = (np.array(top) * (1 - yy) + np.array(bot) * yy).repeat(S, 1)
        m = Image.new("L", (S, S), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, S - 1, S - 1), 18 * s, fill=255)
        im.paste(Image.fromarray(col.astype(np.uint8)).convert("RGBA"), (o, o), m); d = ImageDraw.Draw(im)
        d.rounded_rectangle((o, o, o + S - 1, o + S - 1), 18 * s, outline=(255, 255, 255, 150 if kind == "closed" else 230), width=3 * s)
        if kind == "closed":
            d.ellipse((o + S / 2 - 7 * s, o + S / 2 - 7 * s, o + S / 2 + 7 * s, o + S / 2 + 7 * s), fill=(255, 255, 255, 70))
        else:
            d.text((o + S / 2, o + S / 2 + 1 * s), ch, font=font(F_BOLD, int(S * 0.58)), fill=NAVY if kind == "open" else WHITE, anchor="mm")
        out[kind] = to_np(im.resize((im.width // s, im.height // s), Image.LANCZOS))
    return out


def level_badge(lv, lang="tr", scale=1.0):
    """Seviye rozeti: renkli nokta + ad + 4 çubukluk zorluk göstergesi."""
    tr_, en_, col, k = LEVELS[lv]; name = tr_ if lang == "tr" else en_
    lab = "ZORLUK" if lang == "tr" else "LEVEL"; f1, f2 = font(F_BOLD, int(26 * scale * SS)), font(F_BOLD, int(40 * scale * SS))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1))); w2 = tmp.textlength(name, font=f2)
    bw, bh, gp = int(22 * scale * SS), int(30 * scale * SS), int(8 * scale * SS)
    w = int(40 * scale * SS + w2 + 30 * scale * SS + 4 * bw + 3 * gp + 34 * scale * SS); h = int(84 * scale * SS)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=(10, 18, 56, 235), outline=col + (255,), width=int(4 * scale * SS))
    x = int(30 * scale * SS); d.text((x, h / 2 - 14 * scale * SS), lab, font=f1, fill=(190, 200, 230), anchor="lm")
    d.text((x, h / 2 + 14 * scale * SS), name, font=f2, fill=col, anchor="lm"); x += int(w2 + 26 * scale * SS)
    for i in range(4):
        hh = bh * (0.55 + 0.15 * i); y1 = h / 2 + bh / 2; d.rounded_rectangle((x, y1 - hh, x + bw, y1), int(5 * scale * SS), fill=col + (255,) if i < k else (255, 255, 255, 50))
        x += bw + gp
    return to_np(im.resize((w // SS, h // SS), Image.LANCZOS))


def text_block(lines, maxw=900):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1))); rows = []
    for t, f, col in lines:
        for ln in wrap(tmp, t, f, maxw): rows.append((ln, f, col))
    hh = sum(int(f.size * 1.2) for _, f, _ in rows) + 20
    im = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 10
    for ln, f, col in rows:
        d.text((W / 2 + 2, y + f.size * 0.6 + 4), ln, font=f, fill=(0, 0, 0, 120), anchor="mm")
        d.text((W / 2, y + f.size * 0.6), ln, font=f, fill=col, anchor="mm"); y += int(f.size * 1.2)
    return im


def pill(text, f, bg, fg, padx=34, pady=14):
    tw = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=f)
    w, h = int(tw + 2 * padx), int(f.size + 2 * pady); im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), h * SS // 2, fill=bg + (255,))
    d.text((w * SS / 2, h * SS / 2 + SS), text, font=font(f.path, f.size * SS), fill=fg, anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


# ---------- ses ----------
def tone(f, dur, vol=0.3, decay=8.0):
    t = np.arange(int(dur * SR)) / SR; return (np.sin(2 * np.pi * f * t) * np.exp(-t * decay) * vol).astype(np.float32)
def click():
    n = int(0.035 * SR); t = np.arange(n) / SR
    return (np.random.default_rng(1).standard_normal(n) * np.exp(-t * 260) * 0.22 + np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 180) * 0.16).astype(np.float32)
def whoosh(dur=0.9):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.random.default_rng(2).standard_normal(n).astype(np.float32)
    return (np.convolve(x, np.ones(18) / 18, "same") * np.sin(np.pi * t / dur) ** 2 * 0.5).astype(np.float32)
def chord(fs, dur=1.2, vol=0.16): return sum(tone(f, dur, vol, 2.5) + tone(f * 2, dur, vol * 0.3, 4) for f in fs)
def flip(): return tone(1500, 0.06, 0.16, 60) + tone(700, 0.06, 0.12, 40)


def voice(text, lang):
    if os.environ.get("GEMINI_TTS_KEY") or os.environ.get("GOOGLE_TTS_KEY"):
        try:
            sys.path.insert(0, os.path.join(HERE, "..", ".."))
            from quiz import tts
            return np.asarray(tts.speak(text, lang, "host"), np.float32)
        except Exception as e:
            print("[ses]", e)
    return np.zeros(int(len(text) / 14 * SR), np.float32)


# ---------- çark fiziği ----------
def spin_physics(step, rng, hz=600, tmin=6.0, tmax=9.5, visc_=0.55):
    """Sürtünmeli çark + çivi/ibre yayı. Çivi ibreye değdiği pencerede direnç uygular; yavaş giderken
    çivi geçişleri belirgin biçimde frenler (tık… tık… tıkk), yetmezse çark geri yaylanıp dilimde durur."""
    w = 0.38 * step; k = 400.0 / (w * w); fr, visc = 1.5, visc_
    def run(w0):
        th, om, dt = 0.0, w0, 1.0 / hz; TH, DF, PG = [], [], []; t = 0.0; still = 0
        while t < 20:
            p = (th + step / 2) % step; d = (p - (step - w)) / w if p > step - w else 0.0
            acc = -fr * (1 if om > 0 else -1 if om < 0 else 0) - visc * om - k * w * d
            om_n = om + acc * dt; th_n = th + om_n * dt
            if math.floor((th_n + step / 2) / step) > math.floor((th + step / 2) / step): PG.append(t)
            th, om = th_n, om_n; t += dt; TH.append(th); DF.append(d)
            if abs(om) < 0.6 and k * w * d <= fr * 1.05: still += 1
            else: still = 0
            if still > hz * 0.15: break
        return TH, DF, PG, t
    best, score = None, -1e9
    for w0 in np.linspace(250, 2200, 200):   # en heyecanlı doğal bitiş: son çivi geçişleri belirgin uzasın
        TH, DF, PG, T = run(w0 * rng.uniform(0.995, 1.005))
        if len(PG) < 4 or not (tmin <= T <= tmax): continue
        sc_ = (PG[-1] - PG[-2]) + 0.5 * (PG[-2] - PG[-3]) - 0.4 * max(0.0, T - PG[-1] - 1.2)
        if sc_ > score: best, score = (TH, DF, PG, T), sc_
    TH, DF, PG, T = best
    return {"th": TH, "defl": DF, "pegs": PG, "T": T, "hz": hz}


# ---------- video ----------
def build(tur, lang="tr", seed=None):
    """Kare üretici ve ses döndürür: (frame_fn, total, mix)."""
    T = TXT[lang]; letters = ALFABE[lang]; h = up(tur["harf"], lang); ans = up(tur["cevap"], lang)
    rng = random.Random(seed if seed is not None else sum(map(ord, ans)))
    n = len(letters); step = 360 / n; target = letters.index(h)
    v_letter = voice(T["letter"].format(h=h), lang); v_q = voice(tur["soru"], lang)
    v_ans = voice(f'{T["ans"]}: {tur["cevap"]}. {tur.get("bilgi", "")}'.strip(), lang); v_end = voice(T["end"], lang)

    t_spin0 = 1.3
    sim = spin_physics(step, rng)                  # gerçekçi dönüş: sürtünme + çivilerin ibreyi itmesi
    t_spin1 = t_spin0 + sim["T"]
    t_land = t_spin1; t_q = t_land + max(1.6, len(v_letter) / SR + 0.5)
    t_tiles = t_q + max(2.4, len(v_q) / SR + 0.3)
    idxs = [i for i, c in enumerate(ans) if c != " "]
    order = [i for i in idxs if i != 0]; rng.shuffle(order)
    nf, stepr = REVEAL[tur.get("seviye", "orta")]; reveal = order[:max(0, min(len(order) - 1, nf(len(idxs))))]
    t_r0 = t_tiles + 1.1; t_think = t_r0 + len(reveal) * stepr; t_ans = t_think + 3.2
    t_end = t_ans + max(3.4, len(v_ans) / SR + 0.8); total = t_end + max(2.6, len(v_end) / SR + 0.9)

    C = round((target * step - sim["th"][-1]) / step) * step   # son durak hedef harfte (dilim içi konum fizikten)
    a_end = sim["th"][-1] + C
    def ang(t):
        if t < t_spin0: return C - 10 * math.sin(ease(t / t_spin0) * math.pi)   # kısa geri kurulma
        k_ = min(len(sim["th"]) - 1, int((t - t_spin0) * sim["hz"])); return sim["th"][k_] + C
    def bend(t):
        if t < t_spin0 or t >= t_spin1: return 0.0
        return sim["defl"][min(len(sim["defl"]) - 1, int((t - t_spin0) * sim["hz"]))]
    pegs = [t_spin0 + x for x in sim["pegs"]]

    bg = make_bg(); rays = make_rays(); disc = make_disc(letters); fstat = make_frame_static(); shadow = make_shadow()
    b_off, b_on = bulb_sprites(); ptr = make_pointer(); card = letter_card(h)
    lv = tur.get("seviye", "orta"); badge = level_badge(lv, lang, 0.9)
    title = to_np(gradient_text(T["title"], font(F_ANTON, 118), (255, 238, 170), (255, 140, 20), stroke=4, glow=(255, 110, 10)))
    hook = to_np(text_block([(T["hook"], font(F_BOLD, 60), WHITE)]))
    qtxt = text_block([(tur["soru"], font(F_BOLD, 56), WHITE)], maxw=840)
    qpan = glass_panel(960, qtxt.height + 80); qpan.alpha_composite(qtxt.crop((60, 0, 1020, qtxt.height)), (30, 30 + 60))
    QP = to_np(qpan)
    chip = to_np(pill(T["chip"].format(h=h), font(F_BOLD, 36), ORANGE, WHITE))
    digits = {k_: to_np(gradient_text(str(k_), font(F_BOLD, 120), (255, 245, 210), (255, 170, 40), stroke=0, glow=(255, 120, 20))) for k_ in (1, 2, 3)}
    lastL = to_np(pill(T["last"], font(F_BOLD, 34), (255, 255, 255), NAVY))
    factL = to_np(text_block([(tur.get("bilgi", ""), font(F_REG, 44), SOFT)], maxw=880)) if tur.get("bilgi") else None
    endL = to_np(text_block([(T["end"], font(F_BOLD, 72), WHITE)]))
    endP = to_np(pill(T["end2"], font(F_BOLD, 44), ORANGE, WHITE))
    mascot = to_np(Image.open(A("mascot.png")).convert("RGBA").resize((150, 150), Image.LANCZOS))

    words = ans.split(" "); maxw = max(len(w) for w in words)
    size = int(min(104, (940 - 12 * (maxw - 1)) / maxw)); gap = 12
    pos = {}; row_y = 0; k = 0
    for w_ in words:
        x0 = (W - (len(w_) * (size + gap) - gap)) / 2
        for j in range(len(w_)): pos[k] = (x0 + j * (size + gap), row_y); k += 1
        k += 1; row_y += size + 26
    board_h = row_y - 26; faces = {i: tile_faces(ans[i], size) for i in idxs}
    rev_t = {0: t_tiles + 0.25}; rev_t.update({i: t_r0 + j * stepr for j, i in enumerate(reveal)})

    crng = np.random.default_rng(7); NC = 150
    cv0 = np.stack([crng.uniform(-900, 900, NC), crng.uniform(-1600, -500, NC)], 1)
    ccol = [PALETTE[i % 6] for i in range(NC)]; cspin = crng.uniform(-14, 14, NC); csz = crng.uniform(10, 20, NC)
    def confetti(f, t, t0, ox, oy):
        dt = t - t0
        if dt < 0 or dt > 2.6: return
        fade = max(0.0, 1 - dt / 2.6)
        for i in range(NC):
            x, y = ox + cv0[i, 0] * dt, oy + cv0[i, 1] * dt + 1500 * dt * dt
            if not (0 <= x < W and 0 <= y < H): continue
            a = cspin[i] * dt; s = csz[i]; ca, sa = math.cos(a) * s, math.sin(a) * s * 0.5
            pts = np.array([[x - ca, y - sa], [x + sa * 0.6, y - ca * 0.3], [x + ca, y + sa], [x - sa * 0.6, y + ca * 0.3]], np.int32)
            cv2.fillConvexPoly(f, pts, tuple(int(c * fade + 20 * (1 - fade)) for c in ccol[i][::-1]), cv2.LINE_AA)

    o = (G - D) // 2; NB = 30; rb = D / 2 + RIM / 2
    bpos = [(int(G / 2 + rb * math.cos(math.radians(i * 360 / NB - 90)) - 45), int(G / 2 + rb * math.sin(math.radians(i * 360 / NB - 90)) - 45)) for i in range(NB)]
    fal = fstat[..., 3:4].astype(np.float32) / 255

    def wheel_group(t):
        a = ang(t); da = abs(ang(t + 1 / FPS) - a); kb = int(min(7, max(1, da / 3))); c = (D / 2, D / 2)
        if kb == 1: dr = cv2.warpAffine(disc, cv2.getRotationMatrix2D(c, a, 1.0), (D, D), flags=cv2.INTER_LINEAR)
        else:
            acc = np.zeros((D, D, 4), np.float32)
            for j in range(kb): acc += cv2.warpAffine(disc, cv2.getRotationMatrix2D(c, a - da * j / kb, 1.0), (D, D), flags=cv2.INTER_LINEAR)
            dr = (acc / kb).astype(np.uint8)
        grp = np.zeros((G, G, 4), np.uint8); grp[o:o + D, o:o + D] = dr
        grp[..., :3] = (grp[..., :3] * (1 - fal) + fstat[..., :3] * fal).astype(np.uint8); grp[..., 3] = np.maximum(grp[..., 3], fstat[..., 3])
        for i, (xi, yi) in enumerate(bpos):
            if t < t_land: on = (i + int(t * 10)) % 3 == 0
            elif t < t_land + 2: on = int((t - t_land) * 6) % 2 == 0
            else: on = (i + int(t * 4)) % 2 == 0
            spr = b_on if on else b_off; sub = grp[yi:yi + 90, xi:xi + 90]; al = spr[..., 3:4].astype(np.float32) / 255
            sub[..., :3] = (sub[..., :3] * (1 - al) + spr[..., :3] * al).astype(np.uint8); sub[..., 3] = np.maximum(sub[..., 3], spr[..., 3])
        return grp

    QY = 810

    def frame(t):
        f = bg.copy()
        kw = ease((t - t_q) / 0.7); sc = 1.0 - 0.52 * kw; cx, cy = W / 2, 935 - 360 * kw
        if t_land <= t < t_land + 0.28: sc *= 1 + 0.05 * math.sin((t - t_land) / 0.28 * math.pi)
        rr = cv2.warpAffine(rays, cv2.getRotationMatrix2D((210, 210), t * 9, 1.0), (420, 420))
        RS = int(1750 * sc); inten = 1.0 + 0.8 * max(0.0, 1 - abs(t - t_land - 0.3) / 1.0)
        add_glow(f, np.clip(cv2.resize(rr, (RS, RS)) * inten, 0, 255).astype(np.uint8), cx - RS / 2, cy - RS / 2)
        sh = scaled(shadow, sc); comp(f, sh, cx - sh.shape[1] / 2, cy - sh.shape[0] / 2 + 20 * sc, 0.8)
        grp = scaled(wheel_group(t), sc); comp(f, grp, cx - grp.shape[1] / 2, cy - grp.shape[0] / 2)
        rel = sum(math.exp(-(t - p) * 18) * math.cos((t - p) * 40) for p in pegs if 0 <= t - p < 0.35)  # bırakınca geri yaylanma
        wob = 30 * bend(t) + 10 * rel; P = ptr
        if abs(wob) > 0.5: P = cv2.warpAffine(ptr, cv2.getRotationMatrix2D((85, 12), -wob, 1.0), (ptr.shape[1], ptr.shape[0]), flags=cv2.INTER_LINEAR)
        P = scaled(P, max(0.55, sc)); comp(f, P, cx - P.shape[1] / 2, cy - (D / 2 + RIM) * sc - P.shape[0] * 0.58)
        TL = scaled(title, 1.0 - 0.32 * kw); comp(f, TL, W / 2 - TL.shape[1] / 2, 40)
        comp(f, badge, W / 2 - badge.shape[1] / 2, 205 - 50 * kw, ease(t / 0.5))
        if t < t_land: comp(f, hook, 0, 1490, ease((t - 0.2) / 0.5))
        if t >= t_land:
            s1 = 0.2 + 0.8 * ease_back((t - t_land) / 0.45); mv = ease((t - t_q) / 0.6); s = s1 * (1 - 0.66 * mv)
            C = scaled(card, s); xc = W / 2 + (850 - W / 2) * mv; yc = 1490 + (QY + 20 - 1490) * mv
            if t >= t_q: kq = ease((t - t_q - 0.2) / 0.45); comp(f, QP, 30, QY + int((1 - kq) * 50), kq); comp(f, chip, 90, QY + 22 + int((1 - kq) * 50), kq)
            comp(f, C, xc - C.shape[1] / 2, yc - C.shape[0] / 2)
            confetti(f, t, t_land, cx, cy - D / 2)
        by = QY + QP.shape[0] + 30
        if t >= t_tiles:
            kb = ease((t - t_tiles) / 0.4)
            for i in idxs:
                x0, y0 = pos[i]; fc = faces[i]; tr = rev_t.get(i); state = "closed"; sy = 1.0
                if t >= t_ans:
                    dd = t - t_ans - 0.06 * idxs.index(i)
                    if dd < 0: state = "open"
                    else: state = "open" if dd < 0.15 else "done"; sy = abs(math.cos(min(1, dd / 0.3) * math.pi)) if dd < 0.3 else 1.0
                elif tr is not None and t >= tr:
                    dd = t - tr; state = "open" if dd >= 0.13 else "closed"; sy = abs(math.cos(min(1, dd / 0.26) * math.pi)) if dd < 0.26 else 1.0
                L = fc[state]; yoff = 0
                if sy < 0.999:
                    nh = max(1, int(L.shape[0] * sy)); yoff = (L.shape[0] - nh) / 2; L = cv2.resize(L, (L.shape[1], nh), interpolation=cv2.INTER_LINEAR)
                comp(f, L, x0 - 12, by + y0 - 12 + yoff + (1 - kb) * 40, kb)
            if t_r0 <= t < t_ans:
                frac = 1 - (t - t_r0) / (t_ans - t_r0); x1 = int(110 + 860 * frac); yb = int(by + board_h + 34)
                cv2.rectangle(f, (110, yb), (970, yb + 12), (70, 45, 30), -1, cv2.LINE_AA)
                cv2.rectangle(f, (110, yb), (x1, yb + 12), (26, 107, 255) if frac > 0.3 else (60, 60, 240), -1, cv2.LINE_AA)
                cv2.circle(f, (x1, yb + 6), 12, (190, 235, 255), -1, cv2.LINE_AA)
        ybot = int(by + board_h + 90)
        if t_think <= t < t_ans:  # son saniyeler: halka + 3-2-1, kapalı kutular nabız gibi parlar
            u = (t - t_think) / (t_ans - t_think); left = max(1, 3 - int(u * 3))
            kc = ease((t - t_think) / 0.3); R_ = 78; c0 = (W // 2, ybot + 90)
            cv2.circle(f, c0, R_ + 10, (60, 30, 14), -1, cv2.LINE_AA)
            cv2.circle(f, c0, R_, (80, 50, 30), 10, cv2.LINE_AA)
            cv2.ellipse(f, c0, (R_, R_), -90, 0, 360 * (1 - u), (26, 107, 255), 10, cv2.LINE_AA)
            dk = (u * 3) % 1; Ld = scaled(digits[left], max(0.1, (ease_back(dk / 0.25) if dk < 0.25 else 1.0) * kc))
            comp(f, Ld, c0[0] - Ld.shape[1] / 2, c0[1] - Ld.shape[0] / 2 + 4)
            comp(f, lastL, W / 2 - lastL.shape[1] / 2, ybot - 20, kc)
            glow = 0.5 + 0.5 * math.sin((t - t_think) * 9)
            for i in idxs:
                if i in rev_t: continue
                x0, y0 = pos[i]
                cv2.rectangle(f, (int(x0 - 5), int(by + y0 - 5)), (int(x0 + size + 5), int(by + y0 + size + 5)),
                              (int(26 + 60 * glow), int(107 + 80 * glow), 255), 4, cv2.LINE_AA)
        if t_ans <= t < t_end and factL is not None: comp(f, factL, 0, ybot + 10, ease((t - t_ans - 0.5) / 0.4))
        if t >= t_ans: confetti(f, t, t_ans + 0.3, W / 2, by + board_h / 2)
        if t >= t_end:
            ke = ease((t - t_end) / 0.4); comp(f, endL, 0, ybot, ke)
            comp(f, mascot, 200, ybot + 110, ke); comp(f, endP, 380, ybot + 150, ke)
        return f

    N = int(total * SR); mix = np.zeros(N, np.float32)
    def put(x, at, g=1.0):
        i = int(at * SR)
        if i < N: mix[i:i + len(x)] += x[:N - i] * g
    put(whoosh(1.0), t_spin0 - 0.2, 0.8)
    for j, p in enumerate(pegs):  # yavaşladıkça tık sesi belirginleşir
        gap_ = (p - pegs[j - 1]) if j else 0.05; put(click(), p, min(1.8, 0.8 + gap_ * 2.5))
    put(tone(140, 0.25, 0.3, 10), t_land)  # durunca tok vuruş
    for k_ in range(3): put(tone(880 if k_ < 2 else 1320, 0.12, 0.22, 25), t_think + k_ * (t_ans - t_think) / 3)
    nr = int((t_ans - t_think) * SR); tt_ = np.arange(nr) / SR
    roll = np.random.default_rng(5).standard_normal(nr).astype(np.float32) * (0.5 + 0.5 * np.sin(2 * np.pi * 22 * tt_)) ** 4 * np.linspace(0.02, 0.16, nr)
    put(roll.astype(np.float32), t_think)
    put(chord([523.25, 659.25, 783.99]), t_land); put(tone(1046, 0.6, 0.12, 4), t_land + 0.08)
    put(v_letter, t_land + 0.35); put(whoosh(0.5), t_q, 0.5); put(v_q, t_q + 0.4)
    for tr in rev_t.values(): put(flip(), tr)
    put(chord([523.25, 659.25, 783.99, 1046.5], 1.6, 0.14), t_ans); put(v_ans, t_ans + 0.5); put(v_end, t_end + 0.25)
    try:
        sys.path.insert(0, HERE); import music2
        mus = music2.render("yarisma", total + 1, seed=rng.randint(0, 999))[:N].astype(np.float32)
        if mus.ndim > 1: mus = mus.mean(1)
        mus = mus / max(1e-6, np.abs(mus).max()) * 0.12; duck = np.ones(N, np.float32)
        for v, at in ((v_letter, t_land + 0.35), (v_q, t_q + 0.4), (v_ans, t_ans + 0.5), (v_end, t_end + 0.25)):
            i = int(at * SR); duck[i:i + len(v)] = 0.45
        mix[:len(mus)] += mus * np.convolve(duck, np.ones(4410) / 4410, "same")[:len(mus)]
    except Exception as e:
        print("[müzik]", e)
    fade = int(0.8 * SR); mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    return frame, total, mix


def render(tur, out, lang="tr", seed=None):
    frame, total, mix = build(tur, lang, seed)
    tmp = out + ".tmp.mp4"; wav = out + ".wav"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(int(total * FPS)): p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(tmp); os.remove(wav)
    return total


if __name__ == "__main__":
    tur = json.load(open(sys.argv[1], encoding="utf-8")); lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "tr"
    if "--kare" in sys.argv:  # geliştirme: yalnız seçili anların kareleri
        frame, total, _ = build(tur, lang)
        for s in sys.argv[sys.argv.index("--kare") + 1].split(","):
            cv2.imwrite(f"{sys.argv[2]}_{s}.jpg", frame(float(s)), [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(total)
    else:
        print(render(tur, sys.argv[2], lang))
