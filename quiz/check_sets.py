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
        if errs:
            ok = False; print(f"✗ {p}"); [print("   -", e) for e in errs]
        else:
            print(f"✓ {p}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main(sys.argv[1:])
