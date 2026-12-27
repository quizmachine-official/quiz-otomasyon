"""Büyüteç, Premium ve VS kapaklarına günün sorusundan küçük bir soru kartı ekleme denemesi."""
import os, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro as T
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageOps
from quiz import images
from quiz.kapak_ornek2 import cover, pop, grad, shadow_text, W, H
from quiz.kapak_ornek3 import rr, PAL
OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True); WHITE = (255, 255, 255, 255)


def foto(q, must, ban=("plunge", "swim", "people", "festival", "snake")):
    info = images.fetch(q, "/tmp/ornek_img"); t = (info or {}).get("title", ""); print(q, "→", t)
    assert info and any(k in t.lower() for k in must) and not any(b in t.lower() for b in ban), f"görsel uygun değil: {q} → {t}"
    return Image.open(info["path"]).convert("RGB")


def mini(im, box, etiket, q1, q2, opts, pal="gece"):
    """Küçük soru kartı: etiket, iki satır soru, 2x2 şık."""
    P = PAL[pal]; x0, y0, x1, y1 = box; w = x1 - x0
    rr(im, box, 22, P["card"], P["edge"], 3, shadow=170)
    fe = T.mont(16, 900); d = ImageDraw.Draw(im); ew = int(d.textlength(etiket, font=fe)) + 28
    rr(im, (x0 + 20, y0 - 16, x0 + 20 + ew, y0 + 16), 16, P["edge"]); d = ImageDraw.Draw(im)
    d.text((x0 + 20 + ew / 2, y0), etiket, font=fe, fill=(10, 14, 30, 255), anchor="mm")
    fq = T.mont(23, 800)
    while max(d.textlength(q1, font=fq), d.textlength(q2, font=fq)) > w - 44: fq = T.mont(fq.size - 1, 800)
    d.text((x0 + 22, y0 + 28), q1, font=fq, fill=WHITE); d.text((x0 + 22, y0 + 28 + int(fq.size * 1.25)), q2, font=fq, fill=WHITE)
    ow = (w - 44 - 12) // 2; top = y0 + 28 + int(fq.size * 2.5) + 14
    for i, o in enumerate(opts):
        cx = x0 + 22 + (i % 2) * (ow + 12); cy = top + (i // 2) * 54
        rr(im, (cx, cy, cx + ow, cy + 44), 22, P["opt"], P["optedge"], 2); d = ImageDraw.Draw(im)
        d.ellipse((cx + 8, cy + 7, cx + 38, cy + 37), fill=P["dot"] + (255,)); d.text((cx + 23, cy + 22), "ABCD"[i], font=T.mont(17, 900), fill=P["dotink"] + (255,), anchor="mm")
        fo = T.mont(21, 700)
        while d.textlength(o, font=fo) > ow - 56: fo = T.mont(fo.size - 1, 700)
        d.text((cx + 48, cy + 22), o, font=fo, fill=WHITE, anchor="lm")


def buyutec(ph):
    base = pop(cover(ImageOps.mirror(ph), W, H)); im = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(22))).enhance(0.55).convert("RGBA")
    cx, cy, r = 905, 255, 185
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255); im.paste(base.convert("RGBA"), (0, 0), m)
    d = ImageDraw.Draw(im)
    d.ellipse((cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12), outline=(255, 241, 226, 255), width=10)
    d.ellipse((cx - r - 24, cy - r - 24, cx + r + 24, cy + r + 24), outline=(240, 110, 30, 255), width=13)
    ang = math.radians(-40); x1, y1 = cx + (r + 28) * math.cos(ang), cy + (r + 28) * math.sin(ang)
    for wdt, col in ((52, (255, 241, 226, 255)), (36, (240, 110, 30, 255))): d.line([(x1, y1), (x1 + 80, y1 - 66)], fill=col, width=wdt)
    grad(im, [(0, 235), (0.42, 120), (0.6, 0), (1, 0)], True)
    T.brand(im, "tr"); T.kicker(im, 60, 150, "DÜNYA MUTFAKLARI")
    f = T.anton(150); T.white_text(im, (54, 190), "BU YEMEK", f); T.gold_text(im, (54, 352), "NEREDEN?", f)
    T.chip(im, 60, 572, "30 SORU", fill=True, size=34)
    mini(im, (745, 486, 1236, 700), "SORU 25 · ZOR", "Mole poblano sosundaki", "şaşırtıcı malzeme hangisi?", ["Çikolata", "Bal", "Yoğurt", "Zeytin"])
    return im


def premium(ph):
    im = pop(cover(ph, W, H, 0.5), 1.08, 1.05).convert("RGBA")
    grad(im, [(0, 130), (0.3, 0), (0.55, 40), (1, 245)]); grad(im, [(0, 170), (0.55, 0), (1, 0)], True)
    T.brand(im, "tr")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).text((W - 60, 20), "30", font=T.anton(200), fill=(0, 0, 0, 0), stroke_width=3, stroke_fill=(255, 255, 255, 220), anchor="ra"); im.alpha_composite(ov)
    d = ImageDraw.Draw(im); d.rectangle((60, 436, 124, 442), fill=T.hexc(T.GOLD))
    d.text((142, 427), "KIŞ TESTİ  ·  30 SORU", font=T.mont(24, 800), fill=T.hexc(T.GOLD))
    f = T.anton(96); d.text((60, 470), "KUTUPLARI NE KADAR", font=f, fill=WHITE); d.text((60, 570), "TANIYORSUN?", font=f, fill=T.hexc(T.GOLD))
    mini(im, (805, 486, 1236, 692), "SORU 1 · KOLAY", "Kutup ayıları doğal olarak", "hangi bölgede yaşar?", ["Kuzey Kutbu", "Antarktika", "Amazon", "Sahra"])
    return im


def vs(a, b):
    im = Image.new("RGBA", (W, H), T.INK)
    L = pop(cover(a, 700, H, 0.35)); b = b.crop((0, 0, b.width, int(b.height * 0.66))); R = pop(cover(b, 700, H, 0.0))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon([(0, 0), (700, 0), (580, H), (0, H)], fill=255)
    lay = Image.new("RGBA", (W, H)); lay.paste(L, (0, 0)); im.paste(lay, (0, 0), m)
    m2 = Image.new("L", (W, H), 0); ImageDraw.Draw(m2).polygon([(700, 0), (W, 0), (W, H), (580, H)], fill=255)
    lay2 = Image.new("RGBA", (W, H)); lay2.paste(R, (580, 0)); im.paste(lay2, (0, 0), m2)
    ImageDraw.Draw(im).line([(700, 0), (580, H)], fill=T.hexc(T.GOLD), width=12)
    grad(im, [(0, 200), (0.35, 0), (0.6, 0), (1, 230)])
    T.brand(im, "tr"); f = T.anton(118)
    shadow_text(im, (330, 160), "FRANSA", f, anchor="mm"); shadow_text(im, (960, 160), "RUSYA", f, anchor="mm")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((556, 256, 724, 424), fill=(0, 0, 0, 170)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im); d.ellipse((554, 244, 726, 416), fill=T.hexc(T.GOLD), outline=(255, 255, 255, 255), width=6)
    d.text((640, 332), "VS", font=T.anton(92), fill=T.INK, anchor="mm")
    mini(im, (395, 470, 885, 690), "SORU 30 · UZMAN", "Hangi ülke daha çok", "saat dilimi kullanır?", ["Fransa", "Rusya", "ABD", "Çin"])
    return im


m = foto("Mole poblano", ("mole",)); buyutec(m).convert("RGB").save(f"{OUT}/m_buyutec.jpg", quality=94)
pb = None
for q in ("Polar bear Svalbard", "Polar bear walking on ice", "Polar bear Churchill Manitoba", "Ursus maritimus Svalbard", "Polar bear"):
    try: pb = foto(q, ("polar bear", "ursus maritimus", "isbjørn"), ban=("plunge", "swim", "people", "festival", "tyrannus", "danger", "sign", "skull", "zoo", "statue")); break
    except AssertionError as e: print(e)
premium(pb).convert("RGB").save(f"{OUT}/m_premium.jpg", quality=94)
e = foto("Eiffel Tower", ("eiffel",)); s = foto("Saint Basil's Cathedral", ("basil",)); vs(e, s).convert("RGB").save(f"{OUT}/m_vs.jpg", quality=94)
print("tamam")
