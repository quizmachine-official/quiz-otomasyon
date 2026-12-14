"""Uzun video için iki sunuculu seslendirme metni ve sesleri.
host (erkek): soru + şıklar.  co (kadın): açılış, bölüm yorumları, cevap + açıklama, ilginç bilgi, kapanış."""
import os
from concurrent.futures import ThreadPoolExecutor

from quiz import tts

L = "ABCD"
TXT = {
    "tr": dict(first="Hadi başlıyoruz! Soru {n}.", q="Soru {n}.", ans="Ve doğru cevap... {l}, {o}!",
               intro="{bubble} Bugünün konusu: {title}. Her soruda beş saniyen var, hazırsan başlıyoruz!",
               outro="Kaç tane bildin? Puanını yorumlara yaz! Abone olmayı unutma, yarın yeni testle görüşmek üzere!"),
    "en": dict(first="Let's go! Question {n}.", q="Question {n}.", ans="And the answer is... {l}, {o}!",
               intro="{bubble} Today's topic: {title}. You get five seconds per question. Ready? Let's go!",
               outro="How many did you get? Drop your score in the comments! Subscribe, and see you tomorrow for a new quiz!"),
}


def script(S):
    """(anahtar, rol, metin) listesi."""
    lang = S["lang"]; T = TXT[lang]; out = []
    out.append(("intro", "co", T["intro"].format(bubble=S.get("intro_bubble") or "", title=S["title"]).strip()))
    seen = set()
    for i, q in enumerate(S["questions"]):
        lv = q.get("lvl")
        sb = (S.get("section_bubbles") or {}).get(lv)
        if lv not in seen:
            seen.add(lv)
            if sb:
                out.append((f"sec_{lv}", "co", sb))
        head = (T["first"] if i == 0 else T["q"]).format(n=i + 1)
        if q.get("bubble_ask"):
            head = f'{head} {q["bubble_ask"]}'
        opts = " ".join(f"{L[j]}, {o}." for j, o in enumerate(q["opts"]))
        out.append((f"q{i}", "host", f'{head} {q["q"]} {opts}'))
        a = T["ans"].format(l=L[q["a"]], o=q["opts"][q["a"]])
        if q.get("bubble_reveal"):
            a += " " + q["bubble_reveal"]
        if q.get("why"):
            a += " " + q["why"]
        out.append((f"a{i}", "co", a))
        if q.get("fact"):
            out.append((f"f{i}", "co", q["fact"]))
    out.append(("outro", "co", T["outro"]))
    return out


def narrate(S, workers=4, log=print):
    """Tüm sesleri üretir. Dönüş: (ses sözlüğü, süre sözlüğü). Hata olursa (None, None) — video sessiz üretilir."""
    if not (os.environ.get("GEMINI_TTS_KEY") or os.environ.get("GOOGLE_TTS_KEY")):
        log("[ses] anahtar yok, seslendirmesiz devam")
        return None, None
    items = script(S)
    try:
        with ThreadPoolExecutor(workers) as ex:
            res = list(ex.map(lambda it: tts.speak(it[2], S["lang"], it[1]), items))
    except Exception as e:
        log(f"[ses] seslendirme başarısız, seslendirmesiz devam: {e!s:.200}")
        return None, None
    vo = {k: x for (k, _, _), x in zip(items, res)}
    vod = {k: round(len(x) / tts.SR, 3) for k, x in vo.items()}
    log(f"[ses] {len(vo)} parça, toplam {sum(vod.values()) / 60:.1f} dk")
    return vo, vod
