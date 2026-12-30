"""30 Ara: yayın kodundaki video_url yolunun yayınsız testi (geçici sürüm eki + kapsayıcı + silme)."""
import sys
from quiz.publish import instagram as IG
for p in sys.argv[1:]:
    try:
        cid = IG._video("tr", p, "REELS", "test")
        print("SONUÇ", p, IG._sure(p), "sn → İŞLENDİ (yayınlanmadı)", cid)
    except Exception as e: print("SONUÇ", p, "HATA", str(e)[:200])
    finally:
        while IG._GECICI: IG._gecici_sil(IG._GECICI.pop())
