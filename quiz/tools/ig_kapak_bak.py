"""Son Instagram paylaşımlarının kapaklarını indirir (yalnız okuma): python -m quiz.tools.ig_kapak_bak <kanal> <adet> <klasör>"""
import json, os, sys, requests
from quiz.publish import instagram as I

ch, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; os.makedirs(out, exist_ok=True)
uid, tok = I._creds(ch)
r = requests.get(f"{I.HOST}/{I.VER}/{uid}/media", params={"fields": "id,media_type,media_product_type,thumbnail_url,media_url,timestamp,permalink,caption",
                                                         "limit": n, "access_token": tok}, timeout=60).json()
rows = []
for i, m in enumerate(r.get("data", [])):
    url = m.get("thumbnail_url") or m.get("media_url")
    f = f"{i:02d}_{m.get('media_product_type','')}_{m['timestamp'][:16].replace(':','')}.jpg"
    if url and m.get("media_type") != "CAROUSEL_ALBUM" or url:
        try: open(os.path.join(out, f), "wb").write(requests.get(url, timeout=60).content)
        except Exception as e: f = f"HATA {e}"
    rows.append({"dosya": f, "tur": m.get("media_product_type"), "zaman": m.get("timestamp"), "link": m.get("permalink"), "yazi": (m.get("caption") or "")[:80]})
json.dump(rows, open(os.path.join(out, "liste.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(rows, ensure_ascii=False, indent=1))
