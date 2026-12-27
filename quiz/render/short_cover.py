"""Shorts kapağı (dikey 1080x1920, kullanıcı 28 Ara'da "B" tasarımını seçti): soruyla ilgili tam ekran fotoğraf, logo,
seviye etiketi, büyük soru, 4 şık, "SEN BİLİR MİSİN?". Önemli öğeler akışta kırpılmayan orta 4:5 alanda (y 285–1635).
Fotoğraf cevabı ele veriyorsa (img_acik yok) bulanık kullanılır; görsel yoksa seviye renginde zemin + maskot."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
A = lambda p: os.path.join(os.path.dirname(__file__), "..", "..", "assets", p)
F = lambda s: ImageFont.truetype(A("Outfit-Bold.ttf"), s)
D = lambda s: ImageFont.truetype(A("fonts/ArchivoBlack-Regular.ttf"), s)
AN = lambda s: ImageFont.truetype(A("fonts/Anton-Regular.ttf"), s)
NAVY = (14, 18, 32); ORA = (255, 122, 26); YEL = (255, 214, 0)
LVC = {"easy": (34, 197, 94), "medium": (255, 170, 30), "hard": (255, 107, 26), "expert": (168, 85, 247), "impossible": (239, 68, 68)}
HOOKS = {   # karışık kullanılır (kullanıcı 28 Ara); uydurma istatistik içeren ifade YOK
    "tr": {"easy": ["3 SANİYEDE BİL!", "SENCE HANGİSİ?", "İLK TAHMİNİN NE?", "BUNU HERKES BİLİR… SEN?", "SEN BİLİR MİSİN?"],
           "medium": ["SENCE HANGİSİ?", "BİLEN YORUMA!", "İLK TAHMİNİN NE?", "EMİN MİSİN?", "SEN BİLİR MİSİN?"],
           "hard": ["BİLEN YORUMA!", "BİLEMEZSİN!", "SADECE UZMANLAR BİLİR!", "ZOR AMA İMKANSIZ DEĞİL!"],
           "expert": ["SADECE UZMANLAR BİLİR!", "BİLEMEZSİN!", "BİLEN YORUMA!", "GERÇEK UZMAN MISIN?"]},
    "en": {"easy": ["GUESS IN 3 SECONDS!", "WHICH ONE?", "FIRST GUESS?", "DO YOU KNOW IT?"],
           "medium": ["WHICH ONE?", "COMMENT IF YOU KNOW!", "ARE YOU SURE?", "DO YOU KNOW IT?"],
           "hard": ["COMMENT IF YOU KNOW!", "BET YOU CAN'T!", "ONLY EXPERTS KNOW!"],
           "expert": ["ONLY EXPERTS KNOW!", "BET YOU CAN'T!", "TRUE EXPERT?"]}}


def pick_hook(S, qi, level, lang):
    import zlib
    pool = HOOKS[lang].get(level) or [TX[lang]["hook"]]
    k = zlib.crc32(f'{S.get("theme", "")}|{S["questions"][qi]["q"]}|{level}'.encode())
    return pool[k % len(pool)]


TX = {"tr": {"lv": {"easy": "KOLAY", "medium": "ORTA", "hard": "ZOR", "expert": "UZMAN", "impossible": "İMKANSIZ"}, "soru": "SORU", "hook": "SEN BİLİR MİSİN?"},
      "en": {"lv": {"easy": "EASY", "medium": "MEDIUM", "hard": "HARD", "expert": "EXPERT", "impossible": "IMPOSSIBLE"}, "soru": "QUESTION", "hook": "DO YOU KNOW IT?"}}


def _cover(p, blur):
    im = Image.open(p).convert("RGB"); r = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
    if blur: im = im.resize((W // 10, H // 10), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
    return im.convert("RGBA")


def _grad(img, y0, y1, a0, a1):
    yy = np.arange(H, dtype=np.float32); g = np.clip((yy - y0) / (y1 - y0), 0, 1) * (a1 - a0) + a0
    g = np.maximum(g, np.clip(1 - yy / 420, 0, 1) * 0.66)
    ov = Image.new("RGBA", (W, H), NAVY + (255,)); ov.putalpha(Image.fromarray((np.repeat(g[:, None], W, 1) * 255).astype(np.uint8), "L"))
    img.alpha_composite(ov)


def _wrap(d, t, f, mw):
    out, cur = [], ""
    for w in t.split():
        x = (cur + " " + w).strip()
        if d.textlength(x, font=f) <= mw: cur = x
        else: out.append(cur); cur = w
    out.append(cur); return out


def make(S, qi, level, out, lang=None):
    lang = lang or S.get("lang", "tr"); L = TX[lang]; q = S["questions"][qi]; c = LVC.get(level, ORA)
    path = q.get("_img") if q.get("_img") and os.path.exists(q["_img"]) and not q.get("_ph") else None
    if path:
        img = _cover(path, blur=not (q.get("img_acik") is True or q.get("emoji"))); _grad(img, 640, 1250, 0.18, 0.95)
    else:
        img = Image.new("RGBA", (W, H), NAVY + (255,)); gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse((W / 2 - 420, 260, W / 2 + 420, 900), fill=c + (120,)); img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(120)))
        m = Image.open(A("mascot.png")).convert("RGBA").resize((300, 300), Image.LANCZOS); img.alpha_composite(m, (W // 2 - 150, 420))
    d = ImageDraw.Draw(img)
    m = Image.open(A("mascot.png")).convert("RGBA").resize((86, 86), Image.LANCZOS); img.alpha_composite(m, (70, 320))
    br = S.get("brand") or (["Quiz", "Makinesi"] if lang == "tr" else ["Quiz", "Machine"])
    d.text((170, 340), br[0] + " ", font=F(44), fill="white"); d.text((170 + d.textlength(br[0] + " ", font=F(44)), 340), br[1], font=F(44), fill=ORA)
    t = f'{L["lv"].get(level, "")} {L["soru"]}'.strip(); f = D(44); tw = d.textlength(t, font=f)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 760, W / 2 + tw / 2 + 40, 840), radius=40, fill=c + (255,)); d.text((W / 2, 800), t, font=f, fill="white", anchor="mm")
    fq = F(84); ls = _wrap(d, q["q"], fq, 960)
    while len(ls) > 4 and fq.size > 56: fq = F(fq.size - 6); ls = _wrap(d, q["q"], fq, 960)
    y = 880
    for l in ls: d.text((W / 2, y), l, font=fq, fill="white", anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0, 160)); y += int(fq.size * 1.2)
    y += 30; bw, bh = 450, 96
    for i, o in enumerate(q["opts"][:4]):
        x = W / 2 - bw - 12 + (i % 2) * (bw + 24); yy = y + (i // 2) * (bh + 20)
        d.rounded_rectangle((x, yy, x + bw, yy + bh), radius=24, fill=(16, 20, 36, 235), outline=(255, 255, 255, 70), width=3)
        d.ellipse((x + 16, yy + 18, x + 76, yy + 78), fill=ORA); d.text((x + 46, yy + 48), "ABCD"[i], font=D(32), fill="white", anchor="mm")
        fo = F(46)
        while d.textlength(o, font=fo) > bw - 115 and fo.size > 26: fo = F(fo.size - 2)
        d.text((x + 96, yy + bh / 2), o, font=fo, fill="white", anchor="lm")
    y += 2 * (bh + 20)
    hk = pick_hook(S, qi, level, lang); fh = AN(110)
    while d.textlength(hk, font=fh) > 1000 and fh.size > 60: fh = AN(fh.size - 6)
    d.text((W / 2, min(max(y + 40, 1420), 1500)), hk, font=fh, fill=YEL, anchor="ma", stroke_width=4, stroke_fill=(0, 0, 0, 170))
    img.convert("RGB").save(out, quality=92)
    return out
