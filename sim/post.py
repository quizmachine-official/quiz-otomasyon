"""Simülasyon karelerine yazı + sonuç ekranı ve çarpışmalardan üretilen ses ekler, dikey MP4 yapar.
Kullanım: python sim/post.py OUT çıktı.mp4"""
import os, sys, json, glob, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "quiz", "render"))
W, H, SR = 1080, 1920, 44100
ANTON = os.path.join(ROOT, "assets/fonts/Anton-Regular.ttf"); MONT = os.path.join(ROOT, "assets/fonts/Montserrat-VF.ttf")
GOLD = (255, 200, 61)

def F(kind, size, wght=700):
    f = ImageFont.truetype(ANTON if kind == "a" else MONT, size)
    if kind == "m":
        try: f.set_variation_by_axes([wght])
        except Exception: pass
    return f

def text_img(txt, font, fill=(255, 255, 255), pad=14):
    l, _, r, _ = font.getbbox(txt); _, t, _, b = font.getbbox("İÇÖgj" + txt)
    im = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text((pad - l + 3, pad - t + 5), txt, font=font, fill=(0, 0, 0, 190))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=font, fill=fill)
    return np.array(im)

def paste(fr, ov, x, y, k=1.0):
    if k <= 0.003: return
    h, w = ov.shape[:2]; x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    o = ov[y0 - y:y1 - y, x0 - x:x1 - x]; a = o[..., 3:4].astype(np.float32) / 255 * k
    reg = fr[y0:y1, x0:x1]; reg[:] = (reg * (1 - a) + o[..., :3] * a).astype(np.uint8)

def center(fr, ov, y, k=1.0): paste(fr, ov, W // 2 - ov.shape[1] // 2, y, k)
def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3

def rgb(c): return tuple(int(255 * v) for v in c)


def main(out_dir, out):
    frames = sorted(glob.glob(os.path.join(out_dir, "frames", "*.png")))
    ev = json.load(open(os.path.join(out_dir, "events.json"))); counts = json.load(open(os.path.join(out_dir, "counts.json")))
    fps = ev["fps"]; n = len(frames); hold = int(4.0 * fps); total = n + hold
    q1 = text_img("HANGİ KAVANOZ", F("a", 112)); q2 = text_img("EN ÇOK TOPU KORUYACAK?", F("a", 84), GOLD)
    leg = []
    for c in counts:
        im = Image.new("RGBA", (300, 70), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, 299, 69), 35, fill=(10, 14, 30, 200)); d.ellipse((14, 14, 56, 56), fill=rgb(c["color"]) + (255,))
        d.text((70, 14), c["name"], font=F("m", 32, 800), fill=(255, 255, 255)); leg.append(np.array(im))
    ask = text_img("TAHMİNİN? YORUMLARA YAZ", F("m", 40, 800))
    best = max(counts, key=lambda c: c["kept"]); tie = sum(c["kept"] == best["kept"] for c in counts) > 1
    win = text_img("BERABERE!" if tie else f"KAZANAN: {best['name']}", F("a", 120), GOLD if tie else rgb(best["color"]))
    res_t = text_img("KAVANOZDA KALAN TOPLAR", F("m", 44, 800))
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out + ".v.mp4"], stdin=subprocess.PIPE)
    last = None
    for i in range(total):
        t = i / fps
        if i < n:
            fr = cv2.cvtColor(cv2.imread(frames[i]), cv2.COLOR_BGR2RGB)
            fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4); last = fr.copy()
            k = ease(t / 0.4) * (1 - ease((t - 3.2) / 0.5))
            center(fr, q1, int(170 - 40 * (1 - ease(t / 0.4))), k); center(fr, q2, 320, ease((t - 0.25) / 0.4) * (1 - ease((t - 3.2) / 0.5)))
            for j, l in enumerate(leg):
                paste(fr, l, 60 + j * 330, 470 if t < 3.5 else 70, ease((t - 0.6 - j * 0.15) / 0.35) * 0.95)
            if 4.5 < t < n / fps - 1.0: center(fr, ask, 1700, ease((t - 4.5) / 0.4) * 0.9)
        else:
            th = (i - n) / fps
            fr = last.copy(); k = ease(th / 0.5)
            fr = (fr.astype(np.float32) * (1 - 0.6 * k)).astype(np.uint8)
            center(fr, res_t, 520, k)
            for j, c in enumerate(counts):
                y = 680 + j * 220; kk = ease((th - 0.3 - j * 0.35) / 0.6)
                cv2.rectangle(fr, (120, y), (W - 120, y + 120), (30, 34, 56), -1)
                bw = int((W - 240) * c["kept"] / c["total"] * kk)
                if bw > 0: cv2.rectangle(fr, (120, y), (120 + bw, y + 120), rgb(c["color"]), -1)
                lab = text_img(f"{c['name']}  {round(c['kept'] * kk)}/{c['total']}", F("a", 72)); paste(fr, lab, 150, y + 60 - lab.shape[0] // 2, k)
            center(fr, win, 1400, ease((th - 1.6) / 0.4))
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()

    # ---------------- ses: çarpışmalardan sentez
    rng = np.random.default_rng(3); L = int((total / fps + 0.5) * SR); a = np.zeros(L, np.float32)
    byf = {}
    for e in ev["events"]: byf.setdefault(e["f"], []).append(e)
    for f, es in byf.items():
        for e in sorted(es, key=lambda e: -e["m"])[:7]:
            i0 = int((f - 1) / fps * SR) + int(rng.integers(0, 300))
            if e["k"] == "ball":
                m = int(0.05 * SR); tt = np.arange(m) / SR; f0 = rng.uniform(2400, 4200)
                s = (np.sin(2 * np.pi * f0 * tt) * 0.6 + rng.standard_normal(m) * 0.25) * np.exp(-tt / 0.012)
                amp = min(e["m"] / 4.0, 1.0) * 0.16
            else:
                m = int(0.45 * SR); tt = np.arange(m) / SR; f0 = rng.uniform(900, 1400)
                s = sum(np.sin(2 * np.pi * f0 * r * tt) * g * np.exp(-tt / d) for r, g, d in ((1, 1, .16), (2.76, .6, .09), (5.4, .35, .05)))
                s += np.sin(2 * np.pi * 90 * tt) * np.exp(-tt / 0.05) * 1.2
                amp = min(e["m"] / 3.0, 1.0) * 0.42
            seg = (s * amp).astype(np.float32); a[i0:i0 + m] += seg[:max(0, L - i0)]
    # sonuç anında yumuşak "ding"
    i0 = int(n / fps * SR + 1.6 * SR); m = int(1.2 * SR); tt = np.arange(m) / SR
    a[i0:i0 + m] += (np.sin(2 * np.pi * 1318.5 * tt) + 0.5 * np.sin(2 * np.pi * 1975.5 * tt)) * np.exp(-tt / 0.35) * 0.25
    try:
        import music2
        mus = music2.render("lofi", L / SR + 1, seed=11)[:L].astype(np.float32); mus /= max(1e-6, np.abs(mus).max())
        a[:len(mus)] += mus * 0.07
    except Exception as ex: print("[müzik]", ex)
    a = np.clip(a / max(1.0, np.abs(a).max() / 0.95), -1, 1)
    wavp = out + ".wav"
    with wave.open(wavp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out + ".v.mp4", "-i", wavp, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(out + ".v.mp4"); os.remove(wavp)
    print(f"SONUC {total / fps:.1f} sn, sonuçlar: {[(c['name'], c['kept']) for c in counts]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
