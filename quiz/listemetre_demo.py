"""Listemetre örnek video: 'Dünyanın En Yüksek 5 Gökdeleni' (geri sayım).
Wikimedia fotoğrafları + yavaş yakınlaşma, her maddede yükselen metre göstergesi, sonda karşılaştırma grafiği.
Kullanım: python -m quiz.listemetre_demo out.mp4"""
import os, sys, json, subprocess, tempfile, wave
from multiprocessing import Pool

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
W, H, FPS, SR = 1920, 1080, 30, 44100
NAVY = (11, 21, 48); GOLD = (255, 200, 61); TEAL = (46, 230, 197); WHITE = (255, 255, 255)
ANTON = os.path.join(ROOT, "assets/fonts/Anton-Regular.ttf")
MONT = os.path.join(ROOT, "assets/fonts/Montserrat-VF.ttf")
MAXH = 900.0  # göstergenin tepesi (m)

TITLE = "DÜNYANIN EN YÜKSEK 5 GÖKDELENİ"
INTRO = ("Gökyüzüne en çok yaklaşan binalar hangileri? Listemetre'de bugün dünyanın en yüksek beş gökdelenini ölçüyoruz. "
         "Beşinci sıradan başlıyoruz.")
OUTRO = "Sence hangisi en etkileyici? Yorumlara yaz. Yeni listeler için Listemetre'ye abone olmayı unutma."
ITEMS = [
    dict(rank=5, name="Ping An Finans Merkezi", short="PING AN", place="Shenzhen · Çin", h=599, floors=115, year=2017,
         q=["Ping An Finance Center", "Ping An Finance Centre Shenzhen skyline"],
         fact="Planlanan anten, uçuş güvenliği için iptal edildi",
         vo="Beşinci sırada Çin'in Shenzhen kentindeki Ping An Finans Merkezi var. Beş yüz doksan dokuz metre boyuyla 2017'de açıldı. "
            "Tepesine bir anten konacaktı, ama uçuş güvenliği endişesiyle bu plandan vazgeçildi."),
    dict(rank=4, name="Mekke Saat Kulesi", short="SAAT KULESİ", place="Mekke · Suudi Arabistan", h=601, floors=120, year=2012,
         q=["Abraj Al Bait", "Makkah Royal Clock Tower"],
         fact="Saat kadranları 43 metre çapında",
         vo="Dördüncü sırada Mekke'deki Abraj El-Beyt, yani Mekke Saat Kulesi. Boyu altı yüz bir metre. "
            "Saat kadranlarının her biri kırk üç metre çapında; dünyanın en büyük saat yüzleri."),
    dict(rank=3, name="Şanghay Kulesi", short="ŞANGHAY", place="Şanghay · Çin", h=632, floors=128, year=2015,
         q=["Shanghai Tower", "Shanghai Tower Lujiazui"],
         fact="Yükseldikçe 120 derece burularak dönüyor",
         vo="Üçüncü sırada Şanghay Kulesi. Altı yüz otuz iki metre. "
            "Rüzgârın etkisini azaltmak için yükseldikçe yüz yirmi derece burulan bir gövdeyle tasarlandı."),
    dict(rank=2, name="Merdeka 118", short="MERDEKA 118", place="Kuala Lumpur · Malezya", h=679, floors=118, year=2023,
         q=["Merdeka 118", "Merdeka 118 Kuala Lumpur skyline"],
         fact="Güneydoğu Asya'nın en yüksek binası",
         vo="İkinci sırada Kuala Lumpur'daki Merdeka 118. Yaklaşık altı yüz yetmiş dokuz metrelik boyuyla 2023'te tamamlandı "
            "ve Şanghay Kulesi'ni geride bırakarak dünyanın ikinci en yüksek binası oldu."),
    dict(rank=1, name="Burj Khalifa", short="BURJ KHALIFA", place="Dubai · Birleşik Arap Emirlikleri", h=828, floors=163, year=2010,
         q=["Burj Khalifa", "Burj Khalifa Downtown Dubai"],
         fact="İkinci sıradakinden yaklaşık 150 metre uzun",
         vo="Ve birinci sırada... Dubai'deki Burj Khalifa! Tam sekiz yüz yirmi sekiz metre. "
            "2010'dan beri dünyanın en yüksek binası ve ikinci sıradaki Merdeka 118'den yaklaşık yüz elli metre daha uzun."),
]


# ---------------- yardımcılar
_FC = {}
def F(kind, size, wght=700):
    k = (kind, size, wght)
    if k not in _FC:
        f = ImageFont.truetype(ANTON if kind == "a" else MONT, size)
        if kind == "m":
            try: f.set_variation_by_axes([wght])
            except Exception: pass
        _FC[k] = f
    return _FC[k]

def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3
def clamp(x): return min(max(x, 0.0), 1.0)

def cover(path, w, h):
    im = Image.open(path).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
    x, y = (im.width - w) // 2, max(0, int((im.height - h) * 0.35))
    return im.crop((x, y, x + w, y + h))

def placeholder(seed, w=W, h=H):
    r = np.random.default_rng(seed); a = np.zeros((h, w, 3), np.uint8)
    c1, c2 = r.integers(20, 90, 3), r.integers(90, 200, 3)
    for i in range(h): a[i] = c1 + (c2 - c1) * (i / h)
    return Image.fromarray(a)

def paste_rgba(frame, ov, x, y, k=1.0):
    """frame: uint8 HxWx3 (BGR değil RGB), ov: RGBA numpy; k global saydamlık."""
    if k <= 0.003: return
    h, w = ov.shape[:2]
    x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    o = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = o[..., 3:4].astype(np.uint16) * int(k * 256) >> 8
    reg = frame[y0:y1, x0:x1]
    reg[:] = ((reg.astype(np.uint16) * (255 - a) + o[..., :3].astype(np.uint16) * a) // 255).astype(np.uint8)

def text_img(txt, font, fill=WHITE, shadow=True, pad=12):
    l, _, r, _ = font.getbbox(txt); _, t, _, b = font.getbbox("İÇÖ|gjy" + txt)
    im = Image.new("RGBA", (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text((pad - l + 3, pad - t + 4), txt, font=font, fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(5))); d = ImageDraw.Draw(im)
    d.text((pad - l, pad - t), txt, font=font, fill=fill)
    return np.array(im)

def chip(label, value, accent=GOLD):
    fl, fv = F("m", 24, 600), F("a", 54)
    wl, wv = fl.getlength(label), fv.getlength(value)
    w = int(max(wl, wv) + 56); h = 118
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(10, 18, 40, 190), outline=(255, 255, 255, 60), width=2)
    d.rectangle((0, 18, 5, h - 18), fill=accent + (255,))
    d.text((28, 14), label, font=fl, fill=(200, 210, 230, 255))
    d.text((28, 40), value, font=fv, fill=WHITE)
    return np.array(im)

def logo(size=1.0):
    """Listemetre yazısı + küçük metre simgesi."""
    fa = F("a", int(64 * size)); wtxt = int(fa.getlength("LİSTEMETRE"))
    ic = int(70 * size); w, h = ic + 22 + wtxt + 10, int(96 * size)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # simge: dikey cetvel + dolu sütun
    bx = int(ic * 0.38); d.rounded_rectangle((bx, 6, bx + int(ic * 0.3), h - 6), 6, fill=(255, 255, 255, 40))
    d.rounded_rectangle((bx, int(h * 0.3), bx + int(ic * 0.3), h - 6), 6, fill=GOLD + (255,))
    for i in range(6):
        y = 8 + i * (h - 16) / 5; d.line((bx - int(ic * 0.22), y, bx - 4, y), fill=WHITE + (230,), width=max(2, int(3 * size)))
    l, t, r, b = fa.getbbox("LİSTEMETRE")
    d.text((ic + 22 - l, (h - (b - t)) // 2 - t), "LİSTE", font=fa, fill=WHITE)
    d.text((ic + 22 - l + fa.getlength("LİSTE"), (h - (b - t)) // 2 - t), "METRE", font=fa, fill=GOLD)
    return np.array(im)


_PILL = {}
def pill(txt):
    """Dolum seviyesini gösteren, sağa ok uçlu altın etiket."""
    if txt in _PILL: return _PILL[txt]
    f = F("a", 46); w = int(f.getlength(txt)) + 44; h = 66
    im = Image.new("RGBA", (w + 18, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w, h - 1), 14, fill=GOLD + (255,)); d.polygon([(w - 2, 14), (w + 17, h // 2), (w - 2, h - 14)], fill=GOLD + (255,))
    l, t, r, b = f.getbbox(txt); d.text((22 - l, (h - (b - t)) // 2 - t), txt, font=f, fill=NAVY)
    _PILL[txt] = np.array(im); return _PILL[txt]


# ---------------- metre göstergesi
GX, GY0, GY1, GBW = 1700, 960, 150, 70  # çubuk x, taban y, tepe y, çubuk genişliği
def y_of(m): return GY0 - (GY0 - GY1) * m / MAXH

def gauge_base():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((GX - 14, GY1 - 30, GX + GBW + 14, GY0 + 16), 22, fill=(8, 14, 34, 150))
    d.rectangle((GX, GY1, GX + GBW, GY0), fill=(255, 255, 255, 30))
    f = F("m", 22, 600)
    for m in range(0, int(MAXH) + 1, 50):
        y = y_of(m); big = m % 100 == 0
        d.line((GX - (26 if big else 14), y, GX - 4, y), fill=(255, 255, 255, 220 if big else 120), width=3 if big else 2)
        if big: d.text((GX - 34 - f.getlength(str(m)), y - 13), str(m), font=f, fill=(220, 228, 245, 255))
    d.text((GX + GBW // 2 - F("m", 22, 700).getlength("METRE") / 2, GY0 + 22), "METRE", font=F("m", 22, 700), fill=GOLD + (255,))
    return np.array(im)

_FILL = None
def gauge_fill(frame, m, prev):
    global _FILL
    if _FILL is None:  # turkuazdan altına dikey gradyan
        g = np.zeros((GY0 - GY1, GBW, 3), np.uint8)
        for i in range(GY0 - GY1):
            k = 1 - i / (GY0 - GY1); g[i] = [int(TEAL[c] + (GOLD[c] - TEAL[c]) * k) for c in range(3)]
        _FILL = g
    yt = int(y_of(m))
    if yt < GY0: frame[yt:GY0, GX:GX + GBW] = _FILL[yt - GY1:]
    last = 10 ** 6
    for pm, lab in sorted(prev):  # önceki maddelerin işaretleri (yakın olanlar üst üste binmesin)
        y = int(y_of(pm)); cv2.line(frame, (GX - 6, y), (GX + GBW + 8, y), (255, 255, 255), 2, cv2.LINE_AA)
        ly = min(y + 8, last - 24); last = ly
        cv2.putText(frame, lab, (GX + GBW + 16, ly), cv2.FONT_HERSHEY_DUPLEX, 0.7, (230, 236, 250), 1, cv2.LINE_AA)


# ---------------- sahneler
def kenburns(base, t, dur, seed):
    r = np.random.default_rng(seed); dx, dy = r.uniform(-0.05, 0.05, 2)
    s = 1.06 + 0.10 * (t / max(dur, 0.1))
    px, py = W / 2 * (1 + dx * t / dur), H / 2 * (1 + dy * t / dur)
    M = np.float32([[s, 0, W / 2 - s * px], [0, s, H / 2 - s * py]])
    return cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def left_shade():
    x = np.linspace(0, 1, W); k = np.clip(0.18 + 0.82 * (x / 0.62) ** 1.6, 0, 1)
    y = np.linspace(0, 1, H)[:, None]; v = np.clip(k[None, :] * (0.85 + 0.15 * (1 - (y - 0.5) ** 2 * 4)), 0, 1)
    # sağ uçta gösterge için hafif koyulaştırma
    v = v * np.clip(1 - np.clip((x - 0.84) / 0.16, 0, 1)[None, :] * 0.35, 0, 1)
    return (np.dstack([v] * 3) * 255).astype(np.uint8)

def item_scene(args):
    it, imgs, dur, prev, path = args
    bases = [np.array(im) for im in imgs]
    shade = left_shade(); gb = gauge_base(); lg = logo(0.7)
    num = text_img(f"#{it['rank']}", F("a", 250), GOLD)
    fn = 104 if len(it["name"]) < 16 else 88
    name = text_img(it["name"].upper(), F("a", fn))
    place = text_img(it["place"], F("m", 40, 500), (225, 232, 248))
    chips = [chip("YÜKSEKLİK", f"{it['h']} m"), chip("KAT", str(it["floors"]), TEAL), chip("AÇILIŞ", str(it["year"]), (255, 120, 90))]
    fact = text_img("  " + it["fact"] + "  ", F("m", 34, 600), WHITE, shadow=False)
    fbox = np.zeros((fact.shape[0] + 20, fact.shape[1] + 30, 4), np.uint8)
    cv2.rectangle(fbox, (0, 0), (fbox.shape[1] - 1, fbox.shape[0] - 1), (255, 200, 61, 235), -1)
    fact[..., :3] = 15; fbox_rgb = fbox.copy(); paste_rgba(fbox_rgb[..., :3], fact, 15, 10); fbox = fbox_rgb
    top = text_img(TITLE, F("m", 28, 700), (230, 236, 250))
    enc = ffmpeg_writer(path)
    n = int(round(dur * FPS)); sw = dur * 0.52
    for i in range(n):
        t = i / FPS
        if len(bases) > 1 and t > sw - 0.4:
            a = kenburns(bases[0], t, dur, it["rank"]); b = kenburns(bases[1], t - sw + 0.4, dur - sw + 0.4, it["rank"] + 9)
            k = clamp((t - sw + 0.4) / 0.8); fr = cv2.addWeighted(a, 1 - k, b, k, 0) if k < 1 else b
        else:
            fr = kenburns(bases[0], t, dur, it["rank"])
        fr = cv2.multiply(fr, shade, scale=1 / 255)
        paste_rgba(fr, gb, 0, 0)
        gm = it["h"] * ease((t - 0.9) / 1.8)
        gauge_fill(fr, gm, prev)
        if t > 0.9:
            ct = pill(f"{int(round(gm))} m")
            paste_rgba(fr, ct, GX - 10 - ct.shape[1], int(y_of(gm)) - ct.shape[0] // 2)
        paste_rgba(fr, lg, 96, 48); paste_rgba(fr, top, 96 + lg.shape[1] + 24, 48 + (lg.shape[0] - top.shape[0]) // 2, 0.9)
        p = ease(t / 0.45); sc = 1.35 - 0.35 * p
        nn = cv2.resize(num, None, fx=sc, fy=sc, interpolation=cv2.INTER_LINEAR) if abs(sc - 1) > 0.01 else num
        paste_rgba(fr, nn, 100 - (nn.shape[1] - num.shape[1]) // 2, 170 - (nn.shape[0] - num.shape[0]) // 2, p)
        k = ease((t - 0.35) / 0.5); paste_rgba(fr, name, int(96 - 80 * (1 - k)), 470, k)
        k = ease((t - 0.55) / 0.5); paste_rgba(fr, place, int(100 - 60 * (1 - k)), 470 + name.shape[0] + 2, k)
        x = 104
        for j, c in enumerate(chips):
            k = ease((t - 0.8 - j * 0.15) / 0.45); paste_rgba(fr, c, x, int(720 + 40 * (1 - k)), k); x += c.shape[1] + 22
        k = ease((t - dur * 0.45) / 0.5) * (1 - ease((t - dur + 0.6) / 0.4))
        paste_rgba(fr, fbox, 104, int(890 + 30 * (1 - k)), k)
        if t < 0.25: fr = (fr.astype(np.float32) * (t / 0.25)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()
    return path

def intro_scene(args):
    img, dur, path = args
    bg = np.array(img.filter(ImageFilter.GaussianBlur(14)))
    bg = (bg.astype(np.float32) * 0.38 + np.array(NAVY, np.float32) * 0.45).clip(0, 255).astype(np.uint8)
    lg = logo(1.9); t1 = text_img(TITLE, F("a", 92)); t2 = text_img("GERİ SAYIM", F("m", 34, 800), GOLD)
    enc = ffmpeg_writer(path)
    for i in range(int(round(dur * FPS))):
        t = i / FPS; fr = kenburns(bg, t, dur, 3)
        k = ease(t / 0.7); sc = 0.85 + 0.15 * k
        l2 = cv2.resize(lg, None, fx=sc, fy=sc)
        paste_rgba(fr, l2, W // 2 - l2.shape[1] // 2, 330 - l2.shape[0] // 2, k)
        k = ease((t - 0.9) / 0.6); paste_rgba(fr, t1, W // 2 - t1.shape[1] // 2, int(520 + 40 * (1 - k)), k)
        k = ease((t - 1.5) / 0.5); paste_rgba(fr, t2, W // 2 - t2.shape[1] // 2, 670, k)
        # alt çizgide 5 nokta
        for j in range(5):
            kk = ease((t - 1.8 - j * 0.12) / 0.3)
            if kk > 0: cv2.circle(fr, (W // 2 - 120 + j * 60, 790), int(9 * kk), GOLD, -1, cv2.LINE_AA)
        if t > dur - 0.3: fr = (fr.astype(np.float32) * ((dur - t) / 0.3)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); return path

def outro_scene(args):
    thumbs, dur, path = args
    bg = np.zeros((H, W, 3), np.uint8)
    for y in range(H): bg[y] = (np.array(NAVY) * (1 - 0.4 * y / H)).astype(np.uint8)
    order = sorted(ITEMS, key=lambda x: x["h"])  # soldan sağa artan
    bw, gap, base = 220, 90, 900; x0 = (W - (5 * bw + 4 * gap)) // 2; scale = 600 / 828
    bars = []
    for j, it in enumerate(order):
        th = int(it["h"] * scale); im = np.array(cover(thumbs[it["rank"]], bw, th))
        im = (im.astype(np.float32) * 0.75).astype(np.uint8)
        bars.append((x0 + j * (bw + gap), th, im, text_img(f"{it['h']} m", F("a", 46), GOLD), text_img(it["short"], F("m", 26, 700))))
    q = text_img("SENCE HANGİSİ EN ETKİLEYİCİ?", F("a", 78)); s = text_img("YORUMLARA YAZ  ·  ABONE OL", F("m", 34, 800), GOLD)
    lg = logo(0.7); enc = ffmpeg_writer(path)
    for i in range(int(round(dur * FPS))):
        t = i / FPS; fr = bg.copy()
        cv2.line(fr, (x0 - 40, base), (W - x0 + 40, base), (255, 255, 255), 2, cv2.LINE_AA)
        for j, (x, th, im, lab, nm) in enumerate(bars):
            k = ease((t - 0.2 - j * 0.18) / 0.9); hh = int(th * k)
            if hh > 2: fr[base - hh:base, x:x + bw] = im[th - hh:]
            paste_rgba(fr, lab, x + bw // 2 - lab.shape[1] // 2, base - hh - lab.shape[0] - 4, k)
            paste_rgba(fr, nm, x + bw // 2 - nm.shape[1] // 2, base + 14, k)
        k = ease((t - 1.6) / 0.5); paste_rgba(fr, q, W // 2 - q.shape[1] // 2, 70, k)
        k = ease((t - 2.2) / 0.5); paste_rgba(fr, s, W // 2 - s.shape[1] // 2, 990, k)
        paste_rgba(fr, lg, 60, 960, 0.8)
        if t > dur - 0.5: fr = (fr.astype(np.float32) * ((dur - t) / 0.5)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); return path

def ffmpeg_writer(path):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", path],
                            stdin=subprocess.PIPE)


# ---------------- içerik toplama
def get_images(it, d):
    out = []
    try:
        from quiz import images
        import requests
        seen = set()
        for q in it["q"]:
            info = images.find(q) if not out else images.find_commons(q)
            if not info or info["url"] in seen: continue
            p = os.path.join(d, f"{it['rank']}_{len(out)}.jpg")
            r = requests.get(info["url"], headers=images.UA, timeout=60); r.raise_for_status(); open(p, "wb").write(r.content)
            seen.add(info["url"]); out.append((p, info))
    except Exception as e:
        print(f"[görsel] {it['name']}: {e!s:.120}")
    return out

def voice(text):
    if os.environ.get("GEMINI_TTS_KEY") or os.environ.get("GOOGLE_TTS_KEY"):
        from quiz import tts
        tts.STYLE["tr"] = ("Merak uyandıran bir belgesel anlatıcısı gibi, sıcak, akıcı ve doğal bir tonda oku. "
                           "Sayıları net söyle, abartılı vurgu yapma:")
        return tts.speak(text, "tr", "host").astype(np.float32)
    return np.zeros(int(len(text) / 14.5 * SR), np.float32)  # yerel deneme: sessiz


def main(out):
    tmp = tempfile.mkdtemp(prefix="lm_"); credits = []
    # 1) görseller
    imgs, thumbs = {}, {}
    for it in ITEMS:
        got = get_images(it, tmp)
        ims = [cover(p, W, H) for p, _ in got] or [placeholder(it["rank"])]
        imgs[it["rank"]] = ims; thumbs[it["rank"]] = got[0][0] if got else None
        for p, info in got: credits.append(f"{it['name']}: {info.get('credit','')} ({info.get('license','')}) {info.get('page','')}")
    for k, v in thumbs.items():
        if v is None:
            p = os.path.join(tmp, f"ph{k}.jpg"); placeholder(k).save(p); thumbs[k] = p
    # 2) seslendirme
    vo = {"intro": voice(INTRO), "outro": voice(OUTRO)}
    for it in ITEMS: vo[it["rank"]] = voice(it["vo"])
    # 3) zaman çizelgesi
    order = sorted(ITEMS, key=lambda x: -x["rank"])
    jobs, plan, t = [], [], 0.0
    d_in = max(5.5, len(vo["intro"]) / SR + 0.9); plan.append(("intro", t, 0.5)); jobs.append(("intro", (imgs[1][0], d_in, f"{tmp}/s0.mp4"))); t += d_in
    prev = []
    for k, it in enumerate(order):
        d = len(vo[it["rank"]]) / SR + 1.9
        plan.append((it["rank"], t, 0.9)); jobs.append(("item", (it, imgs[it["rank"]], d, list(prev), f"{tmp}/s{k+1}.mp4"))); t += d
        prev.append((it["h"], f"#{it['rank']}"))
    d_out = max(7.0, len(vo["outro"]) / SR + 2.6); plan.append(("outro", t + 0.0, 1.8))
    jobs.append(("outro", (thumbs, d_out, f"{tmp}/s{len(order)+1}.mp4"))); t += d_out
    total = t
    # 4) çizim (paralel)
    with Pool(min(4, os.cpu_count() or 2)) as pool:
        files = pool.map(_run, jobs)
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    silent = os.path.join(tmp, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
    # 5) ses: anlatım + müzik (anlatım sırasında kısılır) + geçiş sesleri
    n = int((total + 0.5) * SR); narr = np.zeros(n, np.float32)
    for key, start, off in plan:
        x = vo[key]; i = int((start + off) * SR); narr[i:i + len(x)] += x[:max(0, n - i)]
    try:
        import music2
        mus = music2.render("uzay", total + 1, seed=828)[:n].astype(np.float32)
        mus = np.pad(mus, (0, max(0, n - len(mus))))
    except Exception as e:
        print("[müzik]", e); mus = np.zeros(n, np.float32)
    mus /= max(1e-6, np.abs(mus).max())
    env = np.abs(narr); k = int(0.25 * SR); env = np.convolve(env, np.ones(k) / k, "same"); act = np.clip(env / 0.02, 0, 1)
    music_gain = 0.16 - 0.10 * act
    mix = narr * 0.95 + mus * music_gain
    for key, start, off in plan:  # her madde başında 'vuuş'
        if isinstance(key, int):
            m = int(0.5 * SR); tt = np.arange(m) / SR; noise = np.random.default_rng(key).standard_normal(m).astype(np.float32)
            sweep = np.convolve(noise, np.ones(30) / 30, "same") * np.sin(np.pi * tt / 0.5) ** 2 * 0.25
            i = int(start * SR); mix[i:i + m] += sweep[:max(0, n - i)]
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    print(f"SONUC video {total:.1f} sn -> {out}")
    print("GÖRSELLER (Wikimedia Commons):\n" + "\n".join(credits))
    open(out.replace(".mp4", "_credits.txt"), "w").write("\n".join(credits))

def _run(job):
    kind, a = job
    return {"intro": intro_scene, "item": item_scene, "outro": outro_scene}[kind](a)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "listemetre_demo.mp4")
