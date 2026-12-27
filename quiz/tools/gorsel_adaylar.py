"""Her soru için Commons aday fotoğraflarını (yapay zekâ denetimi olmadan, yalnız kalite süzgeci) indirir ve soru başına
bir temas sayfası çizer; insan/Claude bakıp `img_dosya` seçer. Kullanım: python -m quiz.tools.gorsel_adaylar sets/X.json out_dir [soru noları]"""
import json, os, sys, time
from PIL import Image, ImageDraw, ImageFont
from quiz import images

S = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
only = {int(x) for x in sys.argv[3].split(",")} if len(sys.argv) > 3 and sys.argv[3] else None
F = lambda s: ImageFont.truetype("assets/Outfit-Bold.ttf", s)
cache = "/tmp/aday_cache"; res = {}
konu = os.environ.get("KONU") == "1"   # görseli olmayan sorular için konu fotoğrafı adayları
if konu:
    jobs = [(i, dict(q, img=q.get("konu_img"))) for i, q in enumerate(S["questions"]) if q.get("konu_img") and not q.get("img_dosya") and (not only or i + 1 in only)]
else:
    jobs = [(i, q) for i, q in enumerate(S["questions"]) if (not only or i + 1 in only)]
if S.get("thumb_img") and (not only) and not konu: jobs.append((-1, {"q": "KAPAK", "img": S["thumb_img"], "opts": ["-"], "a": 0}))
for i, q in jobs:
    qs = ([q.get("img")] + [a for a in images._alt_queries(q.get("img") or "") if len(a.split()) > 1] if q.get("img") else []) + list(q.get("konu_alt") or [])
    ans = q["opts"][q["a"]] if isinstance(q.get("a"), int) else q.get("a")
    extra = q.get("img_ara") or []
    qs = list(dict.fromkeys([x for x in extra + qs if x]))
    cands, seen = [], set()
    for cq in qs:
        for c in images.candidates(cq, k=6):
            if c["title"] in seen: continue
            seen.add(c["title"])
            try: c = images.download(c, cache)
            except Exception: continue
            if images.quality(c["path"], c, log=lambda *a: None): cands.append(c)
            if len(cands) >= 8: break
        if len(cands) >= 8: break
    if len(cands) < 8:   # Openverse'ten de aday ekle
        for c in images.openverse(q.get("img") or "", k=8):
            if c["title"] in seen: continue
            seen.add(c["title"])
            try: c = images.download(c, cache)
            except Exception: continue
            if images.quality(c["path"], c, log=lambda *a: None): cands.append(c)
            if len(cands) >= 8: break
        time.sleep(0.5)
    tw, th = 400, 250; sheet = Image.new("RGB", (4 * tw, 60 + 2 * (th + 40)), (20, 24, 40)); d = ImageDraw.Draw(sheet)
    d.text((10, 8), f"{i + 1 if i >= 0 else 'KAPAK'}. {q['q']}"[:110], font=F(22), fill=(255, 255, 255))
    d.text((10, 34), f"cevap: {ans} | arama: {q.get('img')}"[:120], font=F(16), fill=(255, 200, 60))
    for k, c in enumerate(cands):
        x, y = (k % 4) * tw, 60 + (k // 4) * (th + 40)
        im = Image.open(c["path"]).convert("RGB"); im.thumbnail((tw - 10, th)); sheet.paste(im, (x + 5, y))
        d.rectangle((x + 5, y, x + 45, y + 32), fill=(255, 122, 26)); d.text((x + 14, y + 2), str(k), font=F(24), fill=(255, 255, 255))
        d.text((x + 5, y + th + 4), c["title"].replace("File:", "")[:46], font=F(13), fill=(190, 200, 230))
    name = f"q{i + 1:02d}" if i >= 0 else "kapak"
    sheet.save(os.path.join(out, name + ".jpg"), quality=82)
    res[name] = [c["title"].replace("File:", "") for c in cands]
    print(name, len(cands))
json.dump(res, open(os.path.join(out, "adaylar.json"), "w"), ensure_ascii=False, indent=1)
