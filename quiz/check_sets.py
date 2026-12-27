"""Haftalık yazılan soru setlerini denetler (biçim, uzunluk, tekrar).
Kullanım: python -m quiz.check_sets sets/2026-12-14_tr.json sets/2026-12-14_en.json ...
Çıkış kodu 0 = hepsi geçerli."""
import json, os, sys
from . import db, generate

REQUIRED = ["screen_title", "intro_bubble", "section_bubbles", "score_labels", "youtube_title", "youtube_intro",
            "tags", "thumb_top", "thumb_badge", "reel_caption", "carousel_caption", "questions",
            "reel_picks", "carousel_picks", "story_pick"]

def main(paths):
    ok = True
    week = {"tr": [], "en": []}
    for p in paths:
        lang = "en" if ("_en.json" in p or "_en_" in os.path.basename(p)) else "tr"
        try:
            G = json.load(open(p, encoding="utf-8"))
        except Exception as e:
            print(f"✗ {p}: JSON okunamadı: {e}"); ok = False; continue
        errs = [f"eksik alan: {k}" for k in REQUIRED if k not in G]
        errs += generate.check_set(G, lang)
        lv = [q.get("lvl") for q in G.get("questions", [])]
        if lv != generate.levels_for(len(lv)) or len(lv) not in (20, 30):
            errs.append("30 soru: 10 kolay / 10 orta / 6 zor / 4 uzman; 20 soru: 7 kolay / 6 orta / 4 zor / 3 uzman olmalı")
        nb = sum(bool(q.get("bubble_ask") or q.get("bubble_reveal")) for q in G.get("questions", []))
        nf = sum(bool(q.get("fact")) for q in G.get("questions", []))
        short = len(lv) == 20
        if not (4 if short else 5) <= nb <= 8: errs.append(f"Q-Bot yorumlu soru sayısı {nb} ({'4' if short else '5'}-8 olmalı)")
        if nf != (3 if short else 4): errs.append(f"bilgi kartı sayısı {nf} ({3 if short else 4} olmalı)")
        for q in G.get("questions", []):  # haftanın diğer setleriyle tekrar
            k = db.norm(q.get("q", "") + " " + str(q.get("opts", [""] * 4)[q.get("a", 0)] if isinstance(q.get("a"), int) else ""))
            if any(db.jaccard(k, o) >= 0.6 for o in week[lang]):
                errs.append(f"haftanın başka bir setiyle tekrar: {q.get('q')}")
            week[lang].append(k)
        qs = G.get("questions") or []
        noimg = [i + 1 for i, q in enumerate(qs) if not (q.get("img") or "").strip()]
        if noimg: errs.append(f"görsel aramasız (img) sorular: {noimg} — her soruya farklı bir img yazılmalı")
        imgs = [q.get("img", "").strip().lower() for q in qs if q.get("img")]
        if len(imgs) - len(set(imgs)) > 2: errs.append("img aramalarının çoğu tekrar ediyor; her soruya ayrı görsel seç")
        if not (G.get("thumb_img") or (G.get("meta") or {}).get("thumb_img")): errs.append("thumb_img (kapak görseli) eksik")
        st = G.get("thumb_style")
        if st is not None and st not in ("kart", "buyutec", "vs", "premium", "skor") and not str(st).startswith("spor") \
                and st not in ("film", "muzik", "bilim", "tarih", "edebiyat"):
            errs.append(f"thumb_style geçersiz: {st} (kart | buyutec | vs | premium | skor)")
        hk = G.get("thumb_hook")
        if hk is not None and not (isinstance(hk, list) and 1 <= len(hk) <= 2 and all(isinstance(x, str) and 0 < len(x) <= 20 for x in hk)):
            errs.append("thumb_hook 1–2 satırlık liste olmalı, satır başına en fazla 20 karakter")
        tq = G.get("thumb_q")
        if tq is not None and not (isinstance(tq, int) and 1 <= tq <= len(qs)): errs.append(f"thumb_q geçersiz: {tq}")
        if st == "vs" and not (isinstance(G.get("thumb_vs"), list) and len(G["thumb_vs"]) == 2 and G.get("thumb_img2")):
            errs.append("vs kapağı için thumb_vs (iki ad) ve thumb_img2 gerekli")
        if G.get("thumb_sticker") and len(G["thumb_sticker"]) > 26: errs.append("thumb_sticker en fazla 26 karakter")
        if errs:
            ok = False; print(f"✗ {p}"); [print("   -", e) for e in errs]
        else:
            print(f"✓ {p}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main(sys.argv[1:])
