"""Dikey Shorts/Reels için v3 şablon (28 Ara; uzun yatay videoyla aynı görünüm): lacivert sahne, seviye renkleri, Archivo Black
başlıklar, tam ekran fotoğraf (cevabı ele veriyorsa cevaba kadar bulanık), konu fotoğrafı yoksa parlayan maskot."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import quiz_long as Q
from quiz_long import font, ease, pop, wrap, with_alpha, F_BOLD, F_REG, ORANGE, WHITE, GREEN, GREEN_D, RED, SOFT, LETTERS

W, H = 1080, 1920
SAFE_CX = (30 + (W - 130)) / 2   # 30 Ara: sağdaki platform düğmeleri hariç güvenli alanın ortası
NAVY = Q.NAVY; YEL = (255, 214, 0)
LV = Q.LV_COL

_BG = {}
def bg(lvl):
    k = lvl or "_"
    if k not in _BG:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        kk = np.clip(np.hypot(xx - 540, yy - 380) / 1500, 0, 1)
        arr = np.array((30, 38, 64), np.float32) * (1 - kk[..., None]) + np.array(NAVY, np.float32) * kk[..., None]
        if lvl:
            c = np.array(LV.get(lvl, ORANGE[:3]), np.float32)
            arr += c[None, None, :] * (1 - kk[..., None]) * (0.42 if lvl == "impossible" else 0.32)
        _BG[k] = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    return _BG[k]

_CV = {}
def cover(path, blur):
    k = (path, blur)
    if k not in _CV:
        im = Image.open(path).convert("RGB"); r = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
        x, y = (im.width - W) // 2, max(0, int((im.height - H) * 0.35))
        im = im.crop((x, y, x + W, y + H))
        if blur: im = im.resize((W // 9, H // 9), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
        im = im.convert("RGBA")
        yy = np.arange(H, dtype=np.float32) / H
        g = np.clip((yy - 0.30) / 0.32, 0, 1) ** 0.9 * 0.95 + np.clip(1 - yy / 0.16, 0, 1) * 0.6
        if blur: g = np.clip(g + 0.3, 0, 1)
        ov = Image.new("RGBA", (W, H), NAVY + (255,)); ov.putalpha(Image.fromarray((np.repeat(g[:, None], W, 1) * 255).astype(np.uint8), "L"))
        im.alpha_composite(ov); _CV[k] = im
    return _CV[k]

def ct(d, cx, y, t, f, fill, **kw):
    d.text((cx, y), t, font=f, fill=fill, anchor="ma", **kw)

def header(img, d, S):
    Q.paste_mascot(img, 80, 110, 150); Q.brand(d, 168, 128, 44, S)

def particles(d, t, col, n=22):
    rng = np.random.default_rng(5)
    for x, y, r, v in zip(rng.uniform(0, W, n), rng.uniform(0, H, n), rng.uniform(4, 10, n), rng.uniform(20, 50, n)):
        yy = (y - v * t) % (H + 40) - 20; a = 40 + 60 * (0.5 + 0.5 * math.sin(t * 1.3 + x))
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=with_alpha(col, a))

def lad_title(S, T):
    lv = S.get("_lad_lv") or ["easy", "expert"]; first, last = lv[0], lv[-1]
    if S.get("lang", "tr") == "tr":
        return ({"easy": "KOLAYDAN", "medium": "ORTADAN", "hard": "ZORDAN", "expert": "UZMANDAN"}.get(first, "KOLAYDAN") + " "
                + {"impossible": "İMKANSIZA", "expert": "UZMANA", "hard": "ZORA", "medium": "ORTAYA"}.get(last, "UZMANA"))
    return ({"easy": "EASY", "medium": "MEDIUM", "hard": "HARD", "expert": "EXPERT"}.get(first, "EASY") + " TO "
            + {"impossible": "IMPOSSIBLE", "expert": "EXPERT", "hard": "HARD", "medium": "MEDIUM"}.get(last, "EXPERT"))

def frame_hook(t, S, T, n, lvl):
    img = bg(lvl).copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    particles(d, t, LV.get(lvl, ORANGE) if lvl else ORANGE)
    header(img, d, S)
    k = pop(t / 0.5); Q.paste_mascot(img, 340, W / 2, 640, scale=max(0.01, k))
    a = ease((t - 0.25) / 0.4)
    lad = S.get("_ladder")
    hb = lad_title(S, T) if lad else (S["levels"][lvl] if lvl else T["hook_big"].format(n=n)); fb = font(Q.F_DISP, 190)
    while d.textlength(hb, font=fb) > W - 100 and fb.size > 70: fb = font(Q.F_DISP, fb.size - 8)
    ct(d, W / 2, 900 + (1 - a) * 30, hb, fb, with_alpha(WHITE, 255 * a))
    a2 = ease((t - 0.55) / 0.4)
    ft = font(F_BOLD, 62)
    while d.textlength(S["title"], font=ft) > W - 100 and ft.size > 34: ft = font(F_BOLD, ft.size - 2)
    ct(d, W / 2, 1150, S["title"], ft, with_alpha(LV.get(lvl, ORANGE) if lvl else ORANGE, 255 * a2))
    sub = T["lad_sub"].format(n=n) if lad else (T["lv_sub"].format(n=n) if lvl else T["hook_sub"])
    ct(d, W / 2, 1245, sub, font(F_BOLD, 48), with_alpha(YEL, 255 * a2))
    img.alpha_composite(ov); return img

def frame_end(t, S, T, total, lvl):
    img = bg(lvl).copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    particles(d, t, ORANGE); header(img, d, S)
    k = pop(t / 0.5); Q.paste_mascot(img, 300, W / 2, 700, scale=max(0.01, k))
    a = ease((t - 0.3) / 0.4)
    if S.get("_ig"): e1, e2 = T["ig_end1"].format(n=S.get("_n_pick", 4)), T["ig_end2"]
    elif S.get("_ladder"): e1, e2 = T["lad_end1"].format(n=len(S.get("_lad_lv") or [0] * 4)), T["lad_end2"]
    else: e1, e2 = T["lv_end1"].format(total=total), T["lv_end2"]
    f = font(Q.F_DISP, 84); ls = wrap(d, e1.upper(), f, 960); y = 940
    for ln in ls: ct(d, W / 2, y + (1 - a) * 25, ln, f, with_alpha(WHITE, 255 * a)); y += 104
    fe = font(F_BOLD, 54); a2_ = ease((t - 0.6) / 0.4)
    for ln in wrap(d, e2, fe, 960): ct(d, W / 2, y + 30, ln, fe, with_alpha(YEL, 255 * a2_)); y += 66
    y -= 66
    b = pop((t - 0.9) / 0.4)
    if b > 0:
        bb = b * (1 + 0.06 * math.exp(-((t % 1.2)) * 5)) if t > 1.4 else b
        tx = ("Takip et" if S.get("_ig") else "Abone ol") if S.get("lang", "tr") == "tr" else ("Follow" if S.get("_ig") else "Subscribe"); fs = font(F_BOLD, 56); tw = d.textlength(tx, font=fs)
        w2, h2 = (tw + 120) * bb, 104 * bb; cy = y + 190
        d.rounded_rectangle((W / 2 - w2 / 2, cy - h2 / 2, W / 2 + w2 / 2, cy + h2 / 2), radius=int(52 * bb), fill=RED)
        if b > 0.8: d.text((W / 2, cy), tx, font=fs, fill=WHITE, anchor="mm")
    img.alpha_composite(ov); return img

def frame_q(t, S, T, q, idx, n, final, R, lvl, TA):
    t_anim = t; tm = t - R; asking = tm < TA or final
    hide = 1.0 if (tm < TA or final) else max(0.0, 1 - ease((tm - TA) / 0.5))
    if q.get("emoji") or q.get("img_acik") is True: hide = 0.0
    has = bool(q.get("_img")) and not q.get("_ph")
    if has:
        sharp = cover(q["_img"], False)
        img = sharp.copy() if hide <= 0 else (cover(q["_img"], True).copy() if hide >= 1 else Image.blend(sharp, cover(q["_img"], True), hide))
    else:
        img = bg(lvl).copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    header(img, d, S)
    # seviye etiketi + sayı + ilerleme
    if lvl:
        f = font(Q.F_DISP, 40); tx = S["levels"][lvl]; tw = d.textlength(tx, font=f)
        d.rounded_rectangle((60, 232, 60 + tw + 64, 300), radius=34, fill=with_alpha(LV.get(lvl, ORANGE), 255)); d.text((92 + tw / 2, 266), tx, font=f, fill=WHITE, anchor="mm")
    d.text((W - 70, 266), f"{idx + 1} / {n}", font=font(Q.F_DISP, 48), fill=with_alpha(WHITE, 240), anchor="rm")
    seg = (W - 120) / n
    for j in range(n):
        cj = LV.get(S["_lad_lv"][j], ORANGE) if S.get("_ladder") and S.get("_lad_lv") and j < len(S["_lad_lv"]) else (LV.get(lvl, ORANGE) if lvl else ORANGE)
        d.rectangle((60 + j * seg + 3, 322, 60 + (j + 1) * seg - 3, 330), fill=with_alpha(cj, 255 if j <= idx else 50))
    k = ease(t_anim / 0.35); dx = (1 - k) * 80
    if not has:
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(gl).ellipse((SAFE_CX - 280, 270, SAFE_CX + 280, 810), fill=with_alpha(LV.get(lvl, ORANGE) if lvl else ORANGE, 110))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(80)))
        Q.paste_mascot(img, 300, SAFE_CX + dx, 540 + (7 * math.sin(t * 2.2) if asking else 0), scale=max(0.01, k))
    elif hide > 0.02:
        d.text((SAFE_CX + dx, 520), "?", font=font(Q.F_DISP, 300), fill=with_alpha(WHITE, 200 * hide * k), anchor="mm")
    # soru
    # 30 Ara kullanıcı: YouTube/Instagram arayüzü sağdaki düğmelerle ve alttaki kanal adıyla yazıyı kapatıyordu →
    # güvenli alan: sağda ~150 px, altta ~420 px boş; soru 840 px genişlikte, güvenli alanın ortasında
    QX = SAFE_CX
    fq = font(F_BOLD, 70); lines = wrap(d, q["q"], fq, 840)
    while len(lines) > 4 and fq.size > 50: fq = font(F_BOLD, fq.size - 4); lines = wrap(d, q["q"], fq, 840)
    lh = int(fq.size * 1.2); y = 1080 - len(lines) * lh
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(band).rounded_rectangle((30, y - 30, W - 130, y + len(lines) * lh + 20), radius=40, fill=NAVY + (int(140 * k),))
    img.alpha_composite(band.filter(ImageFilter.GaussianBlur(26)))
    for ln in lines: ct(d, QX + dx, y, ln, fq, with_alpha(WHITE, 255 * k), stroke_width=2, stroke_fill=(0, 0, 0, int(110 * k))); y += lh
    # sayaç / onay / açık uçlu
    cx, cy, r = W - 140, 470, 84
    if tm < TA:
        remain = min(TA, TA - tm); col = RED if remain <= 2 else ORANGE; rr = r * (1 + 0.09 * math.exp(-(tm % 1.0) * 7)) if remain <= 3 and tm > 0 else r
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(10, 12, 24, 210)); d.arc((cx - rr, cy - rr, cx + rr, cy + rr), 0, 360, fill=(255, 255, 255, 50), width=11)
        d.arc((cx - rr, cy - rr, cx + rr, cy + rr), -90, -90 + 360 * remain / TA, fill=col, width=11)
        d.text((cx, cy), str(max(1, math.ceil(remain))), font=font(Q.F_DISP, 76), fill=WHITE, anchor="mm")
    elif final:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=with_alpha(ORANGE, 255)); d.text((cx, cy), "?", font=font(Q.F_DISP, 96), fill=WHITE, anchor="mm")
    else:
        sp = pop((tm - TA) / 0.35); rr = r * max(0.01, sp)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=GREEN)
        if sp > 0.5: sc_ = r / 66; d.line([(cx - 28 * sc_, cy + 2 * sc_), (cx - 6 * sc_, cy + 26 * sc_), (cx + 32 * sc_, cy - 22 * sc_)], fill=WHITE, width=int(13 * sc_), joint="curve")
        mk = pop((tm - TA - 0.2) / 0.45)
        if mk > 0 and has:
            hop = -26 * math.sin(min(1, (tm - TA - 0.2) / 0.5) * math.pi) if tm - TA - 0.2 < 0.5 else 0
            Q.paste_mascot(img, 110, cx, cy + 170 + hop, scale=max(0.01, mk))
    # şıklar (alt alta)
    top, bh, gap = 1110, 100, 14; x0, x1 = 50, W - 140; fl = font(Q.F_DISP, 38)
    for i, opt in enumerate(q["opts"][:4]):
        ap = ease((t_anim - 0.25 - i * 0.08) / 0.3)
        if ap <= 0: continue
        yy = top + i * (bh + gap); xo = (1 - ap) * 70
        fill, edge, tc, lc = (16, 20, 36, int(225 * ap)), (255, 255, 255, int(60 * ap)), with_alpha(WHITE, 255 * ap), with_alpha(ORANGE, 255 * ap)
        if not asking:
            st_ = tm - TA
            if i == q["a"]: fill, edge, tc, lc = GREEN + (255,), GREEN + (255,), WHITE, GREEN_D
            else:
                fill, tc, lc = (16, 20, 36, 205), (140, 145, 160), (70, 74, 90)
                fl_ = max(0.0, 1 - st_ / 0.6); edge = tuple(int(RED[j] * fl_ + (70, 74, 90)[j] * (1 - fl_)) for j in range(3)) + (255,)
                if 0 <= st_ < 0.35: xo += 12 * math.sin(st_ * 60) * (1 - st_ / 0.35)
        d.rounded_rectangle((x0 + xo, yy, x1 + xo, yy + bh), radius=28, fill=fill, outline=edge, width=3)
        lx, ly = x0 + xo + 62, yy + bh / 2
        d.ellipse((lx - 38, ly - 38, lx + 38, ly + 38), fill=lc); d.text((lx, ly), LETTERS[i], font=fl, fill=WHITE, anchor="mm")
        fo = font(F_BOLD, 50)
        while d.textlength(opt, font=fo) > x1 - x0 - 160 and fo.size > 30: fo = font(F_BOLD, fo.size - 2)
        d.text((x0 + xo + 124, ly), opt, font=fo, fill=tc, anchor="lm")
        if not asking and i != q["a"]:
            sk = ease((tm - TA - 0.1) / 0.3)
            if sk > 0: tw_ = d.textlength(opt, font=fo); d.line((x0 + xo + 118, ly + 3, x0 + xo + 118 + (tw_ + 14) * sk, ly + 3), fill=with_alpha(RED, 220), width=6)
    if final and tm >= TA:  # açık uçlu son soru: cevap uzun videoda
        a = ease((tm - TA) / 0.35); yb = top + 4 * (bh + gap) + 6
        d.rounded_rectangle((x0, yb, x1, yb + 160), radius=40, fill=with_alpha(ORANGE, 255 * a))
        key1, key2 = ("open1", "open2") if lvl else ("end1", "end2")
        ct(d, W / 2, yb + 20, T[key1], font(Q.F_DISP, 52), with_alpha(WHITE, 255 * a))
        ct(d, W / 2, yb + 96, T[key2] if lvl else T[key2] + " · " + " ".join(S["brand"]), font(F_REG, 38), with_alpha(WHITE, 255 * a))
    img.alpha_composite(ov); return img
