"""Harf Çarkı — yatay uzun video (1920x1080, 30 fps). 15 tur, kolaydan uzmana.
Her seviyede hem soru zorlaşır hem açılan harf sayısı azalır. Çark solda, soru ve harf kutuları sağda.

Set: {"baslik": "...", "turlar": [{"seviye": "kolay|orta|zor|uzman", "harf", "soru", "cevap", "bilgi"}, ...]}
Kullanım: python quiz/render/harf_carki_long.py set.json out.mp4 [--lang tr] [--kare 3,40] [--isci 4]
Sahneler ayrı dosyalara (paralel) üretilir, concat ile birleştirilir; ses tek parça eklenir.
"""
import json, math, os, random, subprocess, sys, wave
from multiprocessing import Pool

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harf_carki as HC
from harf_carki import (ease, ease_back, up, comp, add_glow, scaled, to_np, font, wrap, gradient_text, pill, glass_panel,
                        tile_faces, letter_card, level_badge, make_disc, make_frame_static, make_shadow, bulb_sprites, make_pointer,
                        make_rays, spin_physics, tone, click, whoosh, chord, flip, voice, LEVELS, REVEAL, ALFABE, PALETTE,
                        F_BOLD, F_REG, F_ANTON, WHITE, SOFT, ORANGE, NAVY, D, RIM, G, SR)

W, H, FPS = 1920, 1080, 30
WS = 0.80                      # çark grubunun ölçeği
WCX, WCY = 500, 590            # çark merkezi
RX, RW = 990, 880              # sağ sütun
TXT = {"tr": {"intro1": "15 TUR · KOLAYDAN UZMANA", "intro_v": "Harf Çarkı'na hoş geldin! Çark dönüyor, bir harf geliyor; cevabı o harfle başlayan soruyu bil. Sorular gittikçe zorlaşacak, açılan harfler de azalacak. Hazırsan başlıyoruz!",
              "tur": "TUR {i}/{n}", "chip": "{h} ile başlıyor", "letter": "{h} harfi!", "ans": "Cevap", "last": "SON 3 SANİYE",
              "lv_v": {"orta": "Orta seviyeye geçiyoruz. Artık harflerin yarısı açılacak!", "zor": "Zor seviye! Harflerin sadece üçte biri açılacak.",
                       "uzman": "Ve uzman seviye! Sadece ilk harf ve tek bir ipucu. Bakalım kaçını bileceksin."},
              "lv_sub": {"kolay": "Harflerin çoğu açılır", "orta": "Harflerin yarısı açılır", "zor": "Harflerin üçte biri açılır", "uzman": "Sadece ilk harf + 1 ipucu"},
              "outro": "Kaç tanesini bildin?", "outro2": "Puanını yorumlara yaz!", "outro_v": "Kaç tanesini bildin? Puanını yorumlara yaz, bir sonraki harf çarkında görüşmek üzere!"},
       "en": {"intro1": "15 ROUNDS · EASY TO EXPERT", "intro_v": "Welcome to the Letter Wheel! The wheel spins, a letter lands, and the answer starts with that letter. Questions get harder and fewer letters are revealed. Let's go!",
              "tur": "ROUND {i}/{n}", "chip": "Starts with {h}", "letter": "Letter {h}!", "ans": "The answer is", "last": "LAST 3 SECONDS",
              "lv_v": {"orta": "Medium level. Now only half of the letters are revealed!", "zor": "Hard level! Only a third of the letters.",
                       "uzman": "Expert level! Just the first letter and one clue."},
              "lv_sub": {"kolay": "Most letters revealed", "orta": "Half the letters revealed", "zor": "A third of the letters revealed", "uzman": "First letter + one clue only"},
              "outro": "How many did you get?", "outro2": "Drop your score in the comments!", "outro_v": "How many did you get? Drop your score in the comments, see you at the next Letter Wheel!"}}


def make_bg_h(seed=4):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.array((52, 15, 11), np.float32) * (1 - yy / H)[..., None] + np.array((22, 6, 5), np.float32) * (yy / H)[..., None]
    rr = np.hypot(xx - WCX, yy - WCY)
    img += np.clip(1 - rr / 820, 0, 1)[..., None] ** 2 * np.array((130, 55, 30), np.float32)
    img += np.clip(1 - rr / 480, 0, 1)[..., None] ** 2 * np.array((25, 70, 135), np.float32)
    img += np.clip(1 - np.hypot(xx - 1420, yy - 520) / 900, 0, 1)[..., None] ** 2 * np.array((70, 30, 18), np.float32)
    rng = np.random.default_rng(seed); bok = np.zeros((H // 2, W // 2, 3), np.float32)
    for _ in range(60):
        x, y, r = rng.uniform(0, W / 2), rng.uniform(0, H / 2), rng.uniform(5, 28)
        col = [(90, 170, 255), (255, 150, 90), (160, 220, 255)][rng.integers(3)]; a = rng.uniform(0.07, 0.25)
        cv2.circle(bok, (int(x), int(y)), int(r), tuple(float(c) * a for c in col), -1, cv2.LINE_AA)
    img += cv2.resize(cv2.GaussianBlur(bok, (0, 0), 5), (W, H))
    v = np.clip(1 - np.hypot((xx - 960) / 1500, (yy - 540) / 900), 0, 1); img *= (0.55 + 0.45 * v)[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def text_left(text, f, col, maxw):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1))); rows = wrap(tmp, text, f, maxw)
    h = int(len(rows) * f.size * 1.22) + 16; im = Image.new("RGBA", (maxw + 20, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 6
    for ln in rows:
        d.text((maxw / 2 + 12, y + f.size * 0.6 + 3), ln, font=f, fill=(0, 0, 0, 120), anchor="mm")
        d.text((maxw / 2 + 10, y + f.size * 0.6), ln, font=f, fill=col, anchor="mm"); y += int(f.size * 1.22)
    return im


def text_center(text, f, col, maxw=1500):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1))); rows = wrap(tmp, text, f, maxw)
    h = int(len(rows) * f.size * 1.22) + 16; im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 6
    for ln in rows:
        d.text((W / 2 + 2, y + f.size * 0.6 + 3), ln, font=f, fill=(0, 0, 0, 120), anchor="mm")
        d.text((W / 2, y + f.size * 0.6), ln, font=f, fill=col, anchor="mm"); y += int(f.size * 1.22)
    return to_np(im)


# ---------- ortak statikler (her işçide bir kez) ----------
_S = {}
def statics(lang):
    if _S.get("lang") == lang: return _S
    _S.clear(); _S["lang"] = lang
    _S["bg"] = make_bg_h(); _S["rays"] = make_rays(); _S["disc"] = make_disc(ALFABE[lang]); _S["fstat"] = make_frame_static()
    _S["fal"] = _S["fstat"][..., 3:4].astype(np.float32) / 255; _S["shadow"] = scaled(make_shadow(), WS)
    _S["bulbs"] = bulb_sprites(); _S["ptr"] = make_pointer()
    _S["title"] = to_np(gradient_text(TXT_T(lang), font(F_ANTON, 78), (255, 238, 170), (255, 140, 20), stroke=3, glow=(255, 110, 10)))
    _S["mascot"] = to_np(Image.open(HC.A("mascot.png")).convert("RGBA").resize((150, 150), Image.LANCZOS))
    NB = 30; rb = D / 2 + RIM / 2
    _S["bpos"] = [(int(G / 2 + rb * math.cos(math.radians(i * 360 / NB - 90)) - 45), int(G / 2 + rb * math.sin(math.radians(i * 360 / NB - 90)) - 45)) for i in range(NB)]
    return _S


def TXT_T(lang): return HC.TXT[lang]["title"]


def wheel_img(S, a, da, t, mode):
    """mode: 'spin' (ampuller kovalar), 'land' (hepsi yanıp söner), 'idle'."""
    disc = S["disc"]; c = (D / 2, D / 2); kb = int(min(7, max(1, da / 3)))
    if kb == 1: dr = cv2.warpAffine(disc, cv2.getRotationMatrix2D(c, a, 1.0), (D, D), flags=cv2.INTER_LINEAR)
    else:
        acc = np.zeros((D, D, 4), np.float32)
        for j in range(kb): acc += cv2.warpAffine(disc, cv2.getRotationMatrix2D(c, a - da * j / kb, 1.0), (D, D), flags=cv2.INTER_LINEAR)
        dr = (acc / kb).astype(np.uint8)
    o = (G - D) // 2; grp = np.zeros((G, G, 4), np.uint8); grp[o:o + D, o:o + D] = dr
    fst, fal = S["fstat"], S["fal"]
    grp[..., :3] = (grp[..., :3] * (1 - fal) + fst[..., :3] * fal).astype(np.uint8); grp[..., 3] = np.maximum(grp[..., 3], fst[..., 3])
    b_off, b_on = S["bulbs"]
    for i, (xi, yi) in enumerate(S["bpos"]):
        on = ((i + int(t * 10)) % 3 == 0) if mode == "spin" else (int(t * 6) % 2 == 0) if mode == "land" else ((i + int(t * 3)) % 2 == 0)
        spr = b_on if on else b_off; sub = grp[yi:yi + 90, xi:xi + 90]; al = spr[..., 3:4].astype(np.float32) / 255
        sub[..., :3] = (sub[..., :3] * (1 - al) + spr[..., :3] * al).astype(np.uint8); sub[..., 3] = np.maximum(sub[..., 3], spr[..., 3])
    return scaled(grp, WS)


def draw_wheel(f, S, a, da, t, mode, wob=0.0, boost=0.0):
    rr = cv2.warpAffine(S["rays"], cv2.getRotationMatrix2D((210, 210), t * 9, 1.0), (420, 420)); RS = 1500
    add_glow(f, np.clip(cv2.resize(rr, (RS, RS)) * (1.0 + boost), 0, 255).astype(np.uint8), WCX - RS / 2, WCY - RS / 2)
    sh = S["shadow"]; comp(f, sh, WCX - sh.shape[1] / 2, WCY - sh.shape[0] / 2 + 16, 0.8)
    g = wheel_img(S, a, da, t, mode); comp(f, g, WCX - g.shape[1] / 2, WCY - g.shape[0] / 2)
    P = S["ptr"]
    if abs(wob) > 0.5: P = cv2.warpAffine(P, cv2.getRotationMatrix2D((85, 12), -wob, 1.0), (P.shape[1], P.shape[0]), flags=cv2.INTER_LINEAR)
    P = scaled(P, 0.8); comp(f, P, WCX - P.shape[1] / 2, WCY - (D / 2 + RIM) * WS - P.shape[0] * 0.58)


# ---------- sahneler ----------
def scene_intro(t, k, S, lang):
    f = S["bg"].copy(); T = TXT[lang]
    draw_wheel(f, S, t * 25, 25 / FPS, t, "idle")
    big = k["big"]; kt = ease_back(min(1, t / 0.6)); L = scaled(big, max(0.05, kt)); comp(f, L, 1420 - L.shape[1] / 2, 330 - L.shape[0] / 2)
    comp(f, k["sub"], 1420 - k["sub"].shape[1] / 2, 460, ease((t - 0.6) / 0.5))
    for j, lv in enumerate(("kolay", "orta", "zor", "uzman")):
        b = k["badges"][lv]; comp(f, b, 1420 - b.shape[1] / 2, 590 + j * 96, ease((t - 1.0 - j * 0.25) / 0.4))
    return f


def scene_level(t, k, S, lang):
    f = S["bg"].copy(); draw_wheel(f, S, k["a"], 0, t, "idle")
    ov = np.zeros_like(f); ov[:] = (20, 8, 4); al = 0.55 * min(1, t / 0.3) * (1 if t < k["dur"] - 0.3 else (k["dur"] - t) / 0.3)
    f[:] = cv2.addWeighted(f, 1 - al, ov, al, 0)
    kt = ease_back(min(1, t / 0.5)); L = scaled(k["big"], max(0.05, kt)); comp(f, L, W / 2 - L.shape[1] / 2, 380 - L.shape[0] / 2)
    comp(f, k["badge"], W / 2 - k["badge"].shape[1] / 2, 500, ease((t - 0.3) / 0.4)); comp(f, k["sub"], 0, 610, ease((t - 0.5) / 0.4))
    return f


def scene_outro(t, k, S, lang):
    f = S["bg"].copy(); draw_wheel(f, S, k["a"] + t * 20, 20 / FPS, t, "idle")
    kt = ease_back(min(1, t / 0.5)); L = scaled(k["big"], max(0.05, kt)); comp(f, L, 1420 - L.shape[1] / 2, 400 - L.shape[0] / 2)
    comp(f, S["mascot"], 1420 - 260, 560, ease((t - 0.5) / 0.4)); comp(f, k["pill"], 1420 - 80, 600, ease((t - 0.5) / 0.4))
    return f


def scene_round(t, k, S, lang):
    f = S["bg"].copy(); sim = k["sim"]; t0s = k["t_spin0"]; t_land = k["t_land"]
    def ang(tt):
        if tt < t0s: return k["C"] - 8 * math.sin(ease(tt / t0s) * math.pi) if t0s > 0 else k["C"]
        i = min(len(sim["th"]) - 1, int((tt - t0s) * sim["hz"])); return sim["th"][i] + k["C"]
    a = ang(t); da = abs(ang(t + 1 / FPS) - a)
    bend = sim["defl"][min(len(sim["defl"]) - 1, int((t - t0s) * sim["hz"]))] if t0s <= t < t_land else 0.0
    rel = sum(math.exp(-(t - p) * 18) * math.cos((t - p) * 40) for p in k["pegs"] if 0 <= t - p < 0.35)
    boost = 0.8 * max(0.0, 1 - abs(t - t_land - 0.3) / 1.0)
    draw_wheel(f, S, a, da, t, "spin" if t < t_land else "land" if t < t_land + 2 else "idle", 30 * bend + 10 * rel, boost)
    TL = S["title"]; comp(f, TL, 40, 6)
    # sağ üst: tur + seviye
    comp(f, k["tur"], RX, 40); comp(f, k["badge"], RX + RW - k["badge"].shape[1], 34)
    # iniş: kart
    if t >= t_land:
        s1 = 0.2 + 0.8 * ease_back((t - t_land) / 0.45); mv = ease((t - k["t_q"]) / 0.6); s = s1 * (1 - 0.6 * mv)
        C = scaled(k["card"], s * 0.85); xc = WCX + (RX + RW - 40 - WCX) * mv; yc = WCY + (k["QY"] + 10 - WCY) * mv
        if t >= k["t_q"]:
            kq = ease((t - k["t_q"] - 0.2) / 0.45); comp(f, k["QP"], RX - 30, k["QY"] - 30 + int((1 - kq) * 40), kq)
            comp(f, k["chip"], RX + 30, k["QY"] - 8 + int((1 - kq) * 40), kq)
        comp(f, C, xc - C.shape[1] / 2, yc - C.shape[0] / 2)
    by = k["by"]; size = k["size"]
    if t >= k["t_tiles"]:
        kb = ease((t - k["t_tiles"]) / 0.4)
        for i in k["idxs"]:
            x0, y0 = k["pos"][i]; fc = k["faces"][i]; tr = k["rev_t"].get(i); state = "closed"; sy = 1.0
            if t >= k["t_ans"]:
                dd = t - k["t_ans"] - 0.06 * k["idxs"].index(i)
                if dd < 0: state = "open"
                else: state = "open" if dd < 0.15 else "done"; sy = abs(math.cos(min(1, dd / 0.3) * math.pi)) if dd < 0.3 else 1.0
            elif tr is not None and t >= tr:
                dd = t - tr; state = "open" if dd >= 0.13 else "closed"; sy = abs(math.cos(min(1, dd / 0.26) * math.pi)) if dd < 0.26 else 1.0
            L = fc[state]; yoff = 0
            if sy < 0.999:
                nh = max(1, int(L.shape[0] * sy)); yoff = (L.shape[0] - nh) / 2; L = cv2.resize(L, (L.shape[1], nh), interpolation=cv2.INTER_LINEAR)
            comp(f, L, x0 - 12, by + y0 - 12 + yoff + (1 - kb) * 30, kb)
        if k["t_r0"] <= t < k["t_ans"]:
            frac = 1 - (t - k["t_r0"]) / (k["t_ans"] - k["t_r0"]); x1 = int(RX + 20 + (RW - 40) * frac); yb = int(by + k["board_h"] + 26)
            cv2.rectangle(f, (RX + 20, yb), (RX + RW - 20, yb + 10), (70, 45, 30), -1, cv2.LINE_AA)
            cv2.rectangle(f, (RX + 20, yb), (x1, yb + 10), (26, 107, 255) if frac > 0.3 else (60, 60, 240), -1, cv2.LINE_AA)
            cv2.circle(f, (x1, yb + 5), 10, (190, 235, 255), -1, cv2.LINE_AA)
    ybot = int(by + k["board_h"] + 64)
    if k["t_think"] <= t < k["t_ans"]:
        u = (t - k["t_think"]) / (k["t_ans"] - k["t_think"]); left = max(1, 3 - int(u * 3)); kc = ease((t - k["t_think"]) / 0.3)
        R_ = 62; c0 = (RX + RW // 2 + 110, ybot + 70)
        cv2.circle(f, c0, R_ + 9, (60, 30, 14), -1, cv2.LINE_AA); cv2.circle(f, c0, R_, (80, 50, 30), 9, cv2.LINE_AA)
        cv2.ellipse(f, c0, (R_, R_), -90, 0, 360 * (1 - u), (26, 107, 255), 9, cv2.LINE_AA)
        dk = (u * 3) % 1; Ld = scaled(k["digits"][left], max(0.1, 0.8 * (ease_back(dk / 0.25) if dk < 0.25 else 1.0) * kc))
        comp(f, Ld, c0[0] - Ld.shape[1] / 2, c0[1] - Ld.shape[0] / 2 + 3)
        comp(f, k["lastL"], c0[0] - 110 - k["lastL"].shape[1] - 30, c0[1] - k["lastL"].shape[0] / 2, kc)
        glow = 0.5 + 0.5 * math.sin((t - k["t_think"]) * 9)
        for i in k["idxs"]:
            if i in k["rev_t"]: continue
            x0, y0 = k["pos"][i]
            cv2.rectangle(f, (int(x0 - 5), int(by + y0 - 5)), (int(x0 + size + 5), int(by + y0 + size + 5)), (int(26 + 60 * glow), int(107 + 80 * glow), 255), 4, cv2.LINE_AA)
    if t >= k["t_ans"] and k["fact"] is not None: comp(f, k["fact"], RX - 10, ybot + 10, ease((t - k["t_ans"] - 0.5) / 0.4))
    return f


SCENES = {"intro": scene_intro, "level": scene_level, "round": scene_round, "outro": scene_outro}


def render_scene(job):
    idx, kind, dur, k, lang, work = job
    S = statics(lang); k = materialize(k, lang)
    out = os.path.join(work, f"s{idx:03d}.mp4"); tmp = out + ".part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-f", "mp4", tmp], stdin=subprocess.PIPE)
    fn = SCENES[kind]
    for i in range(int(round(dur * FPS))): p.stdin.write(fn(i / FPS, k, S, lang).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode: raise RuntimeError(f"ffmpeg sahne {idx}")
    os.replace(tmp, out); return out


def materialize(k, lang):
    """İşçide ağır katmanları üret (ana süreçten sadece veri gelir)."""
    T = TXT[lang]; kind = k["kind"]
    if kind == "intro":
        k["big"] = to_np(gradient_text(HC.TXT[lang]["title"], font(F_ANTON, 150), (255, 238, 170), (255, 140, 20), stroke=4, glow=(255, 110, 10)))
        k["sub"] = to_np(pill(T["intro1"], font(F_BOLD, 40), (255, 255, 255), NAVY)); k["badges"] = {lv: level_badge(lv, lang, 1.0) for lv in LEVELS}
    elif kind == "level":
        tr_, en_, col, _ = LEVELS[k["lv"]]; name = (tr_ + " SEVİYE") if lang == "tr" else (en_ + " LEVEL")
        k["big"] = to_np(gradient_text(name, font(F_ANTON, 150), tuple(min(255, c + 90) for c in col), col, stroke=4, glow=col))
        k["badge"] = level_badge(k["lv"], lang, 1.2); k["sub"] = text_center(T["lv_sub"][k["lv"]], font(F_BOLD, 48), WHITE)
    elif kind == "outro":
        k["big"] = to_np(gradient_text(T["outro"], font(F_ANTON, 110), (255, 238, 170), (255, 140, 20), stroke=3, glow=(255, 110, 10)))
        k["pill"] = to_np(pill(T["outro2"], font(F_BOLD, 44), ORANGE, WHITE))
    else:
        tur = k["tur_d"]; h = up(tur["harf"], lang); ans = up(tur["cevap"], lang)
        k["card"] = letter_card(h, 260); k["badge"] = level_badge(tur["seviye"], lang, 0.95)
        k["tur"] = to_np(pill(T["tur"].format(i=k["i"], n=k["n"]), font(F_BOLD, 36), (255, 255, 255), NAVY))
        qtxt = text_left(tur["soru"], font(F_BOLD, 48), WHITE, RW - 90)
        qp = glass_panel(RW, qtxt.height + 70); qp.alpha_composite(qtxt, (30 + 35, 30 + 46)); k["QP"] = to_np(qp)
        k["chip"] = to_np(pill(T["chip"].format(h=h), font(F_BOLD, 32), ORANGE, WHITE))
        k["by"] = k["QY"] + k["QP"].shape[0] - 30
        words = ans.split(" "); maxw = max(len(w) for w in words); size = int(min(112, (RW - 40 - 10 * (maxw - 1)) / maxw)); gap = 10
        pos = {}; row_y = 0; j = 0
        for w_ in words:
            x0 = RX + (RW - (len(w_) * (size + gap) - gap)) / 2
            for q in range(len(w_)): pos[j] = (x0 + q * (size + gap), row_y); j += 1
            j += 1; row_y += size + 22
        k["pos"], k["size"], k["board_h"] = pos, size, row_y - 22
        k["faces"] = {i: tile_faces(ans[i], size) for i in k["idxs"]}
        k["digits"] = {d_: to_np(gradient_text(str(d_), font(F_BOLD, 110), (255, 245, 210), (255, 170, 40), glow=(255, 120, 20))) for d_ in (1, 2, 3)}
        k["lastL"] = to_np(pill(T["last"], font(F_BOLD, 30), (255, 255, 255), NAVY))
        k["fact"] = to_np(text_left(tur.get("bilgi", ""), font(F_REG, 38), SOFT, RW - 40)) if tur.get("bilgi") else None
    return k


def plan(S_set, lang, rng):
    """Sahne listesi + ses olayları (ana süreçte; seslendirme burada üretilir)."""
    T = TXT[lang]; turlar = S_set["turlar"]; n = len(turlar); letters = ALFABE[lang]; step = 360 / len(letters)
    scenes, events, t = [], [], 0.0
    v = voice(T["intro_v"], lang); d = max(6.0, len(v) / SR + 1.2)
    scenes.append(("intro", d, {"kind": "intro"})); events.append(("v", t + 0.6, v)); t += d
    prev_lv = "kolay"; last_a = 0.0
    for i, tur in enumerate(turlar, 1):
        lv = tur.get("seviye", "orta")
        if lv != prev_lv:
            v = voice(T["lv_v"][lv], lang); d = max(3.2, len(v) / SR + 1.0)
            scenes.append(("level", d, {"kind": "level", "lv": lv, "a": last_a, "dur": d})); events += [("whoosh", t, None), ("v", t + 0.4, v)]; t += d
            prev_lv = lv
        h = up(tur["harf"], lang); target = letters.index(h)
        full = i in (1, n)   # ilk ve son turda tam dramatik dönüş
        sim = spin_physics(step, rng, tmin=6.0 if full else 3.0, tmax=9.5 if full else 4.6, visc_=0.55 if full else 0.95)
        C = round((target * step - sim["th"][-1]) / step) * step
        t0s = 0.9 if full else 0.4; t_land = t0s + sim["T"]
        v_l = voice(T["letter"].format(h=h), lang); v_q = voice(tur["soru"], lang)
        v_a = voice(f'{T["ans"]}: {tur["cevap"]}. {tur.get("bilgi", "")}'.strip(), lang)
        t_q = t_land + max(1.4, len(v_l) / SR + 0.4); t_tiles = t_q + max(2.2, len(v_q) / SR + 0.3)
        ans = up(tur["cevap"], lang); idxs = [q for q, c in enumerate(ans) if c != " "]
        order = [q for q in idxs if q != 0]; rng.shuffle(order); nf, stepr = REVEAL[lv]
        reveal = order[:max(0, min(len(order) - 1, nf(len(idxs))))]
        t_r0 = t_tiles + 1.0; t_think = t_r0 + len(reveal) * stepr; t_ans = t_think + 3.2
        d = t_ans + max(3.0, len(v_a) / SR + 1.0)
        rev_t = {0: t_tiles + 0.25}; rev_t.update({q: t_r0 + j * stepr for j, q in enumerate(reveal)})
        pegs = [t0s + x for x in sim["pegs"]]
        k = {"kind": "round", "i": i, "n": n, "tur_d": tur, "sim": sim, "C": C, "t_spin0": t0s, "t_land": t_land, "pegs": pegs,
             "t_q": t_q, "t_tiles": t_tiles, "t_r0": t_r0, "t_think": t_think, "t_ans": t_ans, "rev_t": rev_t, "idxs": idxs, "QY": 250}
        scenes.append(("round", d, k))
        if full: events.append(("whoosh", t + t0s - 0.2, None))
        for j, p in enumerate(pegs):
            gap_ = (p - pegs[j - 1]) if j else 0.05; events.append(("click", t + p, min(1.8, 0.8 + gap_ * 2.5)))
        events += [("land", t + t_land, None), ("v", t + t_land + 0.3, v_l), ("v", t + t_q + 0.4, v_q)]
        events += [("flip", t + x, None) for x in rev_t.values()]
        events += [("count", t + t_think, t_ans - t_think), ("win", t + t_ans, None), ("v", t + t_ans + 0.5, v_a)]
        last_a = sim["th"][-1] + C; t += d
    v = voice(T["outro_v"], lang); d = max(5.0, len(v) / SR + 1.2)
    scenes.append(("outro", d, {"kind": "outro", "a": last_a})); events.append(("v", t + 0.4, v)); t += d
    return scenes, events, t


def mix_audio(events, total, rng):
    N = int(total * SR) + SR; mix = np.zeros(N, np.float32); duck = np.ones(N, np.float32)
    def put(x, at, g=1.0):
        i = int(at * SR)
        if 0 <= i < N: mix[i:i + len(x)] += x[:N - i] * g
    for kind, at, x in events:
        if kind == "v": put(x, at); i = int(at * SR); duck[i:i + len(x)] = 0.45
        elif kind == "click": put(click(), at, x)
        elif kind == "whoosh": put(whoosh(1.0), at, 0.8)
        elif kind == "land": put(chord([523.25, 659.25, 783.99]), at); put(tone(1046, 0.6, 0.12, 4), at + 0.08); put(tone(140, 0.25, 0.3, 10), at)
        elif kind == "flip": put(flip(), at)
        elif kind == "win": put(chord([523.25, 659.25, 783.99, 1046.5], 1.6, 0.14), at)
        elif kind == "count":
            for q in range(3): put(tone(880 if q < 2 else 1320, 0.12, 0.22, 25), at + q * x / 3)
            nr = int(x * SR); tt = np.arange(nr) / SR
            put((np.random.default_rng(5).standard_normal(nr) * (0.5 + 0.5 * np.sin(2 * np.pi * 22 * tt)) ** 4 * np.linspace(0.02, 0.16, nr)).astype(np.float32), at)
    try:
        import music2
        mus = music2.render("yarisma", total + 2, seed=rng.randint(0, 999))[:N].astype(np.float32)
        if mus.ndim > 1: mus = mus.mean(1)
        mus = mus / max(1e-6, np.abs(mus).max()) * 0.11; m = min(len(mus), N)
        mix[:m] += mus[:m] * np.convolve(duck, np.ones(4410) / 4410, "same")[:m]
    except Exception as e:
        print("[müzik]", e)
    mix = mix[:int(total * SR)]; fade = int(1.0 * SR); mix[-fade:] *= np.linspace(1, 0, fade)
    return np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)


def render(S_set, out, lang="tr", workers=4, seed=None):
    rng = random.Random(seed if seed is not None else 11)
    scenes, events, total = plan(S_set, lang, rng)
    work = out + "_parts"; os.makedirs(work, exist_ok=True)
    jobs = [(i, kind, d, k, lang, work) for i, (kind, d, k) in enumerate(scenes)]
    with Pool(workers) as pool: parts = pool.map(render_scene, jobs, chunksize=1)
    lst = os.path.join(work, "list.txt"); open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    vid = out + ".v.mp4"; subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
    real = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vid], capture_output=True, text=True).stdout or total)
    mix = mix_audio(events, real, rng); wav = out + ".wav"
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(vid); os.remove(wav)
    chapters, t = [], 0.0   # YouTube bölümleri: seviyelere göre
    for kind, d, k in scenes:
        if kind == "round" and (not chapters or chapters[-1][1] != k["tur_d"]["seviye"]): chapters.append((t, k["tur_d"]["seviye"]))
        t += d
    return real, chapters


if __name__ == "__main__":
    S_set = json.load(open(sys.argv[1], encoding="utf-8")); lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "tr"
    if "--kare" in sys.argv:
        rng = random.Random(11); scenes, events, total = plan(S_set, lang, rng); S = statics(lang)
        starts, t = [], 0.0
        for kind, d, k in scenes: starts.append(t); t += d
        for s_ in sys.argv[sys.argv.index("--kare") + 1].split(","):
            tt = float(s_); i = max(j for j, st in enumerate(starts) if st <= tt); kind, d, k = scenes[i]
            cv2.imwrite(f"{sys.argv[2]}_{s_}.jpg", SCENES[kind](tt - starts[i], materialize(dict(k), lang), S, lang), [cv2.IMWRITE_JPEG_QUALITY, 90])
        print("toplam", round(total, 1), "sn")
    else:
        wk = int(sys.argv[sys.argv.index("--isci") + 1]) if "--isci" in sys.argv else 4
        print(render(S_set, sys.argv[2], lang, wk))
