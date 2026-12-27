"""Yeni kapak tasarımı örnekleri (deneme): büyük fotoğraf + kanca başlık, ve soru kartlı varyant. Çıktı: out/ornek/*.jpg"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro as T
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from quiz import images
W, H = 1280, 720; OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)
INK = T.INK; WHITE = (255, 255, 255, 255)

ORN = [  # (dosya adı, görsel araması, renk, üst satır, kanca başlık 2 satır, soru sayısı)
    ("hangisi_buyuk", "1915 Çanakkale Bridge", "#2F6BFF", "HANGİSİ BÜYÜK?", ["HARİTA SENİ", "KANDIRIYOR!"], 30),
    ("zihinden_hesapla", "Wooden abacus beads", "#FF6B1A", "ZİHİNDEN HESAPLA", ["HESAP MAKİNESİ", "YASAK!"], 30),
    ("dunya_mutfaklari", "Mole poblano", "#16C46B", "DÜNYA MUTFAKLARI", ["BU YEMEK", "NEREDEN?"], 30),
]


def foto(q):
    info = images.fetch(q, "/tmp/ornek_img")
    return Image.open(info["path"]).convert("RGB") if info else None


def cover(im, w, h):
    s = max(w / im.width, h / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x = (im.width - w) // 2; y = (im.height - h) // 2; return im.crop((x, y, x + w, y + h))


def fade_mask(w, h, x0, x1):
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m)
    for x in range(w): d.line((x, 0, x, h), fill=0 if x < x0 else 255 if x > x1 else int(255 * ((x - x0) / (x1 - x0)) ** 1.3))
    return m


def title(im, lines, x, y, maxw, size=150):
    d = ImageDraw.Draw(im)
    while max(d.textlength(l, font=T.anton(size)) for l in lines) > maxw and size > 70: size -= 4
    T.white_text(im, (x, y), lines[0], T.anton(size)); T.gold_text(im, (x, y + int(size * 1.08)), lines[1], T.anton(size))
    return y + int(size * 1.08) * 2


def yeni_a(ph, acc, ust, lines, n):
    """Büyük fotoğraf: sağ %58'i kaplar, sola doğru seri rengine erir; solda büyük kanca başlık, tek büyük çip."""
    im = T.stage(acc, seed=3, spot=(300, -60))
    p = ImageEnhance.Contrast(ImageEnhance.Color(cover(ph, 760, H)).enhance(1.15)).enhance(1.08)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.paste(p, (W - 760, 0))
    lay.putalpha(fade_mask(W, H, W - 760, W - 520)); im.alpha_composite(lay)
    T.brand(im, "tr"); T.kicker(im, 60, 150, ust)
    yb = title(im, lines, 54, 182, 640)
    T.chip(im, 60, max(yb + 30, 560), f"{n} SORU", fill=True, size=34)
    return im


def yeni_b(ph, acc, ust, q, opts):
    """Soru kartı: fotoğraf tüm zemin (karartılmış), solda kanca, sağ altta setten gerçek bir soru ve dört şık."""
    im = ImageEnhance.Brightness(cover(ph, W, H)).enhance(0.8).convert("RGBA")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.putalpha(fade_mask(W, H, 0, 900).point(lambda v: 235 - int(v * 0.75)))
    blk = Image.new("RGBA", (W, H), (*T.hexc(acc)[:3], 255)); blk = Image.blend(blk, Image.new("RGBA", (W, H), (8, 10, 20, 255)), 0.72)
    blk.putalpha(sh.getchannel("A")); im.alpha_composite(blk)
    T.brand(im, "tr"); T.kicker(im, 60, 150, ust)
    title(im, ["BU SOSUN", "SIRRI NE?"], 54, 182, 600, 140)
    box = (680, 300, 1230, 670); T.glass(im, box, glow=acc); d = ImageDraw.Draw(im)
    f = T.mont(30, 800); words = q.split(); l1, l2 = T.split_lines(q)
    d.text((box[0] + 30, box[1] + 26), l1, font=f, fill=WHITE); d.text((box[0] + 30, box[1] + 64), l2, font=f, fill=WHITE)
    for i, o in enumerate(opts):
        cx = box[0] + 30 + (i % 2) * 255; cy = box[1] + 130 + (i // 2) * 105
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).rounded_rectangle((cx, cy, cx + 235, cy + 84), 22, fill=(255, 255, 255, 36), outline=(255, 255, 255, 120), width=2)
        im.alpha_composite(ov); d = ImageDraw.Draw(im)
        d.ellipse((cx + 12, cy + 20, cx + 56, cy + 64), fill=T.hexc(T.GOLD)); d.text((cx + 34, cy + 42), "ABCD"[i], font=T.mont(26, 900), fill=INK, anchor="mm")
        d.text((cx + 70, cy + 42), o, font=T.mont(28, 700), fill=WHITE, anchor="lm")
    T.gold_circle(im, box[2] - 16, box[1] + 8, 52, "?", size=60)
    return im


for ad, q, acc, ust, lines, n in ORN:
    ph = foto(q)
    if not ph: print("görsel yok", ad); continue
    yeni_a(ph, acc, ust, lines, n).convert("RGB").save(f"{OUT}/yeni_{ad}.jpg", quality=93)
    if ad == "dunya_mutfaklari":
        yeni_b(ph, acc, ust, "Mole poblano sosundaki şaşırtıcı malzeme?", ["Çikolata", "Bal", "Yoğurt", "Zeytin"]).convert("RGB").save(f"{OUT}/yeni_kart_{ad}.jpg", quality=93)
    print("tamam", ad)
