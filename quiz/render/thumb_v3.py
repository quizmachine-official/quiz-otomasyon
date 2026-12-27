"""YouTube kapak görseli, v3 (1280x720) — dört formatlı kapak sistemi, ortak marka dili:
  kart     (varsayılan) tam fotoğraf + büyük kanca başlık + setten gerçek bir soru kartı
  buyutec  fotoğraf bulanık, maskotun büyüteci bir bölümü net gösterir + küçük soru kartı
  vs       iki fotoğraf karşı karşıya + VS + küçük soru kartı (karşılaştırma soruları)
  premium  tam fotoğraf, sade tipografi, içi boş büyük soru sayısı + küçük soru kartı (özel günler)
  skor     fotoğrafsız setler: skor kartı "? / 30" + zorluk çubuğu
Renkler (karma palet): başlığın 2. satırı ve üst satır sarı; kart kenarı, soru etiketi, şık harfleri, çip ve marka turuncu;
clickbait etiketi/ok kırmızı. Ok ve halka şıkları ASLA göstermez (cevabı ele vermesin).

Set alanları (hepsi isteğe bağlı; yoksa makul varsayılan):
  thumb_style  kart | buyutec | vs | premium | skor
  thumb_hook   ["BU SOSUN", "SIRRI NE?"]  (yoksa thumb_badge, o da yoksa thumb_top)
  thumb_q      kapakta gösterilecek sorunun sırası (1'den başlar). Yoksa kapak görseliyle aynı görseli kullanan zor soru,
               o da yoksa görselli ilk zor/uzman soru seçilir ve arka plan o sorunun fotoğrafı olur (fotoğraf–soru uyumu).
  thumb_vs     ["FRANSA", "RUSYA"] ve thumb_img2 (VS'nin ikinci fotoğrafı)
  thumb_sticker kırmızı çıkartma yazısı, ör. "ŞAŞIRACAKSIN!" (yalnız doğruysa: "EN ZOR SORU!" sadece son/uzman soruda)
  thumb_kart   false → buyutec/vs/premium'da küçük soru kartını gösterme
  thumb_img_onay true → kapak görseli (ve VS'de thumb_img2) elle onaylı. Onaysızsa kapak görseli yalnız aynı görseli kullanan
               onaylı bir soru varsa kullanılır; yoksa arka plan seçilen sorunun kendi (onaylı) fotoğrafı olur, premium/VS kart'a döner.
"""
import math, os, zlib
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageOps
import thumb_pro as T

W, H = 1280, 720
YEL = (245, 183, 0); ORA = (255, 122, 26); RED = (232, 28, 36, 255); WHITE = (255, 255, 255, 255)
NAVY = (6, 9, 20); CARD = (10, 14, 30, 236); INK = (10, 14, 30, 255)
LV = {"tr": {"easy": "KOLAY", "medium": "ORTA", "hard": "ZOR", "expert": "UZMAN"},
      "en": {"easy": "EASY", "medium": "MEDIUM", "hard": "HARD", "expert": "EXPERT"}}
TX = {"tr": {"q": "SORU", "n": "{n} SORU", "score": "SKORUN", "score2": "KAÇ OLUR?", "easy": "KOLAY", "pro": "UZMAN"},
      "en": {"q": "QUESTION", "n": "{n} QUESTIONS", "score": "WHAT'S", "score2": "YOUR SCORE?", "easy": "EASY", "pro": "EXPERT"}}


def up(t, lang): return (t.replace("i", "İ").upper() if lang == "tr" else t.upper()).strip()


# ---------- yardımcılar ----------
def cover(im, w, h, fx=0.5, fy=0.5):
    s = max(w / im.width, h / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x = int((im.width - w) * fx); y = int((im.height - h) * fy); return im.crop((x, y, x + w, y + h))


def grade(im, sat=1.22, con=1.1):
    im = ImageEnhance.Color(im).enhance(sat); im = ImageEnhance.Contrast(im).enhance(con)
    return im.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))


def grad(im, stops, horizontal=False, col=NAVY):
    m = Image.new("L", (W, H)); d = ImageDraw.Draw(m); n = W if horizontal else H
    for i in range(n):
        t = i / (n - 1); v = stops[-1][1]
        for (a, va), (b, vb) in zip(stops, stops[1:]):
            if a <= t <= b: v = va + (vb - va) * (t - a) / max(b - a, 1e-6); break
        (d.line((i, 0, i, H), fill=int(v)) if horizontal else d.line((0, i, W, i), fill=int(v)))
    lay = Image.new("RGBA", (W, H), (*col, 255)); lay.putalpha(m); im.alpha_composite(lay)


def _shadowed(im, g, off=(4, 7), blur=7, a=170):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.paste((0, 0, 0, a), off, g.getchannel("A"))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); im.alpha_composite(g)


def rr(im, box, r, fill, outline=None, width=0, shadow=0):
    box = tuple(int(v) for v in box)
    if shadow:
        s = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(s).rounded_rectangle((box[0], box[1] + 16, box[2], box[3] + 16), r, fill=(0, 0, 0, shadow))
        im.alpha_composite(s.filter(ImageFilter.GaussianBlur(20)))
    S = 2; w, h = box[2] - box[0], box[3] - box[1]
    t = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    ImageDraw.Draw(t).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=fill, outline=outline, width=width * S)
    im.alpha_composite(t.resize((w, h), Image.LANCZOS), (box[0], box[1]))


def brand(im, lang, x=56, y=40):
    m = Image.open(T.ASSET("mascot.png")).convert("RGBA"); m = m.crop(m.getbbox()).resize((46, 46), Image.LANCZOS)
    im.alpha_composite(m, (x, y)); d = ImageDraw.Draw(im); f = T.mont(22, 800)
    d.text((x + 58, y + 23), "QUIZ ", font=f, fill=WHITE, anchor="lm")
    d.text((x + 58 + d.textlength("QUIZ ", font=f), y + 23), "MACHINE" if lang == "en" else "MAKİNESİ", font=f, fill=ORA + (255,), anchor="lm")


def kicker(im, x, y, text, col=YEL):
    d = ImageDraw.Draw(im); f = T.mont(24, 800)
    while d.textlength(text, font=f) > 560 and f.size > 16: f = T.mont(f.size - 2, 800)
    d.rectangle((x, y - 2, x + 34, y + 2), fill=col + (255,)); d.text((x + 48, y), text, font=f, fill=col + (255,), anchor="lm")


def title(im, l1, l2, x=54, y=186, maxw=620, size=152):
    d = ImageDraw.Draw(im); f = T.anton(size)
    while max(d.textlength(l1, font=f), d.textlength(l2 or "", font=f)) > maxw and f.size > 70: f = T.anton(f.size - 4)
    T.white_text(im, (x, y), l1, f)
    if l2:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(g).text((x, y + int(f.size * 1.08)), l2, font=f, fill=YEL + (255,))
        _shadowed(im, g, (3, 6), 8, 200)
    return y + int(f.size * 1.08) * (2 if l2 else 1)


def chip(im, x, y, text, size=30):
    f = T.mont(size, 800); d = ImageDraw.Draw(im); w = int(d.textlength(text, font=f)) + 44; h = int(size * 1.9)
    rr(im, (x, y, x + w, y + h), h // 2, ORA + (255,), shadow=120); ImageDraw.Draw(im).text((x + w / 2, y + h / 2), text, font=f, fill=WHITE, anchor="mm")


def seri_name(S, lang):
    """Seri adı: meta.thumb_seri ya da tema "X Serisi: …" / "Futbol Günü #1: …" ise iki noktadan önceki kısım."""
    m = S.get("meta") or {}
    if m.get("thumb_seri"): return up(m["thumb_seri"], lang)
    th = str(S.get("theme") or "")
    if ":" in th:
        pre = th.split(":")[0].strip()
        if any(k in pre for k in ("Seri", "Günü", "Series", "Sunday", "Day")): return up(pre, lang)
    return ""


def count_chip(im, S, lang, x, y, size=30):
    """Soru sayısı çipi + (varsa) yanında seri adı çipi."""
    n = len(S.get("questions") or []); t1 = TX[lang]["n"].format(n=n); chip(im, x, y, t1, size)
    sn = seri_name(S, lang)
    if sn:
        f = T.mont(size, 800); d = ImageDraw.Draw(im); x2 = x + int(d.textlength(t1, font=f)) + 44 + 14
        w = int(d.textlength(sn, font=f)) + 44; h = int(size * 1.9)
        rr(im, (x2, y, x2 + w, y + h), h // 2, (12, 18, 40, 235), outline=ORA + (255,), width=3, shadow=120)
        ImageDraw.Draw(im).text((x2 + w / 2, y + h / 2), sn, font=f, fill=YEL + (255,), anchor="mm")


def mascot_badge(im, cx, cy, s=118, rot=-12):
    mm = Image.open(T.ASSET("mascot.png")).convert("RGBA"); mm = mm.crop(mm.getbbox()).resize((s, s), Image.LANCZOS)
    pad = 8; st = Image.new("RGBA", (s + 2 * pad, s + 2 * pad), (0, 0, 0, 0)); o = Image.new("RGBA", st.size, WHITE)
    a = Image.new("L", st.size, 0); a.paste(mm.getchannel("A"), (pad, pad)); o.putalpha(a.filter(ImageFilter.MaxFilter(11)))
    st.alpha_composite(o); st.alpha_composite(mm, (pad, pad)); T.paste_c(im, st.rotate(rot, Image.BICUBIC, expand=True), cx, cy)


def fits(q, w, big=True):
    """Soru 2 satıra, şıklar okunur boyutta (büyük kartta ≥22 px, küçükte ≥16 px) sığıyor mu?"""
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); l1, l2 = T.split_lines(q["q"]); fq = T.mont(22 if big else 17, 800)
    if max(d.textlength(l1, font=fq), d.textlength(l2 or "", font=fq)) > w - 56: return False
    ow = (w - 72) // 2; oh = 72 if big else 44; r = oh * 0.31; room = ow - 12 - 2 * r - 14 - 12
    fo = T.mont(22 if big else 16, 700)
    return all(d.textlength(str(o), font=fo) <= room for o in q["opts"][:4])


def qcard(im, box, label, q, opts, big=True):
    """Soru kartı. big=True ana kart (kart stili), False küçük kart. Soru 2 satıra sığmazsa False döner (çizmez)."""
    x0, y0, x1, y1 = box; w = x1 - x0; d = ImageDraw.Draw(im)
    fq = T.mont(31 if big else 23, 800); l1, l2 = T.split_lines(q)
    while max(d.textlength(l1, font=fq), d.textlength(l2 or "", font=fq)) > w - 56 and fq.size > (22 if big else 17): fq = T.mont(fq.size - 1, 800)
    if max(d.textlength(l1, font=fq), d.textlength(l2 or "", font=fq)) > w - 56: return False
    rr(im, box, 30 if big else 22, CARD, ORA + (255,), 3, shadow=170)
    fe = T.mont(20 if big else 16, 900); ew = int(d.textlength(label, font=fe)) + 30; eh = 22 if big else 16
    rr(im, (x0 + 26, y0 - eh, x0 + 26 + ew, y0 + eh), eh, ORA + (255,)); d = ImageDraw.Draw(im)
    d.text((x0 + 26 + ew / 2, y0), label, font=fe, fill=WHITE, anchor="mm")
    ty = y0 + (44 if big else 28); lh = int(fq.size * 1.28)
    d.text((x0 + 30, ty), l1, font=fq, fill=WHITE)
    if l2: d.text((x0 + 30, ty + lh), l2, font=fq, fill=WHITE)
    oh = 72 if big else 44; gap = 16 if big else 10; ow = (w - 60 - 12) // 2
    top = ty + lh * 2 + (20 if big else 12)
    rr0 = (72 if big else 44) * 0.31; room = ow - 12 - 2 * rr0 - 14 - 12; fo = T.mont(29 if big else 21, 700)
    while max(d.textlength(str(o), font=fo) for o in opts[:4]) > room and fo.size > 14: fo = T.mont(fo.size - 1, 700)  # tüm şıklar aynı boyutta
    for i, o in enumerate(opts[:4]):
        cx = x0 + 30 + (i % 2) * (ow + 12); cy = top + (i // 2) * (oh + gap)
        rr(im, (cx, cy, cx + ow, cy + oh), oh // 2, (255, 255, 255, 22), (255, 255, 255, 70), 2); d = ImageDraw.Draw(im)
        r = oh * 0.31; ccx = cx + 12 + r; ccy = cy + oh / 2
        d.ellipse((ccx - r, ccy - r, ccx + r, ccy + r), fill=ORA + (255,))
        d.text((ccx, ccy), "ABCD"[i], font=T.mont(24 if big else 17, 900), fill=WHITE, anchor="mm")
        tx = ccx + r + 14
        d.text((tx, ccy), o, font=fo, fill=WHITE, anchor="lm")
    return True


def sticker(im, cx, cy, text, rot=-6, size=34):
    f = T.anton(size); tw = ImageDraw.Draw(im).textlength(text, font=f); w, h = int(tw + 60), int(size * 1.7)
    t = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), 14, fill=RED, outline=WHITE, width=5)
    d.text((20 + w / 2, 20 + h / 2 + 2), text, font=f, fill=WHITE, anchor="mm")
    t = t.rotate(rot, Image.BICUBIC, expand=True)
    cx = min(max(cx, t.width / 2 + 8), W - t.width / 2 - 8)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g.alpha_composite(t, (int(cx - t.width / 2), int(cy - t.height / 2))); _shadowed(im, g)


def arrow(im, a, b, w=17):
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g); ang = math.atan2(b[1] - a[1], b[0] - a[0]); L = 46
    mid = ((a[0] + b[0]) / 2 + 36 * math.sin(ang), (a[1] + b[1]) / 2 - 36 * math.cos(ang))
    pts = [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * mid[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * mid[1] + t * t * b[1]) for t in [i / 30 for i in range(28)]]
    d.line(pts, fill=RED, width=w, joint="curve"); e = pts[-1]; ang = math.atan2(b[1] - e[1], b[0] - e[0])
    d.polygon([b, (b[0] - L * math.cos(ang - .5), b[1] - L * math.sin(ang - .5)), (b[0] - L * math.cos(ang + .5), b[1] - L * math.sin(ang + .5))], fill=RED)
    _shadowed(im, g)


def bang(im, x, y, rot, size=110):
    t = Image.new("RGBA", (180, 230), (0, 0, 0, 0)); ImageDraw.Draw(t).text((50, 0), "!", font=T.anton(size), fill=YEL + (255,), stroke_width=7, stroke_fill=(12, 12, 18))
    t = t.rotate(rot, Image.BICUBIC, expand=True); g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g.alpha_composite(t, (x, y)); _shadowed(im, g)


# ---------- seçim ----------
def thumb_ok(S):
    """Kapak görseli elle onaylı mı? (thumb_img_onay ya da aynı görseli kullanan onaylı bir soru)"""
    m = S.get("meta") or {}; timg = m.get("thumb_img")
    if not S.get("_thumb_img"): return False
    return bool(m.get("thumb_img_onay")) or any(q.get("img") == timg and q.get("img_onay") for q in S.get("questions") or [])


def candidates(S):
    """Kapak sorusu adayları, öncelik sırasıyla: [(index, soru, fotoğraf yolu)]. Fotoğraf her zaman soruyla ilgilidir:
    kapak görseliyle aynı görseli kullanan soruda kapak görseli, değilse sorunun kendi fotoğrafı."""
    m = S.get("meta") or {}; qs = S.get("questions") or []; timg = m.get("thumb_img")
    tpath = S.get("_thumb_img") if thumb_ok(S) else None
    ok = lambda q: isinstance(q.get("opts"), list) and len(q["opts"]) >= 2
    has = lambda q: q.get("_img") and os.path.exists(q["_img"])
    out, seen = [], set()
    def add(i, p):
        if i not in seen and p: seen.add(i); out.append((i, qs[i], p))
    n = m.get("thumb_q")
    if isinstance(n, int) and 1 <= n <= len(qs) and ok(qs[n - 1]):
        q = qs[n - 1]; add(n - 1, tpath if (timg and q.get("img") == timg) or not has(q) else q["_img"])
    hard = [i for i, q in enumerate(qs) if q.get("lvl") in ("hard", "expert") and ok(q)]
    for i in hard:
        if timg and qs[i].get("img") == timg: add(i, tpath or (qs[i]["_img"] if has(qs[i]) else None))
    for i in hard:
        if has(qs[i]): add(i, qs[i]["_img"])
    for i, q in enumerate(qs):
        if ok(q) and has(q): add(i, q["_img"])
    return out


def hook(S, lang):
    m = S.get("meta") or {}; h = m.get("thumb_hook")
    if isinstance(h, list) and h: return up(h[0], lang), up(h[1], lang) if len(h) > 1 else ""
    t = up(m.get("thumb_badge") or m.get("thumb_top") or S.get("title") or "", lang)
    l1, l2 = T.split_lines(t); return l1, l2 or ""


def label(i, q, lang): return f'{TX[lang]["q"]} {i + 1} · {LV[lang].get(q.get("lvl"), "")}'.strip(" ·")


# ---------- stiller ----------
def st_kart(S, lang, ph, qi, q):
    im = grade(cover(ph, W, H, 0.5, 0.45)).convert("RGBA")
    grad(im, [(0, 238), (0.3, 238), (0.64, 0), (1, 0)], True)
    grad(im, [(0, 0), (0.6, 0), (1, 170)])
    brand(im, lang); kicker(im, 60, 150, up((S.get("meta") or {}).get("thumb_kicker") or (S.get("meta") or {}).get("thumb_top") or S.get("title") or "", lang))
    l1, l2 = hook(S, lang); title(im, l1, l2)
    count_chip(im, S, lang, 60, 590)
    drawn = q is not None and qcard(im, (700, 330, 1236, 672), label(qi, q, lang), q["q"], q["opts"], big=True)
    if drawn: mascot_badge(im, 1218, 312)
    return im, drawn


def st_buyutec(S, lang, ph, qi, q, mini=True):
    base = grade(cover(ImageOps.mirror(ph), W, H))
    im = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(22))).enhance(0.55).convert("RGBA")
    cx, cy, r = 905, 255, 185
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255); im.paste(base.convert("RGBA"), (0, 0), m)
    d = ImageDraw.Draw(im)
    d.ellipse((cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12), outline=(255, 241, 226, 255), width=10)
    d.ellipse((cx - r - 24, cy - r - 24, cx + r + 24, cy + r + 24), outline=ORA + (255,), width=13)
    ang = math.radians(-40); x1, y1 = cx + (r + 28) * math.cos(ang), cy + (r + 28) * math.sin(ang)
    for wdt, col in ((52, (255, 241, 226, 255)), (36, ORA + (255,))): d.line([(x1, y1), (x1 + 80, y1 - 66)], fill=col, width=wdt)
    grad(im, [(0, 235), (0.42, 120), (0.6, 0), (1, 0)], True)
    brand(im, lang); kicker(im, 60, 150, up((S.get("meta") or {}).get("thumb_kicker") or (S.get("meta") or {}).get("thumb_top") or S.get("title") or "", lang))
    l1, l2 = hook(S, lang); title(im, l1, l2, y=190, size=150)
    count_chip(im, S, lang, 60, 580)
    drawn = mini and q is not None and qcard(im, (745, 486, 1236, 700), label(qi, q, lang), q["q"], q["opts"], big=False)
    return im, drawn


def st_premium(S, lang, ph, qi, q, mini=True):
    im = grade(cover(ph, W, H, 0.5, 0.45), 1.06, 1.06).convert("RGBA")
    grad(im, [(0, 130), (0.3, 0), (0.55, 40), (1, 245)]); grad(im, [(0, 170), (0.55, 0), (1, 0)], True)
    brand(im, lang); n = len(S.get("questions") or [])
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).text((W - 60, 20), str(n), font=T.anton(200), fill=(0, 0, 0, 0), stroke_width=3, stroke_fill=(255, 255, 255, 220), anchor="ra"); im.alpha_composite(ov)
    d = ImageDraw.Draw(im); d.rectangle((60, 436, 124, 442), fill=YEL + (255,))
    d.text((142, 427), f'{up((S.get("meta") or {}).get("thumb_top") or S.get("title") or "", lang)}  ·  {TX[lang]["n"].format(n=n)}', font=T.mont(24, 800), fill=YEL + (255,))
    l1, l2 = hook(S, lang); f = T.anton(96)
    while max(d.textlength(l1, font=f), d.textlength(l2, font=f)) > (730 if mini else 1150) and f.size > 60: f = T.anton(f.size - 4)
    d.text((60, 470), l1, font=f, fill=WHITE); d.text((60, 470 + int(f.size * 1.04)), l2, font=f, fill=YEL + (255,))
    drawn = mini and q is not None and qcard(im, (805, 486, 1236, 692), label(qi, q, lang), q["q"], q["opts"], big=False)
    return im, drawn


def st_vs(S, lang, a, b, qi, q, mini=True):
    m = S.get("meta") or {}; names = [up(x, lang) for x in (m.get("thumb_vs") or ["?", "?"])[:2]]
    im = Image.new("RGBA", (W, H), INK)
    top = lambda x: x.crop((0, 0, x.width, int(x.height * 0.7)))  # alt kısım (meydan, kalabalık) kırpılır
    L = grade(cover(top(a), 700, H, 0.5, 0.0)); R = grade(cover(top(b), 700, H, 0.5, 0.0))
    m1 = Image.new("L", (W, H), 0); ImageDraw.Draw(m1).polygon([(0, 0), (700, 0), (580, H), (0, H)], fill=255)
    lay = Image.new("RGBA", (W, H)); lay.paste(L, (0, 0)); im.paste(lay, (0, 0), m1)
    m2 = Image.new("L", (W, H), 0); ImageDraw.Draw(m2).polygon([(700, 0), (W, 0), (W, H), (580, H)], fill=255)
    lay2 = Image.new("RGBA", (W, H)); lay2.paste(R, (580, 0)); im.paste(lay2, (0, 0), m2)
    ImageDraw.Draw(im).line([(700, 0), (580, H)], fill=YEL + (255,), width=12)
    grad(im, [(0, 200), (0.35, 0), (0.6, 0), (1, 230)])
    brand(im, lang); f = T.anton(118); d = ImageDraw.Draw(im)
    while max(d.textlength(x, font=f) for x in names) > 520 and f.size > 60: f = T.anton(f.size - 4)
    for x, nm in ((330, names[0]), (960, names[1])):
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(g).text((x, 160), nm, font=f, fill=WHITE, anchor="mm"); _shadowed(im, g, (3, 6), 8, 210)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((556, 256, 724, 424), fill=(0, 0, 0, 170)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im); d.ellipse((554, 244, 726, 416), fill=YEL + (255,), outline=WHITE, width=6); d.text((640, 332), "VS", font=T.anton(92), fill=INK, anchor="mm")
    drawn = mini and q is not None and qcard(im, (395, 470, 885, 690), label(qi, q, lang), q["q"], q["opts"], big=False)
    return im, drawn


def st_skor(S, lang):
    m = S.get("meta") or {}; n = len(S.get("questions") or [])
    acc = T.ACCENTS[zlib.crc32((m.get("thumb_top") or "").encode()) % len(T.ACCENTS)]
    im = T.stage("#FF7A1A", seed=5, spot=(980, -80)); brand(im, lang)
    kicker(im, 60, 150, up(m.get("thumb_badge") or m.get("thumb_top") or "", lang))
    h = m.get("thumb_hook")
    l1, l2 = (up(h[0], lang), up(h[1], lang) if len(h) > 1 else "") if isinstance(h, list) and h else (TX[lang]["score"], TX[lang]["score2"])
    title(im, l1, l2, y=182, size=150)
    count_chip(im, S, lang, 60, 604)
    box = (760, 120, 1220, 600); T.glass(im, box, glow="#FF7A1A"); d = ImageDraw.Draw(im)
    em = T.EMOJI_RE.findall(m.get("youtube_title") or S.get("title") or "")
    e = T.emoji(em[-1], 150) if em else None
    if e: T.paste_c(im, e, 990, 230)
    d.text((990, 400), f"? / {n}", font=T.anton(140), fill=WHITE, anchor="mm")
    x0, x1, y = 800, 1180, 520; cols = [(22, 196, 107), (245, 183, 0), (255, 107, 26), (229, 57, 53)]; seg = (x1 - x0) / 4
    for i, c in enumerate(cols): d.rounded_rectangle((x0 + i * seg + 3, y, x0 + (i + 1) * seg - 3, y + 22), 11, fill=c + (255,))
    d.text((x0, y + 48), TX[lang]["easy"], font=T.mont(20, 800), fill=WHITE, anchor="lm"); d.text((x1, y + 48), TX[lang]["pro"], font=T.mont(20, 800), fill=WHITE, anchor="rm")
    return im


# ---------- giriş ----------
def _img(p):
    try: return Image.open(p).convert("RGB") if p and os.path.exists(p) else None
    except Exception: return None


def make(S, out, lang=None):
    lang = lang or S.get("lang", "tr"); m = S.get("meta") or {}
    style = (m.get("thumb_style") or "kart").lower()
    if style not in ("kart", "buyutec", "vs", "premium", "skor"): style = "kart"
    mini = m.get("thumb_kart", True) is not False
    big = style == "kart"; cw = 536 if big else (431 if style == "premium" else 491)
    cands = candidates(S) if mini or big else []
    pick = next((c for c in cands if fits(c[1], cw, big)), None)
    if pick and S.get("_thumb_img") and (m.get("thumb_q") is None) and pick[2] != S.get("_thumb_img") and style in ("premium", "vs"):
        pass  # premium/VS'de arka plan kapak görselidir; soru kartı yine de günün sorusudur
    qi, q, ppath = pick if pick else (None, None, S.get("_thumb_img"))
    if style in ("premium", "vs") and thumb_ok(S): ppath = S["_thumb_img"]
    ph = _img(ppath)
    drawn = False
    if style in ("premium", "vs") and not thumb_ok(S): style = "kart"   # onaysız kapak görseli tam ekran kullanılmaz
    if style == "vs":
        a, b = _img(S.get("_thumb_img")), _img(S.get("_thumb_img2"))
        if a and b and m.get("thumb_vs"): im, drawn = st_vs(S, lang, a, b, qi, q, mini)
        else: style = "kart"
    if style == "skor" or (style != "vs" and ph is None):
        im = st_skor(S, lang); style = "skor"
    elif style == "buyutec": im, drawn = st_buyutec(S, lang, ph, qi, q, mini)
    elif style == "premium": im, drawn = st_premium(S, lang, ph, qi, q, mini)
    elif style == "kart": im, drawn = st_kart(S, lang, ph, qi, q)
    # clickbait süsleri (yalnız thumb_sticker verilmişse); ok soru kartının etiketini gösterir, şıkları asla
    stk = (m.get("thumb_sticker") or "").strip()
    if stk:
        stk = up(stk, lang)
        if style == "kart":
            sticker(im, 1060, 64, stk, rot=5, size=30)
            if drawn: arrow(im, (600, 290), (712, 318))
        elif style == "buyutec":
            sticker(im, 1130, 70, stk, rot=8); bang(im, 560, 150, 12, 120)
            if drawn: arrow(im, (650, 470), (752, 500))
        elif style == "premium":
            sticker(im, 760, 360, stk, rot=-6)
            if drawn: arrow(im, (700, 400), (812, 470), 16)
        elif style == "vs":
            sticker(im, 640, 52, stk, rot=-4, size=36); bang(im, 1150, 420, -10, 120); bang(im, 40, 420, 10, 120)
        elif style == "skor":
            sticker(im, 1000, 640, stk, rot=-5)
    im.convert("RGB").save(out, quality=93)
    S["_thumb_info"] = {"style": style, "q": (qi + 1) if (drawn and qi is not None) else None, "photo": ppath}
    return out
