"""Instagram'da belirli bir izleyici yorumuna kanal adına yanıt yazar (kullanıcının açık isteğiyle, elle tetiklenir).
Kullanım: python -m quiz.yorum_yanit --kanal tr --kullanici sample_9197 --icerik "Güney okyanusu" --yanit "..."
"""
import argparse, sys, requests
from quiz.publish import instagram as ig

ap = argparse.ArgumentParser()
ap.add_argument("--kanal", default="tr"); ap.add_argument("--kullanici", required=True)
ap.add_argument("--icerik", required=True); ap.add_argument("--yanit", required=True)
a = ap.parse_args()
uid, tok = ig._creds(a.kanal)
media = requests.get(f"{ig.HOST}/{ig.VER}/{uid}/media", params={"fields": "id,permalink", "limit": 25, "access_token": tok}, timeout=60).json().get("data", [])
hits = []
for m in media:
    cs = requests.get(f"{ig.HOST}/{ig.VER}/{m['id']}/comments", params={"fields": "id,text,username", "limit": 50, "access_token": tok}, timeout=60).json().get("data", [])
    hits += [(c, m) for c in cs if c.get("username", "").lower() == a.kullanici.lower() and a.icerik.lower() in c.get("text", "").lower()]
if len(hits) != 1:
    print(f"HATA: eşleşen yorum sayısı {len(hits)} (tam 1 olmalı); yanıt yazılmadı."); sys.exit(1)
c, m = hits[0]
r = requests.post(f"{ig.HOST}/{ig.VER}/{c['id']}/replies", data={"message": a.yanit, "access_token": tok}, timeout=60).json()
if "error" in r:
    print("HATA:", r["error"].get("message")); sys.exit(1)
print(f"Yanıt yazıldı: @{c['username']}: {c['text']!r} → {r.get('id')} ({m['permalink']})")
