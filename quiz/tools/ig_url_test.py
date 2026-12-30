"""30 Ara: Reels süre sınırı 'video_url' yöntemiyle de var mı? Videolar YÜKLENİR, işlenir, YAYINLANMAZ.
python -m quiz.tools.ig_url_test <url_taban> <sn,sn,...>   (dosyalar url_taban/test_<sn>.mp4)"""
import sys, time, requests
from quiz.publish import instagram as IG
base, secs = sys.argv[1], sys.argv[2].split(",")
uid, tok = IG._creds("tr")
for s in secs:
    url = f"{base}/test_{s}.mp4"
    try:
        cid = IG._post(f"{IG.HOST}/{IG.VER}/{uid}/media", tok, media_type="REELS", video_url=url)["id"]
        st = "?"
        for _ in range(30):
            time.sleep(15)
            r = requests.get(f"{IG.HOST}/{IG.VER}/{cid}", params={"fields": "status_code,status", "access_token": tok}, timeout=60).json()
            st = r.get("status_code")
            if st in ("FINISHED", "ERROR"): break
        print(f"SONUÇ {s} sn [video_url]: {st} {str(r.get('status',''))[:150]}")
    except Exception as ex:
        print(f"SONUÇ {s} sn [video_url]: HATA {ex!s:.200}")
