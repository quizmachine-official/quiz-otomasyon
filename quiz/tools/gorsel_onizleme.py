"""Bir setin görsellerini indirip uygunluk kontrolünden geçirir ve tek bir temas sayfası (contact sheet) üretir:
her kutuda soru no, cevap, görsel ve Commons dosya adı. Kullanım: python -m quiz.tools.gorsel_onizleme sets/X.json out.jpg"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
from quiz import images, generate

S = generate.normalize(json.load(open(sys.argv[1], encoding="utf-8"))) if hasattr(generate, "normalize") else json.load(open(sys.argv[1]))
log = []; images.attach(S, "/tmp/gorsel_cache", log=lambda *a: (print(*a), log.append(" ".join(map(str, a)))))
F = lambda s: ImageFont.truetype("assets/Outfit-Bold.ttf", s)
cw, ch, cols = 420, 330, 5; rows = (len(S["questions"]) + cols - 1) // cols
sheet = Image.new("RGB", (cw * cols, ch * rows + 10), (20, 24, 40)); d = ImageDraw.Draw(sheet)
for i, q in enumerate(S["questions"]):
    x, y = (i % cols) * cw, (i // cols) * ch
    ans = q["opts"][q["a"]] if isinstance(q.get("a"), int) else q.get("a")
    if q.get("_img"):
        try:
            im = Image.open(q["_img"]).convert("RGB"); im.thumbnail((cw - 20, 220)); sheet.paste(im, (x + 10, y + 50))
        except Exception as e: d.text((x + 10, y + 100), str(e)[:40], font=F(16), fill=(255, 80, 80))
    else: d.text((x + 10, y + 100), "GÖRSEL YOK", font=F(24), fill=(255, 80, 80))
    d.text((x + 10, y + 6), f"{i + 1}. {ans}"[:34], font=F(22), fill=(255, 200, 60))
    d.text((x + 10, y + 30), (q.get("img") or "")[:44], font=F(14), fill=(180, 190, 220))
    d.text((x + 10, y + 276), (q.get("_credit") or "")[:52], font=F(13), fill=(150, 160, 190))
sheet.save(sys.argv[2], quality=85); open(sys.argv[2] + ".log", "w").write("\n".join(log))
