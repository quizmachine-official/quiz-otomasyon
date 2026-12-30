"""Dikey Reel / Shorts üretici (1080x1920, 30 fps). Bir soru setinden 4 soru alır.
Kullanım: python3 reel.py set.json out.mp4 "i1,i2,i3,i4" [--frames]
Son soru cevapsız kalır: izleyici cevabı yoruma yazar.
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import quiz_long as Q
from quiz_long import font, ease, pop, wrap, with_alpha, F_BOLD, F_REG, ORANGE, WHITE, GREEN, GREEN_D, RED, SOFT, LETTERS

W, H, FPS = 1080, 1920, 30
LEVEL_COLORS = {"easy": (46, 204, 113), "medium": (255, 140, 26), "hard": (231, 76, 60), "expert": (155, 89, 182)}
MODE = {"level": None, "ladder": False}  # seviye Shorts'u üretilirken {"level": "easy"} vb.
T_HOOK, T_ASK, T_REV, T_END = 2.2, 3.0, 2.6, 3.8   # Shorts düşünme süresi 3 sn (28 Ara)
IG_MAX_SEC = 85  # 30 Ara: 44 sn üstü Reels "video_url" yöntemiyle gider (90 sn test edildi); merdivende spiker soruları okur (hızlı mod yok)  # Instagram API Reel yüklemesi (Aralık 2026 testi): 45 sn geçiyor, 48 sn reddediliyor; kapak sonu ve yuvarlama için pay
TXT = {
    "tr": {"hook_big": "{n} SORU", "hook_sub": "Hepsini bilebilir misin?", "q": "SORU", "end1": "Cevabını yorumlara yaz!",
           "end2": "Tam test YouTube'da", "bubble": "Sonuncusu çok zor!",
           "lv_big": "{lv} SEVİYE", "lv_sub": "{n} soru · kaçını bilirsin?", "lv_end1": "{total} sorunun tamamı kanalda!",
           "lv_end2": "Skorunu yorumlara yaz!", "open1": "CEVABI TAM VİDEODA!", "open2": "Tam test Quiz Makinesi kanalında",
           "lad_big": "KOLAYDAN UZMANA", "lad_sub": "{n} basamak · {n}'te kaç yapacaksın?", "lad_end1": "{n}'te kaç yaptın?",
           "lad_end2": "Yorumlara yaz! Tam test YouTube'da",
           "ig_end1": "{n}'TE KAÇ YAPTIN?", "ig_end2": "Skorunu yorumlara yaz · Her gün yeni test için takip et"},
    "en": {"hook_big": "{n} QUESTIONS", "hook_sub": "Can you get them all?", "q": "QUESTION", "end1": "Drop your answer below!",
           "end2": "Full quiz on YouTube", "bubble": "The last one is tough!",
           "lv_big": "{lv} LEVEL", "lv_sub": "{n} questions · how many can you get?", "lv_end1": "All {total} questions on the channel!",
           "lv_end2": "Drop your score below!", "open1": "ANSWER ON YOUTUBE!", "open2": "Full quiz on the Quiz Machine channel",
           "lad_big": "EASY TO EXPERT", "lad_sub": "{n} steps · how many will you get?", "lad_end1": "How many out of {n}?",
           "lad_end2": "Tell us below! Full quiz on YouTube",
           "ig_end1": "HOW MANY OUT OF {n}?", "ig_end2": "Drop your score below · Follow for a new quiz every day"},
}

def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(np.hypot(xx - 540, yy - 300) / 1700, 0, 1)[..., None]
    arr = np.array((62, 42, 30), np.float32) * (1 - k) + np.array((8, 6, 10), np.float32) * k
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(gl)
    g.polygon([(330, 0), (750, 0), (1000, 1920), (80, 1920)], fill=(255, 200, 150, 20))
    g.ellipse((600, 1500, 1500, 2300), fill=(255, 107, 26, 30))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(50)))
    return img

BG = None
def init(v3=False):
    global BG
    Q.init(None, v3); BG = make_bg()

def ct(d, cx, y, t, f, fill):
    d.text((cx - d.textlength(t, font=f) / 2, y), t, font=f, fill=fill)

def header(img, d, S):
    Q.paste_mascot(img, 84, 120, 190)
    Q.brand(d, 180, 165, 44, S)

def frame_hook(t, S, T, n):
    img = BG.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    header(img, d, S)
    k = pop(t / 0.5)
    Q.paste_mascot(img, 380, W / 2, 720, scale=max(0.01, k))
    a = ease((t - 0.3) / 0.4)
    lvl = MODE["level"]
    hb = (T["lv_big"].format(lv=S["levels"][lvl]) if lvl else T["hook_big"].format(n=n)); fb = font(F_BOLD, 150)
    while d.textlength(hb, font=fb) > W - 120 and fb.size > 60: fb = font(F_BOLD, fb.size - 4)
    ct(d, W / 2, 980 + (150 - fb.size) * 0.5 + (1 - a) * 30, hb, fb, with_alpha(WHITE, 255 * a))
    # alt satır: günün konusu; altında kısa not
    a2 = ease((t - 0.6) / 0.4)
    ft = font(F_BOLD, 66)
    while d.textlength(S["title"], font=ft) > W - 100 and ft.size > 34: ft = font(F_BOLD, ft.size - 2)
    ct(d, W / 2, 1165, S["title"], ft, with_alpha(LEVEL_COLORS[lvl] if lvl else ORANGE, 255 * a2))
    sub = T["lv_sub"].format(n=n) if lvl else T["hook_sub"]
    fs = font(F_REG, 46)
    while d.textlength(sub, font=fs) > W - 100 and fs.size > 28: fs = font(F_REG, fs.size - 2)
    ct(d, W / 2, 1265, sub, fs, with_alpha(SOFT, 255 * a2))
    img.alpha_composite(ov)
    return img

def frame_q(t, S, T, q, idx, n, reveal, final, R=0.0):
    t_anim = t; t = t - R  # R: seslendirmede soru okunurken sayaç bekler
    has_img = bool(q.get("_img"))
    hide = 1.0 if (t < T_ASK or final) else max(0.0, 1 - ease((t - T_ASK) / 0.5))  # cevap gelene kadar fotoğraf gizli
    if q.get("emoji"): hide = 0.0  # emoji sorusunda görsel ipucunun kendisi: hep açık
    if q.get("img_acik") is True: hide = 0.0  # görsel cevabı ele vermiyor (soruyla ilgili): baştan net gösterilir
    img = (Q.blur_bg(q["_img"], (W, H), 0.3) if has_img else BG).copy()
    if has_img and hide > 0: img = Image.blend(img, BG.copy().convert(img.mode), 0.7 * hide)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    header(img, d, S)
    # soru etiketi
    lvl = MODE["level"]
    lab = (f'{S["levels"][lvl]} · ' if lvl else "") + f'{T["q"]} {idx + 1}/{n}'
    f = font(F_BOLD, 38); tw = d.textlength(lab, font=f)
    d.rounded_rectangle((W / 2 - tw / 2 - 30, 300, W / 2 + tw / 2 + 30, 362), radius=31, fill=LEVEL_COLORS[lvl] if lvl else ORANGE)
    ct(d, W / 2, 308, lab, f, WHITE)
    # soru
    if has_img:  # fotoğraf üstte, sayaç fotoğrafın sağ alt köşesinde, soru altında
        z = 0 if (t < T_ASK or final) else 14 * ease((t - T_ASK) / 0.4)
        Q.photo_panel(img, (int(90 - z), int(400 - z), int(990 + z), int(900 + z)), q["_img"], None, ease(t_anim / 0.45), 0, hide)
        fq = font(F_BOLD, 62); lines = wrap(d, q["q"], fq, 900)
        while len(lines) > 3 and fq.size > 44: fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, 900)
        k = ease(t_anim / 0.35); y = 960
        for ln in lines:
            ct(d, W / 2, y + (1 - k) * 25, ln, fq, with_alpha(WHITE, 255 * k)); y += int(fq.size * 1.25)
        cy = 890; tcx = 900
    else:
        fq = font(F_BOLD, 70)
        lines = wrap(d, q["q"], fq, 900)
        k = ease(t_anim / 0.35)
        y = 420
        for ln in lines:
            ct(d, W / 2, y + (1 - k) * 25, ln, fq, with_alpha(WHITE, 255 * k)); y += 88
        cy = max(y + 110, 760); tcx = W / 2
    asking = t < T_ASK or final
    if t < T_ASK:
        remain = min(T_ASK, T_ASK - t); r = 74
        d.ellipse((tcx - r, cy - r, tcx + r, cy + r), fill=(0, 0, 0, 200) if has_img else (0, 0, 0, 70))
        d.arc((tcx - r, cy - r, tcx + r, cy + r), 0, 360, fill=(255, 255, 255, 50), width=13)
        d.arc((tcx - r, cy - r, tcx + r, cy + r), -90, -90 + 360 * remain / T_ASK, fill=RED if remain <= 2 else ORANGE, width=13)
        ct(d, tcx, cy - 46, str(max(1, math.ceil(remain))), font(F_BOLD, 70), WHITE)
    elif final:
        ct(d, tcx, cy - 46, "?", font(F_BOLD, 110), with_alpha(ORANGE, 255))
    else:
        s = pop((t - T_ASK) / 0.35); rr = 74 * max(0.01, s)
        d.ellipse((tcx - rr, cy - rr, tcx + rr, cy + rr), fill=GREEN)
        if s > 0.5:
            d.line([(tcx - 32, cy + 2), (tcx - 8, cy + 28), (tcx + 36, cy - 24)], fill=WHITE, width=14, joint="curve")
    # şıklar (alt alta)
    top, bh, gap = (y + 30, 116, 20) if has_img else (cy + 130, 128, 26); x0, x1 = 90, 990
    fo = font(F_BOLD, 50)
    for i, opt in enumerate(q["opts"]):
        ap = ease((t_anim - 0.3 - i * 0.09) / 0.3)
        if ap <= 0: continue
        yy = top + i * (bh + gap); xo = (1 - ap) * 60
        card, txt, lf, edge = (20, 14, 12, int(230 * ap)), with_alpha(WHITE, 255 * ap), ORANGE, with_alpha(ORANGE, 255 * ap)
        if not asking:
            if i == q["a"]: card, txt, lf, edge = GREEN + (255,), WHITE, GREEN_D, GREEN
            else: card, txt, lf, edge = (20, 14, 12, 200), (150, 140, 135), (90, 80, 75), (90, 80, 75)
        d.rounded_rectangle((x0 + xo, yy, x1 + xo, yy + bh), radius=34, fill=card, outline=edge, width=4)
        lx = x0 + xo + 70; ly = yy + bh / 2
        d.ellipse((lx - 42, ly - 42, lx + 42, ly + 42), fill=lf)
        ct(d, lx, ly - 30, LETTERS[i], font(F_BOLD, 44), WHITE)
        f2 = fo
        while d.textlength(opt, font=f2) > x1 - x0 - 170 and f2.size > 32: f2 = font(F_BOLD, f2.size - 2)
        d.text((x0 + xo + 140, ly - f2.size * 0.62), opt, font=f2, fill=txt)
    # son soru: yorum çağrısı
    if final and t >= T_ASK:
        a = ease((t - T_ASK) / 0.35)
        yb = top + 4 * (bh + gap) + 10
        d.rounded_rectangle((90, yb, 990, yb + 170), radius=40, fill=with_alpha(ORANGE, 255 * a))
        if MODE["level"]:
            ct(d, W / 2, yb + 22, T["open1"], font(F_BOLD, 58), with_alpha(WHITE, 255 * a))
            ct(d, W / 2, yb + 98, T["open2"], font(F_REG, 40), with_alpha(WHITE, 255 * a))
        else:
            ct(d, W / 2, yb + 22, T["end1"], font(F_BOLD, 58), with_alpha(WHITE, 255 * a))
            ct(d, W / 2, yb + 98, T["end2"] + ": " + " ".join(S["brand"]), font(F_REG, 40), with_alpha(WHITE, 255 * a))
    img.alpha_composite(ov)
    return img

def frame_end(t, S, T):
    img = BG.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    header(img, d, S)
    Q.paste_mascot(img, 360, W / 2, 700, scale=max(0.01, pop(t / 0.5)))
    a = ease((t - 0.2) / 0.4)
    l1 = T["lv_end1"].format(total=len(S["questions"])); f1 = font(F_BOLD, 76)
    lines = wrap(d, l1, f1, 940); y = 960
    for ln in lines: ct(d, W / 2, y, ln, f1, with_alpha(WHITE, 255 * a)); y += 96
    d.rounded_rectangle((140, y + 40, 940, y + 170), radius=40, fill=with_alpha(ORANGE, 255 * ease((t - 0.5) / 0.4)))
    ct(d, W / 2, y + 74, T["lv_end2"], font(F_BOLD, 52), with_alpha(WHITE, 255 * ease((t - 0.5) / 0.4)))
    img.alpha_composite(ov)
    return img

def scenes(S, picks, vod=None):
    v = vod or {}
    n = len(picks); out = [("hook", max(T_HOOK, v.get("h", 0) + 0.8), {})]
    lvl = MODE["level"]
    for j, qi in enumerate(picks):
        ig = S.get("_ig")   # Instagram sürümü (28 Ara): kendi içinde tamamlanır; son soru da cevaplanır, YouTube'a yönlendirme yok
        final = (j == n - 1) and not ig and (not (lvl or MODE.get("ladder")) or MODE.get("open_last") or MODE.get("ladder"))   # seviye Shorts'unda son soru açık uçlu: cevap uzun videoda
        R = v[f"q{j}"] + 0.5 if f"q{j}" in v else 0.0
        tail = max(T_END if final else T_REV, v.get(f"a{j}", 0) + 0.8)
        out.append(("q", R + T_ASK + tail, {"qi": qi, "idx": j, "final": final, "R": R}))
    if lvl or MODE.get("ladder") or S.get("_ig"): out.append(("end", max(3.5, v.get("end", 0) + 0.8), {}))
    return out

def static_window(kind, dur, kw):
    if kind == "q":
        R = kw.get("R", 0.0)
        return ([(1.0, R)] if R > 1.2 else []) + [(R + T_ASK + 0.6, dur)]
    return [(1.6, dur)]

def draw(kind, t, S, T, kw, n):
    if S.get("_v3"):   # uzun yatay videoyla aynı v3 görünüm
        import reel_v3 as V
        if kind == "hook": return V.frame_hook(t, S, T, n, MODE["level"])
        if kind == "end": return V.frame_end(t, S, T, len(S["questions"]), MODE["level"])
        return V.frame_q(t, S, T, S["questions"][kw["qi"]], kw["idx"], n, kw["final"], kw.get("R", 0.0),
                         MODE["level"] or ((S["questions"][kw["qi"]].get("_lad") or S["questions"][kw["qi"]].get("lvl")) if MODE.get("ladder") else None), T_ASK)
    if kind == "hook": return frame_hook(t, S, T, n)
    if kind == "end": return frame_end(t, S, T)
    R = kw.get("R", 0.0)
    return frame_q(t, S, T, S["questions"][kw["qi"]], kw["idx"], n, t - R >= T_ASK, kw["final"], R)

def audio(sc, path, vo=None, v3=False):
    vo = vo or {}
    SR = Q.SR; total = sum(d for _, d, _ in sc)
    buf = np.zeros(int(SR * (total + 0.3))); voice = np.zeros_like(buf)
    def add(x, at):
        i = int(at * SR); buf[i:i + len(x)] += x[:len(buf) - i]
    def say(key, at):
        x = vo.get(key)
        if x is not None:
            i = int(at * SR); voice[i:i + len(x)] += x[:len(voice) - i]
    t0 = 0
    for kind, dur, kw in sc:
        if kind == "hook":
            for k, f in enumerate([523.25, 659.25, 783.99]): add(Q.tone(f, 0.5, 0.2), t0 + 0.1 + k * 0.1)
            say("h", t0 + 0.4)
        elif kind == "end":
            for k, f in enumerate([783.99, 659.25, 783.99, 1046.5]): add(Q.tone(f, 0.4, 0.18), t0 + 0.1 + k * 0.12)
            say("end", t0 + 0.4)
        else:
            R = kw.get("R", 0.0); j = kw["idx"]
            if v3: add(Q.whoosh(0.4, 0.13, seed=j), t0)
            say(f"q{j}", t0 + 0.2)
            for s in range(int(T_ASK)):
                hi = T_ASK - s <= 2
                if v3: add(Q.soft_tick(784 if hi else 660, 0.14 if hi else 0.10), t0 + R + s + 0.02)
                else: add(Q.tone(1500 if hi else 1000, 0.07, 0.16 if hi else 0.1, decay=60, harm=(1.0,)), t0 + R + s + 0.02)
            if v3 and not kw["final"]:
                add(Q.tone(1318.5, 1.4, 0.32, decay=3.2, harm=(1.0, 0.5, 0.18, 0.08)), t0 + R + T_ASK)
                add(Q.tone(1975.5, 1.0, 0.16, decay=4.0, harm=(1.0, 0.3)), t0 + R + T_ASK + 0.04)
            elif kw["final"]:
                add(Q.tone(392, 0.6, 0.2), t0 + R + T_ASK); add(Q.tone(523.25, 0.9, 0.2), t0 + R + T_ASK + 0.15)
            else:
                add(Q.tone(659.25, 0.5, 0.2), t0 + R + T_ASK); add(Q.tone(987.77, 0.8, 0.2), t0 + R + T_ASK + 0.12)
            say(f"a{j}", t0 + R + T_ASK + 0.5)
        t0 += dur
    env = None
    if vo:
        pk = np.abs(voice).max() or 1.0
        voice *= 0.85 / pk
        buf = buf * 0.7 + voice
        k = int(0.3 * SR)
        act = np.convolve((np.abs(voice) > 0.02).astype(float), np.ones(k) / k, mode="same")
        env = np.clip(act * 3, 0, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(buf, -1, 1) * 32767).astype(np.int16).tobytes())
    return env

def main():
    src, out, picks = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")]
    S = json.load(open(src, encoding="utf-8"))
    render_reel(S, picks, out, frames="--frames" in sys.argv)

def img_score(q):
    """Görselin Shorts/Reels'teki etkisi (kullanıcı 28 Ara: en etkili görselli sorular seçilsin): gerçek fotoğraf şart;
    net kullanılabilen (cevabı ele vermeyen) > onaylı > yüksek çözünürlük; küçük fotoğraf ve maskot geride."""
    p = q.get("_img")
    if not p or q.get("_ph") or not os.path.exists(p): return -1.0
    try:
        from PIL import Image
        w, h = Image.open(p).size
    except Exception: return -1.0
    net = q.get("img_acik") is True or bool(q.get("_konu"))
    onay = bool(q.get("img_onay") or q.get("konu_onay"))
    return (2 if net else 0) + (3 if onay else 0) + (1.5 if not q.get("_konu") else 0) + min(2.0, w * h / 2.0e6) - (3 if min(w, h) < 700 else 0)


def cover_score(q):
    """Kapak için: NET kullanılabilen fotoğraf açık ara önde (bulanık kapak kötü görünür), sonra genel görsel puanı."""
    return img_score(q) + (5 if (q.get("img_acik") is True or q.get("_konu")) and img_score(q) >= 0 else 0)


def best_picks(S, level, n=3, avoid=()):
    """Seviyenin en etkili görselli n sorusu (en iyisi başta: Shorts/Reels kapağı ilk sorudan); eşitlikte soru sırası."""
    idx = [i for i, q in enumerate(S["questions"]) if q.get("lvl") == level]
    free = [i for i in idx if i not in avoid]
    pick = sorted(free, key=lambda i: (-img_score(S["questions"][i]), i))[:n]
    if len(pick) < n: pick += [i for i in idx if i not in pick][:n - len(pick)]
    return pick


def render_ladder(S, picks, out, frames=False, voice=None, fast=False):
    """Merdiven Reels'i (28 Ara): her seviyeden 1 soru, kolaydan uzmana; son basamak açık uçlu (cevabı uzun videoda)."""
    global T_ASK
    MODE["ladder"] = True; S["_ladder"] = True; S["_ig"] = True   # merdiven yalnız Instagram'da
    old = T_ASK
    if FAST_LADDER or fast: S["_fast"] = True; T_ASK = 3.5   # hızlı mod (denendi, kapalı): spiker soruyu okumaz
    try:
        return render_reel(S, picks, out, frames=frames, voice=voice)
    finally:
        MODE["ladder"] = False; T_ASK = old
        for k in ("_ladder", "_ig", "_fast"): S.pop(k, None)


def render_level_ig(S, level, out, n=3, avoid=(), voice=None):
    """Seviye Reels'inin Instagram sürümü: aynı sorular, hepsi cevaplı, sonda skor/takip çağrısı (YouTube'a yönlendirme yok)."""
    S["_ig"] = True
    try:
        return render_level_short(S, level, out, n=n, avoid=avoid, voice=voice)
    finally:
        S.pop("_ig", None)


FAST_LADDER = False
LADDER_LEVELS = ("easy", "hard")   # 28 Ara kullanıcı: merdiven 3 soru, normal mod -> kolay, zor, İMKANSIZ (46 sn sınırı)


def ladder_picks(S, avoid=(), imp=None, seed=None):
    """seed verilirse (28 Ara kullanıcı) basamaklar rastgele: 5 seviyeden (kolay…İMKANSIZ) artan sırada 3'ü, ör. kolay-orta-zor,
    kolay-zor-İMKANSIZ, zor-uzman-İMKANSIZ; boş sorusu olmayan kombinasyon seçilmez."""
    if seed is not None:
        import itertools, random
        order = ["easy", "medium", "hard", "expert", "impossible"]
        def free(lv):
            if lv == "impossible": return [imp] if imp is not None and imp not in avoid else []
            return [i for i, q in enumerate(S["questions"]) if q.get("lvl") == lv and i not in avoid and i != imp]
        combos = [c for c in itertools.combinations(order, 3) if all(free(l) for l in c)]
        if combos:
            c = random.Random(seed).choice(combos)
            return [free(l)[0] if l == "impossible" else sorted(free(l), key=lambda i: (-img_score(S["questions"][i]), i))[0] for l in c]
    return _ladder_fixed(S, avoid, imp)


def _ladder_fixed(S, avoid=(), imp=None):
    """Her seviyeden en etkili görselli 1 soru (seviye Shorts'larında kullanılanlar hariç), kolaydan uzmana sırayla;
    imp verilirse 5. basamak İMKANSIZ soru (28 Ara, kullanıcı: Instagram kitlesi ayrı, kancayla çelişmez)."""
    out = []
    alt = {"easy": ("easy", "medium"), "hard": ("hard", "expert", "medium")}
    for lv in LADDER_LEVELS:
        for lv2 in alt.get(lv, (lv,)):   # o seviyede boş soru kalmadıysa yakın seviyeden
            c = [i for i, q in enumerate(S["questions"]) if q.get("lvl") == lv2 and i not in avoid and i != imp and i not in out]
            if c: out.append(sorted(c, key=lambda i: (-img_score(S["questions"][i]), i))[0]); break
    if imp is not None: out.append(imp)
    else:
        c = [i for i, q in enumerate(S["questions"]) if q.get("lvl") == "expert" and i not in avoid and i not in out]
        if c: out.append(sorted(c, key=lambda i: (-img_score(S["questions"][i]), i))[0])
    return out


def render_level_short(S, level, out, n=3, avoid=(), frames=False, voice=None):
    """Uzun videonun bir zorluk bölümünden dikey Shorts: '<SEVİYE> TUR', n soru, son soru açık uçlu (cevabı uzun videoda)."""
    pick = best_picks(S, level, n, avoid)
    MODE["level"] = level; MODE["open_last"] = True
    try:
        return render_reel(S, pick, out, frames=frames, voice=voice)
    finally:
        MODE["level"] = None; MODE["open_last"] = False

def render_reel(S, picks, out, frames=False, voice=None):
    """voice: (S, picks, level) -> (vo, vod) veren fonksiyon; hata ya da None olursa seslendirmesiz üretilir."""
    T = TXT[S.get("lang", "tr")]
    orig_picks = list(picks); S["_n_pick"] = len(picks)
    vo = vod = None
    if voice and not frames:
        if not MODE["level"] and not MODE.get("ladder") and len(picks) > 2:
            picks = [picks[0], picks[-1]]  # Instagram Reel yüklemesi ~50 sn üstünü reddediyor: sesli Reel'de 2 soru
        try:
            vo, vod = voice(S, picks, MODE["level"])
            while MODE.get("ladder") and len(picks) > 3 and sum(d for _, d, _ in scenes(S, picks, vod)) > IG_MAX_SEC:
                drop = next((p_ for lv_ in ("medium", "hard", "easy") for p_ in picks if S["questions"][p_].get("_lad") == lv_), None)
                picks = [p_ for p_ in picks if p_ != drop] if drop is not None else picks[:-1]
                S["_lad_lv"] = [S["questions"][p_].get("_lad") or S["questions"][p_]["lvl"] for p_ in picks]; S["_n_pick"] = len(picks); vo, vod = voice(S, picks, MODE["level"])
                print(f"[reel] merdiven uzun, {len(picks)} basamağa indirildi")
            if not MODE["level"] and not MODE.get("ladder") and sum(d for _, d, _ in scenes(S, picks, vod)) > IG_MAX_SEC:
                print("[reel] sesli Reel çok uzun, seslendirmesiz 4 soruyla üretiliyor"); vo = vod = None; picks = orig_picks
        except Exception as e:
            print(f"[reel] seslendirme yok: {e!s:.150}"); vo = vod = None; picks = orig_picks
    init(S.get("_v3")); sc = scenes(S, picks, vod); n = len(picks); S["_final_picks"] = list(picks)
    if frames:
        last = sc[-1]
        fr = [draw("hook", 1.5, S, T, {}, n), draw("q", 3.0, S, T, sc[1][2], n), draw("q", 6.5, S, T, sc[1][2], n),
              draw(last[0], 2.5 if last[0] == "end" else 7.5, S, T, last[2], n)]
        sheet = Image.new("RGB", (4 * 540 + 50, 960 + 20), (90, 90, 90))
        for i, im in enumerate(fr): sheet.paste(im.convert("RGB").resize((540, 960)), (10 + i * 550, 10))
        sheet.save(os.path.splitext(out)[0] + "_frames.png"); return
    tmp = out + ".v.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    XF = 0.4; prev_sc = None   # 28 Ara kullanıcı: sahneler arası yumuşak geçiş
    for kind, dur, kw in sc:
        pf = None
        if prev_sc is not None:
            try: pf = np.asarray(draw(prev_sc[0], max(0.0, prev_sc[1] - 1.0 / FPS), S, T, prev_sc[2], n).convert("RGB"), np.float32)
            except Exception as e: print("[geçiş]", e)
        prev_sc = (kind, dur, kw)
        wins = [] if (S.get("_v3") and kind in ("hook", "end")) else static_window(kind, dur, kw)
        if S.get("_v3") and kind == "q" and not (S["questions"][kw["qi"]].get("_img") and not S["questions"][kw["qi"]].get("_ph")):
            wins = [w for w in wins if w[0] > kw.get("R", 0.0)]   # maskot süzülürken önbellek yok
        cache = {}
        for f in range(int(round(dur * FPS))):
            t = f / FPS
            if pf is not None and t < XF:
                a_ = t / XF; a_ = a_ * a_ * (3 - 2 * a_)
                cur = np.asarray(draw(kind, t, S, T, kw, n).convert("RGB"), np.float32)
                p.stdin.write((cur * a_ + pf * (1 - a_)).astype(np.uint8).tobytes()); continue
            w = next((i for i, (a, b) in enumerate(wins) if a <= t < b), None)
            if w is not None and w in cache:
                p.stdin.write(cache[w]); continue
            fr = draw(kind, t, S, T, kw, n).convert("RGB").tobytes()
            if w is not None: cache[w] = fr
            p.stdin.write(fr)
    p.stdin.close(); p.wait()
    wav = out + ".wav"; env = audio(sc, wav, vo, v3=bool(S.get("_v3")))
    import music2
    total = sum(d for _, d, _ in sc); mus = out + ".m.wav"
    ms = S.get("music_seed")
    if ms is not None: ms = ms + 1 + 10 * (["easy", "medium", "hard", "expert"].index(MODE["level"]) + 1 if MODE["level"] else 0)
    x = music2.render(S.get("reel_music", S.get("music", "neseli")), total + 0.5, seed=ms)
    if env is not None:
        e = np.interp(np.arange(len(x)) / music2.SR, np.arange(len(env)) / Q.SR, env)
        x = x * (1 - 0.65 * e)
    st = np.stack([x, np.roll(x, int(0.012 * music2.SR))], axis=1)
    with wave.open(mus, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(music2.SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-i", mus, "-filter_complex",
                    "[2:a]volume=0.25[m];[1:a]aformat=channel_layouts=stereo[s];[s][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=" + ("-14" if S.get("_v3") else "-16") + ":TP=-1.5:LRA=11[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", out + ".tmp.mp4"], check=True)
    os.replace(out + ".tmp.mp4", out); os.remove(tmp); os.remove(wav); os.remove(mus)
    try:  # Instagram kapağı: ilk sorunun soru + 4 şık ekrandayken (cevap açılmadan) karesi; build_day okur
        c = sc[0][1] + (sc[1][2].get("R", 0.0) if len(sc) > 1 else 0) + 1.2
        with open(out + ".kapak_ms", "w") as f: f.write(str(int(c * 1000)))
    except Exception: pass
    return sum(d for _, d, _ in sc)

if __name__ == "__main__":
    main()
