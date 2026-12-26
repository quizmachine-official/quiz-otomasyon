"""Günün soru setini Claude API ile üretir, kurallara göre denetler ve gerekirse sorunlu soruları yeniletir."""
import json, re, os, random
from collections import Counter
from . import ai, db

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = ["easy"] * 10 + ["medium"] * 10 + ["hard"] * 6 + ["expert"] * 4
LEVELS_20 = ["easy"] * 7 + ["medium"] * 6 + ["hard"] * 4 + ["expert"] * 3  # dar konulu seriler için kısa format


def levels_for(n):
    """Soru sayısına göre seviye dizisi (20 ya da 30 soru)."""
    return LEVELS_20 if n <= 20 else LEVELS
LANG_NAME = {"tr": "Türkçe", "en": "English"}
CHANNEL_NAME = {"tr": "Quiz Makinesi (Türk izleyiciler)", "en": "Quiz Machine (global, English-speaking audience)"}

SYSTEM = """You are the head writer of a popular trivia YouTube channel. You write original, surprising,
100% accurate multiple-choice questions. Your output is published automatically, so accuracy matters more than anything.

HARD RULES
- Only stable, well-documented facts. NO numbers or records that change over time (populations, "current" holders,
  latest records, prices, recent events after 2024). NO contested facts (e.g. "longest river").
- Exactly ONE option is correct; the other three must be plausible but clearly wrong.
- Avoid clichés every quiz channel uses (a list is given). Prefer "I didn't know that!" facts.
- No politics, no religion-based controversy, nothing offensive, nothing about living private persons.
- Questions must be answerable from general knowledge; no trick wording.
- Lengths: question ≤ 80 characters, each option ≤ 26 characters, explanation ("why") ≤ 85 characters,
  facts ≤ 105 characters. Write everything in the requested language with correct spelling and diacritics.
- Difficulty: 10 easy, 10 medium, 6 hard, 4 expert, in that order.
- Do not put the answer inside the question. Vary the topics inside the theme.

Return ONLY JSON."""

SCHEMA_HINT = """JSON format:
{
 "screen_title": "SHORT UPPERCASE TITLE, max 22 chars, e.g. 'COĞRAFYA TESTİ' / 'GEOGRAPHY QUIZ'",
 "intro_bubble": "mascot greeting, max 50 chars",
 "section_bubbles": {"easy": "...", "medium": "...", "hard": "...", "expert": "..."},   // each max 38 chars
 "score_labels": ["for 0-10", "for 11-20", "for 21-26", "for 27-30"],                    // themed, max 24 chars each
 "youtube_title": "max 70 chars, catchy, one emoji at the end",
 "youtube_intro": "1-2 sentence description opening, mention 2-3 topics from the questions",
 "tags": ["8-12 search tags"],
 "thumb_top": "1-2 WORDS UPPERCASE, max 16 chars",
 "thumb_badge": "UPPERCASE badge, max 24 chars",
 "reel_caption": "Instagram/Shorts caption, 1-2 lines + 4 hashtags",
 "carousel_caption": "Instagram carousel caption, 1-2 lines + 4 hashtags",
 "questions": [
   {"q": "...", "opts": ["A","B","C","D"], "a": 0-3, "why": "short explanation",
    "lvl": "easy|medium|hard|expert",
    "bubble_ask": "OPTIONAL mascot line shown while thinking (max 40 chars)",
    "bubble_reveal": "OPTIONAL mascot reaction after the answer (max 40 chars)",
    "fact": "OPTIONAL 'did you know' fact card (max 105 chars)"}
 ],
 "reel_picks": [4 indices of the most surprising questions, the last one should be hard],
 "carousel_picks": [5 indices],
 "story_pick": index of a fun easy/medium question
}
- Exactly 30 questions.
- Mascot ("Q-Bot", a friendly robot): comments on ONLY 6-8 questions in total (ask and/or reveal), witty and specific
  to that question, never generic filler. The first and last question should have one.
- Exactly 4 questions have a "fact" (spread across the video)."""

def _cliches():
    p = os.path.join(ROOT, "data", "kliseler.txt")
    return [l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")]

def build_prompt(lang, theme, special, series, extra=""):
    used = db.recent_summaries(lang, 250)
    return f"""Language: {LANG_NAME[lang]}
Channel: {CHANNEL_NAME[lang]}
Series: {series}
Theme of today's 30-question quiz: {theme}
{('Special day: ' + special) if special else ''}
{extra}

Clichés to AVOID (do not ask these, even reworded):
{chr(10).join('- ' + c for c in _cliches())}

Questions already used on this channel (do NOT repeat or closely rephrase):
{chr(10).join('- ' + u for u in used) if used else '- (none yet)'}

{SCHEMA_HINT}"""

# ---------- kural denetimi (kod tarafı) ----------
def check_set(S, lang):
    """Biçim hatalarını listeler; boş liste = sorun yok."""
    errs = []
    qs = S.get("questions", [])
    if len(qs) not in (20, 30):
        errs.append(f"20 ya da 30 soru olmalı, {len(qs)} soru var")
    used = db.load(lang)
    seen = []
    for i, q in enumerate(qs):
        p = f"soru {i + 1}"
        if not isinstance(q.get("opts"), list) or len(q["opts"]) != 4:
            errs.append(f"{p}: 4 şık yok"); continue
        if not isinstance(q.get("a"), int) or not 0 <= q["a"] <= 3:
            errs.append(f"{p}: cevap indeksi geçersiz"); continue
        if len(set(o.strip().lower() for o in q["opts"])) < 4:
            errs.append(f"{p}: şıklar tekrar ediyor")
        if len(q.get("q", "")) > 95: errs.append(f"{p}: soru çok uzun")
        if any(len(o) > 32 for o in q["opts"]): errs.append(f"{p}: şık çok uzun")
        if len(q.get("why", "")) > 110: errs.append(f"{p}: açıklama çok uzun")
        if q.get("fact") and len(q["fact"]) > 130: errs.append(f"{p}: bilgi kartı çok uzun")
        ans = q["opts"][q["a"]]
        if db.is_duplicate(q["q"], ans, used): errs.append(f"{p}: daha önce kullanılmış soruya çok benziyor")
        key = db.norm(q["q"] + " " + ans)
        if any(db.jaccard(key, k) >= 0.6 for k in seen): errs.append(f"{p}: set içinde tekrar")
        seen.append(key)
    return errs

# Outfit yazı tipinde olmayan karakterler (kutu □ olarak görünür): üst simgeler ⁰⁵⁶⁷⁸⁹, alt simgeler, √ π ≈ ≠ ≤ ≥ ∞ ⅓
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_NOGLYPH = set("⁰⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉√π∞≈≠≤≥⅓⅔")
def glyph_fix(t, lang):
    """Yazı tipinde olmayan matematik simgelerini okunur yazıya çevirir (videoda/görselde kutu çıkmasın)."""
    if not isinstance(t, str) or not any(c in _NOGLYPH for c in t): return t
    tr = lang == "tr"
    t = re.sub(r"(\d+)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: f"{m[1]} üzeri {m[2].translate(_SUP)}" if tr else f"{m[1]} to the power of {m[2].translate(_SUP)}", t)
    for a, b_tr, b_en in [("√", "karekök ", "square root of "), ("π", "pi", "pi"), ("≈", "yaklaşık", "approx."), ("≠", "eşit değil", "is not"),
                          ("≤", "küçük eşit", "<="), ("≥", "büyük eşit", ">="), ("∞", "sonsuz", "infinity"), ("⅓", "1/3", "1/3"), ("⅔", "2/3", "2/3")]:
        t = t.replace(a, b_tr if tr else b_en)
    return t.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))

def normalize(S, lang=None):
    """Seviyeleri sabitler, yorum ve bilgi kartı sayısını sınırlar, cevap harflerini dengeli karıştırır."""
    lang = lang or S.get("lang") or "tr"
    for q in S["questions"]:
        for k, v in list(q.items()):
            if k in ("img", "thumb_img", "emoji"): continue
            if isinstance(v, str): q[k] = glyph_fix(v, lang)
            elif isinstance(v, list): q[k] = [glyph_fix(x, lang) for x in v]
    qs = S["questions"][:30]
    if 20 <= len(qs) < 30: qs = qs[:20]
    LV = levels_for(len(qs)); n = len(qs)
    for q, lvl in zip(qs, LV):
        q["lvl"] = lvl
    # en fazla 8 yorumlu soru, en fazla 4 bilgi kartı
    commented = [i for i, q in enumerate(qs) if q.get("bubble_ask") or q.get("bubble_reveal")]
    for i in commented[8:]:
        qs[i].pop("bubble_ask", None); qs[i].pop("bubble_reveal", None)
    facts = [i for i, q in enumerate(qs) if q.get("fact")]
    for i in facts[4:]:
        qs[i].pop("fact", None)
    # cevap harfi dengesi (sayısal şıklar sıralı kalır)
    for seed in range(300):
        rng = random.Random(seed); orders = []
        for q in qs:
            o = list(range(4))
            if not all(str(x)[:1].isdigit() for x in q["opts"]): rng.shuffle(o)
            orders.append(o)
        cnt = Counter(o.index(q["a"]) for o, q in zip(orders, qs))
        if max(cnt.values()) <= (9 if n > 20 else 6): break
    for o, q in zip(orders, qs):
        q["opts"] = [q["opts"][i] for i in o]; q["a"] = o.index(q["a"])
    S["questions"] = qs
    # seçim indekslerini sınırla
    S["reel_picks"] = [i for i in S.get("reel_picks", []) if 0 <= i < n][:4] or ([7, 14, 21, 26] if n > 20 else [5, 10, 14, 18])
    S["carousel_picks"] = [i for i in S.get("carousel_picks", []) if 0 <= i < n][:5] or ([3, 9, 15, 21, 27] if n > 20 else [2, 6, 10, 14, 18])
    sp = S.get("story_pick", 2)
    S["story_pick"] = sp if isinstance(sp, int) and 0 <= sp < n and sp not in S["reel_picks"] else 2
    return S

def generate(lang, theme, special, series, model):
    """Tam set üretir; biçim hatası varsa hataları geri besleyerek en fazla 3 kez dener."""
    extra = ""
    for attempt in range(3):
        S, _ = ai.ask_json(SYSTEM, build_prompt(lang, theme, special, series, extra), model, max_tokens=16000)
        errs = check_set(S, lang)
        if not errs:
            return normalize(S, lang)
        if len(errs) <= 4 and len(S.get("questions", [])) == 30:
            bad = sorted({int(e.split(":")[0].split()[1]) - 1 for e in errs if e.startswith("soru ")})
            if bad:
                S = replace_questions(S, bad, lang, theme, model, reason="; ".join(errs))
                if not check_set(S, lang):
                    return normalize(S, lang)
        extra = "PREVIOUS ATTEMPT HAD THESE PROBLEMS, FIX THEM:\n" + "\n".join(errs[:20])
    raise RuntimeError("Geçerli soru seti üretilemedi: " + "; ".join(errs[:5]))

REPLACE_SYSTEM = SYSTEM + "\nYou are replacing a few questions in an existing quiz."

def replace_questions(S, idxs, lang, theme, model, reason=""):
    """Belirtilen sorular yerine aynı seviyede yeni sorular yazdırır."""
    keep = [q["q"] for i, q in enumerate(S["questions"]) if i not in idxs]
    need = [{"index": i, "lvl": LEVELS[i]} for i in idxs]
    user = f"""Language: {LANG_NAME[lang]}. Theme: {theme}.
Write {len(idxs)} NEW replacement questions for these slots: {json.dumps(need)}.
Reason the old ones were rejected: {reason}
They must not overlap with these questions already in the quiz:
{chr(10).join('- ' + k for k in keep)}
Already used on the channel (avoid): {json.dumps(db.recent_summaries(lang, 120), ensure_ascii=False)}
Return JSON: {{"questions": [{{"index": n, "q": "...", "opts": [4], "a": 0-3, "why": "..."}}]}}"""
    R, _ = ai.ask_json(REPLACE_SYSTEM, user, model, max_tokens=4000)
    for r in R.get("questions", []):
        i = r.get("index")
        if i in idxs and isinstance(r.get("opts"), list) and len(r["opts"]) == 4 and isinstance(r.get("a"), int):
            # yeni soru eski sorunun bilgi kartını ve Q-Bot yorumunu taşımaz
            S["questions"][i] = {"q": r["q"], "opts": r["opts"], "a": r["a"], "why": r.get("why", ""), "lvl": LEVELS[i]}
    return S
