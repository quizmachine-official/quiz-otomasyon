"""Instagram Story ve Carousel görselleri.
python3 social.py story_q SET.json IDX out.png          # günün sorusu (quiz çıkartması için boşluklu)
python3 social.py story_new SET.json THUMB.png out.png  # "yeni video yayında" story'si
python3 social.py carousel SET.json "i1,i2,..." OUTDIR   # kaydırmalı gönderi (1080x1350)
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import quiz_long as Q
from quiz_long import font, wrap, F_BOLD, F_REG, ORANGE, WHITE, LETTERS

T = {
 "tr": {"daily": "GÜNÜN SORUSU", "sticker": "Cevabını aşağıdan seç", "foot": "Cevap birkaç saat sonra story'de!", "new": "YENİ TEST YAYINDA!",
        "watch": "Profildeki linkten izle", "answer": "CEVAP", "today": "Bugünün testi YouTube'da!", "swipe": "Kaydır ve kendini test et", "q": "SORU", "ans": "CEVAPLAR",
        "save": "Kaydet ve bir arkadaşını etiketle!", "full": "Tam test YouTube'da", "cover_n": "{n} SORU", "test": "GÜNÜN TESTİ", "foot_at": "Cevaplar {t}'te story'de!", "score": "{n}'te kaç yaptın?"},
 "en": {"daily": "QUESTION OF THE DAY", "sticker": "Pick your answer below", "foot": "Answer coming later today!", "new": "NEW QUIZ IS LIVE!",
        "watch": "Watch via the link in our bio", "answer": "ANSWER", "today": "Today's quiz is on YouTube!", "swipe": "Swipe and test yourself", "q": "QUESTION", "ans": "ANSWERS",
        "save": "Save it and tag a friend!", "full": "Full quiz on YouTube", "cover_n": "{n} QUESTIONS", "test": "DAILY QUIZ", "foot_at": "Answers in {h} hours!", "score": "How many did you get out of {n}?"},
}

def bg(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.clip(np.hypot(xx - w / 2, yy - h * 0.18) / (h * 0.9), 0, 1)[..., None]
    arr = np.array((62, 42, 30), np.float32) * (1 - k) + np.array((8, 6, 10), np.float32) * k
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); g = ImageDraw.Draw(gl)
    g.ellipse((w * 0.5, h * 0.75, w * 1.4, h * 1.2), fill=(255, 107, 26, 30))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(50)))
    return img

def ct(d, cx, y, t, f, fill):
    d.text((cx - d.textlength(t, font=f) / 2, y), t, font=f, fill=fill)

def pill(d, cx, y, text, size=40, fill=ORANGE, tc=WHITE):
    f = font(F_BOLD, size); tw = d.textlength(text, font=f)
    d.rounded_rectangle((cx - tw / 2 - 34, y, cx + tw / 2 + 34, y + size + 30), radius=(size + 30) // 2, fill=fill)
    ct(d, cx, y + 13, text, f, tc)

def head(img, d, S, w, y=110):
    if Q.MASCOT is None: Q.init()
    Q.paste_mascot(img, 80, 110, y + 30)
    Q.brand(d, 165, y + 4, 44, S)

def fit_lines(d, text, max_w, size, max_lines):
    while True:
        f = font(F_BOLD, size); ls = wrap(d, text, f, max_w)
        if len(ls) <= max_lines or size <= 40: return f, ls
        size -= 4

def story_q(S, i, out, num=None, total=None, foot=None):
    """Günün sorusu: çıkartmasız, şıklar görselde. API çıkartma desteklemiyor.
    num/total verilirse 'GÜNÜN TESTİ · 1/3' başlığıyla seri hikâye olur."""
    t = T[S["lang"]]; q = S["questions"][i]; w, h = 1080, 1920
    img = bg(w, h); d = ImageDraw.Draw(img)
    head(img, d, S, w)
    pill(d, w / 2, 330, f'{t["test"]}  ·  {num}/{total}' if num else t["daily"], 42)
    f, ls = fit_lines(d, q["q"], 900, 80, 4)
    y = 470
    for l in ls: ct(d, w / 2, y, l, f, WHITE); y += int(f.size * 1.22)
    top = max(y + 80, 860); bh, gap = 130, 28
    for k, opt in enumerate(q["opts"]):
        yy = top + k * (bh + gap)
        d.rounded_rectangle((90, yy, 990, yy + bh), radius=34, fill=(20, 14, 12, 235), outline=ORANGE, width=4)
        d.ellipse((120, yy + 23, 204, yy + 107), fill=ORANGE); ct(d, 162, yy + 32, LETTERS[k], font(F_BOLD, 44), WHITE)
        fo = font(F_BOLD, 50)
        while d.textlength(opt, font=fo) > 720 and fo.size > 30: fo = font(F_BOLD, fo.size - 2)
        d.text((236, yy + bh / 2 - fo.size * 0.62), opt, font=fo, fill=WHITE)
    yb = top + 4 * (bh + gap) + 40
    ct(d, w / 2, yb, foot or t["foot"], font(F_BOLD, 46), ORANGE)
    img.convert("RGB").save(out, quality=95)

def story_answers(S, idxs, out):
    """Seri soruların cevapları tek hikâyede: kısa soru + doğru şık, altta 'kaç yaptın?'."""
    t = T[S["lang"]]; w, h = 1080, 1920; n = len(idxs)
    img = bg(w, h); d = ImageDraw.Draw(img)
    head(img, d, S, w)
    pill(d, w / 2, 300, t["ans"], 46)
    y = 430
    for k, i in enumerate(idxs, 1):
        q = S["questions"][i]
        d.ellipse((90, y, 160, y + 70), fill=ORANGE); ct(d, 125, y + 9, str(k), font(F_BOLD, 44), WHITE)
        f, ls = fit_lines(d, q["q"], 800, 44, 2)
        if len(ls) > 2:
            ls = ls[:2]; ls[1] = ls[1].rstrip(" ?.,") + "…"
        yy = y + 6
        for l in ls: d.text((185, yy), l, font=f, fill=(255, 255, 255, 215)); yy += int(f.size * 1.22)
        yy = max(yy + 18, y + 90)
        a = f'{LETTERS[q["a"]]}) {q["opts"][q["a"]]}'
        fa = font(F_BOLD, 56)
        while d.textlength(a, font=fa) > 780 and fa.size > 32: fa = font(F_BOLD, fa.size - 2)
        d.rounded_rectangle((185, yy, 990, yy + 110), radius=32, fill=(34, 197, 94, 255))
        d.text((220, yy + 55 - fa.size * 0.62), a, font=fa, fill=WHITE)
        y = yy + 110 + 60
    if Q.MASCOT is None: Q.init()
    Q.paste_mascot(img, 200, w / 2, y + 110)
    sf = font(F_BOLD, 64); st = t["score"].format(n=n)
    while d.textlength(st, font=sf) > 960: sf = font(F_BOLD, sf.size - 2)
    ct(d, w / 2, y + 240, st, sf, WHITE)
    ct(d, w / 2, y + 340, t["today"], font(F_BOLD, 48), ORANGE)
    ct(d, w / 2, y + 410, t["watch"], font(F_REG, 40), (255, 255, 255, 210))
    img.convert("RGB").save(out, quality=95)

def story_answer(S, i, out):
    t = T[S["lang"]]; q = S["questions"][i]; w, h = 1080, 1920
    img = bg(w, h); d = ImageDraw.Draw(img)
    head(img, d, S, w)
    pill(d, w / 2, 330, t["answer"], 46)
    f, ls = fit_lines(d, q["q"], 900, 58, 3)
    y = 460
    for l in ls: ct(d, w / 2, y, l, f, (255, 255, 255, 210)); y += int(f.size * 1.22)
    yy = max(y + 70, 760)
    a = f'{LETTERS[q["a"]]}) {q["opts"][q["a"]]}'
    fa = font(F_BOLD, 72)
    while d.textlength(a, font=fa) > 820 and fa.size > 36: fa = font(F_BOLD, fa.size - 2)
    d.rounded_rectangle((90, yy, 990, yy + 170), radius=44, fill=(34, 197, 94, 255))
    ct(d, w / 2, yy + 85 - fa.size * 0.62, a, fa, WHITE)
    fw, lw = fit_lines(d, q["why"], 860, 46, 4)
    fw = font(F_REG, fw.size)
    y2 = yy + 230
    for l in wrap(d, q["why"], fw, 860): ct(d, w / 2, y2, l, fw, WHITE); y2 += int(fw.size * 1.3)
    Q.paste_mascot(img, 230, w / 2, y2 + 200)
    ct(d, w / 2, y2 + 350, t["today"], font(F_BOLD, 48), ORANGE)
    ct(d, w / 2, y2 + 420, t["watch"], font(F_REG, 40), (255, 255, 255, 210))
    img.convert("RGB").save(out, quality=95)

def story_new(S, thumb, out):
    t = T[S["lang"]]; w, h = 1080, 1920
    img = bg(w, h); d = ImageDraw.Draw(img)
    head(img, d, S, w)
    pill(d, w / 2, 470, t["new"], 52)
    ty = 640
    th = Image.open(thumb).convert("RGB").resize((940, 529))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((70, ty + 20, 1010, ty + 549), 36, fill=(0, 0, 0, 160))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)))
    m = Image.new("L", th.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 939, 528), 32, fill=255)
    img.paste(th, (70, ty), m)
    d = ImageDraw.Draw(img)
    # oynat simgesi (sağ alt köşe, yazıları kapatmaz)
    cx, cy = 900, ty + 430
    d.ellipse((cx - 62, cy - 62, cx + 62, cy + 62), fill=(255, 0, 0, 255))
    d.polygon([(cx - 18, cy - 30), (cx - 18, cy + 30), (cx + 34, cy)], fill=WHITE)
    ct(d, w / 2, ty + 620, t["watch"], font(F_BOLD, 50), WHITE)
    img.convert("RGB").save(out, quality=95)

def carousel(S, picks, outdir):
    t = T[S["lang"]]; w, h = 1080, 1350; os.makedirs(outdir, exist_ok=True); n = len(picks)
    # kapak
    img = bg(w, h); d = ImageDraw.Draw(img); head(img, d, S, w, 80)
    Q.paste_mascot(img, 300, w / 2, 430)
    pill(d, w / 2, 640, S["title"], 40)
    cf = font(F_BOLD, 170); cn = t["cover_n"].format(n=n)
    while d.textlength(cn, font=cf) > w - 120: cf = font(F_BOLD, cf.size - 6)
    ct(d, w / 2, 730, cn, cf, WHITE)
    ct(d, w / 2, 960, t["swipe"] + "  →", font(F_BOLD, 54), ORANGE)
    img.convert("RGB").save(os.path.join(outdir, "01_kapak.jpg"), quality=95)
    # sorular
    for j, qi in enumerate(picks):
        q = S["questions"][qi]
        img = bg(w, h); d = ImageDraw.Draw(img); head(img, d, S, w, 80)
        pill(d, w / 2, 210, f'{t["q"]} {j + 1}/{n}', 38)
        f, ls = fit_lines(d, q["q"], 920, 66, 3)
        y = 330
        for l in ls: ct(d, w / 2, y, l, f, WHITE); y += int(f.size * 1.22)
        top = max(y + 60, 600); bh, gap = 120, 24
        for i, opt in enumerate(q["opts"]):
            yy = top + i * (bh + gap)
            d.rounded_rectangle((90, yy, 990, yy + bh), radius=32, fill=(20, 14, 12, 235), outline=ORANGE, width=4)
            d.ellipse((120, yy + 20, 200, yy + 100), fill=ORANGE); ct(d, 160, yy + 28, LETTERS[i], font(F_BOLD, 42), WHITE)
            fo = font(F_BOLD, 48)
            while d.textlength(opt, font=fo) > 740 and fo.size > 30: fo = font(F_BOLD, fo.size - 2)
            d.text((230, yy + bh / 2 - fo.size * 0.62), opt, font=fo, fill=WHITE)
        img.convert("RGB").save(os.path.join(outdir, f"{j + 2:02d}_soru.jpg"), quality=95)
    # cevaplar
    img = bg(w, h); d = ImageDraw.Draw(img); head(img, d, S, w, 80)
    pill(d, w / 2, 210, t["ans"], 44)
    y = 340
    for j, qi in enumerate(picks):
        q = S["questions"][qi]
        d.rounded_rectangle((90, y, 990, y + 118), radius=30, fill=(34, 197, 94, 255))
        ct(d, 170, y + 30, str(j + 1), font(F_BOLD, 52), WHITE)
        a = f'{LETTERS[q["a"]]}) {q["opts"][q["a"]]}'
        fa = font(F_BOLD, 48)
        while d.textlength(a, font=fa) > 700 and fa.size > 30: fa = font(F_BOLD, fa.size - 2)
        d.text((240, y + 59 - fa.size * 0.62), a, font=fa, fill=WHITE)
        y += 140
    ct(d, w / 2, y + 40, t["save"], font(F_BOLD, 50), ORANGE)
    ct(d, w / 2, y + 115, t["full"] + ": " + " ".join(S["brand"]), font(F_REG, 40), (255, 255, 255, 200))
    img.convert("RGB").save(os.path.join(outdir, f"{n + 2:02d}_cevaplar.jpg"), quality=95)

def image_to_video(img_path, out, dur=7.0, music_style="neseli", zoom=True, seed=None):
    """Durağan görseli hafif yakınlaşan, müzikli kısa videoya çevirir."""
    import subprocess, wave
    import music2
    W2, H2 = Image.open(img_path).size
    fps = 30; n = int(dur * fps)
    vf = (f"scale={W2*2}:{H2*2},zoompan=z='min(1+0.0006*on,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W2}x{H2}:fps={fps},format=yuv420p"
          if zoom else f"format=yuv420p")
    mus = out + ".m.wav"
    x = music2.render(music_style, dur + 0.5, seed=seed)
    st = np.stack([x, np.roll(x, int(0.012 * music2.SR))], axis=1) * 0.5
    with wave.open(mus, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(music2.SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", img_path, "-i", mus, "-vf", vf, "-t", str(dur),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-c:a", "aac", "-b:a", "128k", "-shortest", out + ".tmp.mp4"], check=True)
    os.replace(out + ".tmp.mp4", out); os.remove(mus)
    return out

if __name__ == "__main__":
    Q.init()
    kind, S = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
    if kind == "story_q": story_q(S, int(sys.argv[3]), sys.argv[4])
    elif kind == "story_answer": story_answer(S, int(sys.argv[3]), sys.argv[4])
    elif kind == "story_new": story_new(S, sys.argv[3], sys.argv[4])
    elif kind == "carousel": carousel(S, [int(x) for x in sys.argv[3].split(",")], sys.argv[4])
