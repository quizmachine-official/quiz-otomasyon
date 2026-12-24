"""Harf Çarkı — dikey Shorts/Reels (1080x1920, 30 fps).
Çark döner → bir harfte durur → cevabı o harfle başlayan soru → cevabın harfleri tek tek açılır → cevap + bilgi.

Tur verisi: {"harf": "K", "soru": "...", "cevap": "KIZILIRMAK", "bilgi": "..."}
Kullanım: python -m quiz.render.harf_carki tur.json out.mp4 [--lang tr]
"""
import json, math, os, random, subprocess, sys, wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda p: os.path.join(HERE, "..", "..", "assets", p)
W, H, FPS, SR = 1080, 1920, 30, 44100
F_BOLD, F_REG = A("Outfit-Bold.ttf"), A("Outfit-Regular.ttf")
NAVY_1, NAVY_2 = (16, 33, 92), (6, 14, 44)
ORANGE, ORANGE_D = (255, 107, 26), (201, 71, 10)
WHITE, SOFT, GREEN = (255, 255, 255), (196, 206, 236), (34, 197, 94)
ALFABE = {"tr": list("ABCDEFGHIİJKLMNOÖPRSŞTUÜVYZ"), "en": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
SLICE_COLS = [(255, 107, 26), (37, 99, 235), (34, 197, 94), (234, 179, 8), (168, 85, 247), (239, 68, 68)]
TXT = {"tr": {"title": "HARF ÇARKI", "hook": "Çark hangi harfte duracak?", "letter": "{h} harfi!", "q": "Cevap {h} ile başlıyor",
              "think": "Bildin mi?", "ans": "Cevap", "end": "Kaçıncı harfte bildin?", "end2": "Yorumlara yaz 👇"},
       "en": {"title": "LETTER WHEEL", "hook": "Where will the wheel stop?", "letter": "Letter {h}!", "q": "The answer starts with {h}",
              "think": "Got it?", "ans": "Answer", "end": "How many letters did you need?", "end2": "Tell us in the comments 👇"}}

_fc = {}
def font(p, s):
    k = (p, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(p, s)
    return _fc[k]


def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def up(s, lang): return s.replace("i", "İ").replace("ı", "I").upper() if lang == "tr" else s.upper()


def wrap(d, text, f, maxw):
    out, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not line: line = t
        else: out.append(line); line = w
    if line: out.append(line)
    return out


# ---------- statik katmanlar ----------
def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(np.hypot(xx - 540, yy - 700) / 1500, 0, 1)[..., None]
    arr = np.array(NAVY_1, np.float32) * (1 - k) + np.array(NAVY_2, np.float32) * k
    return np.ascontiguousarray(arr[:, :, ::-1].astype(np.uint8))  # BGR


def make_wheel(letters, R=440):
    S = 2 * R + 40; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2; n = len(letters)
    d.ellipse((c - R - 16, c - R - 16, c + R + 16, c + R + 16), fill=(255, 255, 255, 255))
    d.ellipse((c - R - 8, c - R - 8, c + R + 8, c + R + 8), fill=ORANGE_D + (255,))
    for i, L in enumerate(letters):
        a0 = -90 - 180 / n + i * 360 / n  # i. dilimin ortası 0 açıda (yukarı) iken
        d.pieslice((c - R, c - R, c + R, c + R), a0, a0 + 360 / n, fill=SLICE_COLS[i % len(SLICE_COLS)] + (255,), outline=(255, 255, 255, 200), width=3)
        ang = math.radians(a0 + 180 / n); r = R * 0.80
        f = font(F_BOLD, 56); t = Image.new("RGBA", (90, 90), (0, 0, 0, 0)); td = ImageDraw.Draw(t)
        td.text((45, 45), L, font=f, fill=WHITE, anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0, 120))
        t = t.rotate(-(a0 + 180 / n + 90), resample=Image.BICUBIC)
        im.alpha_composite(t, (int(c + r * math.cos(ang) - 45), int(c + r * math.sin(ang) - 45)))
    return im


def cap(r=90):
    im = Image.new("RGBA", (2 * r + 12, 2 * r + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = r + 6
    d.ellipse((c - r, c - r, c + r, c + r), fill=NAVY_2 + (255,), outline=(255, 255, 255, 255), width=6)
    d.text((c, c + 4), "?", font=font(F_BOLD, int(r * 1.2)), fill=ORANGE, anchor="mm")
    return im


def pointer():
    im = Image.new("RGBA", (120, 130), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.polygon([(10, 10), (110, 10), (60, 120)], fill=WHITE); d.polygon([(24, 20), (96, 20), (60, 100)], fill=ORANGE)
    return im


def comp(frame, layer, x, y, k=1.0):
    if k <= 0: return frame
    a = np.asarray(layer); h, w = a.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return frame
    sub = a[y0 - y:y1 - y, x0 - x:x1 - x]; al = sub[:, :, 3:4].astype(np.float32) / 255 * k
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (roi * (1 - al) + sub[:, :, 2::-1].astype(np.float32) * al).astype(np.uint8)
    return frame


def text_layer(lines, h=None):
    """lines: [(metin, font, renk)] ortalı."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1))); rows = []
    for t, f, col in lines:
        for ln in wrap(tmp, t, f, 960): rows.append((ln, f, col))
    hh = h or sum(int(f.size * 1.18) for _, f, _ in rows) + 20
    im = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 10
    for ln, f, col in rows:
        d.text((W / 2, y + f.size / 2), ln, font=f, fill=col, anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 160)); y += int(f.size * 1.18)
    return im


def tiles(answer, shown, done=False, k_last=1.0):
    """Cevap kutuları; shown: açık harf indeksleri."""
    ch = [c for c in answer]; n = len(ch); words = answer.split(" ")
    size = min(104, int(960 / max(len(w) for w in words) - 10)); gap = 10
    rows = words if sum(len(w) for w in words) * (size + gap) > 960 or len(words) > 1 else [answer]
    im = Image.new("RGBA", (W, len(rows) * (size + 24) + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font(F_BOLD, int(size * 0.66))
    idx = 0
    for r, wd in enumerate(rows):
        x = (W - (len(wd) * (size + gap) - gap)) / 2; y = 10 + r * (size + 24)
        for c in wd:
            open_ = idx in shown or done
            fill = GREEN if done else (WHITE if open_ else (255, 255, 255, 40))
            d.rounded_rectangle((x, y, x + size, y + size), 16, fill=fill, outline=(255, 255, 255, 230), width=4)
            if open_: d.text((x + size / 2, y + size / 2 + 2), c, font=f, fill=WHITE if done else NAVY_2, anchor="mm")
            x += size + gap; idx += 1
        idx += 1  # boşluk
    return im


# ---------- ses ----------
def tone(f, dur, vol=0.3, decay=8.0):
    t = np.arange(int(dur * SR)) / SR; return (np.sin(2 * np.pi * f * t) * np.exp(-t * decay) * vol).astype(np.float32)


def tick(): return tone(1800, 0.04, 0.35, 120) + tone(900, 0.04, 0.2, 80)


def voice(text, lang):
    if os.environ.get("GEMINI_TTS_KEY") or os.environ.get("GOOGLE_TTS_KEY"):
        try:
            sys.path.insert(0, os.path.join(HERE, "..", ".."))
            from quiz import tts
            return np.asarray(tts.speak(text, lang, "host"), np.float32)
        except Exception as e:
            print("[ses]", e)
    return np.zeros(int(len(text) / 14 * SR), np.float32)


# ---------- video ----------
def render(tur, out, lang="tr", seed=None):
    T = TXT[lang]; letters = ALFABE[lang]; h = up(tur["harf"], lang); ans = up(tur["cevap"], lang)
    rng = random.Random(seed if seed is not None else hash(ans) & 0xffff)
    n = len(letters); target = letters.index(h)
    # zamanlama
    v_letter = voice(T["letter"].format(h=h), lang); v_q = voice(tur["soru"], lang)
    v_ans = voice(f'{T["ans"]}: {tur["cevap"]}. {tur.get("bilgi", "")}'.strip(), lang); v_end = voice(T["end"], lang)
    t_spin0, t_spin1 = 1.2, 5.6
    t_land = t_spin1; t_q = t_land + max(1.4, len(v_letter) / SR + 0.3)
    t_tiles = t_q + max(2.6, len(v_q) / SR + 0.4)
    letter_idx = [i for i, c in enumerate(ans) if c != " "]
    order = [i for i in letter_idx if i != 0]; rng.shuffle(order)
    reveal = order[:max(0, len(order) - 2)]  # son 2 harf kapalı kalır
    step = 1.1; t_think = t_tiles + 0.8 + len(reveal) * step; t_ans = t_think + 1.6
    t_end = t_ans + max(3.0, len(v_ans) / SR + 0.6); total = t_end + max(2.4, len(v_end) / SR + 0.8)
    # çark açısı: başlangıç rastgele, hedef dilim yukarıda
    a_end = target * 360 / n + rng.uniform(-0.3, 0.3) * 360 / n
    a_start = a_end - 360 * rng.choice([5, 6]) - rng.uniform(0, 360)
    def ang(t):
        if t < t_spin0: return a_start
        if t >= t_spin1: return a_end
        x = (t - t_spin0) / (t_spin1 - t_spin0); return a_start + (a_end - a_start) * (1 - (1 - x) ** 3.2)

    bg = make_bg(); wheel = make_wheel(letters); wh = np.asarray(wheel); ws = wheel.width; ptr = pointer(); CAP = cap()
    WY = 420  # çark merkezinin y'si (dönüş sırasında)
    title = text_layer([(T["title"], font(F_BOLD, 96), ORANGE)])
    hook = text_layer([(T["hook"], font(F_BOLD, 58), WHITE)])
    big = lambda: text_layer([(h, font(F_BOLD, 300), ORANGE)])
    BIG = big()
    qlay = text_layer([(T["q"].format(h=h), font(F_REG, 44), SOFT), (tur["soru"], font(F_BOLD, 64), WHITE)])
    think = text_layer([(T["think"], font(F_BOLD, 80), ORANGE)])
    fact = text_layer([(tur.get("bilgi", ""), font(F_REG, 44), SOFT)]) if tur.get("bilgi") else None
    end = text_layer([(T["end"], font(F_BOLD, 70), WHITE), (T["end2"].replace(" 👇", ""), font(F_REG, 50), ORANGE)])
    tile_cache = {}

    def rot_wheel(a, scale):
        M = cv2.getRotationMatrix2D((ws / 2, ws / 2), a, scale)
        return cv2.warpAffine(wh, M, (ws, ws), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))

    def frame(t):
        f = bg.copy()
        # çark: dönüşte büyük ve ortada, harf geldikten sonra küçülüp yukarı çıkar
        k = ease((t - t_q) / 0.6); sc = 1.0 - 0.55 * k; cy = 760 - 280 * k
        rw = Image.fromarray(rot_wheel(ang(t), sc))
        comp(f, rw, W // 2 - ws // 2, int(cy - ws / 2))
        cp = CAP.resize((int(CAP.width * sc), int(CAP.height * sc))); comp(f, cp, W // 2 - cp.width // 2, int(cy - cp.height / 2))
        comp(f, ptr, W // 2 - 60, int(cy - ws / 2 * sc) - 70)
        comp(f, title, 0, 60)
        if t < t_land: comp(f, hook, 0, 1450, ease(t / 0.5))
        if t_land <= t < t_q + 0.6:  # büyük harf
            kk = ease((t - t_land) / 0.35); comp(f, BIG, 0, 1300, kk)
        if t >= t_q:
            kq = ease((t - t_q) / 0.4); comp(f, qlay, 0, 760 + int((1 - kq) * 40), kq)
        if t >= t_tiles:
            nshow = 0 if t < t_tiles + 0.8 else min(len(reveal), int((t - t_tiles - 0.8) / step) + 1)
            done = t >= t_ans
            key = (nshow, done)
            if key not in tile_cache: tile_cache[key] = tiles(ans, {0, *reveal[:nshow]}, done)
            comp(f, tile_cache[key], 0, 1180, ease((t - t_tiles) / 0.4))
            if t_tiles + 0.8 <= t < t_ans:  # süre çubuğu
                frac = 1 - (t - t_tiles - 0.8) / (t_ans - t_tiles - 0.8)
                cv2.rectangle(f, (90, 1140), (90 + int(900 * frac), 1152), ORANGE[::-1], -1)
        if t_think <= t < t_ans: comp(f, think, 0, 1450, ease((t - t_think) / 0.3))
        if t_ans <= t < t_end and fact: comp(f, fact, 0, 1480, ease((t - t_ans - 0.4) / 0.4))
        if t >= t_end: comp(f, end, 0, 1480, ease((t - t_end) / 0.4))
        return f

    # ses
    N = int(total * SR); mix = np.zeros(N, np.float32)
    def put(x, at):
        i = int(at * SR); mix[i:i + len(x)] += x[:max(0, N - i)]
    last = None
    for i in range(int((t_spin1 - t_spin0) * FPS) + 1):
        t = t_spin0 + i / FPS; s = int(((ang(t) - a_end) / (360 / n)))
        if last is not None and s != last: put(tick(), t)
        last = s
    put(tone(660, 0.5, 0.3, 5) + tone(990, 0.5, 0.2, 5), t_land)
    put(v_letter, t_land + 0.15); put(v_q, t_q + 0.2)
    for j in range(len(reveal)): put(tone(1200, 0.08, 0.2, 30), t_tiles + 0.8 + j * step)
    put(tone(523, 0.25, 0.25, 6), t_ans); put(tone(784, 0.4, 0.25, 5), t_ans + 0.12); put(v_ans, t_ans + 0.4); put(v_end, t_end + 0.2)
    try:
        sys.path.insert(0, HERE); import music2
        mus = music2.render("yarisma", total + 1, seed=rng.randint(0, 999))[:N].astype(np.float32)
        if mus.ndim > 1: mus = mus.mean(1)
        mix += mus / max(1e-6, np.abs(mus).max()) * 0.1
    except Exception as e:
        print("[müzik]", e)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)

    tmp = out + ".tmp.mp4"; wav = out + ".wav"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(int(total * FPS)): p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    os.remove(tmp); os.remove(wav)
    return total


if __name__ == "__main__":
    tur = json.load(open(sys.argv[1], encoding="utf-8")); lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "tr"
    print(render(tur, sys.argv[2], lang))
