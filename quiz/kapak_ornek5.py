"""Soru kartlı kapaklara clickbait süsleri (deneme): kırmızı halka ve ok, çıkartma etiketi, ünlemler, daha canlı renk."""
import os, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro as T
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from quiz.kapak_ornek4 import foto, buyutec, premium, vs, W, H
from quiz.kapak_ornek3 import kart
OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)
RED = (232, 28, 36, 255); WHITE = (255, 255, 255, 255); INK = (12, 12, 18, 255)


def _shadowed(im, g, off=(4, 7), blur=7, a=170):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.paste((0, 0, 0, a), off, g.getchannel("A")); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); im.alpha_composite(g)


def ring(im, box, w=9):
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    for k in range(3): d.ellipse((box[0] - k * 4, box[1] + k * 3, box[2] + k * 3, box[3] - k * 2), outline=RED, width=w)
    _shadowed(im, g)


def arrow(im, a, b, w=18):
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g); ang = math.atan2(b[1] - a[1], b[0] - a[0]); L = 48
    mid = ((a[0] + b[0]) / 2 + 40 * math.sin(ang), (a[1] + b[1]) / 2 - 40 * math.cos(ang))
    pts = [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * mid[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * mid[1] + t * t * b[1]) for t in [i / 30 for i in range(28)]]
    d.line(pts, fill=RED, width=w, joint="curve")
    e = pts[-1]; ang = math.atan2(b[1] - e[1], b[0] - e[0])
    d.polygon([b, (b[0] - L * math.cos(ang - .5), b[1] - L * math.sin(ang - .5)), (b[0] - L * math.cos(ang + .5), b[1] - L * math.sin(ang + .5))], fill=RED)
    _shadowed(im, g)


def sticker(im, cx, cy, text, rot=-8, size=34, fill=RED, ink=WHITE):
    f = T.anton(size); tw = ImageDraw.Draw(im).textlength(text, font=f); w, h = int(tw + 60), int(size * 1.7)
    t = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), 14, fill=fill, outline=WHITE, width=5)
    d.text((20 + w / 2, 20 + h / 2 + 2), text, font=f, fill=ink, anchor="mm")
    t = t.rotate(rot, Image.BICUBIC, expand=True); g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g.alpha_composite(t, (int(cx - t.width / 2), int(cy - t.height / 2))); _shadowed(im, g)


def bang(im, x, y, rot, size=110, col=(255, 214, 0, 255)):
    t = Image.new("RGBA", (180, 230), (0, 0, 0, 0)); ImageDraw.Draw(t).text((50, 0), "!", font=T.anton(size), fill=col, stroke_width=7, stroke_fill=INK)
    t = t.rotate(rot, Image.BICUBIC, expand=True); g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g.alpha_composite(t, (x, y)); _shadowed(im, g)


def punch(im):
    rgb = im.convert("RGB"); rgb = ImageEnhance.Color(rgb).enhance(1.18); rgb = ImageEnhance.Contrast(rgb).enhance(1.06); return rgb.convert("RGBA")


if __name__ == "__main__":
    mole = foto("Mole poblano", ("mole",)); au = foto("Aurora borealis", ("aurora",))
    e = foto("Eiffel Tower", ("eiffel",)); sb = foto("Saint Basil's Cathedral", ("basil",))

    im = punch(buyutec(mole))
    sticker(im, 1130, 70, "ŞAŞIRACAKSIN!", rot=8); arrow(im, (640, 650), (735, 610)); bang(im, 560, 150, 12, 120)
    im.convert("RGB").save(f"{OUT}/cb_buyutec.jpg", quality=94)

    im = punch(premium(au))
    sticker(im, 760, 360, "KOLAY MI SANDIN?", rot=-6); arrow(im, (760, 410), (815, 520), 16)
    im.convert("RGB").save(f"{OUT}/cb_premium.jpg", quality=94)

    im = punch(vs(e, sb))
    sticker(im, 640, 52, "EN ZOR SORU!", rot=-4, size=36); ring(im, (408, 562, 872, 676), 7); bang(im, 1150, 420, -10, 120); bang(im, 40, 420, 10, 120)
    im.convert("RGB").save(f"{OUT}/cb_vs.jpg", quality=94)

    p = f"{OUT}/_k.jpg"; kart(mole, "gece", p); im = punch(Image.open(p).convert("RGBA")); os.remove(p)
    ring(im, (735, 150, 1150, 330)); arrow(im, (600, 300), (725, 245)); sticker(im, 1100, 60, "BUNU KİMSE TAHMİN ETMEZ!", rot=5, size=28)
    im.convert("RGB").save(f"{OUT}/cb_kart.jpg", quality=94)
    print("tamam")
