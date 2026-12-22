"""Listemetre video motoru: JSON içerik dosyasından geri sayımlı sıralama videosu üretir.
Kullanım: python -m quiz.listemetre config/listemetre/xxx.json out.mp4
Görseller: Wikimedia (serbest lisans, insan içermeyen). Ses: anlatım + özgün müzik. Telifli ses/görüntü yok."""
import os, sys, json, subprocess, tempfile, wave
from multiprocessing import Pool

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

from quiz.listemetre_demo import (W, H, FPS, SR, NAVY, GOLD, TEAL, WHITE, F, ease, clamp, cover, placeholder,
                                  paste_rgba, text_img, chip, logo, kenburns, left_shade, ffmpeg_writer, voice)

def tr_upper(s): return s.replace("i", "İ").replace("ı", "I").upper()

C = {}  # içerik (main'de yüklenir; alt süreçlere fork ile geçer)
GX, GY0, GY1, GBW = 1700, 960, 170, 70


# ---------------- sıra göstergesi (#10 aşağıda, #1 tepede)
def slot_y(rank, n):
    return GY0 - (GY0 - GY1) * (n - rank + 1) / n

def gauge_base(n):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((GX - 14, GY1 - 30, GX + GBW + 14, GY0 + 16), 22, fill=(8, 14, 34, 150))
    d.rectangle((GX, GY1, GX + GBW, GY0), fill=(255, 255, 255, 30))
    f = F("m", 24, 700)
    for r in range(1, n + 1):
        y = slot_y(r, n); d.line((GX - 18, y, GX - 4, y), fill=(255, 255, 255, 200), width=3)
        lab = f"#{r}"; d.text((GX - 28 - f.getlength(lab), y - 14), lab, font=f, fill=(GOLD if r == 1 else (220, 228, 245)) + (255,))
    lab = C.get("gauge_label", "ZİRVE")
    d.text((GX + GBW // 2 - F("m", 22, 800).getlength(lab) / 2, GY0 + 22), lab, font=F("m", 22, 800), fill=GOLD + (255,))
    return np.array(im)

_FILL = None
def gauge_fill(frame, level, n):
    """level: 0..n (kaç basamak dolu)."""
    global _FILL
    if _FILL is None:
        g = np.zeros((GY0 - GY1, GBW, 3), np.uint8)
        for i in range(GY0 - GY1):
            k = 1 - i / (GY0 - GY1); g[i] = [int(TEAL[c] + (GOLD[c] - TEAL[c]) * k) for c in range(3)]
        _FILL = g
    yt = int(GY0 - (GY0 - GY1) * level / n)
    if yt < GY0: frame[yt:GY0, GX:GX + GBW] = _FILL[yt - GY1:]

_PILL = {}
def pill(txt):
    if txt in _PILL: return _PILL[txt]
    f = F("a", 46); w = int(f.getlength(txt)) + 44; h = 66
    im = Image.new("RGBA", (w + 18, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w, h - 1), 14, fill=GOLD + (255,)); d.polygon([(w - 2, 14), (w + 17, h // 2), (w - 2, h - 14)], fill=GOLD + (255,))
    l, t, r, b = f.getbbox(txt); d.text((22 - l, (h - (b - t)) // 2 - t), txt, font=f, fill=NAVY)
    _PILL[txt] = np.array(im); return _PILL[txt]

def boxed(txt, size=34, bg=(255, 200, 61, 235), fg=(15, 15, 15)):
    t = text_img("  " + txt + "  ", F("m", size, 650), WHITE, shadow=False)
    box = np.zeros((t.shape[0] + 20, t.shape[1] + 30, 4), np.uint8)
    cv2.rectangle(box, (0, 0), (box.shape[1] - 1, box.shape[0] - 1), bg, -1)
    t[..., :3] = fg; paste_rgba(box[..., :3], t, 15, 10)
    return box

def hint_img(txt):
    f = F("m", 26, 700); w = int(f.getlength(txt)) + 70; h = 54
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 27, fill=(10, 18, 40, 200), outline=(255, 255, 255, 90), width=2)
    d.polygon([(22, 16), (22, 38), (40, 27)], fill=(255, 70, 70, 255))
    d.text((52, 12), txt, font=f, fill=WHITE)
    return np.array(im)


# ---------------- sahneler
def item_scene(args):
    it, imgs, dur, path = args
    n = C["n"]; bases = [np.array(im) for im in imgs]
    shade = left_shade(); gb = gauge_base(n); lg = logo(0.7)
    num = text_img(f"#{it['rank']}", F("a", 250), GOLD)
    fn = 104 if len(it["title"]) <= 16 else (88 if len(it["title"]) <= 22 else 74)
    title = text_img(tr_upper(it["title"]), F("a", fn))
    sub = text_img(it["sub"], F("m", 44, 600), (225, 232, 248))
    chips = [chip(a, b, col) for (a, b), col in zip(it["chips"], [GOLD, TEAL, (255, 120, 90)])]
    fbox = boxed(it["fact"])
    top = text_img(C["title"], F("m", 28, 700), (230, 236, 250))
    hint = hint_img(C["hint"]) if C.get("hint") else None
    enc = ffmpeg_writer(path)
    frames = int(round(dur * FPS)); sw = dur * 0.5
    target = n - it["rank"] + 1
    for i in range(frames):
        t = i / FPS
        if len(bases) > 1 and t > sw - 0.4:
            a = kenburns(bases[0], t, dur, it["rank"]); b = kenburns(bases[1], t - sw + 0.4, dur - sw + 0.4, it["rank"] + 9)
            k = clamp((t - sw + 0.4) / 0.8); fr = cv2.addWeighted(a, 1 - k, b, k, 0) if k < 1 else b
        else:
            fr = kenburns(bases[0], t, dur, it["rank"])
        fr = cv2.multiply(fr, shade, scale=1 / 255)
        paste_rgba(fr, gb, 0, 0)
        lv = (target - 1) + ease((t - 0.8) / 1.0)  # önceki basamaklar dolu gelir, bu basamak dolar
        gauge_fill(fr, lv, n)
        if t > 0.8:
            pl = pill(f"#{it['rank']}"); paste_rgba(fr, pl, GX - 10 - pl.shape[1], int(GY0 - (GY0 - GY1) * lv / n) - pl.shape[0] // 2)
        paste_rgba(fr, lg, 96, 48); paste_rgba(fr, top, 96 + lg.shape[1] + 24, 48 + (lg.shape[0] - top.shape[0]) // 2, 0.9)
        p = ease(t / 0.45); sc = 1.35 - 0.35 * p
        nn = cv2.resize(num, None, fx=sc, fy=sc) if abs(sc - 1) > 0.01 else num
        paste_rgba(fr, nn, 100 - (nn.shape[1] - num.shape[1]) // 2, 170 - (nn.shape[0] - num.shape[0]) // 2, p)
        k = ease((t - 0.35) / 0.5); paste_rgba(fr, title, int(96 - 80 * (1 - k)), 470, k)
        k = ease((t - 0.55) / 0.5); paste_rgba(fr, sub, int(100 - 60 * (1 - k)), 470 + title.shape[0] + 2, k)
        x = 104
        for j, c in enumerate(chips):
            k = ease((t - 0.8 - j * 0.15) / 0.45); paste_rgba(fr, c, x, int(730 + 40 * (1 - k)), k); x += c.shape[1] + 22
        k = ease((t - dur * 0.4) / 0.5) * (1 - ease((t - dur + 0.6) / 0.4))
        paste_rgba(fr, fbox, 104, int(890 + 30 * (1 - k)), k)
        if hint is not None:
            k = ease((t - 1.5) / 0.5); paste_rgba(fr, hint, W - 90 - hint.shape[1], 52, k * 0.95)
        if t < 0.25: fr = (fr.astype(np.float32) * (t / 0.25)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); return path

def intro_scene(args):
    img, dur, path = args
    bg = np.array(img.filter(ImageFilter.GaussianBlur(12)))
    bg = (bg.astype(np.float32) * 0.40 + np.array(NAVY, np.float32) * 0.45).clip(0, 255).astype(np.uint8)
    lg = logo(1.9); fn = 92 if len(C["title"]) <= 34 else 78
    t1 = text_img(C["title"], F("a", fn)); t2 = text_img("GERİ SAYIM", F("m", 34, 800), GOLD)
    src = text_img(C.get("source", ""), F("m", 24, 500), (200, 208, 228)) if C.get("source") else None
    enc = ffmpeg_writer(path)
    for i in range(int(round(dur * FPS))):
        t = i / FPS; fr = kenburns(bg, t, dur, 3)
        k = ease(t / 0.7); sc = 0.85 + 0.15 * k; l2 = cv2.resize(lg, None, fx=sc, fy=sc)
        paste_rgba(fr, l2, W // 2 - l2.shape[1] // 2, 330 - l2.shape[0] // 2, k)
        k = ease((t - 0.9) / 0.6); paste_rgba(fr, t1, W // 2 - t1.shape[1] // 2, int(520 + 40 * (1 - k)), k)
        k = ease((t - 1.5) / 0.5); paste_rgba(fr, t2, W // 2 - t2.shape[1] // 2, 670, k)
        for j in range(C["n"]):
            kk = ease((t - 1.8 - j * 0.08) / 0.3)
            if kk > 0: cv2.circle(fr, (W // 2 - (C["n"] - 1) * 24 + j * 48, 790), int(8 * kk), GOLD, -1, cv2.LINE_AA)
        if src is not None: paste_rgba(fr, src, W // 2 - src.shape[1] // 2, 980, ease((t - 2) / 0.5) * 0.9)
        if t > dur - 0.3: fr = (fr.astype(np.float32) * ((dur - t) / 0.3)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); return path

def list_scene(args):
    """Başlık + sırayla beliren satırlar (bonus bölüm ve kapanış listesi)."""
    img, dur, path, title, rows, footer, cols, reveal = args
    bg = np.array(img.filter(ImageFilter.GaussianBlur(18)))
    bg = (bg.astype(np.float32) * 0.22 + np.array(NAVY, np.float32) * 0.70).clip(0, 255).astype(np.uint8)
    tt = text_img(title, F("a", 76)); ft = text_img(footer, F("m", 34, 800), GOLD) if footer else None
    lg = logo(0.7)
    per = (len(rows) + cols - 1) // cols; colw = (W - 240) // cols; rh = min(132 if rows[0][2] else 110, int(700 / per))
    rimg = []
    for j, (num, a, b) in enumerate(rows):
        im = Image.new("RGBA", (colw - 40, rh - 14), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        hi = (j == 0)
        d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 16, fill=((255, 200, 61, 235) if hi else (12, 22, 50, 210)),
                            outline=(255, 255, 255, 50), width=2)
        two = bool(b); fa, fb, fnum = F("a", int(rh * (0.36 if two else 0.42))), F("m", int(rh * 0.2), 600), F("a", int(rh * 0.5))
        col = NAVY if hi else WHITE
        d.text((22, (im.height - rh * 0.5) / 2 - rh * 0.06), num, font=fnum, fill=(NAVY if hi else GOLD))
        x = 22 + fnum.getlength("#10") + 26
        if b:
            d.text((x, im.height * 0.08), a, font=fa, fill=col); d.text((x, im.height * 0.64), b, font=fb, fill=((40, 40, 60) if hi else (200, 210, 232)))
        else:
            d.text((x, (im.height - rh * 0.42) / 2 - rh * 0.06), a, font=fa, fill=col)
        rimg.append(np.array(im))
    enc = ffmpeg_writer(path)
    for i in range(int(round(dur * FPS))):
        t = i / FPS; fr = kenburns(bg, t, dur, 5)
        k = ease(t / 0.5); paste_rgba(fr, tt, W // 2 - tt.shape[1] // 2, int(70 - 30 * (1 - k)), k)
        for j, r in enumerate(rimg):
            c, row = divmod(j, per)
            k = ease((t - 0.6 - reveal * j) / 0.45)
            paste_rgba(fr, r, 120 + c * colw + int(60 * (1 - k)), 220 + row * rh, k)
        if ft is not None: paste_rgba(fr, ft, W // 2 - ft.shape[1] // 2, 985, ease((t - 0.8 - reveal * len(rows)) / 0.5))
        paste_rgba(fr, lg, 60, 980, 0.8)
        if t < 0.25: fr = (fr.astype(np.float32) * (t / 0.25)).astype(np.uint8)
        if t > dur - 0.5: fr = (fr.astype(np.float32) * ((dur - t) / 0.5)).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); return path

def _run(job):
    kind, a = job
    return {"intro": intro_scene, "item": item_scene, "list": list_scene}[kind](a)


# ---------------- görseller
def pool_images(queries, d, need, files=()):
    """Önce elle seçilmiş Commons dosyaları (insan/logo içermediği kontrol edilmiş), yetmezse arama."""
    from quiz import images
    import requests
    out, seen = [], set()
    for q in [("file", f) for f in files] + [("q", q) for q in queries]:
        if len(out) >= need: break
        kind, q = q
        try:
            info = images._commons_info(q) if kind == "file" else images.find(q)
            if info and (q.lower().endswith(".svg") or not images.OK_LIC.match(info.get("license") or "")): continue
            if not info or info["url"] in seen: continue
            p = os.path.join(d, f"pool_{len(out)}.jpg")
            r = requests.get(info["url"], headers=images.UA, timeout=60); r.raise_for_status(); open(p, "wb").write(r.content)
            Image.open(p).verify()
            seen.add(info["url"]); out.append((p, info))
        except Exception as e:
            print(f"[görsel] {q}: {e!s:.100}")
    return out


def main(cfg_path, out):
    C.update(json.load(open(cfg_path, encoding="utf-8")))
    items = sorted(C["items"], key=lambda x: -x["rank"]); C["n"] = len(items)
    tmp = tempfile.mkdtemp(prefix="lm_")
    try:
        pool = pool_images(C.get("img_pool", []), tmp, 2 * len(items) + 3, C.get("img_files", []))
    except Exception as e:
        print("[görsel]", e); pool = []
    pics = [cover(p, W, H) for p, _ in pool] or [placeholder(s) for s in range(6)]
    try:  # kontrol için tüm görsellerin küçük önizlemesi
        cs = Image.new("RGB", (6 * 320, ((len(pics) + 5) // 6) * 180))
        for i, im in enumerate(pics): cs.paste(im.resize((320, 180)), ((i % 6) * 320, (i // 6) * 180))
        cs.save(out.replace(".mp4", "_pool.jpg"), quality=80)
    except Exception as e: print("[önizleme]", e)
    credits = [f"{info.get('credit','')} ({info.get('license','')}) {info.get('page','')}" for _, info in pool]
    pic = lambda k: pics[k % len(pics)]
    # seslendirme
    vo = {"intro": voice(C["intro_vo"]), "outro": voice(C["outro_vo"])}
    if C.get("bonus"): vo["bonus"] = voice(C["bonus"]["vo"])
    for it in items: vo[it["rank"]] = voice(it["vo"])
    # zaman çizelgesi
    jobs, plan, t = [], [], 0.0
    d = max(6.0, len(vo["intro"]) / SR + 1.0); plan.append(("intro", t, 0.5)); jobs.append(("intro", (pic(0), d, f"{tmp}/s00.mp4"))); t += d
    for k, it in enumerate(items):
        d = len(vo[it["rank"]]) / SR + 1.9
        plan.append((it["rank"], t, 0.9)); jobs.append(("item", (it, [pic(1 + 2 * k), pic(2 + 2 * k)], d, f"{tmp}/s{k+1:02d}.mp4"))); t += d
    if C.get("bonus"):
        b = C["bonus"]; d = len(vo["bonus"]) / SR + 1.6
        rows = [(f"#{i+1}", r, "") for i, r in enumerate(b["rows"])]
        plan.append(("bonus", t, 0.6)); jobs.append(("list", (pic(len(pics) - 2), d, f"{tmp}/s90.mp4", b["title"], rows, "", 1, min(0.9, (d - 2) / len(rows)))))
        t += d
    o = C["outro"]; d = max(10.0, len(vo["outro"]) / SR + 2.5)
    rows = [(f"#{it['rank']}", it["title"], it["sub"]) for it in sorted(items, key=lambda x: x["rank"])]
    plan.append(("outro", t, 1.2)); jobs.append(("list", (pic(len(pics) - 1), d, f"{tmp}/s99.mp4", o["title"], rows, o.get("footer", ""), 2, 0.12)))
    t += d; total = t
    with Pool(min(4, os.cpu_count() or 2)) as p:
        files = p.map(_run, jobs)
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in files))
    silent = os.path.join(tmp, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
    # ses
    n = int((total + 0.5) * SR); narr = np.zeros(n, np.float32)
    for key, start, off in plan:
        x = vo[key]; i = int((start + off) * SR); narr[i:i + len(x)] += x[:max(0, n - i)]
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render")); import music2
        mus = music2.render(C.get("music", "lofi"), total + 1, seed=C.get("seed", 2026))[:n].astype(np.float32)
        mus = np.pad(mus, (0, max(0, n - len(mus))))
    except Exception as e:
        print("[müzik]", e); mus = np.zeros(n, np.float32)
    mus /= max(1e-6, np.abs(mus).max())
    env = np.convolve(np.abs(narr), np.ones(int(0.25 * SR)) / int(0.25 * SR), "same"); act = np.clip(env / 0.02, 0, 1)
    mix = narr * 0.95 + mus * (0.16 - 0.10 * act)
    for key, start, off in plan:
        if isinstance(key, int):
            m = int(0.5 * SR); tt = np.arange(m) / SR; nz = np.random.default_rng(key).standard_normal(m).astype(np.float32)
            sw = np.convolve(nz, np.ones(30) / 30, "same") * np.sin(np.pi * tt / 0.5) ** 2 * 0.25
            i = int(start * SR); mix[i:i + m] += sw[:max(0, n - i)]
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    # bölümler (açıklama için)
    chap = []
    for key, start, off in plan:
        lab = "Giriş" if key == "intro" else (C["bonus"].get("chapter", "Bonus") if key == "bonus" else ("Tam liste" if key == "outro" else
              next(f"#{it['rank']} {it['title']} – {it['sub']}" for it in items if it["rank"] == key)))
        chap.append(f"{int(start)//60}:{int(start)%60:02d} {lab}")
    open(out.replace(".mp4", "_info.txt"), "w").write("Bölümler:\n" + "\n".join(chap) + "\n\nGörseller (Wikimedia Commons):\n" + "\n".join(credits))
    print(f"SONUC video {total:.1f} sn -> {out}")
    print("\n".join(chap))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
