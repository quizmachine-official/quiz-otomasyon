"""Her akşam üretimden sonra GitHub'da açılan önizleme notunun metnini yazar (telefona bildirim olarak gelir).
Kullanım: python -m quiz.preview_issue 2026-12-10 > body.md
"""
import json, os, sys
from datetime import datetime

KIND = {"video": "Uzun video", "short": "Shorts", "reel": "Reel", "story": "Story", "carousel": "Carousel"}
LV = {"easy": "Kolay", "medium": "Orta", "hard": "Zor", "expert": "Uzman"}

def main(day, base="out"):
    d = os.path.join(base, day)
    m = json.load(open(os.path.join(d, "manifest.json")))
    out = []
    sets = {}
    for lang in ("tr", "en"):
        p = os.path.join(d, f"{day}_{lang}_set.json")
        if os.path.exists(p):
            sets[lang] = json.load(open(p))
    tr = sets.get("tr", {}); en = sets.get("en", {})
    out.append("## " + " / ".join(x for x in (tr.get("title"), en.get("title")) if x) + "\n")
    out.append("Her şey saatinde **otomatik** yayınlanacak. Bu günü durdurmak için bu nota **iptal** yazın "
               "(YouTube'daki zamanlanmış videolar silinir, Instagram paylaşımları yapılmaz).\n")
    for lang, flag in (("tr", "🇹🇷 Quiz Makinesi"), ("en", "🌍 Quiz Machine")):
        es = [e for e in m["entries"] if e["channel"] == lang]
        if not es:
            continue
        out.append(f"### {flag}")
        for e in sorted(es, key=lambda e: e["publish_at"]):
            t = datetime.fromisoformat(e["publish_at"]).strftime("%d.%m %H:%M")
            what = KIND.get(e["kind"], e["kind"]) + (f" ({LV[e['level']]})" if e.get("level") else "")
            extra = f": {e['title']}" if e["platform"] == "youtube" and e["kind"] == "video" else ""
            out.append(f"- `{t}` {'YouTube' if e['platform'] == 'youtube' else 'Instagram'} · {what}{extra}")
        out.append("")
    if tr.get("questions"):
        out.append("<details><summary>Türkçe sorular ve cevaplar</summary>\n")
        for i, q in enumerate(tr["questions"], 1):
            out.append(f"{i}. {q['q']} → **{q['opts'][q['a']]}**")
        out.append("\n</details>")
    if m.get("warnings"):
        out.append("\n⚠️ Uyarılar: " + "; ".join(m["warnings"]))
    print("\n".join(out))

if __name__ == "__main__":
    main(sys.argv[1], *(sys.argv[2:3]))
