"""YouTube kapak görseli şablonu (1280x720).
Kullanım: python3 thumb.py "ÜST SATIR" "BÜYÜK SATIR" "ALT ROZET" out.png
Örnek:    python3 thumb.py "GENEL KÜLTÜR" "10 SORU" "KOLAYDAN ZORA" kapak.png
"""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np
import os

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda p: os.path.join(HERE, "..", "..", "assets", p)
W, H = 1280, 720
ORANGE, ORANGE_D, NAVY, WHITE = (255, 107, 26), (201, 71, 10), (11, 27, 77), (255, 255, 255)
F = lambda s: ImageFont.truetype(A("Outfit-Bold.ttf"), s)

def fit(d, text, max_w, start):
    s = start
    while d.textlength(text, font=F(s)) > max_w and s > 20:
        s -= 2
    return F(s)

def main(top, big, badge, out):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(np.hypot(xx - 900, yy - 300) / 1100, 0, 1)[..., None]
    arr = np.array((255, 150, 80), np.float32) * (1 - k) + np.array(ORANGE_D, np.float32) * k
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.text((1080, -150), "?", font=F(520), fill=(255, 255, 255, 40))
    img.alpha_composite(ov)

    # maskot: lacivert disk + beyaz çerçeve, turuncu zeminden ayrışsın
    cx, cy, R = 1010, 380, 255
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((cx - R + 10, cy - R + 20, cx + R + 10, cy + R + 20), fill=(80, 20, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(28)))
    dd = ImageDraw.Draw(img)
    dd.ellipse((cx - R, cy - R, cx + R, cy + R), fill=WHITE)
    dd.ellipse((cx - R + 14, cy - R + 14, cx + R - 14, cy + R - 14), fill=NAVY)
    ms = 2 * (R - 40)
    m = Image.open(A("mascot.png")).convert("RGBA").resize((ms, ms), Image.LANCZOS).rotate(-8, resample=Image.BICUBIC)
    img.alpha_composite(m, (cx - ms // 2, cy - ms // 2))
    d = ImageDraw.Draw(img)
    x = 60
    ft = fit(d, top, 680, 92)
    # metin gölgesi
    def stext(xy, t, f, fill, sh=(90, 25, 0, 160)):
        s = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(s).text((xy[0] + 6, xy[1] + 8), t, font=f, fill=sh)
        img.alpha_composite(s.filter(ImageFilter.GaussianBlur(6)))
        ImageDraw.Draw(img).text(xy, t, font=f, fill=fill)
    stext((x, 70), top, ft, WHITE)
    # büyük satır lacivert kutu içinde
    fb = fit(d, big, 640, 190)
    bw = d.textlength(big, font=fb); bb = d.textbbox((0, 0), big, font=fb)
    box = (x - 10, 200, x + bw + 50, 200 + (bb[3] - bb[1]) + 70)
    s = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(s).rounded_rectangle((box[0] + 8, box[1] + 12, box[2] + 8, box[3] + 12), 36, fill=(90, 25, 0, 150))
    img.alpha_composite(s.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, 36, fill=NAVY)
    d.text((x + 20, 200 + 35 - bb[1]), big, font=fb, fill=WHITE)
    # rozet
    fbd = F(44)
    tw = d.textlength(badge, font=fbd)
    y = box[3] + 40
    d.rounded_rectangle((x - 10, y, x + tw + 50, y + 76), 38, fill=WHITE)
    d.text((x + 20, y + 12), badge, font=fbd, fill=ORANGE_D)
    img.convert("RGB").save(out, quality=95)

if __name__ == "__main__":
    main(*sys.argv[1:5])
