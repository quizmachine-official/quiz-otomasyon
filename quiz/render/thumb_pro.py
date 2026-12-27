"""YouTube kapak görseli, 'Pro+' stili (1280x720): koyu sahne ışığı, altın vurgulu başlık, cam kart içinde
soru fotoğrafı ya da emoji. Gerçek kişi görseli kullanılmaz; fotoğraf sadece setin (lisanslı) soru görsellerinden gelir.

make(S, out): S = build_day'in hazırladığı set (meta, questions, lang, title).
"""
import math, os, re, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET = lambda *p: os.path.join(HERE, "..", "..", "assets", *p)
W, H = 1280, 720
GOLD = "#F5B700"; INK = (11, 15, 26)
GOLD_G = [(255, 236, 170), (238, 186, 40), (150, 98, 0)]
ACCENTS = ["#2F6BFF", "#8A4DFF", "#16C46B", "#F0359E", "#FF6B1A", "#16B8C4", "#E53935"]


def mont(size, w=900):
    f = ImageFont.truetype(ASSET("fonts", "Montserrat-VF.ttf"), size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f

def anton(size): return ImageFont.truetype(ASSET("fonts", "Anton-Regular.ttf"), size)

def hexc(h, a=255):
    h = h.lstrip("#"); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def stage(accent, seed=1, spot=(900, -80)):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.array([10, 13, 24], np.float32); acc = np.array(hexc(accent)[:3], np.float32)
    d = np.sqrt(((xx - spot[0]) / 900) ** 2 + ((yy - spot[1]) / 760) ** 2)
    img = base + (acc * 0.55 + 30) * (np.clip(1 - d, 0, 1) ** 1.6)[..., None]
    d2 = np.sqrt(((xx - 200) / 900) ** 2 + ((yy - 820) / 500) ** 2)
    img += acc * 0.25 * (np.clip(1 - d2, 0, 1) ** 2)[..., None]
    img += np.random.default_rng(seed).normal(0, 3.2, img.shape[:2])[..., None]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(ov)
    for a in (-0.35, -0.12, 0.1, 0.32):
        x2 = spot[0] + math.tan(a) * 900
        dr.polygon([(spot[0] - 20, spot[1]), (spot[0] + 20, spot[1]), (x2 + 120, H), (x2 - 120, H)], fill=(255, 255, 255, 10))
    im.alpha_composite(ov.filter(ImageFilter.GaussianBlur(30)))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for x in range(0, W, 64): gd.line([(x, 0), (x, H)], fill=(255, 255, 255, 6))
    for y in range(0, H, 64): gd.line([(0, y), (W, y)], fill=(255, 255, 255, 6))
    im.alpha_composite(g)
    return im


def paste_c(im, obj, cx, cy, shadow=True):
    if shadow:
        a = obj.split()[3].filter(ImageFilter.GaussianBlur(10))
        s = Image.new("RGBA", obj.size, (0, 0, 0, 0)); s.putalpha(a.point(lambda v: int(v * 0.55)))
        im.alpha_composite(s, (int(cx - obj.width / 2 + 6), int(cy - obj.height / 2 + 12)))
    im.alpha_composite(obj, (int(cx - obj.width / 2), int(cy - obj.height / 2)))


def emoji(ch, size):
    f = ImageFont.truetype(ASSET("fonts", "NotoColorEmoji.ttf"), 109)
    t = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((90, 90), ch, font=f, embedded_color=True, anchor="mm")
    bb = t.getbbox()
    if not bb: return None
    t = t.crop(bb); r = size / max(t.size)
    return t.resize((max(1, int(t.width * r)), max(1, int(t.height * r))), Image.LANCZOS)


def brand(im, lang, x=56, y=40):
    m = Image.open(ASSET("mascot.png")).convert("RGBA"); m = m.crop(m.getbbox()).resize((46, 46), Image.LANCZOS)
    im.alpha_composite(m, (x, y))
    d = ImageDraw.Draw(im); f = mont(22, 800)
    d.text((x + 58, y + 23), "QUIZ ", font=f, fill=(255, 255, 255), anchor="lm")
    d.text((x + 58 + d.textlength("QUIZ ", font=f), y + 23), "MACHINE" if lang == "en" else "MAKİNESİ", font=f, fill=(255, 122, 26, 255), anchor="lm")


def kicker(im, x, y, text):
    d = ImageDraw.Draw(im); f = mont(24, 800)
    while d.textlength(text, font=f) > 560 and f.size > 16: f = mont(f.size - 2, 800)
    d.rectangle((x, y - 2, x + 34, y + 2), fill=hexc(GOLD))
    d.text((x + 48, y), text, font=f, fill=hexc(GOLD), anchor="lm")


def white_text(im, xy, text, font):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((xy[0] + 3, xy[1] + 6), text, font=font, fill=(0, 0, 0, 200))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(im).text(xy, text, font=font, fill=(255, 255, 255))


def gold_text(im, xy, text, font, anchor="la"):
    d = ImageDraw.Draw(im); xy = (int(round(xy[0])), int(round(xy[1])))
    b = [int(round(v)) for v in d.textbbox(xy, text, font=font, anchor=anchor)]
    w, h = b[2] - b[0] + 4, b[3] - b[1] + 4
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((xy[0] - b[0] + 2, xy[1] - b[1] + 2), text, font=font, fill=255, anchor=anchor)
    t = np.linspace(0, 1, h)[:, None]; st = np.array(GOLD_G, np.float32)
    col = np.where(t < 0.5, st[0] * (1 - t * 2) + st[1] * (t * 2), st[1] * (1 - (t - 0.5) * 2) + st[2] * ((t - 0.5) * 2))
    g = np.zeros((h, w, 4), np.uint8); g[..., :3] = col[:, None, :].astype(np.uint8); g[..., 3] = np.array(m)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.paste((0, 0, 0, 200), (b[0] + 1, b[1] + 4), m)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    im.alpha_composite(Image.fromarray(g), (b[0] - 2, b[1] - 2))


def glass(im, box, radius=28, glow=None):
    x0, y0, x1, y1 = box
    if glow:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle(box, radius, fill=hexc(glow, 110))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 16, x1, y1 + 16), radius, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
    region = im.crop(box).filter(ImageFilter.GaussianBlur(18))
    m = Image.new("L", region.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, region.width - 1, region.height - 1), radius, fill=255)
    im.paste(region, (x0, y0), m)
    ov = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), radius, fill=(255, 255, 255, 26), outline=(255, 255, 255, 70), width=2)
    im.alpha_composite(ov, (x0, y0))


def photo(im, box, path, radius=22):
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
    p = Image.open(path).convert("RGB"); r = max(w / p.width, h / p.height)
    p = p.resize((int(p.width * r) + 1, int(p.height * r) + 1), Image.LANCZOS)
    p = p.crop(((p.width - w) // 2, (p.height - h) // 2, (p.width - w) // 2 + w, (p.height - h) // 2 + h))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    im.paste(p, (x0, y0), m)
    ImageDraw.Draw(im).rounded_rectangle(box, radius, outline=(255, 255, 255, 200), width=3)


def chip(im, x, y, text, fill=False, size=24):
    d = ImageDraw.Draw(im); f = mont(size, 800); tw = d.textlength(text, font=f)
    w, h = int(tw + 40), int(size * 1.9); S = 2
    c = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); cd = ImageDraw.Draw(c)
    if fill: cd.rounded_rectangle((0, 0, w * S - 1, h * S - 1), h * S // 2, fill=hexc(GOLD))
    else: cd.rounded_rectangle((0, 0, w * S - 1, h * S - 1), h * S // 2, fill=(255, 255, 255, 14), outline=hexc(GOLD), width=3 * S)
    cd.text((w * S / 2, h * S / 2), text, font=mont(size * S, 800), fill=INK if fill else hexc(GOLD), anchor="mm")
    im.alpha_composite(c.resize((w, h), Image.LANCZOS), (int(x), int(y)))
    return x + w


def gold_circle(im, cx, cy, r, text, size=44):
    S = 2; c = Image.new("RGBA", (r * 2 * S + 8, r * 2 * S + 8), (0, 0, 0, 0)); cd = ImageDraw.Draw(c)
    cd.ellipse((4, 4, r * 2 * S + 4, r * 2 * S + 4), fill=hexc(GOLD))
    cd.ellipse((4 + 8 * S, 4 + 8 * S, r * 2 * S + 4 - 8 * S, r * 2 * S + 4 - 8 * S), outline=(255, 255, 255, 120), width=2 * S)
    cd.text((r * S + 4, r * S + 4), text, font=anton(size * S), fill=INK, anchor="mm")
    paste_c(im, c.resize((c.width // S, c.height // S), Image.LANCZOS), cx, cy)


EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u23F0-\u23FF]")


def split_lines(text):
    """Başlığı iki satıra böler: üst beyaz, alt altın."""
    w = text.split()
    if len(w) == 1: return [w[0], ""]
    best = min(range(1, len(w)), key=lambda k: abs(len(" ".join(w[:k])) - len(" ".join(w[k:]))))
    return [" ".join(w[:best]), " ".join(w[best:])]


def filmstrip(w, h, frames=5):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(18, 16, 14, 255))
    for x in range(14, w - 14, 34):
        d.rounded_rectangle((x, 10, x + 18, 30), 4, fill=(235, 230, 220, 255))
        d.rounded_rectangle((x, h - 30, x + 18, h - 10), 4, fill=(235, 230, 220, 255))
    fw = (w - 24 * (frames + 1)) // frames
    for i in range(frames):
        x0 = 24 + i * (fw + 24); fh = h - 88
        t = np.linspace(1, 0, fh)[:, None]
        g = np.zeros((fh, fw, 4), np.uint8); g[..., 0] = (60 + 120 * t); g[..., 1] = (45 + 90 * t); g[..., 2] = (30 + 40 * t); g[..., 3] = 255
        im.alpha_composite(Image.fromarray(g), (x0, 44))
        d.text((x0 + fw // 2, 44 + fh // 2), "?", font=anton(110), fill=(255, 236, 170, 230), anchor="mm")
    return im


L_ = (245, 245, 240, 230)

def _stripes(d, w, h, c1, c2, step=90, vertical=True):
    for i, x in enumerate(range(0, w if vertical else h, step)):
        box = (x, 0, x + step, h) if vertical else (0, x, w, x + step)
        d.rectangle(box, fill=c1 if i % 2 else c2)


def band_futbol(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); _stripes(d, w, h, (34, 120, 60, 255), (40, 138, 70, 255))
    d.rectangle((6, 6, w - 7, h - 7), outline=L_, width=6); d.line([(w // 2, 6), (w // 2, h - 7)], fill=L_, width=6)
    r = h // 3; d.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), outline=L_, width=6)
    for x0, x1 in ((6, 200), (w - 200, w - 7)): d.rectangle((x0, h // 2 - h // 3, x1, h // 2 + h // 3), outline=L_, width=6)
    return im


def band_basketbol(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
    for i, x in enumerate(range(0, w, 26)): d.rectangle((x, 0, x + 26, h), fill=(196, 132, 74, 255) if i % 2 else (184, 122, 66, 255))
    d.rectangle((6, 6, w - 7, h - 7), outline=L_, width=6); d.line([(w // 2, 6), (w // 2, h - 7)], fill=L_, width=6)
    r = h // 6; d.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), outline=L_, width=6)
    for side in (0, 1):
        x = 6 if side == 0 else w - 7; k = 1 if side == 0 else -1
        d.rectangle((min(x, x + k * 230), h // 2 - 70, max(x, x + k * 230), h // 2 + 70), fill=(150, 40, 40, 255), outline=L_, width=6)
        R = h // 2 - 20; d.arc((x - R, h // 2 - R, x + R, h // 2 + R), -90 if side == 0 else 90, 90 if side == 0 else 270, fill=L_, width=6)
    return im


def band_voleybol(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(30, 90, 160, 255))
    d.rectangle((120, 20, w - 120, h - 20), fill=(222, 120, 50, 255), outline=L_, width=6)
    d.line([(w // 2, 20), (w // 2, h - 20)], fill=L_, width=10)
    for x in (w // 2 - 180, w // 2 + 180): d.line([(x, 20), (x, h - 20)], fill=L_, width=5)
    for y in range(28, h - 20, 22): d.line([(w // 2 - 4, y), (w // 2 + 4, y)], fill=(30, 30, 30, 255), width=2)
    return im


def band_tenis(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(40, 95, 60, 255))
    d.rectangle((100, 20, w - 100, h - 20), fill=(42, 92, 160, 255), outline=L_, width=6)
    d.line([(100, 60), (w - 100, 60)], fill=L_, width=5); d.line([(100, h - 60), (w - 100, h - 60)], fill=L_, width=5)
    d.line([(w // 2, 20), (w // 2, h - 20)], fill=L_, width=8)
    for x in (w // 2 - 330, w // 2 + 330): d.line([(x, 60), (x, h - 60)], fill=L_, width=5)
    d.line([(w // 2 - 330, h // 2), (w // 2 + 330, h // 2)], fill=L_, width=5)
    return im


def band_gures(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(30, 70, 150, 255))
    cx, cy = w // 2, h // 2
    for r, c in ((h * 0.95, (30, 70, 150)), (h * 0.62, (210, 50, 50)), (h * 0.5, (240, 196, 60)), (h * 0.12, (240, 196, 60))):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c + (255,))
    d.ellipse((cx - h * 0.12, cy - h * 0.12, cx + h * 0.12, cy + h * 0.12), outline=(210, 50, 50, 255), width=6)
    return im


def band_halter(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
    for i, x in enumerate(range(0, w, 60)): d.rectangle((x, 0, x + 60, h), fill=(150, 100, 58, 255) if i % 2 else (162, 110, 64, 255))
    cy = h // 2; d.rounded_rectangle((60, cy - 9, w - 60, cy + 9), 9, fill=(200, 200, 205, 255))
    for side in (0, 1):
        for k, (pw, ph, col) in enumerate(((48, h - 60, (200, 40, 40)), (40, h - 90, (40, 80, 190)), (34, h - 130, (240, 196, 40)))):
            x = 150 + k * 52 if side == 0 else w - 150 - k * 52 - pw
            d.rounded_rectangle((x, cy - ph // 2, x + pw, cy + ph // 2), 10, fill=col + (255,), outline=(20, 20, 20, 255), width=3)
    return im


def band_yuzme(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(30, 150, 210, 255))
    n = 5; lh = h / n
    for i in range(1, n):
        y = int(i * lh)
        for x in range(0, w, 40): d.ellipse((x, y - 8, x + 16, y + 8), fill=(240, 60, 60, 255) if (x // 40) % 2 else (250, 250, 250, 255))
    for i in range(n): d.rectangle((0, int((i + 0.5) * lh) - 4, w, int((i + 0.5) * lh) + 4), fill=(20, 60, 120, 200))
    return im


def band_atletizm(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(186, 70, 50, 255))
    n = 6
    for i in range(n + 1): d.line([(0, 10 + i * (h - 20) // n), (w, 10 + i * (h - 20) // n)], fill=L_, width=5)
    for i in range(n): d.text((60, 10 + i * (h - 20) // n + (h - 20) // (2 * n)), str(i + 1), font=anton(36), fill=L_, anchor="mm")
    return im


def band_boks(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(40, 70, 140, 255))
    for k, col in enumerate(((220, 40, 40), (245, 245, 240), (40, 90, 200))):
        y = 40 + k * (h - 80) // 2; d.rectangle((0, y - 6, w, y + 6), fill=col + (255,))
    for x in (120, w - 120): d.rounded_rectangle((x - 20, 10, x + 20, h - 10), 10, fill=(200, 40, 40, 255))
    return im


def band_f1(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, h), fill=(55, 58, 64, 255))
    for x in range(0, w, 60):
        d.rectangle((x, 0, x + 30, 22), fill=(220, 40, 40, 255)); d.rectangle((x + 30, 0, x + 60, 22), fill=(245, 245, 240, 255))
        d.rectangle((x, h - 22, x + 30, h), fill=(245, 245, 240, 255)); d.rectangle((x + 30, h - 22, x + 60, h), fill=(220, 40, 40, 255))
    s = 30
    for r in range(4):
        for c in range(8):
            if (r + c) % 2: d.rectangle((w // 2 - 4 * s + c * s, h // 2 - 2 * s + r * s, w // 2 - 3 * s + c * s, h // 2 - s + r * s), fill=(245, 245, 240, 255))
    return im


def band_muzik(w, h):
    im = Image.new("RGBA", (w, h), (34, 16, 58, 255)); d = ImageDraw.Draw(im)
    import random as _r; rnd = _r.Random(7)
    for i, x in enumerate(range(20, w - 20, 34)):
        hh = int((0.25 + 0.75 * abs(math.sin(i * 0.37)) * rnd.uniform(0.5, 1)) * (h - 60))
        col = (240, 53, 158, 255) if i % 3 else (255, 196, 40, 255)
        d.rounded_rectangle((x, h // 2 - hh // 2, x + 20, h // 2 + hh // 2), 8, fill=col)
    for cx in (130, w - 130):
        r = h // 2 - 20; d.ellipse((cx - r, h // 2 - r, cx + r, h // 2 + r), fill=(15, 15, 18, 255))
        for k in range(6, r, 10): d.ellipse((cx - k, h // 2 - k, cx + k, h // 2 + k), outline=(45, 45, 52, 255), width=2)
        d.ellipse((cx - 28, h // 2 - 28, cx + 28, h // 2 + 28), fill=(240, 53, 158, 255))
    return im


def band_bilim(w, h):
    im = Image.new("RGBA", (w, h), (18, 46, 60, 255)); d = ImageDraw.Draw(im)
    f = mont(34, 600); c = (210, 235, 240, 200)
    items = ["E = mc²", "F = m·a", "H₂O", "π ≈ 3,14", "a² + b² = c²", "DNA", "λ", "∫ f(x) dx", "6,02·10²³", "⚛", "c = 299 792 km/s"]
    x = 30; y0 = 30
    for i, t in enumerate(items * 2):
        y = y0 + (i % 3) * (h - 60) // 3
        d.text((x, y), t, font=f, fill=c); x += int(d.textlength(t, font=f)) + 70
        if x > w: break
    for cx, cy in ((w * 0.2, h * 0.5), (w * 0.8, h * 0.45)):
        for a in (0, 60, 120):
            d.ellipse((cx - 90, cy - 30, cx + 90, cy + 30), outline=(90, 200, 230, 200), width=3)
            break
    return im


def band_tarih(w, h):
    im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
    t = np.linspace(0, 1, h)[:, None]
    g = np.zeros((h, w, 4), np.uint8); g[..., 0] = 222 - 40 * t; g[..., 1] = 196 - 40 * t; g[..., 2] = 140 - 35 * t; g[..., 3] = 255
    im = Image.fromarray(g); d = ImageDraw.Draw(im)
    ink = (110, 72, 34, 200)
    for k in range(0, w, 120): d.line([(k, 0), (k + 60, h)], fill=(150, 110, 60, 70), width=2)
    pts = [(60, 220), (200, 160), (330, 190), (420, 110), (560, 140), (640, 90)]
    d.line(pts, fill=ink, width=4)
    pts2 = [(w - 80, 230), (w - 260, 200), (w - 330, 120), (w - 520, 150), (w - 640, 80)]
    d.line(pts2, fill=ink, width=4)
    cx, cy, r = w // 2 + 420, h // 2, 90
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ink, width=4)
    for a in range(0, 360, 45):
        L = r if a % 90 == 0 else r * 0.6
        d.line([(cx, cy), (cx + L * math.cos(math.radians(a)), cy + L * math.sin(math.radians(a)))], fill=ink, width=4)
    return im


def band_edebiyat(w, h):
    im = Image.new("RGBA", (w, h), (246, 238, 220, 255)); d = ImageDraw.Draw(im)
    d.rectangle((w // 2 - 6, 0, w // 2 + 6, h), fill=(200, 186, 160, 255))
    for side in (0, 1):
        x0 = 40 if side == 0 else w // 2 + 40; x1 = w // 2 - 40 if side == 0 else w - 40
        for y in range(40, h - 30, 26): d.line([(x0, y), (x1 - (y * 37 % 120), y)], fill=(150, 140, 120, 160), width=4)
    d.line([(w - 260, h - 30), (w - 60, 40)], fill=(60, 40, 30, 255), width=8)
    d.polygon([(w - 60, 40), (w - 30, 10), (w - 120, 60)], fill=(80, 60, 50, 255))
    return im


CELEB_BANDS = {"muzik": (band_muzik, "#F0359E"), "bilim": (band_bilim, "#16B8C4"),
               "tarih": (band_tarih, "#F5B700"), "edebiyat": (band_edebiyat, "#8A4DFF")}

SPORTS = [  # (anahtar kelimeler, çizim fonksiyonu, arka plan rengi)
    (("basketbol", "basketball", "nba", "🏀"), band_basketbol, "#FF6B1A"),
    (("voleybol", "volleyball", "🏐"), band_voleybol, "#2F6BFF"),
    (("tenis", "tennis", "🎾"), band_tenis, "#16B8C4"),
    (("güreş", "gures", "wrestl", "🤼"), band_gures, "#E53935"),
    (("halter", "weightlift", "🏋"), band_halter, "#F5B700"),
    (("yüzme", "yuzme", "swim", "🏊"), band_yuzme, "#16B8C4"),
    (("atletizm", "koşu", "sprint", "athlet", "olimpiyat", "🏃"), band_atletizm, "#E53935"),
    (("boks", "boxing", "boxer", "🥊"), band_boks, "#E53935"),
    (("formula", "f1", "yarış pilotu", "racing driver", "🏎"), band_f1, "#E53935"),
    (("futbol", "football", "soccer", "⚽"), band_futbol, "#16C46B"),
]


def sport_band(key):
    """thumb_style 'spor:<dal>' ya da metindeki anahtar kelimelere göre spor dalına özel bant."""
    for keys, fn, col in SPORTS:
        if any(k in key for k in keys):
            return fn, col
    return None, None


def make_celeb(S, out, lang):
    """Ünlüler Serisi: isim tüm genişlikte, arkada film şeridi ya da saha bandı. Kişi fotoğrafı yok."""
    m = S.get("meta") or {}
    raw = (m.get("thumb_top") or S.get("title") or "").strip()
    name = raw.replace("i", "İ").upper() if lang == "tr" else raw.upper()
    txt = " ".join([S.get("theme") or "", m.get("youtube_title") or "", m.get("thumb_style") or ""]).lower()
    st = (m.get("thumb_style") or "").lower()
    fn, acc = sport_band(st) if st.startswith("spor") else (None, None)
    sport = fn is not None
    if st in CELEB_BANDS:
        fn, acc = CELEB_BANDS[st]
    elif not fn and st != "film":
        fn, acc = sport_band(txt); sport = fn is not None
    acc = acc or "#F5B700"
    im = stage(acc, seed=zlib.crc32(name.encode()) % 997, spot=(640, -120)); brand(im, lang)
    band = (fn(1500, 330) if fn else filmstrip(1500, 330)).rotate(-4, expand=True, resample=Image.BICUBIC)
    b = Image.new("RGBA", (W, H), (0, 0, 0, 0)); b.alpha_composite(band, (-110, 170))
    b.putalpha(b.split()[3].point(lambda v: int(v * (0.45 if fn else 0.55)))); im.alpha_composite(b)
    d = ImageDraw.Draw(im); w = name.split()
    one = " ".join(w); size = 210
    while d.textlength(one, font=anton(size)) > 1160 and size > 120: size -= 6
    if d.textlength(one, font=anton(size)) <= 1160:  # tek satır: son kelime altın
        a, z = (" ".join(w[:-1]) + " ") if len(w) > 1 else "", w[-1]
        x0 = (W - d.textlength(a + z, font=anton(size))) / 2; y = 360 - size * 0.62
        if a: white_text(im, (x0, y), a, anton(size))
        gold_text(im, (x0 + d.textlength(a, font=anton(size)), y), z, anton(size))
    else:  # iki satır
        l1, l2 = split_lines(one); size = 150
        while max(d.textlength(l1, font=anton(size)), d.textlength(l2, font=anton(size))) > 1160: size -= 6
        white_text(im, ((W - d.textlength(l1, font=anton(size))) / 2, 170), l1, anton(size))
        gold_text(im, ((W - d.textlength(l2, font=anton(size))) / 2, 170 + size * 1.1), l2, anton(size))
    KT = {"muzik": ("ŞARKICILAR SERİSİ", "MUSIC LEGENDS"), "bilim": ("BİLİM İNSANLARI SERİSİ", "GREAT MINDS"),
          "tarih": ("TARİHÎ ŞAHSİYETLER SERİSİ", "HISTORY MAKERS"), "edebiyat": ("YAZARLAR VE ŞAİRLER SERİSİ", "GREAT WRITERS")}
    if st in KT: kick = KT[st][0 if lang == "tr" else 1]
    else: kick = ("SPORCULAR SERİSİ" if sport else "OYUNCULAR SERİSİ") if lang == "tr" else ("SPORTS LEGENDS" if sport else "MOVIE STARS")
    f = mont(24, 800); kicker(im, (W - d.textlength(kick, font=f) - 48) / 2, 150, kick)
    c1 = f"{len(S.get('questions') or [])} SORU" if lang == "tr" else f"{len(S.get('questions') or [])} QUESTIONS"
    c2 = (m.get("thumb_badge") or (f"SADECE GERÇEK HAYRANLAR {len(S.get('questions') or [])}/{len(S.get('questions') or [])}" if lang == "tr" else f"ONLY TRUE FANS GET {len(S.get('questions') or [])}/{len(S.get('questions') or [])}")).strip()
    c2 = c2.replace("i", "İ").upper() if lang == "tr" else c2.upper()
    fw = mont(24, 800); wid = d.textlength(c1, font=fw) + 40 + 14 + d.textlength(c2, font=fw) + 40
    x = chip(im, (W - wid) / 2, 570, c1) + 14; chip(im, x, 570, c2, fill=True)
    im.convert("RGB").save(out, quality=92)
    return out


def make(S, out, lang=None):
    lang = lang or S.get("lang", "tr"); m = S.get("meta") or {}
    th = (S.get("theme") or "").replace("İ", "i").lower()
    v3_explicit = (m.get("thumb_style") or "").lower() in ("kart", "buyutec", "vs", "premium", "skor")
    if not v3_explicit and any(k in th for k in ("ünlüler serisi", "oyuncular serisi", "sporcular serisi", "şarkıcılar serisi", "bilim insanları serisi",
                             "tarihî şahsiyetler serisi", "tarihi şahsiyetler serisi", "yazarlar ve şairler serisi", "movie stars series",
                             "sports legends series", "legends series", "music legends series", "great minds series",
                             "history makers series", "great writers series")) \
            or (m.get("thumb_style") or "").lower() in ("film", "muzik", "bilim", "tarih", "edebiyat") \
            or (m.get("thumb_style") or "").lower().startswith("spor"):
        return make_celeb(S, out, lang)
    if os.environ.get("THUMB_V3") != "0":  # v3 kapak sistemi (THUMB_V3=0 ile eski Pro+ tasarım)
        try:
            import thumb_v3
            return thumb_v3.make(S, out, lang)
        except Exception as e:
            print(f"[kapak] v3 kapak çizilemedi, eski tasarıma dönülüyor: {e!r}")
    raw = (m.get("thumb_top") or S.get("title") or "").strip()
    top = raw.replace("i", "İ").upper() if lang == "tr" else raw.upper()
    badge = (m.get("thumb_badge") or "").strip()
    n = len(S.get("questions") or []); nlv = len({q.get("lvl") for q in S.get("questions") or [] if q.get("lvl")}) or 3
    acc = ACCENTS[zlib.crc32(top.encode()) % len(ACCENTS)]
    im = stage(acc, seed=zlib.crc32(top.encode()) % 997)
    brand(im, lang)
    if badge: kicker(im, 60, 150, badge.upper() if lang == "en" else badge.replace("i", "İ").upper())
    l1, l2 = split_lines(top)
    d = ImageDraw.Draw(im); size = 132
    while max(d.textlength(l1, font=anton(size)), d.textlength(l2, font=anton(size))) > 640 and size > 60: size -= 4
    white_text(im, (56, 180), l1, anton(size))
    if l2: gold_text(im, (56, 180 + int(size * 1.14)), l2, anton(size))
    yb = 180 + int(size * 1.14) * (2 if l2 else 1) + 40
    x = chip(im, 60, max(yb, 520), (f"{n} SORU" if lang == "tr" else f"{n} QUESTIONS")) + 14
    chip(im, x, max(yb, 520), (f"{nlv} SEVİYE" if lang == "tr" else f"{nlv} LEVELS"), fill=True)
    # sağ: cam kart + fotoğraf (yoksa emoji)
    box = (760, 140, 1220, 590)
    glass(im, box, glow=acc)
    img = S.get("_thumb_img") if S.get("_thumb_img") and os.path.exists(S["_thumb_img"]) else None
    img = img or next((q["_img"] for q in S.get("questions") or [] if q.get("_img") and os.path.exists(q["_img"])), None)
    if img:
        photo(im, (box[0] + 18, box[1] + 18, box[2] - 18, box[3] - 18), img)
    else:
        em = EMOJI_RE.findall(m.get("youtube_title") or S.get("title") or "")
        e = emoji(em[-1], 230) if em else None
        if e: paste_c(im, e, (box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
        else: gold_text(im, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), "?", anton(260), anchor="mm")
    gold_circle(im, box[0] + 10, box[3] - 10, 62, "?", size=70)
    im.convert("RGB").save(out, quality=92)
    return out
