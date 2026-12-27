"""Soru kartlı kapak, rafine sürüm (deneme): iştah açıcı net fotoğraf, nötr karartma, yüksek kontrastlı kart, 3 renk paleti."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro as T
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageOps
from quiz import images
W, H = 1280, 720; OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)

PAL = {  # zemin karartması, kart dolgusu, kart kenarı, harf dairesi, harf rengi, şık dolgusu, vurgu (üst satır ve 2. başlık satırı)
    "gece":  dict(shade=(6, 9, 20), card=(10, 14, 30, 236), edge=(245, 183, 0, 255), dot=(245, 183, 0), dotink=(10, 14, 30), opt=(255, 255, 255, 22), optedge=(255, 255, 255, 70), acc=(245, 183, 0)),
    "sicak": dict(shade=(24, 10, 4), card=(34, 14, 6, 238), edge=(255, 122, 26, 255), dot=(255, 122, 26), dotink=(255, 255, 255), opt=(255, 240, 225, 26), optedge=(255, 200, 160, 80), acc=(255, 160, 60)),
    "turuncu": dict(shade=(6, 9, 20), card=(10, 14, 30, 236), edge=(255, 122, 26, 255), dot=(255, 122, 26), dotink=(255, 255, 255), opt=(255, 255, 255, 22), optedge=(255, 255, 255, 70), acc=(255, 122, 26)),
    "karma": dict(shade=(6, 9, 20), card=(10, 14, 30, 236), edge=(255, 122, 26, 255), dot=(255, 122, 26), dotink=(255, 255, 255), opt=(255, 255, 255, 22), optedge=(255, 255, 255, 70), acc=(245, 183, 0)),
    "acik":  dict(shade=(14, 10, 8), card=(255, 252, 247, 250), edge=(255, 122, 26, 255), dot=(255, 122, 26), dotink=(255, 255, 255), opt=(255, 122, 26, 20), optedge=(255, 122, 26, 90), acc=(255, 170, 40), dark=True),
}


def cover(im, w, h, fx=0.5, fy=0.5):
    s = max(w / im.width, h / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x = int((im.width - w) * fx); y = int((im.height - h) * fy); return im.crop((x, y, x + w, y + h))


def grade(im):
    im = ImageEnhance.Color(im).enhance(1.25); im = ImageEnhance.Contrast(im).enhance(1.12)
    r, g, b = im.split(); r = r.point(lambda v: min(255, int(v * 1.05))); b = b.point(lambda v: int(v * 0.94))  # sıcak ton
    im = Image.merge("RGB", (r, g, b))
    return im.filter(ImageFilter.UnsharpMask(radius=2, percent=90, threshold=2))


def mask_lr(x0, x1, a0, a1):
    m = Image.new("L", (W, H)); d = ImageDraw.Draw(m)
    for x in range(W):
        t = 0 if x <= x0 else 1 if x >= x1 else (x - x0) / (x1 - x0)
        d.line((x, 0, x, H), fill=int(a0 + (a1 - a0) * t))
    return m


def rr(im, box, r, fill, outline=None, width=0, shadow=0):
    if shadow:
        s = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(s).rounded_rectangle((box[0], box[1] + 18, box[2], box[3] + 18), r, fill=(0, 0, 0, shadow))
        im.alpha_composite(s.filter(ImageFilter.GaussianBlur(22)))
    S = 2; w, h = box[2] - box[0], box[3] - box[1]
    t = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); ImageDraw.Draw(t).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=fill, outline=outline, width=width * S)
    im.alpha_composite(t.resize((w, h), Image.LANCZOS), (box[0], box[1]))


def kart(ph, p, out, ust="DÜNYA MUTFAKLARI", l1="BU SOSUN", l2="SIRRI NE?", etiket="SORU 25 · ZOR", q1="Mole poblano sosundaki", q2="şaşırtıcı malzeme hangisi?", opts=("Çikolata", "Bal", "Yoğurt", "Zeytin"), mirror=True):
    P = PAL[p]; dark_card = P.get("dark")
    im = grade(cover(ImageOps.mirror(ph) if mirror else ph, W, H, 0.5, 0.45)).convert("RGBA")
    lay = Image.new("RGBA", (W, H), (*P["shade"], 255)); lay.putalpha(mask_lr(380, 820, 238, 0)); im.alpha_composite(lay)
    vg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(vg).rectangle((0, 0, W, H), fill=(0, 0, 0, 0))
    bot = Image.new("RGBA", (W, H), (*P["shade"], 255)); m = Image.new("L", (W, H)); md = ImageDraw.Draw(m)
    for y in range(H): md.line((0, y, W, y), fill=int(170 * max(0, (y - 430) / 290) ** 1.4))
    bot.putalpha(m); im.alpha_composite(bot)
    T.brand(im, "tr")
    d = ImageDraw.Draw(im); acc = P["acc"]
    d.rectangle((60, 148, 94, 152), fill=acc + (255,)); d.text((108, 150), ust, font=T.mont(24, 800), fill=acc + (255,), anchor="lm")
    f = T.anton(152)
    while max(ImageDraw.Draw(im).textlength(x, font=f) for x in (l1, l2)) > 620: f = T.anton(f.size - 4)
    T.white_text(im, (54, 186), l1, f)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((57, 186 + int(f.size * 1.08) + 6), l2, font=f, fill=(0, 0, 0, 200))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8))); ImageDraw.Draw(im).text((54, 186 + int(f.size * 1.08)), l2, font=f, fill=acc + (255,))
    g0 = T.GOLD; T.GOLD = "#%02X%02X%02X" % P["edge"][:3]; T.chip(im, 60, 590, "30 SORU", fill=True, size=30); T.GOLD = g0
    # soru kartı
    box = (700, 330, 1236, 672)
    rr(im, box, 30, P["card"], P["edge"], 3, shadow=170)
    d = ImageDraw.Draw(im); ink = (20, 14, 10, 255) if dark_card else (255, 255, 255, 255)
    rr(im, (box[0] + 28, box[1] - 22, box[0] + 210, box[1] + 22), 22, P["edge"])
    ImageDraw.Draw(im).text((box[0] + 119, box[1]), etiket, font=T.mont(20, 900), fill=(255, 255, 255, 255) if p != "gece" else (10, 14, 30, 255), anchor="mm")
    d = ImageDraw.Draw(im)
    d.text((box[0] + 32, box[1] + 44), q1, font=T.mont(31, 800), fill=ink)
    d.text((box[0] + 32, box[1] + 84), q2, font=T.mont(31, 800), fill=ink)
    for i, o in enumerate(opts):
        cx = box[0] + 30 + (i % 2) * 246; cy = box[1] + 148 + (i // 2) * 88
        rr(im, (cx, cy, cx + 230, cy + 72), 36, P["opt"], P["optedge"], 2)
        d = ImageDraw.Draw(im)
        d.ellipse((cx + 12, cy + 14, cx + 56, cy + 58), fill=P["dot"] + (255,)); d.text((cx + 34, cy + 36), "ABCD"[i], font=T.mont(24, 900), fill=P["dotink"] + (255,), anchor="mm")
        fo = T.mont(29, 700)
        while d.textlength(o, font=fo) > 146: fo = T.mont(fo.size - 1, 700)
        d.text((cx + 72, cy + 36), o, font=fo, fill=ink, anchor="lm")
    # köşede maskot: "?" yerine marka karakteri
    mm = Image.open(os.path.join(os.path.dirname(__file__), "..", "assets", "mascot.png")).convert("RGBA"); mm = mm.crop(mm.getbbox()).resize((118, 118), Image.LANCZOS)
    pad = 8; st = Image.new("RGBA", (134, 134), (0, 0, 0, 0)); o = Image.new("RGBA", st.size, (255, 255, 255, 255))
    a = Image.new("L", st.size, 0); a.paste(mm.getchannel("A"), (pad, pad)); o.putalpha(a.filter(ImageFilter.MaxFilter(11))); st.alpha_composite(o); st.alpha_composite(mm, (pad, pad))
    T.paste_c(im, st.rotate(-12, Image.BICUBIC, expand=True), box[2] - 18, box[1] - 18)
    im.convert("RGB").save(out, quality=94)


if __name__ == "__main__":
    ph = None
    for q in ("Mole poblano",):
        info = images.fetch(q, "/tmp/ornek_img")
        if info and "mole" in info["title"].lower() and "snake" not in info["title"].lower() and ("poblano" in info["title"].lower() or "chick" in info["title"].lower()): ph = Image.open(info["path"]).convert("RGB"); print(q, "→", info["title"], ph.size); break
    assert ph is not None, "doğru mole poblano fotoğrafı bulunamadı"
    for p in PAL: kart(ph, p, f"{OUT}/kart_{p}.jpg")
    info = images.fetch("Gold nugget", "/tmp/ornek_img"); print("altın →", info and info["title"])
    if info and ("gold" in info["title"].lower() or "nugget" in info["title"].lower()):
        g = Image.open(info["path"]).convert("RGB")
        for p in ("gece", "sicak"):
            kart(g, p, f"{OUT}/kart2_{p}.jpg", ust="HANGİSİ PAHALI?", l1="ALTINDAN", l2="BİLE PAHALIYDI!", etiket="SORU 21 · ZOR",
                 q1="19. yüzyılda altından bile", q2="pahalı olan metal hangisi?", opts=("Bakır", "Alüminyum", "Kurşun", "Çinko"), mirror=False)
    print("tamam")
