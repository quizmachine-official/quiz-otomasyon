"""İkinci tur kapak konseptleri (deneme): VS bölünmüş, büyüteç gizemi, skor meydan okuması, premium editoryal."""
import os, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro as T
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from quiz import images
W, H = 1280, 720; OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)
INK = T.INK; WHITE = (255, 255, 255, 255); RED = (235, 35, 45, 255)


def foto(q):
    info = images.fetch(q, "/tmp/ornek_img"); print(q, "→", info and info.get("title"))
    return Image.open(info["path"]).convert("RGB") if info else None


def cover(im, w, h, fy=0.5):
    s = max(w / im.width, h / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x = (im.width - w) // 2; y = int((im.height - h) * fy); return im.crop((x, y, x + w, y + h))


def pop(im, c=1.15, s=1.12): return ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(s)).enhance(c)


def shadow_text(im, xy, text, font, fill=WHITE, anchor="la", blur=8):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((xy[0] + 3, xy[1] + 6), text, font=font, fill=(0, 0, 0, 210), anchor=anchor)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); ImageDraw.Draw(im).text(xy, text, font=font, fill=fill, anchor=anchor)


def grad(im, stops, horizontal=False, col=(8, 10, 20)):
    m = Image.new("L", (W, H)); d = ImageDraw.Draw(m); n = W if horizontal else H
    for i in range(n):
        t = i / (n - 1)
        for (a, va), (b, vb) in zip(stops, stops[1:]):
            if a <= t <= b: v = va + (vb - va) * (t - a) / max(b - a, 1e-6); break
        (d.line((i, 0, i, H), fill=int(v)) if horizontal else d.line((0, i, W, i), fill=int(v)))
    lay = Image.new("RGBA", (W, H), (*col, 255)); lay.putalpha(m); im.alpha_composite(lay)


# 1) VS: iki fotoğraf yan yana, ortada şimşekli VS, üstte karşılaştırma
def vs(a, b):
    im = Image.new("RGBA", (W, H), INK)
    L = pop(cover(a, 700, H, 0.35)); b = b.crop((0, 0, b.width, int(b.height * 0.66))); R = pop(cover(b, 700, H, 0.0))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon([(0, 0), (700, 0), (580, H), (0, H)], fill=255)
    lay = Image.new("RGBA", (W, H)); lay.paste(L, (0, 0)); im.paste(lay, (0, 0), m)
    m2 = Image.new("L", (W, H), 0); ImageDraw.Draw(m2).polygon([(700, 0), (W, 0), (W, H), (580, H)], fill=255)
    lay2 = Image.new("RGBA", (W, H)); lay2.paste(R, (580, 0)); im.paste(lay2, (0, 0), m2)
    d = ImageDraw.Draw(im); d.line([(700, 0), (580, H)], fill=T.hexc(T.GOLD), width=12)
    grad(im, [(0, 200), (0.38, 0), (0.7, 0), (1, 210)])
    T.brand(im, "tr")
    f = T.anton(118)
    shadow_text(im, (330, 160), "FRANSA", f, anchor="mm"); shadow_text(im, (960, 160), "RUSYA", f, anchor="mm")
    T.gold_circle(im, 640, 380, 92, "VS", size=96)
    fq = T.mont(40, 900); q = "HANGİSİ DAHA ÇOK SAAT DİLİMİ KULLANIR?"
    while d.textlength(q, font=fq) > 1180: fq = T.mont(fq.size - 2, 900)
    shadow_text(im, (640, 640), q, fq, anchor="mm")
    return im


# 2) Büyüteç: fotoğraf bulanık, maskotun büyüteci bir bölümü net gösteriyor
def buyutec(ph):
    from PIL import ImageOps; base = pop(cover(ImageOps.mirror(ph), W, H)); blur = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(22))).enhance(0.55).convert("RGBA")
    cx, cy, r = 880, 330, 210
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    blur.paste(base.convert("RGBA"), (0, 0), m)
    d = ImageDraw.Draw(blur)
    for k in range(3): d.ellipse((cx - r - 14 - k, cy - r - 14 - k, cx + r + 14 + k, cy + r + 14 + k), outline=(255, 241, 226, 255), width=10)
    d.ellipse((cx - r - 26, cy - r - 26, cx + r + 26, cy + r + 26), outline=(240, 110, 30, 255), width=14)
    ang = math.radians(45); x1, y1 = cx + (r + 30) * math.cos(ang), cy + (r + 30) * math.sin(ang)
    d.line([(x1, y1), (x1 + 170, y1 + 170)], fill=(255, 241, 226, 255), width=56)
    d.line([(x1, y1), (x1 + 170, y1 + 170)], fill=(240, 110, 30, 255), width=40)
    grad(blur, [(0, 235), (0.45, 120), (0.62, 0), (1, 0)], True)
    T.brand(blur, "tr"); T.kicker(blur, 60, 150, "DÜNYA MUTFAKLARI")
    f = T.anton(150); T.white_text(blur, (54, 190), "BU YEMEK", f); T.gold_text(blur, (54, 352), "NEREDEN?", f)
    T.chip(blur, 60, 560, "30 SORU", fill=True, size=34)
    return blur


# 3) Skor meydan okuması: büyük skor kartı "__/30", seviye çubuğu
def skor():
    im = T.stage("#FF6B1A", seed=5, spot=(980, -80)); T.brand(im, "tr")
    T.kicker(im, 60, 150, "HESAP MAKİNESİ YASAK!")
    f = T.anton(150); T.white_text(im, (54, 182), "SKORUN", f); T.gold_text(im, (54, 344), "KAÇ OLUR?", f)
    T.chip(im, 60, 560, "30 SORU · ZİHİNDEN", fill=True, size=30)
    box = (760, 120, 1220, 600); T.glass(im, box, glow="#FF6B1A"); d = ImageDraw.Draw(im)
    e = T.emoji("🧮", 150); T.paste_c(im, e, 990, 230)
    d.text((990, 400), "? / 30", font=T.anton(140), fill=WHITE, anchor="mm")
    x0, x1, y = 800, 1180, 520; cols = [(22, 196, 107), (245, 183, 0), (255, 107, 26), (229, 57, 53)]; seg = (x1 - x0) / 4
    for i, c in enumerate(cols): d.rounded_rectangle((x0 + i * seg + 3, y, x0 + (i + 1) * seg - 3, y + 22), 11, fill=c + (255,))
    for t, xx, an in (("KOLAY", x0, "lm"), ("UZMAN", x1, "rm")): d.text((xx, y + 48), t, font=T.mont(20, 800), fill=WHITE, anchor=an)
    return im


# 4) Premium editoryal: tam fotoğraf, sade ve küçük tipografi, içi boş büyük "30"
def premium(ph):
    im = pop(cover(ph, W, H, 0.45), 1.08, 1.05).convert("RGBA")
    grad(im, [(0, 120), (0.3, 0), (0.55, 30), (1, 245)])
    grad(im, [(0, 160), (0.55, 0), (1, 0)], True)
    T.brand(im, "tr")
    f30 = T.anton(230); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.text((W - 60, 20), "30", font=f30, fill=(0, 0, 0, 0), stroke_width=3, stroke_fill=(255, 255, 255, 220), anchor="ra"); im.alpha_composite(ov)
    d = ImageDraw.Draw(im); d.rectangle((60, 436, 124, 442), fill=T.hexc(T.GOLD))
    T.spaced = None
    d.text((142, 427), "KIŞ TESTİ  ·  30 SORU", font=T.mont(24, 800), fill=T.hexc(T.GOLD))
    f = T.anton(104); d.text((60, 470), "KUTUPLARI NE KADAR", font=f, fill=WHITE); d.text((60, 576), "TANIYORSUN?", font=f, fill=T.hexc(T.GOLD))
    return im


if __name__ == "__main__":
    a, b = foto("Eiffel Tower"), foto("Saint Basil's Cathedral")
    if a and b: vs(a, b).convert("RGB").save(f"{OUT}/k1_vs.jpg", quality=93)
    m = foto("Mole poblano")
    if m: buyutec(m).convert("RGB").save(f"{OUT}/k2_buyutec.jpg", quality=93)
    skor().convert("RGB").save(f"{OUT}/k3_skor.jpg", quality=93)
    au = foto("Aurora borealis")
    if au: premium(au).convert("RGB").save(f"{OUT}/k4_premium.jpg", quality=93)
    print("tamam")
