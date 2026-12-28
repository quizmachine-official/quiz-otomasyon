"""Quiz Makinesi / Quiz Machine — yatay uzun video üretici (1920x1080, 30 fps).

Kullanım:
  python3 quiz_long.py set_tr_01.json out.mp4            # tam video
  python3 quiz_long.py set_tr_01.json out.mp4 --frames   # sadece kontrol kareleri
Soru seti ve tüm metinler JSON dosyasından gelir; aynı şablon TR ve global için çalışır.
"""
import json, math, os, subprocess, sys, wave
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda p: os.path.join(HERE, "..", "..", "assets", p)
W, H, FPS = 1920, 1080, 30
F_BOLD, F_REG = A("Outfit-Bold.ttf"), A("Outfit-Regular.ttf")
F_DISP = A("fonts/ArchivoBlack-Regular.ttf")   # v3 başlık yazı tipi (bölüm adları, sayaç, puan)
CARD = (20, 14, 12)
NAVY = (14, 18, 32)

# Marka renkleri
NAVY_1 = (16, 33, 92)
NAVY_2 = (6, 14, 44)
ORANGE = (255, 107, 26)
ORANGE_D = (201, 71, 10)
WHITE = (255, 255, 255)
SOFT = (196, 206, 236)
INK = (30, 21, 12)
GREEN = (34, 197, 94)
GREEN_D = (21, 128, 61)
RED = (239, 68, 68)
LETTERS = "ABCD"

T_INTRO, T_SECTION, T_ASK, T_REVEAL, T_SCORE, T_OUTRO = 5.0, 2.6, 7.0, 4.0, 7.0, 10.0
T_FACT = 6.5
# --- v2 format (27 Ara 2026): kanca açılış, zorluğa göre düşünme süresi, puan sistemi, tek İMKANSIZ soru ---
THINK = {"easy": 3.0, "medium": 4.0, "hard": 5.0, "expert": 5.0, "impossible": 5.0}
POINTS = {"easy": 10, "medium": 20, "hard": 30, "expert": 50, "impossible": 100}
LV_COL = {"easy": (34, 197, 94), "medium": (255, 170, 30), "hard": (255, 107, 26), "expert": (168, 85, 247), "impossible": (239, 68, 68)}
V2TXT = {"tr": {"hook_top": "VİDEONUN SONUNDA", "hook_sub": "Cevabı en sonda!", "pts": "PUAN", "total": "Toplam {p} puan",
                "imp": "Sadece 1 soru, 100 puan!", "rule": "Puanları topla, seviyeni gör!", "cum": "Şu ana kadar en fazla {p} puan",
                "wait": "İMKANSIZ soru seni bekliyor…", "next": "SIRADAKİ VİDEO", "noimg": "?",
                "bonus": "{lv} seviye · 2X puan: {p} · Cevap videoda yok", "b1": "CEVABINI YORUMLARA YAZ!", "b2": "Doğru cevabı 2 gün sonra yorumlarda açıklıyoruz",
                "b_score": "+ BONUS {p} puan: cevap 2 gün sonra yorumlarda"},
         "en": {"hook_top": "AT THE END OF THIS VIDEO", "hook_sub": "Answer at the very end!", "pts": "PTS", "total": "{p} points total",
                "imp": "Just 1 question, 100 points!", "rule": "Collect the points, find your level!", "cum": "Up to {p} points so far",
                "wait": "The IMPOSSIBLE question is waiting…", "next": "NEXT VIDEO", "noimg": "?",
                "bonus": "{lv} level · 2X points: {p} · No answer in the video", "b1": "WRITE YOUR ANSWER IN THE COMMENTS!", "b2": "We reveal the answer in the comments in 2 days",
                "b_score": "+ BONUS {p} pts: answer in the comments in 2 days"}}
THINK["impossible"] = 7.0
# BONUS (28 Ara): en sonda, İMKANSIZ'dan sonra; rastgele bir seviyeden, o seviyenin 2 katı puan; cevabı videoda yok,
# izleyici yorumlara yazar, kanal 2 gün sonra yorumda açıklar.
THINK["bonus"] = 6.0; LV_COL["bonus"] = (255, 196, 0)
MUSIC_LV = {"easy": 0.85, "medium": 0.95, "hard": 1.05, "expert": 1.15, "impossible": 0.3, "bonus": 0.9}


def placeholder(lvl, out_dir="/tmp/qm_ph"):
    """Görseli olmayan soru için seviye renginde kart (düzen hep aynı kalsın)."""
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, f"ph2_{lvl}.jpg")
    if os.path.exists(p): return p
    w, h = 1200, 760; c = np.array(LV_COL.get(lvl, ORANGE[:3]), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.clip(np.hypot(xx - w * 0.5, yy - h * 0.45) / (w * 0.75), 0, 1)[..., None]
    arr = c * 0.55 * (1 - k) + np.array((14, 12, 22), np.float32) * k
    im = Image.fromarray(arr.astype(np.uint8)).convert("RGBA"); d = ImageDraw.Draw(im)
    m = Image.open(A("mascot.png")).convert("RGBA").resize((400, 400), Image.LANCZOS)
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(gl).ellipse((w / 2 - 260, h / 2 - 260, w / 2 + 260, h / 2 + 260), fill=tuple(int(v) for v in c) + (150,))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(60)))
    im.alpha_composite(m, (w // 2 - 200, h // 2 - 200))
    im.convert("RGB").save(p, quality=92)
    return p



def pick_bonus(S):
    """BONUS soru indeksi (meta.bonus_q 1'den, ya da soruda "bonus": true); yoksa None."""
    m = S.get("meta") or {}; qs = S["questions"]; n = m.get("bonus_q")
    if isinstance(n, int) and 1 <= n <= len(qs): return n - 1
    for i, q in enumerate(qs):
        if q.get("bonus") is True: return i
    return None


def bonus_points(q):
    return 2 * POINTS.get(q.get("_blv") or q.get("lvl"), 10)


def pick_impossible(S):
    """En zor ve en merak uyandıran soru: önce ayrı İMKANSIZ soru (seviyesi "impossible" ya da "imkansiz": true),
    sonra elle seçilen (meta.imkansiz_q), sonra kapak sorusu (meta.thumb_q) uzman/zorsa, yoksa son uzman soru."""
    m = S.get("meta") or {}; qs = S["questions"]
    for i, q in enumerate(qs):
        if q.get("lvl") == "impossible" or q.get("imkansiz") is True: return i
    for key in ("imkansiz_q", "thumb_q"):
        n = m.get(key)
        if isinstance(n, int) and 1 <= n <= len(qs) and (key == "imkansiz_q" or qs[n - 1].get("lvl") in ("hard", "expert")):
            return n - 1
    ex = [i for i, q in enumerate(qs) if q.get("lvl") == "expert"]
    return ex[-1] if ex else len(qs) - 1


def prepare_v2(S):
    """Uzun video için v2 düzeni: İMKANSIZ soru en sona alınır; kanca açılışta o soru gösterilir; puan tablosu puana göre."""
    if S.get("_v2_ready"): return S
    qs0 = list(S["questions"]); bi = pick_bonus(S); bon = None
    if bi is not None:   # İMKANSIZ, BONUS hariç seçilir (sıra numaraları özgün setten)
        S2 = dict(S, questions=[dict(q, lvl="_x") if k == bi else q for k, q in enumerate(qs0)],
                  meta=dict(S.get("meta") or {}, imkansiz_q=(S.get("meta") or {}).get("imkansiz_q") if (S.get("meta") or {}).get("imkansiz_q") != bi + 1 else None))
        i = pick_impossible(S2)
        bon = dict(qs0[bi]); bon["_blv"] = bon["lvl"] if bon["lvl"] in POINTS and bon["lvl"] != "impossible" else "medium"
        bon["lvl"] = "bonus"; bon["_bonus"] = True
    else:
        i = pick_impossible(S)
    imp = dict(qs0[i]); imp["lvl"] = "impossible"
    qs = [q for k, q in enumerate(qs0) if k not in (i, bi)] + [imp]
    S["questions"] = qs; S["_v2"] = True; S["_v2_ready"] = True
    S.setdefault("levels", {}).setdefault("impossible", "İMKANSIZ" if S.get("lang", "tr") == "tr" else "IMPOSSIBLE")
    mx = sum(POINTS.get(q["lvl"], 1) for q in qs)   # puan tablosu BONUS hariç (cevabı videoda yok)
    cuts = [0, round(mx * 0.25 / 10) * 10, round(mx * 0.5 / 10) * 10, round(mx * 0.75 / 10) * 10, mx]
    labs = [r[1] for r in S.get("score_rows") or []] or ["", "", "", ""]
    S["score_rows"] = [[f"{cuts[k] + (10 if k else 0)}–{cuts[k + 1]}", labs[k] if k < len(labs) else ""] for k in range(4)]
    S["_max_points"] = mx
    if S.get("lang", "tr") == "tr": S["score_title"] = "Puanın kaç?"; S["score_cta"] = "Puanını yorumlara yaz!"
    qs[-1].pop("fact", None)   # İMKANSIZ'dan sonra bilgi kartı yok: cevaptan doğrudan puan tablosuna
    if bon is not None:
        bon.pop("fact", None); qs.append(bon); S["_bonus_pts"] = bonus_points(bon)
        S["levels"] = dict(S["levels"], bonus="BONUS")
    for q in qs:
        if not q.get("_img") and q.get("ikon") and not q.get("emoji"):
            q["_ikon"] = q["ikon"]
        if not q.get("_img") and not q.get("emoji"):
            try: q["_img"] = placeholder(q["lvl"]); q["_ph"] = True; q["img_acik"] = True
            except Exception: pass
    sb = S.setdefault("section_bubbles", {})
    sb.setdefault("impossible", "Ve geldik İMKANSIZ soruya!" if S.get("lang", "tr") == "tr" else "Here comes the IMPOSSIBLE question!")
    if bon is not None:
        S["section_bubbles"] = dict(sb, bonus=("Ama bitmedi! Bir de BONUS soru var, puanı tam iki katı!" if S.get("lang", "tr") == "tr"
                                               else "Not done yet! Here's a BONUS question, worth double points!"))
    return S

_fc = {}
def font(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]

def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def pop(t):
    """hafif taşan büyüme (0→1)."""
    t = max(0.0, min(1.0, t)); c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

# ---------- arka plan ----------
def make_bg_navy():
    """v3: koyu lacivert sahne, üstte hafif ışık."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(np.hypot(xx - 960, yy - 120) / 1300, 0, 1)[..., None]
    arr = np.array((30, 38, 64), np.float32) * (1 - k) + np.array(NAVY, np.float32) * k
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

def make_bg(motif=None):
    """Yarışma sahnesi: üstten spot ışığı, sıcak karanlık zemin."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(np.hypot(xx - 960, yy - 200) / 1300, 0, 1)[..., None]
    arr = np.array((60, 40, 30), np.float32) * (1 - k) + np.array((8, 6, 10), np.float32) * k
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(gl)
    g.polygon([(700, 0), (1220, 0), (1500, 1080), (420, 1080)], fill=(255, 200, 150, 22))
    g.ellipse((1450, 750, 2300, 1400), fill=(255, 107, 26, 26))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(40)))
    if motif == "geo":  # silik dünya küresi
        m = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(m)
        cx, cy, r = 1560, 640, 560; col = (255, 255, 255, 30)
        g.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=4)
        for k in range(1, 6):
            rx = r * k / 6
            g.ellipse((cx - rx, cy - r, cx + rx, cy + r), outline=col, width=3)
        for k in range(-5, 6):
            y = cy + r * k / 6; hw = (r * r - (y - cy) ** 2) ** 0.5
            g.line((cx - hw, y, cx + hw, y), fill=col, width=3)
        img.alpha_composite(m.filter(ImageFilter.GaussianBlur(1.5)))
    return img

BG = None
MASCOT = None
LBG = {}
V3 = False
def init(motif=None, v3=False):
    global BG, MASCOT, CARD, V3
    V3 = bool(v3)
    CARD = (16, 20, 36) if V3 else (20, 14, 12)
    BG = make_bg_navy() if V3 else make_bg(motif)
    MASCOT = Image.open(A("mascot.png")).convert("RGBA")
    LBG.clear()

def bgl(S, lvl):
    """v2: seviyeye göre renklenen sahne (kolay ferah yeşil → İMKANSIZ kırmızı ve karanlık)."""
    if not S.get("_v2") or not lvl: return BG
    if lvl not in LBG:
        c = LV_COL.get(lvl, ORANGE[:3])
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        k = np.clip(np.hypot(xx - 960, yy - 140) / 1250, 0, 1)
        base = np.asarray(BG.convert("RGB"), np.float32)
        strength = {"easy": 0.30, "medium": 0.30, "hard": 0.32, "expert": 0.36, "impossible": 0.42}.get(lvl, 0.3)
        tint = np.array(c, np.float32)[None, None, :] * (1 - k[..., None]) * strength
        arr = base * (0.82 if lvl == "impossible" else 1.0) + tint
        if lvl == "impossible":  # kenarlarda koyu kırmızı vinyet
            vg = np.clip((np.hypot(xx - 960, yy - 540) / 1100 - 0.45) * 1.6, 0, 1)[..., None]
            arr = arr * (1 - 0.6 * vg) + np.array((60, 0, 0), np.float32) * 0.6 * vg
        LBG[lvl] = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    return LBG[lvl]

_mc = {}
def mascot(size):
    if size not in _mc:
        m = MASCOT.resize((size, size), Image.LANCZOS)
        sh = Image.new("RGBA", (size + 80, size + 80), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.ellipse((40, 58, 40 + size, 58 + size), fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        sh.alpha_composite(m, (40, 40))
        _mc[size] = sh
    return _mc[size]

def paste_mascot(img, size, cx, cy, scale=1.0, alpha=1.0):
    s = max(2, int(size * scale))
    m = mascot(size) if scale == 1.0 else mascot(size).resize((s + int(80 * scale),) * 2, Image.LANCZOS)
    if alpha < 1:
        m = m.copy(); m.putalpha(m.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(m, (int(cx - m.width / 2), int(cy - m.height / 2 + 9 * scale)))

# ---------- yardımcılar ----------
def wrap(d, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= max_w: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def ctext(d, cx, y, text, f, fill):
    d.text((cx - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)

def bubble(d, x, cy, text, a=1.0, max_w=500, size=32, tail="left"):
    """Konuşma balonu. x: kuyruğun ucu, cy: dikey merkez."""
    if a <= 0 or not text: return
    f = font(F_BOLD, size)
    lines = wrap(d, text, f, max_w)
    tw = max(d.textlength(l, font=f) for l in lines)
    lh = int(size * 1.25); h = lh * len(lines) + 36; w = tw + 52
    x0 = x + 22 if tail == "left" else x - 22 - w
    y0 = cy - h / 2
    col = (255, 255, 255, int(250 * a))
    if tail == "left":
        d.polygon([(x, cy), (x0 + 2, cy - 16), (x0 + 2, cy + 16)], fill=col)
    else:
        d.polygon([(x, cy), (x0 + w - 2, cy - 16), (x0 + w - 2, cy + 16)], fill=col)
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=26, fill=col)
    for i, l in enumerate(lines):
        d.text((x0 + 26, y0 + 16 + i * lh), l, font=f, fill=with_alpha((26, 20, 40), 255 * a))

def with_alpha(c, a):
    return tuple(c[:3]) + (int(max(0, min(255, a))),)

def brand(d, x, y, size, S):
    f = font(F_BOLD, size)
    d.text((x, y), S["brand"][0], font=f, fill=WHITE)
    x2 = x + d.textlength(S["brand"][0] + " ", font=f)
    d.text((x2, y), S["brand"][1], font=f, fill=ORANGE)

def top_bar(img, d, S, qi=None, lvl=None):
    paste_mascot(img, 74, 92, 70)
    brand(d, 150, 44, 40, S)
    if qi is not None:
        n = S.get("_n_total") or len(S["questions"]); no = S["questions"][qi].get("_no") or qi + 1
        lab = f'{S["q_label"]} {no}/{n}'
        f = font(F_BOLD, 40)
        ctext(d, W / 2, 44, lab, f, WHITE)
        if S.get("_v2"):  # tüm genişlikte, seviye renkli ilerleme çubuğu
            x0, x1, y = 60, W - 60, 124; qs = S.get("_all_lvls") or [q["lvl"] for q in S["questions"]]
            seg = (x1 - x0) / len(qs)
            for k, lv in enumerate(qs):
                c = LV_COL.get(lv, ORANGE); done = k < no
                d.rectangle((x0 + k * seg + 1, y, x0 + (k + 1) * seg - 1, y + 10), fill=with_alpha(c, 255 if done else 55))
            cx = x0 + seg * (no - 0.5)
            d.ellipse((cx - 11, y - 6, cx + 11, y + 16), fill=WHITE)
        else:
            x0, x1, y = 760, 1160, 104
            d.rounded_rectangle((x0, y, x1, y + 10), radius=5, fill=(255, 255, 255, 40))
            d.rounded_rectangle((x0, y, x0 + (x1 - x0) * (qi + 1) / n, y + 10), radius=5, fill=ORANGE)
    if lvl:
        f = font(F_BOLD, 30)
        txt = S["levels"][lvl]
        tw = d.textlength(txt, font=f)
        x1 = W - 70; x0 = x1 - tw - 56
        col = LV_COL.get(lvl, ORANGE) if S.get("_v2") else ORANGE
        d.rounded_rectangle((x0, 42, x1, 96), radius=27, fill=with_alpha(col, 255))
        d.text((x0 + 28, 49), txt, font=f, fill=WHITE)
        if S.get("_v2"):  # puan çipi
            pt = f'+{POINTS.get(lvl, 1)} {V2TXT[S.get("lang", "tr")]["pts"]}'
            pw = d.textlength(pt, font=f); px1 = x0 - 14; px0 = px1 - pw - 48
            d.rounded_rectangle((px0, 42, px1, 96), radius=27, fill=(*CARD, 220), outline=with_alpha((255, 214, 0), 255), width=3)
            d.text((px0 + 24, 49), pt, font=f, fill=(255, 214, 0))

# ---------- sahneler ----------
def frame_intro(t, S):
    img = BG.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    k = pop(t / 0.6)
    paste_mascot(img, 420, 560, 540, scale=max(0.01, k))
    a1 = ease((t - 0.3) / 0.5); a2 = ease((t - 0.6) / 0.5); a3 = ease((t - 0.9) / 0.5)
    x = 880
    fb = font(F_BOLD, 200)
    while d.textlength(S["intro_big"], font=fb) > W - x - 90 and fb.size > 80:
        fb = font(F_BOLD, fb.size - 4)
    d.text((x - 6 + (1 - a2) * 40, 300 + (200 - fb.size) * 0.6), S["intro_big"], font=fb, fill=with_alpha(WHITE, 255 * a2))
    # alt satır: günün konusu (bugünkü tema), altında kısa not
    ft = font(F_BOLD, 72)
    while d.textlength(S["title"], font=ft) > W - x - 70 and ft.size > 36:
        ft = font(F_BOLD, ft.size - 2)
    d.text((x + (1 - a3) * 40, 560), S["title"], font=ft, fill=with_alpha(ORANGE, 255 * a3))
    note = f'{S["intro_sub"]} · {S["intro_note"]}'
    fn = font(F_REG, 40)
    while d.textlength(note, font=fn) > W - x - 70 and fn.size > 26:
        fn = font(F_REG, fn.size - 1)
    d.text((x + (1 - a3) * 40, 670), note, font=fn, fill=with_alpha(SOFT, 255 * a3))
    if S.get("intro_bubble") and not S.get("_vod"):
        bubble(d, 560, 820, S["intro_bubble"], ease((t - 1.3) / 0.4), max_w=560, size=36, tail="left") if False else None
        ab = ease((t - 1.3) / 0.4)
        if ab > 0:
            bubble(d, 560, 820, S["intro_bubble"], ab, max_w=620, size=36)
    img.alpha_composite(ov)
    brand_ov(img, S)
    return img

def brand_ov(img, S):
    d = ImageDraw.Draw(img)
    brand(d, 70, H - 90, 36, S)

def frame_hook(t, S, dur=None):
    """Kanca açılış: videonun sonundaki İMKANSIZ soru gösterilir (cevap verilmez)."""
    q = S["questions"][-1]; L = V2TXT[S.get("lang", "tr")]
    has_img = bool(q.get("_img")) and not q.get("_ph")
    img = (blur_bg(q["_img"], (W, H), 0.3) if has_img else bgl(S, "impossible")).copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    paste_mascot(img, 74, 92, 70); brand(d, 150, 44, 40, S)
    a0 = ease(t / 0.25); fade = 1 - ease((t - ((dur or 5) - 0.3)) / 0.3)
    # üst: "VİDEONUN SONUNDA" + kırmızı İMKANSIZ etiketi
    ft = font(F_BOLD, 44); ctext(d, W / 2, 140, L["hook_top"], ft, with_alpha(SOFT, 255 * a0 * fade))
    lv = S["levels"]["impossible"]; fl = font(F_DISP if S.get("_v3") else F_BOLD, 96); tw = d.textlength(lv, font=fl); k = pop((t - 0.1) / 0.35)
    if k > 0:
        bw, bh = (tw + 120) * k, 140 * k
        d.rounded_rectangle((W / 2 - bw / 2, 205, W / 2 + bw / 2, 205 + bh), radius=int(40 * k), fill=with_alpha(RED, 255 * fade))
        if k > 0.85: ctext(d, W / 2, 210, lv, fl, with_alpha(WHITE, 255 * fade))
    # soru + bulanık fotoğraf
    a1 = ease((t - 0.35) / 0.3) * fade
    if has_img: photo_panel(img, (150, 400, 760, 860), q["_img"], None, a1, 0, 0.0 if q.get("img_acik") is True else 1.0)
    fq = font(F_BOLD, 58); x_c = 1290 if has_img else W / 2; mw = 1000 if has_img else 1500
    lines = wrap(d, q["q"], fq, mw)
    while len(lines) > 3 and fq.size > 40: fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, mw)
    y = 420
    for ln in lines: ctext(d, x_c, y + (1 - a1) * 20, ln, fq, with_alpha(WHITE, 255 * a1)); y += int(fq.size * 1.25)
    fo = font(F_BOLD, 40); bw, bh = (470, 92) if has_img else (560, 100); x0 = x_c - bw - 12; y0 = max(y + 30, 640)
    for i, o in enumerate(q["opts"][:4]):
        ap = ease((t - 0.55 - i * 0.08) / 0.25) * fade
        if ap <= 0: continue
        xx = x0 + (i % 2) * (bw + 24); yy = y0 + (i // 2) * (bh + 18)
        d.rounded_rectangle((xx, yy, xx + bw, yy + bh), radius=28, fill=(*CARD, int(225 * ap)), outline=with_alpha(ORANGE, 255 * ap), width=3)
        d.ellipse((xx + 18, yy + 16, xx + 78, yy + 76), fill=with_alpha(ORANGE, 255 * ap)); ctext(d, xx + 48, yy + 22, LETTERS[i], font(F_BOLD, 36), with_alpha(WHITE, 255 * ap))
        fo2 = fo
        while d.textlength(o, font=fo2) > bw - 120 and fo2.size > 24: fo2 = font(F_BOLD, fo2.size - 2)
        d.text((xx + 98, yy + bh / 2 - fo2.size * 0.62), o, font=fo2, fill=with_alpha(WHITE, 255 * ap))
    a2 = ease((t - 1.0) / 0.3) * fade
    ctext(d, x_c, min(H - 90, y0 + 2 * (bh + 18) + 22), L["hook_sub"], font(F_BOLD, 46), with_alpha((255, 214, 0), 255 * a2))
    img.alpha_composite(ov)
    z = 1 + 0.08 * (1 - ease(t / 0.6))  # içeri doğru hızlı yakınlaşma
    if z > 1.001:
        zw, zh = int(W * z), int(H * z); img = img.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
    fl = max(0.0, 0.45 * (1 - t / 0.35))  # açılışta kırmızı flaş
    if fl > 0: img = Image.blend(img, Image.new(img.mode, (W, H), (200, 20, 30, 255)), fl)
    return img

def frame_section(t, S, lvl, a, b, dur=None, cum=0, first=False):
    img = bgl(S, lvl).copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    k = pop(t / 0.5)
    fade = 1 - ease((t - ((dur or T_SECTION) - 0.35)) / 0.35)
    paste_mascot(img, 220, W / 2, 380, scale=max(0.01, k), alpha=fade)
    f = font(F_BOLD, 170)
    txt = S["levels"][lvl]
    ctext(d, W / 2, 530 + (1 - ease(t / 0.5)) * 30, txt, f, with_alpha(WHITE, 255 * ease(t / 0.4) * fade))
    sub = (V2TXT[S.get("lang", "tr")]["imp"] if lvl == "impossible" else S["section_range"].format(a=a, b=b)) if S.get("_v2") else S["section_range"].format(a=a, b=b)
    if S.get("_v2") and lvl != "impossible": sub += f'  ·  +{POINTS.get(lvl, 1)} {V2TXT[S.get("lang", "tr")]["pts"]}'
    ctext(d, W / 2, 740, sub, font(F_REG, 48), with_alpha(RED if lvl == "impossible" else ORANGE, 255 * ease((t - 0.3) / 0.4) * fade))
    if S.get("_v2"):  # puan kuralı / ara toplam + İMKANSIZ hatırlatması
        L = V2TXT[S.get("lang", "tr")]; a3 = ease((t - 0.6) / 0.4) * fade
        if first: ctext(d, W / 2, 830, L["rule"], font(F_BOLD, 50), with_alpha((255, 214, 0), 255 * a3))
        elif lvl != "impossible": ctext(d, W / 2, 830, L["cum"].format(p=cum), font(F_BOLD, 46), with_alpha((255, 214, 0), 255 * a3))
        if lvl in ("medium", "hard", "expert"):
            a4 = ease((t - 0.9) / 0.4) * fade; fw = font(F_BOLD, 42); tx = L["wait"]; tw = d.textlength(tx, font=fw)
            d.rounded_rectangle((W / 2 - tw / 2 - 40, 930, W / 2 + tw / 2 + 40, 1000), radius=35, fill=with_alpha((150, 20, 25), 230 * a4))
            ctext(d, W / 2, 940, tx, fw, with_alpha(WHITE, 255 * a4))
    sb = S.get("section_bubbles", {}).get(lvl)
    if sb and not S.get("_vod"):
        bubble(d, W / 2 + 130, 380, sb, ease((t - 0.5) / 0.3) * fade, max_w=520, size=34)
    img.alpha_composite(ov)
    return img

def ring(d, cx, cy, r, frac, col, label, fsize=64):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(0, 0, 0, 70))
    d.arc((cx - r, cy - r, cx + r, cy + r), 0, 360, fill=(255, 255, 255, 50), width=12)
    if frac > 0:
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * frac, fill=col, width=12)
    f = font(F_BOLD, fsize)
    ctext(d, cx, cy - fsize * 0.66, label, f, WHITE)

_gc = {}
def glow_layer(qi, revealed, gx0, gy0, bw, bh, gx, gy):
    key = (qi, revealed)
    if key not in _gc:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
        a = CUR_Q["a"]
        for i in range(4):
            if revealed and i != a: continue
            x0 = gx0 + (i % 2) * (bw + gx); y0 = gy0 + (i // 2) * (bh + gy)
            d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=32, outline=GREEN if revealed else ORANGE, width=8)
        _gc[key] = g.filter(ImageFilter.GaussianBlur(12))
    return _gc[key]

CUR_Q = None
GLOW_PENDING = []
_PHOTO = {}

def _photo(path, size):
    k = (path, size)
    if k not in _PHOTO:
        im = Image.open(path).convert("RGB")
        w, h = size; r = max(w / im.width, h / im.height)
        im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
        x, y = (im.width - w) // 2, (im.height - h) // 2
        _PHOTO[k] = im.crop((x, y, x + w, y + h)).convert("RGBA")
    return _PHOTO[k]

_HID = {}

def _hidden(path, size):
    """Soru sorulurken fotoğraf cevabı ele vermesin: çok bulanık + karartılmış hali (cevapta netleşir)."""
    k = (path, size)
    if k not in _HID:
        w, h = size; ph = _photo(path, size).convert("RGB")
        sm = ph.resize((max(2, w // 50), max(2, h // 50)), Image.BILINEAR).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(10))
        _HID[k] = Image.blend(sm, Image.new("RGB", (w, h), (8, 12, 30)), 0.45).convert("RGBA")
    return _HID[k]

_BLUR = {}

def blur_bg(path, size, dark=0.35):
    """Fotoğrafın koyulaştırılmış, bulanık hali (tüm ekran arka planı)."""
    k = (path, size)
    if k not in _BLUR:
        w, h = size; im = Image.open(path).convert("RGB")
        r = max(w / 4 / im.width, h / 4 / im.height)
        im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
        x, y = (im.width - w // 4) // 2, (im.height - h // 4) // 2
        im = im.crop((x, y, x + w // 4, y + h // 4)).filter(ImageFilter.GaussianBlur(10)).resize((w, h), Image.LANCZOS)
        _BLUR[k] = ImageEnhance.Brightness(im).enhance(dark).convert("RGBA")
    return _BLUR[k]

def photo_panel(img, box, path, path_r, a, rev, hide=0.0):
    """Yuvarlak köşeli fotoğraf çerçevesi; cevapta (rev) varsa cevap görseline geçer."""
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
    if a <= 0: return
    ph = _photo(path, (w, h))
    if path_r and rev > 0:
        ph = Image.blend(ph, _photo(path_r, (w, h)), min(1.0, rev))
    if hide > 0:
        ph = Image.blend(ph, _hidden(path, (w, h)), min(1.0, hide))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=int(255 * a))
    sh = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((40, 52, w + 40, h + 52), 34, fill=(0, 0, 0, int(150 * a)))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (x0 - 40, y0 - 40))
    img.paste(ph, (x0, y0), m)
    fr = Image.new("RGBA", (w, h), (0, 0, 0, 0)); fd = ImageDraw.Draw(fr)
    fd.rounded_rectangle((0, 0, w - 1, h - 1), 34, outline=(255, 255, 255, int(200 * a)), width=4)
    if hide > 0:  # ortada büyük soru işareti
        fqm = font(F_BOLD, int(min(w, h) * 0.55)); al = int(235 * a * min(1.0, hide))
        fd.text((w / 2, h / 2), "?", font=fqm, fill=(255, 255, 255, al), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, int(al * 0.5)))
    img.alpha_composite(fr, (x0, y0))

def frame_question(t, S, qi, R=0.0, TA=None):
    """R: seslendirmeli videoda soru okunurken geçen süre (sayaç bekler); TA: cevap süresi."""
    global CUR_Q
    q = S["questions"][qi]; CUR_Q = q
    TA = TA or T_ASK; tm = t - R
    voiced = bool(S.get("_vod"))
    has_img = bool(q.get("_img"))
    asking = tm < TA
    hide = 1.0 if asking else max(0.0, 1 - ease((tm - TA) / 0.5))  # cevap gelene kadar fotoğraf gizli
    if q.get("emoji"): hide = 0.0  # emoji sorusunda görsel ipucunun kendisi: hep açık
    if q.get("img_acik") is True: hide = 0.0  # görsel cevabı ele vermiyor (soruyla ilgili): baştan net gösterilir
    LB = bgl(S, q["lvl"])
    if q.get("_ph"): img = LB.copy()
    else:
        img = (blur_bg(q["_img"], (W, H)) if has_img else LB).copy()
        if has_img and hide > 0: img = Image.blend(img, LB.copy().convert(img.mode), 0.7 * hide)
        if has_img and S.get("_v2"): img = Image.blend(img, LB.copy().convert(img.mode), 0.35)
    if S.get("_v2") and q["lvl"] == "impossible" and asking and tm > 0:  # kalp atışıyla nabız gibi kızaran ekran
        ph_ = (tm % 1.0); pulse = math.exp(-ph_ * 6) * 0.22
        if pulse > 0.01: img = Image.blend(img, Image.new(img.mode, (W, H), (120, 0, 0, 255)), pulse)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    top_bar(img, d, S, qi, q["lvl"])

    if has_img:  # görselli düzen: arkada bulanık fotoğraf, solda net fotoğraf, sağda soru + sayaç, altta şıklar
        z = 0 if asking else 20 * ease((tm - TA) / 0.4)  # cevapta fotoğraf hafifçe büyür (değişmez)
        photo_panel(img, (int(110 - z), int(190 - z * 0.8), int(880 + z), int(680 + z * 0.8)), q["_img"], None, ease(t / 0.45), 0, hide)
        fq = font(F_BOLD, 54); lines = wrap(d, q["q"], fq, 860)
        while len(lines) > 4 and fq.size > 40:
            fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, 860)
        k = ease(t / 0.4); lh = int(fq.size * 1.28)
        y0 = 215 + max(0, (300 - lh * len(lines)) / 2); y = y0 + (1 - k) * 30
        for ln in lines:
            ctext(d, 1370, y, ln, fq, with_alpha(WHITE, 255 * k)); y += lh
        cx, cy, r = 1370, 590, (84 if S.get("_v2") else 66)
    else:
        fq = font(F_BOLD, 66)
        lines = wrap(d, q["q"], fq, 1500)
        k = ease(t / 0.4)
        y = 215 + (1 - k) * 30
        for ln in lines:
            ctext(d, W / 2, y, ln, fq, with_alpha(WHITE, 255 * k))
            y += 84
        qb = 215 + 84 * len(lines)
        cx, cy, r = W / 2, qb + 105, 66

    # sayaç / onay
    if asking:
        remain = min(TA, TA - tm)
        col = RED if remain <= 3 else ORANGE
        rr_ = r
        if S.get("_v2") and remain <= 3 and tm > 0:  # son 3 saniye: halka nabız gibi büyür
            rr_ = r * (1 + 0.09 * math.exp(-((tm % 1.0)) * 7))
        ring(d, cx, cy, rr_, remain / TA, col, str(max(1, math.ceil(remain))), fsize=82 if S.get("_v2") else 64)
    else:
        s = pop((tm - TA) / 0.35)
        rr = r * max(0.01, s)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=GREEN)
        if s > 0.5:
            sc_ = r / 66
            pts = [(cx - 28 * sc_, cy + 2 * sc_), (cx - 6 * sc_, cy + 26 * sc_), (cx + 32 * sc_, cy - 22 * sc_)]
            d.line(pts, fill=WHITE, width=int(13 * sc_), joint="curve")

    if S.get("_v2") and not asking:  # cevapta "+N PUAN" fırlar
        pk = pop((tm - TA - 0.15) / 0.4)
        if pk > 0:
            pt = f'+{POINTS.get(q["lvl"], 1)} {V2TXT[S.get("lang", "tr")]["pts"]}'; fpp = font(F_BOLD, int(46 * max(0.3, pk)))
            d.text((cx - r - 30 - d.textlength(pt, font=fpp), cy - fpp.size * 0.62), pt, font=fpp, fill=with_alpha((255, 214, 0), 255 * min(1, pk)))

    # Q-Bot ve konuşma balonu (sayacın sağında)
    has_b = bool(q.get("bubble_ask") or q.get("bubble_reveal")) and not voiced and not has_img  # sesliyse yorumları sunucu söyler
    mb = pop((t - 0.5) / 0.5) if has_b else 0
    if mb > 0:
        paste_mascot(img, 120, 1150, cy, scale=max(0.01, mb))
    if voiced:
        pass
    elif asking:
        bubble(d, 1215, cy, q.get("bubble_ask", ""), ease((t - 0.8) / 0.3), max_w=520)
    else:
        bubble(d, 1215, cy, q.get("bubble_reveal", ""), ease((tm - TA - 0.4) / 0.3), max_w=520)

    # şıklar (2x2)
    fo, fl = font(F_BOLD, 46), font(F_BOLD, 40)
    bw, bh, gx, gy = 800, 128, 40, 30
    gx0 = (W - (2 * bw + gx)) / 2
    gy0 = 740 if has_img else cy + r + 60
    for i, opt in enumerate(q["opts"]):
        ap = ease((t - 0.35 - i * 0.1) / 0.35)
        if ap <= 0: continue
        col_i, row_i = i % 2, i // 2
        x0 = gx0 + col_i * (bw + gx) + (1 - ap) * (60 if col_i else -60)
        y0 = gy0 + row_i * (bh + gy)
        card, txt, lfill, ltxt, edge = (*CARD, int(230 * ap)), with_alpha(WHITE, 255 * ap), ORANGE, WHITE, with_alpha(ORANGE, 255 * ap)
        if not asking:
            rp = ease((tm - TA) / 0.3)
            if i == q["a"]:
                card, txt, lfill, edge = GREEN + (255,), WHITE, GREEN_D, GREEN
            else:
                card = (*CARD, 200); txt = (150, 140, 135); edge = with_alpha((90, 80, 75), 255)
                lfill = with_alpha((90, 80, 75), 255)
                if S.get("_v2"):
                    st_ = (tm - TA)
                    if 0 <= st_ < 0.35: x0 += 12 * math.sin(st_ * 60) * (1 - st_ / 0.35)  # kısa sarsıntı
                    fl_ = max(0.0, 1 - st_ / 0.6)
                    edge = with_alpha(tuple(int(RED[j] * fl_ + (90, 80, 75)[j] * (1 - fl_)) for j in range(3)), 255)
        d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=32, fill=card, outline=edge, width=4)
        lx, ly = x0 + 68, y0 + bh / 2
        d.ellipse((lx - 40, ly - 40, lx + 40, ly + 40), fill=lfill)
        ctext(d, lx, ly - 29, LETTERS[i], fl, ltxt)
        fo2 = fo
        while d.textlength(opt, font=fo2) > bw - 170 and fo2.size > 30:
            fo2 = font(F_BOLD, fo2.size - 2)
        d.text((x0 + 132, ly - fo2.size * 0.62), opt, font=fo2, fill=txt)
        if S.get("_v2") and not asking and i != q["a"]:  # yanlış şıkların üstü kırmızı çizilir
            sk = ease((tm - TA - 0.1) / 0.3)
            if sk > 0:
                tw_ = d.textlength(opt, font=fo2)
                d.line((x0 + 124, ly, x0 + 124 + (tw_ + 16) * sk, ly), fill=with_alpha(RED, 220), width=6)

    # kart ışıması (önbellekli)
    ga = ease((t - 0.9) / 0.4)
    if ga > 0:
        gimg = glow_layer(qi, not asking, gx0, gy0, bw, bh, gx, gy)
        if ga < 1:
            gimg = gimg.copy(); gimg.putalpha(gimg.getchannel("A").point(lambda v: int(v * ga)))
        GLOW_PENDING.append(gimg)

    # açıklama
    if not asking:
        a = ease((tm - TA - 0.35) / 0.4)
        fw = font(F_REG, 40)
        while d.textlength(q["why"], font=fw) > 1660 and fw.size > 26:
            fw = font(F_REG, fw.size - 2)
        tw = d.textlength(q["why"], font=fw)
        ey = gy0 + 2 * (bh + gy) + 14
        d.rounded_rectangle((W / 2 - tw / 2 - 40, ey, W / 2 + tw / 2 + 40, ey + 72), radius=36,
                            fill=with_alpha((255, 255, 255), 28 * a))
        ctext(d, W / 2, ey + 12, q["why"], fw, with_alpha(WHITE, 255 * a))
    while GLOW_PENDING:
        img.alpha_composite(GLOW_PENDING.pop())
    img.alpha_composite(ov)
    return img

def frame_fact(t, S, qi, dur=None):
    q = S["questions"][qi]
    img = (bgl(S, q["lvl"]) if S.get("_v3") else BG).copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    (top_bar_v3 if S.get("_v3") else top_bar)(img, d, S, qi, q["lvl"])
    fade = 1 - ease((t - ((dur or T_FACT) - 0.35)) / 0.35)
    k = pop(t / 0.5)
    paste_mascot(img, 300, 400, 560, scale=max(0.01, k), alpha=fade)
    a = ease((t - 0.25) / 0.4) * fade
    x0, x1, y0, y1 = 640, 1780, 330, 790
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=(*CARD, int(235 * a)), outline=with_alpha(ORANGE, 255 * a), width=5)
    ft = font(F_BOLD, 34); tt = S.get("fact_title", "BUNU BİLİYOR MUYDUN?")
    tw = d.textlength(tt, font=ft)
    d.rounded_rectangle((x0 + 60, y0 - 32, x0 + 60 + tw + 60, y0 + 32), radius=32, fill=with_alpha(ORANGE, 255 * a))
    d.text((x0 + 90, y0 - 22), tt, font=ft, fill=with_alpha(WHITE, 255 * a))
    ff = font(F_BOLD, 54)
    lines = wrap(d, q["fact"], ff, x1 - x0 - 140)
    ty = (y0 + y1) / 2 - len(lines) * 70 / 2
    for i, l in enumerate(lines):
        d.text((x0 + 70, ty + i * 70), l, font=ff, fill=with_alpha(WHITE, 255 * ease((t - 0.45) / 0.4) * fade))
    img.alpha_composite(ov)
    return img

def frame_score(t, S):
    img = BG.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    (top_bar_v3 if S.get("_v3") else top_bar)(img, d, S)
    ctext(d, W / 2, 150, S["score_title"], font(F_DISP if S.get("_v3") else F_BOLD, 90), with_alpha(WHITE, 255 * ease(t / 0.4)))
    rows = S["score_rows"]
    for i, (rng, lab) in enumerate(rows):
        a = ease((t - 0.4 - i * 0.25) / 0.4)
        y = 310 + i * 130
        x0, x1 = 460 + (1 - a) * 50, 1460 + (1 - a) * 50
        hi = i == len(rows) - 1
        d.rounded_rectangle((x0, y, x1, y + 106), radius=30, fill=with_alpha(ORANGE, 255 * a) if hi else (*CARD, int(220 * a)),
                            outline=with_alpha(ORANGE, 255 * a), width=4)
        d.text((x0 + 44, y + 22), rng, font=font(F_BOLD, 52), fill=with_alpha(WHITE, 255 * a))
        if S.get("_v3"):
            er = emoji_row(["🥉", "🥈", "🥇", "🏆"][i] if i < 4 else "⭐", 70)
            if a > 0.95: ov.alpha_composite(er, (int(x1 - er.width - 20), int(y + 18)))
        d.text((x0 + 300, y + 26), lab, font=font(F_BOLD if hi else F_REG, 48), fill=with_alpha(WHITE, 255 * a))
    a = ease((t - 1.6) / 0.5)
    ctext(d, W / 2, 870, S["score_cta"], font(F_BOLD, 56), with_alpha(ORANGE, 255 * a))
    if S.get("_bonus_pts"):
        ctext(d, W / 2, 950, V2TXT[S.get("lang", "tr")]["b_score"].format(p=S["_bonus_pts"]), font(F_BOLD, 42), with_alpha(LV_COL["bonus"], 255 * a))
    img.alpha_composite(ov)
    return img

def frame_outro(t, S):
    """Sağ taraf YouTube bitiş ekranı öğeleri için boş bırakılır."""
    img = BG.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    k = pop(t / 0.6)
    paste_mascot(img, 300, 420, 330, scale=max(0.01, k))
    a = ease((t - 0.4) / 0.5)
    ctext(d, 420, 520, S["brand"][0] + " " + S["brand"][1], font(F_BOLD, 64), with_alpha(WHITE, 255 * a))
    # abone ol butonu
    b = pop((t - 0.8) / 0.5)
    if S.get("_v3") and t > 1.5: b = 1 + 0.06 * math.exp(-((t - 1.5) % 1.2) * 5)  # abone ol düğmesi nabız gibi atar
    if b > 0:
        f = font(F_BOLD, 52)
        tw = d.textlength(S["outro_1"], font=f)
        w2, h2 = (tw + 120) * b, 96 * b
        d.rounded_rectangle((420 - w2 / 2, 680 - h2 / 2, 420 + w2 / 2, 680 + h2 / 2), radius=int(48 * b), fill=RED)
        if b > 0.8: ctext(d, 420, 648, S["outro_1"], f, WHITE)
    ctext(d, 420, 770, S["outro_2"], font(F_REG, 44), with_alpha(SOFT, 255 * ease((t - 1.2) / 0.5)))
    nx = S.get("_next")
    if S.get("_v2") and nx:  # sıradaki video kartı (sağ taraf)
        an = ease((t - 1.6) / 0.5); L = V2TXT[S.get("lang", "tr")]
        x0, y0, x1, y1 = 900, 300, 1800, 760
        d.rounded_rectangle((x0, y0 + (1 - an) * 40, x1, y1 + (1 - an) * 40), radius=40, fill=(*CARD, int(225 * an)), outline=with_alpha(ORANGE, 255 * an), width=5)
        ctext(d, (x0 + x1) / 2, y0 + 50, L["next"], font(F_BOLD, 44), with_alpha(ORANGE, 255 * an))
        ctext(d, (x0 + x1) / 2, y0 + 120, nx[0], font(F_BOLD, 52), with_alpha((255, 214, 0), 255 * an))
        ft = font(F_BOLD, 58); lines = wrap(d, nx[1], ft, x1 - x0 - 90)
        while len(lines) > 3 and ft.size > 36: ft = font(F_BOLD, ft.size - 4); lines = wrap(d, nx[1], ft, x1 - x0 - 90)
        yy = y0 + 230
        for ln in lines: ctext(d, (x0 + x1) / 2, yy, ln, ft, with_alpha(WHITE, 255 * an)); yy += int(ft.size * 1.25)
    img.alpha_composite(ov)
    return img

# ---------- v3 şablon (27 Ara): tam ekran fotoğraf, lacivert, başlık yazı tipi ----------
_CV = {}
def cover_full(path, blur=0):
    k = (path, blur)
    if k not in _CV:
        im = Image.open(path).convert("RGB"); r = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
        x, y = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((x, y, x + W, y + H))
        if blur: im = im.resize((W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4)).resize((W, H), Image.BICUBIC)
        im = im.convert("RGBA")
        # alttan yukarı koyu geçiş + üstte ince karartma (yazılar her fotoğrafta okunur)
        g = np.zeros((H, 1), np.float32); yy = np.arange(H) / H
        g[:, 0] = np.clip((yy - 0.10) / 0.62, 0, 1) ** 0.85 * 0.93 + np.clip(1 - yy / 0.2, 0, 1) * 0.6
        if blur: g = np.clip(g + 0.35, 0, 1)
        a = Image.fromarray((np.repeat(g, W, 1) * 255).astype(np.uint8), "L")
        ov = Image.new("RGBA", (W, H), NAVY + (255,)); ov.putalpha(a); im.alpha_composite(ov)
        _CV[k] = im
    return _CV[k]

FLUENT_DIR = os.environ.get("FLUENT_DIR", "/tmp/fluent")
def fluent_png(ch):
    """Microsoft Fluent 3D emoji (MIT lisanslı, gerçekçi 3B görünüm). Yoksa None (Noto'ya düşülür)."""
    try:
        import emoji as _em
        nm = _em.demojize(ch).strip(":")
    except Exception:
        nm = {"⚽": "soccer_ball", "🏆": "trophy", "🚀": "rocket", "🌕": "full_moon", "🏁": "chequered_flag", "❄": "snowflake", "🥇": "1st_place_medal", "📺": "television", "🎶": "musical_notes"}.get(ch.replace("\ufe0f", ""))
    if not nm: return None
    fn = os.path.join(FLUENT_DIR, nm.lower() + ".png")
    if os.path.exists(fn): return fn
    try:
        import urllib.request, urllib.parse
        os.makedirs(FLUENT_DIR, exist_ok=True)
        folder = nm.replace("_", " "); folder = folder[0].upper() + folder[1:]
        url = "https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/" + urllib.parse.quote(folder) + "/3D/" + urllib.parse.quote(nm.lower()) + "_3d.png"
        urllib.request.urlretrieve(url, fn); return fn
    except Exception:
        return None

_EM = {}
def emoji_row(text, size=220):
    """Emojileri renkli çizer (Noto Color Emoji), şeffaf zeminli tek görsel."""
    k = (text, size)
    if k not in _EM:
        f = ImageFont.truetype(A("fonts/NotoColorEmoji.ttf"), 109)
        try:
            import regex as _re; chars = [c for c in _re.findall(r"\X", text) if c.strip()]
        except Exception:
            chars = [c for c in text if c.strip() and ord(c) not in (0xFE0F, 0x200D)]
        tiles = []
        for c in chars[:3]:
            fp = fluent_png(c)
            if fp:
                im = Image.open(fp).convert("RGBA").resize((size, size), Image.LANCZOS)
                sh = Image.new("RGBA", (size, size), (0, 0, 0, 0)); sh.putalpha(im.getchannel("A").point(lambda v: int(v * 0.55)))
                sh = Image.merge("RGBA", (*Image.new("RGB", (size, size), (0, 0, 0)).split(), sh.getchannel("A"))).filter(ImageFilter.GaussianBlur(10))
                t_ = Image.new("RGBA", (size, size + 30), (0, 0, 0, 0)); t_.alpha_composite(sh, (0, 24)); t_.alpha_composite(im, (0, 0))
                tiles.append(t_.crop((0, 0, size, size)) if False else t_.resize((size, size), Image.LANCZOS))
            else:
                im = Image.new("RGBA", (150, 150), (0, 0, 0, 0)); ImageDraw.Draw(im).text((75, 75), c, font=f, embedded_color=True, anchor="mm")
                tiles.append(im.resize((size, size), Image.LANCZOS))
        row = Image.new("RGBA", (max(1, len(tiles)) * (size + 40), size), (0, 0, 0, 0))
        for i, im in enumerate(tiles): row.alpha_composite(im, (i * (size + 40) + 20, 0))
        _EM[k] = row
    return _EM[k]

_FR = {}
def is_framed(path):
    """Dikey ya da küçük fotoğraf tam ekranda bulanık görünür: çerçeveli düzen kullanılır."""
    if path not in _FR:
        try:
            w_, h_ = Image.open(path).size; _FR[path] = (w_ < 1100) or (w_ / h_ < 1.25)
        except Exception: _FR[path] = True
    return _FR[path]

_IG = {}
def integrated(path, hide=0.0):
    """Dikey/küçük fotoğraf: arka planı kendi bulanık hâli; net fotoğraf tam boy ortada, kenarları yumuşakça zemine karışır."""
    k = (path, round(hide, 2))
    if k in _IG: return _IG[k].copy()
    base = cover_full(path, blur=1).copy()
    if hide < 1:
        im = Image.open(path).convert("RGB"); r = H / im.height; im = im.resize((max(1, int(im.width * r)), H), Image.LANCZOS)
        if im.width > W * 0.75: im = im.resize((int(W * 0.75), int(H * W * 0.75 / im.width)), Image.LANCZOS)
        w_, h_ = im.size; feather = max(60, w_ // 6)
        xa = np.minimum(np.arange(w_) / feather, (w_ - 1 - np.arange(w_)) / feather).clip(0, 1)
        ya = np.minimum(np.arange(h_) / 80, 1)[:, None] * np.ones((1, w_))
        a = (xa[None, :] * ya * (1 - hide) * 255).astype(np.uint8)
        im = im.convert("RGBA"); im.putalpha(Image.fromarray(a, "L"))
        base.alpha_composite(im, ((W - w_) // 2, (H - h_) // 2))
        g = np.zeros((H, 1), np.float32); yy = np.arange(H) / H   # yazılar okunsun: aynı alt geçiş
        g[:, 0] = np.clip((yy - 0.30) / 0.45, 0, 1) ** 0.9 * 0.93 + np.clip(1 - yy / 0.2, 0, 1) * 0.5
        ov = Image.new("RGBA", (W, H), NAVY + (255,)); ov.putalpha(Image.fromarray((np.repeat(g, W, 1) * 255).astype(np.uint8), "L")); base.alpha_composite(ov)
    if len(_IG) > 40: _IG.clear()
    _IG[k] = base
    return base.copy()

def chip_v3(d, S, lvl):
    """Ayrı iki çip (kullanıcı tercihi): sarı çerçeveli "+10 PUAN" ve renkli seviye etiketi."""
    f = font(F_DISP, 34); t1 = S["levels"][lvl]
    t2 = f'+{S.get("_bonus_pts", 0) if lvl == "bonus" else POINTS.get(lvl, 10)} {V2TXT[S.get("lang", "tr")]["pts"]}' + (" · 2X" if lvl == "bonus" else "")
    w1 = d.textlength(t1, font=f); x1 = W - 60; x0 = x1 - w1 - 60
    d.rounded_rectangle((x0, 34, x1, 98), radius=32, fill=with_alpha(LV_COL.get(lvl, ORANGE), 255))
    d.text(((x0 + x1) / 2, 66), t1, font=f, fill=WHITE, anchor="mm")
    w2 = d.textlength(t2, font=f); px1 = x0 - 16; px0 = px1 - w2 - 56
    d.rounded_rectangle((px0, 34, px1, 98), radius=32, fill=(10, 12, 24, 210), outline=(255, 214, 0, 255), width=3)
    d.text(((px0 + px1) / 2, 66), t2, font=f, fill=(255, 214, 0), anchor="mm")

def top_bar_v3(img, d, S, qi=None, lvl=None):
    paste_mascot(img, 66, 88, 66); brand(d, 140, 44, 38, S)
    if qi is not None:
        n = S.get("_n_total") or len(S["questions"]); no = S["questions"][qi].get("_no") or qi + 1
        d.text((W / 2, 66), f"{no} / {n}", font=font(F_DISP, 44), fill=with_alpha(WHITE, 240), anchor="mm")
        qs = [q["lvl"] for q in S["questions"]]; x0, x1, y = 60, W - 60, 118; seg = (x1 - x0) / len(qs)
        for k, lv in enumerate(qs):
            d.rectangle((x0 + k * seg + 1, y, x0 + (k + 1) * seg - 1, y + 6), fill=with_alpha(LV_COL.get(lv, ORANGE), 255 if k < no else 45))
    if lvl: chip_v3(d, S, lvl)

def particles(d, t, col, n=26, seed=7):
    """Hareketli zemin: yavaşça yükselen yumuşak ışık noktaları."""
    rng = np.random.default_rng(seed)
    xs, ys, rs, sp = rng.uniform(0, W, n), rng.uniform(0, H, n), rng.uniform(3, 9, n), rng.uniform(18, 45, n)
    for x, y, r, v in zip(xs, ys, rs, sp):
        yy = (y - v * t) % (H + 40) - 20; a = 40 + 60 * (0.5 + 0.5 * math.sin(t * 1.3 + x))
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=with_alpha(col, a))

def last_of_section(S, qi):
    qs = S["questions"]; lv = qs[qi]["lvl"]
    return lv not in ("impossible", "bonus") and (qi + 1 == len(qs) or qs[qi + 1]["lvl"] != lv)

def frame_question_v3(t, S, qi, R=0.0, TA=None):
    q = S["questions"][qi]
    if q.get("lvl") == "bonus" and t - R >= (TA or T_ASK) - 0.04:   # BONUS: cevap açılmaz; yorum kartı
        img = _frame_question_v3(R + (TA or T_ASK) - 0.05, S, qi, R, TA)
        tm = t - R - (TA or T_ASK); a = ease(tm / 0.4); L = V2TXT[S.get("lang", "tr")]
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rectangle((0, 0, W, H), fill=(5, 7, 14, int(120 * a)))
        cy = 620 + (1 - a) * 40; c = LV_COL["bonus"]
        d.rounded_rectangle((W / 2 - 760, cy - 150, W / 2 + 760, cy + 150), radius=50, fill=with_alpha(NAVY, 245 * a), outline=with_alpha(c, 255 * a), width=6)
        ctext(d, W / 2, cy - 105, L["b1"], font(F_DISP, 84), with_alpha(c, 255 * a))
        ctext(d, W / 2, cy + 20, L["b2"], font(F_BOLD, 52), with_alpha(WHITE, 255 * a))
        b = pop((tm - 0.3) / 0.4)
        img.alpha_composite(ov)
        if b > 0: paste_mascot(img, 150, W / 2 + 740, cy - 160, scale=max(0.01, b))
        return img
    return _frame_question_v3(t, S, qi, R, TA)

def _frame_question_v3(t, S, qi, R=0.0, TA=None):
    global CUR_Q
    q = S["questions"][qi]; CUR_Q = q; TA = TA or T_ASK; tm = t - R
    asking = tm < TA
    hide = 1.0 if asking else max(0.0, 1 - ease((tm - TA) / 0.5))
    if q.get("emoji") or q.get("img_acik") is True: hide = 0.0
    ph = q.get("_ph") or not q.get("_img")
    LB = bgl(S, q["lvl"])
    framed = (not ph) and is_framed(q["_img"])
    if ph: img = LB.copy()
    elif framed: img = integrated(q["_img"], hide)
    else:
        sharp = cover_full(q["_img"])
        img = sharp.copy() if hide <= 0 else (cover_full(q["_img"], blur=1).copy() if hide >= 1 else Image.blend(sharp, cover_full(q["_img"], blur=1), hide))
    shake = (0, 0)
    if q["lvl"] == "impossible" and asking and tm > 0:
        last3 = TA - tm <= 3
        per = 0.5 if last3 else 1.0   # son 3 saniyede kalp iki kat hızlı ve daha güçlü
        pulse = math.exp(-(tm % per) * 6) * (0.38 if last3 else 0.22)
        if pulse > 0.01: img = Image.blend(img, Image.new("RGBA", (W, H), (120, 0, 0, 255)), pulse)
        if last3:
            e_ = math.exp(-(tm % per) * 9); shake = (int(3 * e_ * math.sin(tm * 97)), int(2 * e_ * math.cos(tm * 83)))
            vg = Image.new("L", (W, H), 0); ImageDraw.Draw(vg).ellipse((-300, -250, W + 300, H + 250), fill=255)
            vg = vg.filter(ImageFilter.GaussianBlur(160)).point(lambda v: int((255 - v) * (0.8 + 0.2 * e_)))
            dark = Image.new("RGBA", (W, H), (40, 0, 0, 255)); dark.putalpha(vg); img.alpha_composite(dark)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    top_bar_v3(img, d, S, qi, q["lvl"])
    # geçiş: içerik sağdan kayarak gelir
    k = ease(t / 0.35); dx = (1 - k) * 90
    if ph:  # görselsiz: ortada seviye renginde parıltı + konu emojileri (yoksa maskot)
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(gl).ellipse((W / 2 - 300, 150, W / 2 + 300, 610), fill=with_alpha(LV_COL.get(q["lvl"], ORANGE), 110))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(70)))
        bob = 6 * math.sin(t * 2.2) if asking else 0
        if q.get("_ikon"):
            er = emoji_row(q["_ikon"], 200)
            if k < 1: er = er.resize((max(1, int(er.width * k)), max(1, int(er.height * k))), Image.LANCZOS)
            img.alpha_composite(er, (int(W / 2 - er.width / 2 + dx), int(370 + bob - er.height / 2)))
        else:
            paste_mascot(img, 230, W / 2 + dx, 360 + bob, scale=max(0.01, k))
    elif framed and hide > 0.02:
        d.text((W / 2 + dx, 360), "?", font=font(F_DISP, 230), fill=with_alpha(WHITE, 200 * hide * k), anchor="mm")
    elif hide > 0.02 and not framed:  # bulanıkken ortada soru işareti
        fqm = font(F_DISP, 230); ctext(d, W / 2 + dx, 190, "?", fqm, with_alpha(WHITE, 200 * hide * k))
    # SON SORU vurgusu
    if last_of_section(S, qi) and asking:
        sp = pop((t - 0.3) / 0.4)
        if sp > 0:
            fs = font(F_DISP, int(34 * max(0.3, sp))); tx = "SON SORU!" if S.get("lang", "tr") == "tr" else "LAST ONE!"
            tw = d.textlength(tx, font=fs); d.rounded_rectangle((W / 2 - tw / 2 - 24, 140, W / 2 + tw / 2 + 24, 140 + fs.size + 22), radius=22, fill=with_alpha(RED, 235))
            ctext(d, W / 2, 148, tx, fs, WHITE)
    # soru (ortada, büyük)
    fq = font(F_BOLD, 68); lines = wrap(d, q["q"], fq, 1560)
    while len(lines) > 2 and fq.size > 50: fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, 1560)
    lh = int(fq.size * 1.22); y = 690 - len(lines) * lh
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle((W / 2 - 860, y - 34, W / 2 + 860, y + len(lines) * lh + 24), radius=40, fill=NAVY + (int(140 * k),))
    img.alpha_composite(band.filter(ImageFilter.GaussianBlur(28)))
    for ln in lines:
        d.text((W / 2 + dx, y), ln, font=fq, fill=with_alpha(WHITE, 255 * k), anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0, int(110 * k))); y += lh
    # sayaç / onay (sağ üst)
    cx, cy, r = W - 150, 228, 78
    if asking:
        remain = min(TA, TA - tm); col = RED if remain <= 3 else ORANGE; rr_ = r
        if remain <= 3 and tm > 0: rr_ = r * (1 + 0.09 * math.exp(-(tm % 1.0) * 7))
        d.ellipse((cx - rr_, cy - rr_, cx + rr_, cy + rr_), fill=(10, 12, 24, 200))
        d.arc((cx - rr_, cy - rr_, cx + rr_, cy + rr_), 0, 360, fill=(255, 255, 255, 50), width=10)
        d.arc((cx - rr_, cy - rr_, cx + rr_, cy + rr_), -90, -90 + 360 * remain / TA, fill=col, width=10)
        d.text((cx, cy), str(max(1, math.ceil(remain))), font=font(F_DISP, 70), fill=WHITE, anchor="mm")
    else:
        sp = pop((tm - TA) / 0.35); rr = r * max(0.01, sp)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=GREEN)
        if sp > 0.5:
            sc_ = r / 66; d.line([(cx - 28 * sc_, cy + 2 * sc_), (cx - 6 * sc_, cy + 26 * sc_), (cx + 32 * sc_, cy - 22 * sc_)], fill=WHITE, width=int(13 * sc_), joint="curve")
        pk = pop((tm - TA - 0.15) / 0.4)
        if pk > 0:
            pt = f'+{POINTS.get(q["lvl"], 10)} {V2TXT[S.get("lang", "tr")]["pts"]}'; fpp = font(F_DISP, int(48 * max(0.3, pk)))
            d.text((cx - r - 26, cy), pt, font=fpp, fill=with_alpha((255, 214, 0), 255 * min(1, pk)), anchor="rm", stroke_width=3, stroke_fill=(0, 0, 0, 140))
        # maskot tepkisi: sağ altta zıplar
        mk = pop((tm - TA - 0.2) / 0.45)
        if mk > 0 and not ph:
            hop = -26 * math.sin(min(1, (tm - TA - 0.2) / 0.5) * math.pi) if tm - TA - 0.2 < 0.5 else 0
            paste_mascot(img, 110, W - 150, 400 + hop, scale=max(0.01, mk))
    # cevap açıklaması (şıkların hemen üstünde ince şerit)
    if not asking and q.get("why"):
        aw = ease((tm - TA - 0.5) / 0.4)
        if aw > 0:
            fw = font(F_BOLD, 34)
            while d.textlength(q["why"], font=fw) > 1700 and fw.size > 24: fw = font(F_BOLD, fw.size - 2)
            tw = d.textlength(q["why"], font=fw)
            d.rounded_rectangle((W / 2 - tw / 2 - 30, 712, W / 2 + tw / 2 + 30, 766), radius=27, fill=(10, 12, 24, int(200 * aw)))
            d.text((W / 2, 739), q["why"], font=fw, fill=with_alpha((220, 228, 245), 255 * aw), anchor="mm")
    # şıklar
    bw, bh, gx, gy = 860, 116, 40, 24; gx0 = (W - 2 * bw - gx) / 2; gy0 = 784
    fl = font(F_DISP, 36)
    for i, opt in enumerate(q["opts"]):
        ap = ease((t - 0.25 - i * 0.08) / 0.3)
        if ap <= 0: continue
        x0 = gx0 + (i % 2) * (bw + gx) + (1 - ap) * 70; y0 = gy0 + (i // 2) * (bh + gy)
        fill, edge, tc, lc = (16, 20, 36, int(225 * ap)), (255, 255, 255, int(60 * ap)), with_alpha(WHITE, 255 * ap), with_alpha(ORANGE, 255 * ap)
        if not asking:
            st_ = tm - TA
            if i == q["a"]: fill, edge, tc, lc = GREEN + (255,), GREEN + (255,), WHITE, GREEN_D
            else:
                fill, tc, lc = (16, 20, 36, 205), (140, 145, 160), (70, 74, 90)
                fl_ = max(0.0, 1 - st_ / 0.6); edge = tuple(int(RED[j] * fl_ + (70, 74, 90)[j] * (1 - fl_)) for j in range(3)) + (255,)
                if 0 <= st_ < 0.35: x0 += 12 * math.sin(st_ * 60) * (1 - st_ / 0.35)
        d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=26, fill=fill, outline=edge, width=3)
        d.ellipse((x0 + 22, y0 + 21, x0 + 96, y0 + 95), fill=lc); d.text((x0 + 59, y0 + 58), LETTERS[i], font=fl, fill=WHITE, anchor="mm")
        fo = font(F_BOLD, 52)
        while d.textlength(opt, font=fo) > bw - 160 and fo.size > 30: fo = font(F_BOLD, fo.size - 2)
        d.text((x0 + 122, y0 + bh / 2), opt, font=fo, fill=tc, anchor="lm")
        if not asking and i != q["a"]:
            sk = ease((tm - TA - 0.1) / 0.3)
            if sk > 0:
                tw_ = d.textlength(opt, font=fo); d.line((x0 + 116, y0 + bh / 2 + 3, x0 + 116 + (tw_ + 16) * sk, y0 + bh / 2 + 3), fill=with_alpha(RED, 220), width=6)
    img.alpha_composite(ov)
    if shake != (0, 0): img = Image.fromarray(np.roll(np.asarray(img), shake, axis=(1, 0)))
    return img

HOOK_VARIANTS = {   # 28 Ara: format çeşitliliği (her video aynı kancayla açılmasın); uydurma istatistik YOK
    "tr": [("BU SORUYU ÇOK AZ KİŞİ BİLİYOR", "CEVABI EN SONDA!", "Bu soruyu çok az kişi biliyor. Cevabı en sonda!"),
           ("BU SORU TAM 100 PUAN", "CEVABI EN SONDA!", "Bu soru tam yüz puan! Cevabını en sonda açıklıyoruz."),
           ("İLK TAHMİNİN NE?", "AKLINDA TUT, CEVABI EN SONDA!", "İlk tahminin ne? Aklında tut, cevabı en sonda!"),
           ("BUNU BİLEN ÇIKAR MI?", "CEVABI EN SONDA!", "Bunu bilen çıkar mı? Cevabı en sonda!"),
           ("SONA KADAR DAYANABİLECEK MİSİN?", "BU SORU SENİ BEKLİYOR!", "Sona kadar dayanabilecek misin? Bu soru seni bekliyor!")],
    "en": [("VERY FEW PEOPLE KNOW THIS", "ANSWER AT THE VERY END!", "Very few know this one! Answer at the very end."),
           ("THIS ONE IS WORTH 100 POINTS", "ANSWER AT THE VERY END!", "This one is worth a hundred points! Answer at the very end."),
           ("WHAT'S YOUR FIRST GUESS?", "HOLD IT, ANSWER AT THE END!", "What's your first guess? Hold on to it, the answer comes at the end!"),
           ("CAN ANYONE GET THIS?", "ANSWER AT THE VERY END!", "Can anyone get this one? Answer at the very end!")]}

def hook_variant(S):
    import zlib
    L = HOOK_VARIANTS[S.get("lang", "tr")]
    return L[zlib.crc32(f'{S.get("theme", "")}|{S.get("title", "")}'.encode()) % len(L)]

HOOK_FLASH = 2.0   # 28 Ara kullanıcı: İMKANSIZ soru kancada çok kısa görünsün, izleyici okuyup düşünemeden geçilsin

def frame_hook_v3(t, S, dur=None):
    """Kanca (v3): İMKANSIZ soru yalnız HOOK_FLASH sn görünür (hızlı giriş), sonra sert geçişle merak kartı."""
    if t < HOOK_FLASH:
        return _frame_hook_q(t * 1.5, S, 99)   # tüm öğeler ~0,5 sn.de ekranda; soluklaşma yok
    return _frame_hook_card(t - HOOK_FLASH, S, (dur or 6) - HOOK_FLASH, t)

def _frame_hook_card(t, S, dur, tt):
    """Kancanın devamı: soru kaybolur; büyük soru işareti + 'cevabı en sonda' merak kartı."""
    L = V2TXT[S.get("lang", "tr")]; img = bgl(S, "impossible").copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    particles(d, tt, (239, 68, 68)); paste_mascot(img, 66, 88, 66); brand(d, 140, 44, 38, S)
    fade = 1 - ease((t - (dur - 0.3)) / 0.3)
    k = pop(t / 0.35)
    d.text((W / 2, 330), "?", font=font(F_DISP, int(300 * max(0.3, k))), fill=with_alpha(WHITE, 235 * fade), anchor="mm")
    tr = S.get("lang", "tr") == "tr"
    l1, l2, _ = hook_variant(S)
    n = len(S["questions"])
    l3 = (f"Kolaydan imkansıza {n} soru · puanları topla!" if tr else f"{n} questions, easy to impossible · collect the points!")
    a1 = ease((t - 0.15) / 0.3) * fade; a2 = pop((t - 0.45) / 0.35); a3 = ease((t - 0.9) / 0.4) * fade
    s1 = 76
    while d.textlength(l1, font=font(F_DISP, s1)) > 1700 and s1 > 44: s1 -= 4
    ctext(d, W / 2, 560, l1, font(F_DISP, s1), with_alpha(WHITE, 255 * a1))
    if a2 > 0:
        s2 = 96
        while d.textlength(l2, font=font(F_DISP, s2)) > 1600 and s2 > 50: s2 -= 4
        f2 = font(F_DISP, int(s2 * max(0.3, a2))); tw = d.textlength(l2, font=f2)
        d.rounded_rectangle((W / 2 - tw / 2 - 50, 680, W / 2 + tw / 2 + 50, 680 + f2.size + 46), radius=40, fill=with_alpha(RED, 245 * fade))
        d.text((W / 2, 680 + (f2.size + 46) / 2), l2, font=f2, fill=with_alpha(WHITE, 255 * fade), anchor="mm")
    img.alpha_composite(ov)
    fl = max(0.0, 0.7 * (1 - t / 0.18))   # sert geçiş: kısa beyaz parlama
    if fl > 0: img = Image.blend(img, Image.new(img.mode, (W, H), (255, 255, 255, 255)), fl)
    return img

def _frame_hook_q(t, S, dur=None):
    """Kanca (v3): İMKANSIZ soru, soru sahnesiyle aynı tasarımda; cevap verilmez."""
    q = S["questions"][-1]; L = V2TXT[S.get("lang", "tr")]; dur = dur or 6
    ph = q.get("_ph") or not q.get("_img")
    img = (bgl(S, "impossible") if ph else cover_full(q["_img"], blur=1)).copy()
    pulse = math.exp(-(t % 1.0) * 5) * 0.18
    if pulse > 0.01: img = Image.blend(img, Image.new("RGBA", (W, H), (120, 0, 0, 255)), pulse)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    paste_mascot(img, 66, 88, 66); brand(d, 140, 44, 38, S)
    fade = 1 - ease((t - (dur - 0.3)) / 0.3)
    # kırmızı bant: VİDEONUN SONUNDA · İMKANSIZ
    kb = pop((t - 0.05) / 0.35)
    if kb > 0:
        tx = f'{L["hook_top"]}  ·  {S["levels"]["impossible"]}'; fb = font(F_DISP, int(54 * max(0.4, kb)))
        tw = d.textlength(tx, font=fb); d.rounded_rectangle((W / 2 - tw / 2 - 44, 140, W / 2 + tw / 2 + 44, 140 + fb.size + 40), radius=36, fill=with_alpha(RED, 245 * fade))
        d.text((W / 2, 140 + (fb.size + 40) / 2), tx, font=fb, fill=with_alpha(WHITE, 255 * fade), anchor="mm")
    if ph:
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(gl).ellipse((W / 2 - 260, 250, W / 2 + 260, 610), fill=(239, 68, 68, 120))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(70)))
        if q.get("_ikon"):
            er = emoji_row(q["_ikon"], 170); img.alpha_composite(er, (int(W / 2 - er.width / 2), int(440 - er.height / 2)))
        else: paste_mascot(img, 190, W / 2, 440, scale=max(0.01, pop((t - 0.2) / 0.4)))
    else:
        d.text((W / 2, 440), "?", font=font(F_DISP, 200), fill=with_alpha(WHITE, 200 * fade), anchor="mm")
    k = ease((t - 0.3) / 0.35) * fade
    fq = font(F_BOLD, 68); lines = wrap(d, q["q"], fq, 1560)
    while len(lines) > 2 and fq.size > 50: fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, 1560)
    lh = int(fq.size * 1.22); y = 690 - len(lines) * lh
    for ln in lines: d.text((W / 2, y), ln, font=fq, fill=with_alpha(WHITE, 255 * k), anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0, int(110 * k))); y += lh
    bw, bh, gx, gy = 860, 116, 40, 24; gx0 = (W - 2 * bw - gx) / 2
    for i, opt in enumerate(q["opts"]):
        ap = ease((t - 0.5 - i * 0.07) / 0.25) * fade
        if ap <= 0: continue
        x0 = gx0 + (i % 2) * (bw + gx); y0 = 784 + (i // 2) * (bh + gy)
        d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=26, fill=(16, 20, 36, int(225 * ap)), outline=(255, 255, 255, int(60 * ap)), width=3)
        d.ellipse((x0 + 22, y0 + 21, x0 + 96, y0 + 95), fill=with_alpha(ORANGE, 255 * ap)); d.text((x0 + 59, y0 + 58), LETTERS[i], font=font(F_DISP, 36), fill=with_alpha(WHITE, 255 * ap), anchor="mm")
        d.text((x0 + 122, y0 + bh / 2), opt, font=font(F_BOLD, 52), fill=with_alpha(WHITE, 255 * ap), anchor="lm")
    a2 = pop((t - 1.1) / 0.4)
    if a2 > 0:
        tx = L["hook_sub"].upper(); f2 = font(F_DISP, int(50 * max(0.3, a2)))
        d.text((W / 2, 268), tx, font=f2, fill=with_alpha((255, 214, 0), 255 * min(1, a2) * fade), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 150))
    img.alpha_composite(ov)
    z = 1 + 0.08 * (1 - ease(t / 0.6))
    if z > 1.001:
        zw, zh = int(W * z), int(H * z); img = img.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
    fl = max(0.0, 0.45 * (1 - t / 0.35))
    if fl > 0: img = Image.blend(img, Image.new(img.mode, (W, H), (200, 20, 30, 255)), fl)
    return img

def frame_section_v3(t, S, lvl, a, b, dur=None, cum=0, first=False):
    img = bgl(S, lvl).copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    particles(d, t, LV_COL.get(lvl, ORANGE))
    k = pop(t / 0.5); fade = 1 - ease((t - ((dur or T_SECTION) - 0.35)) / 0.35)
    paste_mascot(img, 200, W / 2, 270, scale=max(0.01, k), alpha=fade)
    txt = S["levels"][lvl]; f = font(F_DISP, 210)
    while d.textlength(txt, font=f) > 1700: f = font(F_DISP, f.size - 10)
    ctext(d, W / 2, 400 + (1 - ease(t / 0.5)) * 30, txt, f, with_alpha(WHITE, 255 * ease(t / 0.4) * fade))
    L = V2TXT[S.get("lang", "tr")]
    _bq = next((q for q in S["questions"] if q.get("lvl") == "bonus"), {})
    _bl = (S.get("levels") or {}).get(_bq.get("_blv"), "")
    _bl = _bl.title() if S.get("lang", "tr") != "tr" else _bl[:1] + _bl[1:].replace("I", "ı").replace("İ", "i").lower()
    sub = L["bonus"].format(p=S.get("_bonus_pts", 0), lv=_bl) if lvl == "bonus" else L["imp"] if lvl == "impossible" else S["section_range"].format(a=a, b=b) + f'  ·  her soru +{POINTS.get(lvl, 10)} {L["pts"]}' if S.get("lang", "tr") == "tr" else S["section_range"].format(a=a, b=b) + f'  ·  +{POINTS.get(lvl, 10)} {L["pts"]} each'
    ctext(d, W / 2, 690, sub, font(F_BOLD, 50), with_alpha(LV_COL.get(lvl, ORANGE), 255 * ease((t - 0.3) / 0.4) * fade))
    a3 = ease((t - 0.6) / 0.4) * fade
    if first: ctext(d, W / 2, 775, L["rule"], font(F_BOLD, 48), with_alpha((255, 214, 0), 255 * a3))
    elif lvl not in ("impossible", "bonus"): ctext(d, W / 2, 775, L["cum"].format(p=cum), font(F_BOLD, 46), with_alpha((255, 214, 0), 255 * a3))
    if lvl in ("medium", "hard", "expert"):
        a4 = ease((t - 0.9) / 0.4) * fade; fw = font(F_BOLD, 42); tx = L["wait"]; tw = d.textlength(tx, font=fw)
        d.rounded_rectangle((W / 2 - tw / 2 - 40, 875, W / 2 + tw / 2 + 40, 945), radius=35, fill=with_alpha((150, 20, 25), 230 * a4))
        ctext(d, W / 2, 885, tx, fw, with_alpha(WHITE, 255 * a4))
    img.alpha_composite(ov)
    return img

# ---------- zaman çizelgesi ----------
T_ASK_VOICED = 5.0   # seslendirmeli videoda soru okunduktan sonraki düşünme süresi

def timeline(S):
    v = S.get("_vod") or {}
    if S.get("_v2"):
        dh = (max(3.2, v.get("intro", 0) + 0.4) if S.get("_v3") and "intro2" in v else max(4.5, v.get("intro", 0) + (0.5 if S.get("_v3") else 0.9)))
        scenes = [("hook", dh, {"dur": dh})]
    else:
        scenes = [("intro", max(T_INTRO, v.get("intro", 0) + 1.2), {})]
    qs = S["questions"]; prev = None; cum = 0; first = True
    for i, q in enumerate(qs):
        if q["lvl"] != prev:
            j = i
            while j + 1 < len(qs) and qs[j + 1]["lvl"] == q["lvl"]: j += 1
            d = max(T_SECTION, v.get(f"sec_{q['lvl']}", 0) + 0.9)
            if S.get("_v2"): d = max(2.2, v.get(f"sec_{q['lvl']}", 0) + 0.6 + ((v.get("intro2", 0) + 0.3) if first and "intro2" in v else 0))
            kw_ = {"lvl": q["lvl"], "a": qs[i].get("_no") or i + 1, "b": qs[j].get("_no") or j + 1, "dur": d}
            if S.get("_v2"): kw_.update(cum=cum, first=first); first = False
            scenes.append(("section", d, kw_))
            prev = q["lvl"]
        cum += POINTS.get(q["lvl"], 0)
        if S.get("_v2"):
            TA = THINK.get(q["lvl"], 4.0)
            R = (v[f"q{i}"] + 0.3) if f"q{i}" in v else 1.2
            rev = max(3.0, v.get(f"a{i}", 0) + 1.0) if f"a{i}" in v else 3.0
            if q["lvl"] == "bonus": rev = max(5.0, v.get(f"a{i}", 0) + 1.8)
            scenes.append(("question", R + TA + rev, {"qi": i, "R": R, "TA": TA}))
        elif f"q{i}" in v:
            R = v[f"q{i}"] + 0.6
            scenes.append(("question", R + T_ASK_VOICED + max(T_REVEAL, v.get(f"a{i}", 0) + 1.2),
                           {"qi": i, "R": R, "TA": T_ASK_VOICED}))
        else:
            scenes.append(("question", T_ASK + T_REVEAL, {"qi": i}))
        if q.get("fact"):
            d = max(T_FACT, v.get(f"f{i}", 0) + 1.2)
            scenes.append(("fact", d, {"qi": i, "dur": d}))
    scenes.append(("score", T_SCORE, {}))
    scenes.append(("outro", max(16.0 if S.get("_v2") else T_OUTRO, v.get("outro", 0) + 2.0), {}))
    return scenes

def static_window(kind, dur, kw):
    """Görüntünün değişmediği aralık (çizim önbelleği için)."""
    if kind == "question":
        R, TA = kw.get("R", 0.0), kw.get("TA", T_ASK)
        if kw.get("_v3"):
            w = [(1.4, R)] if (R > 1.6 and not kw.get("_ph")) else []
            return w + [(R + TA + 1.0, dur)]
        w = [(1.4, R)] if R > 1.6 else []
        return w + [(R + TA + 1.0, dur)]
    if kind == "section" and kw.get("_v3"):
        return []
    if kind in ("section", "fact"):
        return [(1.2, dur - 0.4)]
    if kind == "outro" and kw.get("_v3"):
        return []
    if kind in ("intro", "outro"):
        return [(2.2, dur)]
    if kind == "hook":
        return [] if kw.get("_v3") else [(1.4, dur - 0.35)]
    if kind == "score":
        return [(2.4, dur)]
    return []

def draw(kind, t, S, kw):
    if kind == "intro": return frame_intro(t, S)
    if kind == "hook": return (frame_hook_v3 if S.get("_v3") else frame_hook)(t, S, kw.get("dur"))
    if kind == "section": return (frame_section_v3 if S.get("_v3") else frame_section)(t, S, **kw)
    if kind == "question": return (frame_question_v3 if S.get("_v3") else frame_question)(t, S, kw["qi"], kw.get("R", 0.0), kw.get("TA"))
    if kind == "score": return frame_score(t, S)
    if kind == "fact": return frame_fact(t, S, kw["qi"], kw.get("dur"))
    return frame_outro(t, S)

XFADE = 0.5   # 28 Ara kullanıcı: sahneler arası yumuşak geçiş (önceki sahnenin son karesinden çözülme; süreler değişmez)


def render_scene(args):
    idx, kind, dur, kw, S, outdir = args[:6]
    prev = args[6] if len(args) > 6 else None
    init(S.get("bg_motif"), S.get("_v3"))
    path = os.path.join(outdir, f"s{idx:03d}.mp4"); tmp = path + ".tmp.mp4"
    n = int(round(dur * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp], stdin=subprocess.PIPE)
    kw_w = dict(kw, _v3=S.get("_v3"), _ph=(S["questions"][kw["qi"]].get("_ph") if kind == "question" else None))
    wins = static_window(kind, dur, kw_w); cache = {}
    pf = None
    if prev is not None:
        try: pf = np.asarray(draw(prev[0], max(0.0, prev[1] - 1.0 / FPS), S, prev[2]).convert("RGB"), np.float32)
        except Exception as e: print("[geçiş]", e)
    for f in range(n):
        t = f / FPS
        if pf is not None and t < XFADE:
            a_ = t / XFADE; a_ = a_ * a_ * (3 - 2 * a_)
            cur = np.asarray(draw(kind, t, S, kw).convert("RGB"), np.float32)
            p.stdin.write((cur * a_ + pf * (1 - a_)).astype(np.uint8).tobytes()); continue
        w = next((i for i, (a, b) in enumerate(wins) if a <= t < b), None)
        if w is not None and w in cache:
            p.stdin.write(cache[w]); continue
        fr = draw(kind, t, S, kw).convert("RGB").tobytes()
        if w is not None:
            cache[w] = fr
        p.stdin.write(fr)
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, path)
    return path

# ---------- ses ----------
SR = 44100
def tone(freq, dur, vol=0.3, decay=6.0, harm=(1.0, 0.3)):
    t = np.arange(int(SR * dur)) / SR
    w = sum(a * np.sin(2 * np.pi * freq * (i + 1) * t) for i, a in enumerate(harm))
    return vol * w * np.exp(-decay * t) * np.minimum(1, t * 400)

def soft_tick(freq=660, vol=0.11):
    """Yumuşak, ahşap/marimba benzeri tık: yavaş atak, hızlı sönüm, tiz harmonik yok."""
    t = np.arange(int(SR * 0.22)) / SR
    w = np.sin(2 * np.pi * freq * t) + 0.12 * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-60 * t)
    return vol * w * np.exp(-22 * t) * np.minimum(1, t * 150)

def whoosh(dur=0.45, vol=0.16, seed=1):
    """Geçiş sesi: yükselip alçalan, yumuşak filtreli gürültü süpürmesi."""
    n = int(SR * dur); rng = np.random.default_rng(seed); x = rng.standard_normal(n)
    t = np.arange(n) / n; out = np.zeros(n); y = 0.0
    a = 0.02 + 0.25 * np.sin(np.pi * t) ** 2   # süzgeç açıklığı (ortada en parlak)
    for i in range(n): y += a[i] * (x[i] - y); out[i] = y
    env = np.sin(np.pi * t) ** 1.5
    return vol * out / (np.abs(out).max() or 1) * env

def build_audio(S, scenes, path, vo=None):
    """Efektler + (varsa) sunucu sesleri. Ses izinin zarfını müziği kısmak için döndürür."""
    vo = vo or {}
    total = sum(d for _, d, _ in scenes)
    buf = np.zeros(int(SR * (total + 0.5))); voice = np.zeros_like(buf)
    def say(key, at):
        x = vo.get(key)
        if x is not None:
            i = int(at * SR); voice[i:i + len(x)] += x[:len(voice) - i]
    def add(x, at):
        i = int(at * SR); buf[i:i + len(x)] += x[:len(buf) - i]
    t0 = 0.0
    for kind, dur, kw in scenes:
        if kind == "intro":
            for k, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
                add(tone(f, 0.6, 0.22), t0 + 0.15 + k * 0.12)
            say("intro", t0 + 0.9)
        elif kind == "hook":
            add(tone(55, 1.6, 0.6, decay=2.2, harm=(1.0, 0.6, 0.3)), t0 + 0.0)             # sinematik bas vuruşu
            add(tone(110, 1.2, 0.35, decay=2.5, harm=(1.0, 0.5, 0.25)), t0 + 0.2)          # derin vuruş
            for k, f in enumerate([392, 466.16, 587.33]): add(tone(f, 0.5, 0.18), t0 + 0.25 + k * 0.14)
            say("intro", t0 + 0.35)
            if S.get("_v3"):   # soru kaybolurken sert geçiş sesi
                add(whoosh(0.45, 0.2, seed=99), t0 + HOOK_FLASH - 0.15); add(tone(55, 1.0, 0.45, decay=3.0, harm=(1.0, 0.6, 0.3)), t0 + HOOK_FLASH)
        elif kind == "section":
            if S.get("_v3"): add(whoosh(0.6, 0.2, seed=3), t0)
            i2 = (len(vo["intro2"]) / SR + 0.3) if kw.get("first") and vo.get("intro2") is not None else 0
            if i2: say("intro2", t0 + 0.3)
            say(f"sec_{kw['lvl']}", t0 + 0.4 + i2)
            n = np.random.default_rng(1).standard_normal(int(SR * 0.5))
            env = np.sin(np.linspace(0, np.pi, len(n))) ** 2
            add(0.05 * n * env, t0)
            add(tone(880, 0.4, 0.15), t0 + 0.25)
        elif kind == "question":
            R, TA = kw.get("R", 0.0), kw.get("TA") or T_ASK
            if S.get("_v3"): add(whoosh(0.4, 0.13, seed=kw["qi"]), t0)
            say(f"q{kw['qi']}", t0 + 0.3)
            v2 = S.get("_v2")
            imp = v2 and S["questions"][kw["qi"]]["lvl"] == "impossible"
            for s in range(int(TA)):
                if imp:  # kalp atışı (tık yerine); son 3 saniyede iki kat hızlı ve daha güçlü
                    last3 = TA - s <= 3
                    for off in ((0.0, 0.5) if last3 else (0.0,)):
                        add(tone(62, 0.25, 0.85 if last3 else 0.55, decay=14, harm=(1.0, 0.45, 0.2)), t0 + R + s + off + 0.02)
                        add(tone(55, 0.25, 0.65 if last3 else 0.40, decay=14, harm=(1.0, 0.45, 0.2)), t0 + R + s + off + 0.20)
                    continue
                hi = TA - s <= 3
                if v2:  # yumuşak tık; son 3 saniyede biraz daha tiz ve belirgin
                    add(soft_tick(784 if hi else 660, 0.14 if hi else 0.10), t0 + R + s + 0.02)
                else:
                    add(tone(1500 if hi else 1000, 0.07, 0.16 if hi else 0.1, decay=60, harm=(1.0,)), t0 + R + s + 0.02)
            if v2:  # parlak "ding" (zil)
                add(tone(1318.5, 1.4, 0.32, decay=3.2, harm=(1.0, 0.5, 0.18, 0.08)), t0 + R + TA)
                add(tone(1975.5, 1.0, 0.16, decay=4.0, harm=(1.0, 0.3)), t0 + R + TA + 0.04)
            else:
                add(tone(659.25, 0.5, 0.2), t0 + R + TA)
                add(tone(987.77, 0.8, 0.2), t0 + R + TA + 0.12)
            say(f"a{kw['qi']}", t0 + R + TA + (0.35 if S.get("_v2") else 0.6))
        elif kind == "fact":
            say(f"f{kw['qi']}", t0 + 0.5)
            for k, f in enumerate([1046.5, 1318.5, 1568.0]):
                add(tone(f, 0.5, 0.13), t0 + 0.2 + k * 0.08)
        elif kind == "score":
            for k, f in enumerate([392, 523.25, 659.25]):
                add(tone(f, 0.5, 0.18), t0 + 0.4 + k * 0.25)
        elif kind == "outro":
            add(tone(783.99, 0.7, 0.2), t0 + 0.8); add(tone(1046.5, 1.0, 0.2), t0 + 0.95)
            say("outro", t0 + 1.2)
        t0 += dur
    if vo:
        pk = np.abs(voice).max() or 1.0
        voice *= 0.85 / pk  # sunucu sesi efektlerin üstünde, net
        buf = buf * 0.7 + voice
    buf = np.clip(buf, -1, 1)
    env = None
    if vo:  # müziği konuşma sırasında kıs (yumuşak geçişli)
        k = int(0.3 * SR)
        act = (np.abs(voice) > 0.02).astype(float)
        act = np.convolve(act, np.ones(k) / k, mode="same")
        env = np.clip(act * 3, 0, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())
    return env

# ---------- ana ----------
def main():
    src, out = sys.argv[1], sys.argv[2]
    S = json.load(open(src, encoding="utf-8"))
    if "--frames" in sys.argv:
        return render_frames(S, out)
    render_video(S, out)

def set_chapters(S, scenes):
    """YouTube bölümleri (chapters) için sahne başlangıç zamanları."""
    t = 0.0; ch = []
    for k, d, kw in scenes:
        if k in ("intro", "hook"): ch.append([0.0, "intro", None, None, None])
        elif k == "section": ch.append([t, "section", kw["lvl"], kw["a"], kw["b"]])
        elif k == "score": ch.append([t, "score", None, None, None])
        t += d
    S["_chapters"] = ch


def render_frames(S, out):
    scenes = timeline(S); set_chapters(S, scenes)
    work = os.path.splitext(out)[0] + "_parts"; os.makedirs(work, exist_ok=True)
    init(S.get("bg_motif"))
    picks = [("intro", 3.0, {}), ("section", 1.2, scenes[1][2]),
             ("question", 4.0, {"qi": 3}), ("question", 12.0, {"qi": 3}),
             ("question", 12.0, {"qi": 9}), ("score", 5.0, {}), ("outro", 4.0, {})]
    for i, (k, t, kw) in enumerate(picks):
        draw(k, t, S, kw).convert("RGB").save(os.path.join(work, f"f{i}_{k}.png"))
    return work

def render_video(S, out, workers=None, vo=None):
    import shutil
    scenes = timeline(S); set_chapters(S, scenes)
    work = os.path.splitext(out)[0] + "_parts"; os.makedirs(work, exist_ok=True)
    jobs = [(i, k, d, kw, S, work, scenes[i - 1] if i else None) for i, (k, d, kw) in enumerate(scenes)]
    with Pool(workers or min(len(jobs), os.cpu_count() or 2)) as pool:
        parts = pool.map(render_scene, jobs)
    with open(os.path.join(work, "list.txt"), "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    vid = os.path.join(work, "video.mp4"); wav = os.path.join(work, "audio.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                    os.path.join(work, "list.txt"), "-c", "copy", vid], check=True)
    env = build_audio(S, scenes, wav, vo)
    tmp = out + ".tmp.mp4"
    total = sum(d for _, d, _ in scenes)
    style = S.get("music")
    if style:
        import music2
        mus = os.path.join(work, "music.wav")
        x = music2.render(style, total + 0.5, seed=S.get("music_seed"))
        if env is not None:
            e = np.interp(np.arange(len(x)) / music2.SR, np.arange(len(env)) / SR, env)
            x = x * (1 - 0.65 * e)
        if S.get("_v2"):  # seviye ilerledikçe müzik yükselir; İMKANSIZ'da geri çekilir (kalp atışı öne çıksın)
            g = np.ones(len(x)); tt = 0.0; cur = 0.85
            for k_, d_, kw_ in scenes:
                if k_ == "section": cur = MUSIC_LV.get(kw_["lvl"], 1.0)
                if k_ in ("score", "outro"): cur = 0.9
                a_, b_ = int(tt * music2.SR), int((tt + d_) * music2.SR); g[a_:b_] = cur; tt += d_
            k_ = int(0.8 * music2.SR); g = np.convolve(g, np.ones(k_) / k_, mode="same")
            x = x * g
        st = np.stack([x, np.roll(x, int(0.012 * music2.SR))], axis=1)
        with wave.open(mus, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(music2.SR)
            w.writeframes((st * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-i", mus, "-filter_complex",
                        "[2:a]volume=0.22[m];[1:a]aformat=channel_layouts=stereo[s];[s][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=" + ("-14" if S.get("_v2") else "-16") + ":TP=-1.5:LRA=11[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", tmp], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", tmp], check=True)
    os.replace(tmp, out)
    shutil.rmtree(work, ignore_errors=True)
    return sum(d for _, d, _ in scenes)

if __name__ == "__main__":
    main()
