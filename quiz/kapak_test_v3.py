"""v3 kapak sistemini gerçek setlerle dener (görseller indirilir, Claude görsel denetimi kapalı)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
import thumb_pro
from quiz import build_day, images
OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)
TESTS = [
    ("2026-12-28_tr_b", "tr", {}), ("2026-12-29_tr", "tr", {}), ("2026-12-30_tr_b", "tr", {}), ("2026-12-29_en", "en", {}),
    ("2026-12-22_tr", "tr", {"thumb_style": "buyutec", "thumb_hook": ["BU YEMEK", "NEREDEN?"], "thumb_q": 25, "thumb_sticker": "ŞAŞIRACAKSIN!"}),
    ("2026-12-23_tr_b", "tr", {"thumb_style": "vs", "thumb_vs": ["Fransa", "Rusya"], "thumb_img": "Eiffel Tower", "thumb_img2": "Saint Basil's Cathedral", "thumb_q": 30, "thumb_sticker": "EN ZOR SORU!"}),
    ("2026-12-25_tr", "tr", {"thumb_style": "premium", "thumb_hook": ["KUTUPLARI NE KADAR", "TANIYORSUN?"], "thumb_q": 7}),
    ("2026-12-26_tr_b", "tr", {"thumb_style": "skor", "thumb_hook": ["HESAP MAKİNESİ", "YASAK!"]}),
]
for f, lang, o in TESTS:
    try:
        G = json.load(open(f"sets/{f}.json", encoding="utf-8")); G.update(o)
        S = build_day.assemble(G, lang, "genel", G.get("screen_title") or "")
        images.attach(S, "/tmp/kt_cache", log=print)
        out = f"{OUT}/v3_{f}.jpg"; thumb_pro.make(S, out, lang)
        print("KAPAK", f, S.get("_thumb_info"), "| kapak görseli:", S.get("_thumb_credit"), "|", S.get("_thumb_credit2"))
    except Exception as e:
        import traceback; traceback.print_exc(); print("HATA", f, e)
