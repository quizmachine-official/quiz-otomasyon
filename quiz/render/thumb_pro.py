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
    d.text((x + 58 + d.textlength("QUIZ ", font=f), y + 23), "MACHINE" if lang == "en" else "MAKİNESİ", font=f, fill=hexc(GOLD), anchor="lm")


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


def make(S, out, lang=None):
    lang = lang or S.get("lang", "tr"); m = S.get("meta") or {}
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
