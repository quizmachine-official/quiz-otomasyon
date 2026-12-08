"""Kullanılmış soruların kaydı: aynı soru iki kez çıkmasın."""
import json, os, re, unicodedata
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "used_questions.jsonl")
STOP = set("bir ve ile hangi hangisi nedir kim kaç ne the a an of which what who is in to for on how many by olarak olan en".split())

def norm(text):
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9ıçğöşü ]", " ", t.replace("ı", "i"))
    return [w for w in t.split() if w not in STOP and len(w) > 1]

def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / max(1, len(a | b))

def load(lang=None):
    if not os.path.exists(DB):
        return []
    out = []
    with open(DB, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if lang is None or r.get("lang") == lang:
                out.append(r)
    return out

def is_duplicate(q, answer, used, threshold=0.6):
    """Soru metni + doğru cevap birlikte daha önce kullanılanlara çok benziyorsa True."""
    key = norm(q + " " + answer)
    return any(jaccard(key, norm(u["q"] + " " + u["answer"])) >= threshold for u in used)

def recent_summaries(lang, limit=250):
    """Üreticiye 'bunları sorma' diye verilecek kısa liste."""
    rows = load(lang)[-limit:]
    return [f'{r["q"]} → {r["answer"]}' for r in rows]

def record(S, day):
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with open(DB, "a", encoding="utf-8") as f:
        for q in S["questions"]:
            f.write(json.dumps({"date": str(day), "lang": S["lang"], "q": q["q"],
                                "answer": q["opts"][q["a"]]}, ensure_ascii=False) + "\n")
