"""Instagram Reels kapağı (28 Ara, kullanıcı "I" tasarımını yanık turuncu #E0621E şeritle seçti): üstte turuncu seri
şeridi (maskot + seri adı), altında seviye renginde ince çizgi; ortada soruyla ilgili fotoğraf (cevabı ele veriyorsa bulanık;
yoksa maskot); altta lacivert zemin, büyük konu başlığı ve "SEVİYE · 3 SORU" rozeti. Önemli her şey profil ızgarasının
3:4 kırpımında (y 240–1680)."""
import os
from PIL import Image, ImageDraw, ImageFilter
import short_cover as SC

W, H = 1080, 1920
STRIP = (224, 98, 30); NAVY = SC.NAVY; WHITE = (255, 255, 255)
TX = {"tr": {"n": "{n} SORU", "seri": "GÜNÜN TESTİ"}, "en": {"n": "{n} QUESTIONS", "seri": "DAILY QUIZ"}}


def _up(t, lang):
    return t.replace("i", "İ").replace("ı", "I").upper() if lang == "tr" else t.upper()


def seri(S, lang):
    try:
        import thumb_v3
        s = thumb_v3.seri_name(S, lang)
        if s: return s
    except Exception: pass
    m = S.get("meta") or {}   # 29 Ara: seri yoksa setin kendi rozeti ("EFSANE OYUNLAR"); genel "GÜNÜN TESTİ" en son
    for k in ("thumb_badge", "thumb_top"):
        if m.get(k) or S.get(k): return _up(str(m.get(k) or S.get(k)).replace(" TESTİ", "").replace(" TESTI", ""), lang)
    return TX[lang]["seri"]


def konu(S, lang):
    m = S.get("meta") or {}
    if isinstance(m.get("thumb_hook"), list) and m["thumb_hook"]: return " ".join(m["thumb_hook"])
    th = str(S.get("theme") or "")
    if ":" in th: return _up(th.split(":", 1)[1].strip(), lang)
    t = str(S.get("title") or th)
    for suf in (" TESTİ", " TESTI", " QUIZ"): t = t[:-len(suf)] if t.endswith(suf) else t
    return _up(t, lang)


def make(S, qi, level, out, lang=None, n=3, badge=None):
    lang = lang or S.get("lang", "tr"); q = S["questions"][qi]; c = SC.LVC.get(level, STRIP)
    path = q.get("_img") if q.get("_img") and os.path.exists(q["_img"]) and not q.get("_ph") else None
    fg_bottom = 980
    if path:
        blur = not (q.get("img_acik") is True or q.get("emoji"))
        src = Image.open(path).convert("RGB")
        if src.width / src.height > 0.85:
            # 29 Ara kullanıcı: yatay fotoğraf dikeye zorla kırpılınca anlamsız bir parça ve bulanık görünüyordu.
            # Fotoğraf tam genişlikte, bütün hâliyle; arkasında aynı fotoğrafın koyu bulanık zemini.
            img = SC._cover(path, blur=True)
            img = Image.blend(img, Image.new("RGBA", (W, H), NAVY + (255,)), 0.45)
            fw = W; fh = int(src.height * W / src.width)
            if fh > 900: fh = 900; fw = int(src.width * 900 / src.height)
            fg = src.resize((fw, fh), Image.LANCZOS)
            if blur: fg = fg.resize((max(1, fw // 10), max(1, fh // 10)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize((fw, fh), Image.BICUBIC)
            y0 = 452; img.paste(fg, ((W - fw) // 2, y0)); fg_bottom = y0 + fh - 120
        else:
            img = SC._cover(path, blur=blur)
    else:
        img = Image.new("RGBA", (W, H), NAVY + (255,)); gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse((W / 2 - 380, 430, W / 2 + 380, 1100), fill=STRIP + (120,)); img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(110)))
        m = Image.open(SC.A("mascot.png")).convert("RGBA").resize((360, 360), Image.LANCZOS); img.alpha_composite(m, (W // 2 - 180, 560))
    # alttan lacivert geçiş
    import numpy as np
    yy = np.arange(H, dtype=np.float32); g = np.clip((yy - fg_bottom) / 230, 0, 1)
    ov = Image.new("RGBA", (W, H), NAVY + (255,)); ov.putalpha(Image.fromarray((np.repeat(g[:, None], W, 1) * 255).astype(np.uint8), "L")); img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    # seri şeridi
    d.rectangle((0, 240, W, 420), fill=STRIP); d.rectangle((0, 420, W, 432), fill=c)
    m = Image.open(SC.A("mascot.png")).convert("RGBA").resize((96, 96), Image.LANCZOS); img.alpha_composite(m, (62, 282))
    st = seri(S, lang); f = SC.D(62)
    while d.textlength(st, font=f) > W - 230 and f.size > 34: f = SC.D(f.size - 4)
    d.text((180, 330), st, font=f, fill=WHITE, anchor="lm")
    # konu başlığı (alttan yukarı yerleşir: rozet 3:4 alanın içinde kalsın)
    t = konu(S, lang); fs = 170; lines = [t]
    while fs > 80:
        f = SC.D(fs); lines = SC._wrap(d, t, f, 960)
        if len(lines) <= 2 and all(d.textlength(l, font=f) <= 960 for l in lines): break
        fs -= 8
    f = SC.D(fs); lh = int(fs * 1.04); pill_h = 88
    y = 1640 - pill_h - 30 - lh * len(lines)
    for l in lines: d.text((W / 2, y), l, font=f, fill=WHITE, anchor="ma"); y += lh
    pt = f'{badge or SC.TX[lang]["lv"].get(level, "")} · {TX[lang]["n"].format(n=n)}'; fp = SC.D(48); tw = d.textlength(pt, font=fp)
    if badge: c = STRIP
    y += 30; d.rounded_rectangle((W / 2 - tw / 2 - 40, y, W / 2 + tw / 2 + 40, y + pill_h), radius=pill_h // 2, fill=c)
    d.text((W / 2, y + pill_h / 2), pt, font=fp, fill=WHITE, anchor="mm")
    img.convert("RGB").save(out, quality=92); return out
