"""İkinci kontrol: üretilen her sorunun cevabını ayrı bir yapay zeka çağrısıyla doğrular.
Yanlış ya da şüpheli bulunan sorular yenisiyle değiştirilir, yeni sorular da tekrar kontrol edilir."""
import json
from . import ai, generate

SYSTEM = """You are a strict fact-checker for a trivia channel. For each question, independently decide whether
the marked answer is correct, the only correct option, and whether the explanation and fact card are accurate.
Be skeptical: flag anything you are not highly confident about. If a web search tool is available, use it for
anything uncertain. Also flag questions whose answer may change over time or is disputed.
Return ONLY JSON."""

def _payload(S, idxs=None):
    items = []
    for i, q in enumerate(S["questions"]):
        if idxs is not None and i not in idxs:
            continue
        items.append({"i": i, "q": q["q"], "opts": q["opts"], "marked": q["opts"][q["a"]],
                      "why": q.get("why", ""), "fact": q.get("fact", "")})
    return items

def check(S, model, web_search=False, idxs=None):
    user = f"""Language of the quiz: {S.get('lang')}
Check these questions:
{json.dumps(_payload(S, idxs), ensure_ascii=False, indent=1)}

Return: {{"results": [{{"i": n, "verdict": "ok|wrong|ambiguous|outdated|unsure", "fact_ok": true|false, "note": "short reason"}}]}}
Include every question."""
    R, _ = ai.ask_json(SYSTEM, user, model, max_tokens=8000, web_search=web_search)
    return {r["i"]: r for r in R.get("results", []) if isinstance(r.get("i"), int)}

def verify_and_fix(S, lang, theme, model, web_search=False, rounds=2, log=print):
    """Tüm seti kontrol eder; sorunlu soruları değiştirir; değişenleri tekrar kontrol eder."""
    res = check(S, model, web_search)
    for rnd in range(rounds + 1):
        bad = sorted(i for i, r in res.items() if r.get("verdict") != "ok")
        for i, r in res.items():  # sadece bilgi kartı hatalıysa kartı kaldır
            if r.get("verdict") == "ok" and r.get("fact_ok") is False:
                S["questions"][i].pop("fact", None)
        missing = [i for i in range(len(S["questions"])) if i not in res]
        bad = sorted(set(bad) | set(missing))
        if not bad:
            log(f"[doğrulama] {S['lang']}: 30/30 soru onaylandı")
            return S, []
        log(f"[doğrulama] {S['lang']}: {len(bad)} soru değiştiriliyor: " +
            "; ".join(f"{i + 1}: {res.get(i, {}).get('note', 'kontrol edilmedi')}" for i in bad))
        if rnd == rounds:
            return S, bad
        notes = "; ".join(f"Q{i + 1}: {res.get(i, {}).get('note', '')}" for i in bad)
        S = generate.replace_questions(S, bad, lang, theme, model, reason=notes)
        res.update(check(S, model, web_search, idxs=set(bad)))
    return S, bad
