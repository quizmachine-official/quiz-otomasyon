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
    d.text((x + 10, y + 30), (("KONU: " + q.get("konu_img", "")) if q.get("_konu") else (q.get("img") or ""))[:44], font=F(14), fill=(120, 220, 255) if q.get("_konu") else (180, 190, 220))
    d.text((x + 10, y + 276), (q.get("_credit") or "")[:52], font=F(13), fill=(150, 160, 190))
json.dump({str(i + 1): (q.get("_credit") or "").split(" — ")[0] for i, q in enumerate(S["questions"]) if q.get("_img")},
          open(sys.argv[2].replace(".jpg", "_dosyalar.json"), "w"), ensure_ascii=False, indent=1)
sheet.save(sys.argv[2], quality=85); open(sys.argv[2] + ".log", "w").write("\n".join(log))
# kapak önizlemesi: sistemin bu setle çizeceği gerçek kapak + kapak görseli bilgisi (elle onay için)
try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "render"))
    import thumb_pro
    KEYS = ("youtube_title", "thumb_top", "thumb_badge", "thumb_img", "thumb_style", "thumb_hook", "thumb_q", "thumb_vs", "thumb_img2",
            "thumb_sticker", "thumb_kart", "thumb_img_onay", "thumb_kicker", "thumb_dosya")
    S2 = dict(S); S2["meta"] = {k: S.get(k, (S.get("meta") or {}).get(k)) for k in KEYS}; S2.setdefault("lang", "en" if "_en" in sys.argv[1] else "tr")
    try:   # seri adı kapakta görünsün: tema takvimden
        import re, datetime
        from quiz import build_day as _B
        mm = re.search(r"(\d{4}-\d{2}-\d{2})_(tr|en)(_b)?", sys.argv[1])
        r = _B.calendar_row(datetime.date.fromisoformat(mm.group(1)), "b" if mm.group(3) else "")
        S2["theme"] = (r or {}).get("tr_theme" if mm.group(2) == "tr" else "en_theme") or ""
    except Exception as e:
        print("tema bulunamadı:", e)
    kp = sys.argv[2].replace(".jpg", "_kapak.jpg"); thumb_pro.make(S2, kp, S2["lang"])
    info = S2.get("_thumb_info") or {}
    open(kp + ".txt", "w").write("\n".join([f"stil: {info.get('style')}  kapak sorusu: {info.get('q')}",
                                            f"kapak görseli (thumb_img): {S.get('_thumb_credit') or 'YOK'}",
                                            f"ikinci görsel (thumb_img2): {S.get('_thumb_credit2') or '-'}",
                                            f"kullanılan fotoğraf: {info.get('photo')}"]))
    print("kapak önizlemesi:", kp, info)
except Exception as e:
    print("kapak önizlemesi çizilemedi:", e)
