"""Uzun video için iki sunuculu seslendirme metni ve sesleri.
host (erkek): soru + şıklar.  co (kadın): açılış, bölüm yorumları, cevap + açıklama, ilginç bilgi, kapanış."""
import os
from concurrent.futures import ThreadPoolExecutor

from quiz import tts

L = "ABCD"
SHORT = {
    "tr": dict(hook_lv="{lv} seviye turu! {n} soru geliyor.", hook="{n} soru geliyor! Sonuncusu çok zor, hazır mısın?",
               ans="Cevap: {o}!", fin="Sence cevap ne? Yorumlara yaz!", open="Bunun cevabı kanaldaki tam videoda! Tahminini yorumlara yaz.",
               end="{total} sorunun tamamı kanalda! Skorunu yorumlara yaz!",
               lad_hook="{t} {n} basamak! Bakalım {w} kaç yapacaksın?",
               lad_end="{w} kaç yaptın? Yorumlara yaz! Testin tamamı YouTube kanalımızda.",
               ig_end="{w} kaç yaptın? Skorunu yorumlara yaz, her gün yeni test için takip et!",
               fast_hook="Kolaydan imkansıza {n} basamak! Hazır mısın?", fast_end="{w} kaç yaptın? Yorumlara yaz, takip et!",
               step={"easy": "Kolay!", "medium": "Orta!", "hard": "Zor!", "expert": "Uzman!", "impossible": "Ve İMKANSIZ!"}),
    "en": dict(hook_lv="{lv} level round! {n} questions coming up.", hook="{n} questions coming up! The last one is tough, ready?",
               ans="It's {o}!", fin="What's your answer? Drop it in the comments!", open="The answer is in the full quiz on YouTube! Drop your guess in the comments.",
               end="All {total} questions are on the channel! Drop your score in the comments!",
               lad_hook="{t}, {n} steps! How many will you get?",
               lad_end="How many out of {n}? Tell us in the comments! The full quiz is on our YouTube channel.",
               ig_end="How many out of {n}? Drop your score in the comments, and follow for a new quiz every day!",
               fast_hook="{n} steps, easy to impossible! Ready?", fast_end="How many out of {n}? Comment and follow!",
               step={"easy": "Easy!", "medium": "Medium!", "hard": "Hard!", "expert": "Expert!", "impossible": "And IMPOSSIBLE!"}),
}

TXT = {
    "tr": dict(first="Hadi başlıyoruz! Soru {n}.", q="Soru {n}.", ans="Ve doğru cevap... {l}, {o}!",
               intro="{bubble} Bugünün konusu: {title}. Her soruda beş saniyen var, hazırsan başlıyoruz!",
               outro="Kaç tane bildin? Puanını yorumlara yaz! Abone olmayı unutma, yarın yeni testle görüşmek üzere!"),
    "en": dict(first="Let's go! Question {n}.", q="Question {n}.", ans="And the answer is... {l}, {o}!",
               intro="{bubble} Today's topic: {title}. You get five seconds per question. Ready? Let's go!",
               outro="How many did you get? Drop your score in the comments! Subscribe, and see you tomorrow for a new quiz!"),
}


V2 = {
    "tr": dict(hook="Bu soruyu çok az kişi biliyor. Cevabı en sonda!", hook2="Kolaydan imkansıza {n} soru, puanları topla!",
               q="Soru {n}.", ans="Doğru cevap: {o}!", imp="Ve geldik videonun başındaki İMKANSIZ soruya! Tam yüz puan değerinde!",
               rule="Kural basit: bildiğin her sorunun puanını topla, sonda seviyeni göreceğiz!", wait="İMKANSIZ soru hâlâ seni bekliyor!",
               outro="Kaç puan topladın? Yorumlara yaz! Sıradaki videoda: {nx}. Kaçırmamak için abone ol!",
               bonus_a="Süre doldu! Bu sorunun cevabını burada söylemiyoruz. Cevabını yorumlara yaz, doğru cevabı iki gün sonra yorumlarda açıklayacağız!"),
    "en": dict(hook="Very few know this one! Answer at the very end.", hook2="{n} questions, easy to impossible, collect the points!",
               q="Question {n}.", ans="The answer is: {o}!", imp="And here is the IMPOSSIBLE question from the start! Worth a hundred points!",
               rule="Simple rule: add up the points of every question you get right, and see your level at the end!", wait="The IMPOSSIBLE question is still waiting!",
               outro="How many points did you get? Tell us in the comments! Next video: {nx}. Subscribe so you don't miss it!",
               bonus_a="Time's up! We're not revealing this one here. Write your answer in the comments, and we'll reveal it in the comments in two days!"),
}


def script_v2(S):
    """v2: kanca açılış; sunucu sadece soruyu okur, süre bitince sadece cevabı söyler."""
    lang = S["lang"]; T = V2[lang]
    try:
        import quiz_long; hk = quiz_long.hook_variant(S)[2] if S.get("_v3") else T["hook"]
    except Exception: hk = T["hook"]
    out = [("intro", "co", hk)]
    # 28 Ara kullanıcı: "Kolaydan imkansıza…" cümlesi söylenirken kancadan sonraki sahneye (ilk bölüm) geçilmiş olsun
    out.append(("intro2", "co", T["hook2"].format(n=S.get("_n_total") or len(S["questions"]))))
    seen = set()
    for i, q in enumerate(S["questions"]):
        lv = q.get("lvl")
        if lv not in seen:
            seen.add(lv)
            sb = T["imp"] if lv == "impossible" else ((S.get("section_bubbles") or {}).get(lv) or "")
            if lv in ("medium", "expert"): sb = (sb + " " + T["wait"]).strip()
            if sb: out.append((f"sec_{lv}", "co", sb))
        out.append((f"q{i}", "host", q["q"]))   # numara ekranda yazıyor; spiker doğrudan soruyu okur
        out.append((f"a{i}", "co", T["bonus_a"] if lv == "bonus" else T["ans"].format(o=q["opts"][q["a"]])))
        if q.get("fact"):
            out.append((f"f{i}", "co", q["fact"]))
    nx = S.get("_next")
    out.append(("outro", "co", T["outro"].format(nx=nx[1]) if nx else TXT[lang]["outro"]))
    return out


def script(S):
    """(anahtar, rol, metin) listesi."""
    if S.get("_v2"): return script_v2(S)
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
    if os.environ.get("QUIZ_TEK_SES") == "1":   # 29 Ara: deneme — iki sunucu tek seferde (yayında kapalı)
        try: vo = tts.speak_take(items, S["lang"], log=log)
        except Exception as e:
            log(f"[ses] tek seferde seslendirme başarısız: {e!s:.200}"); return None, None
    else:
        try:
            with ThreadPoolExecutor(workers) as ex:
                res = list(ex.map(lambda it: _speak_memo(it[2], S["lang"], it[1]), items))
        except Exception as e:
            log(f"[ses] seslendirme başarısız, seslendirmesiz devam: {e!s:.200}")
            return None, None
        vo = {k: x for (k, _, _), x in zip(items, res)}
    vod = {k: round(len(x) / tts.SR, 3) for k, x in vo.items()}
    log(f"[ses] {len(vo)} parça, toplam {sum(vod.values()) / 60:.1f} dk")
    return vo, vod


def short_script(S, picks, level=None):
    """Dikey video (Shorts/Reel) için kısa ve hızlı metin. Anahtarlar reel.py ile uyumlu: h, q{j}, a{j}, end."""
    lang = S["lang"]; T = SHORT[lang]; n = len(picks); out = []
    lv = (S.get("levels") or {}).get(level, level or "") if level else ""
    lad = S.get("_ladder")
    w = ({3: "üçte", 4: "dörtte", 5: "beşte"}.get(n, f"{n}'te") if lang == "tr" else "")
    fast = S.get("_fast")
    try:
        import reel_v3; tl = reel_v3.lad_title(S, None) if lad else ""
        tl = (tl.replace("I", "ı").replace("İ", "i").lower() if lang == "tr" else tl.lower()); tl = tl[:1].upper() + tl[1:]
    except Exception: tl = "Kolaydan zora" if lang == "tr" else "Easy to hard"
    out.append(("h", "co", T["fast_hook"].format(n=n) if fast else T["lad_hook"].format(n=n, w=w, t=tl) if lad else T["hook_lv"].format(lv=lv.capitalize(), n=n) if level else T["hook"].format(n=n)))
    for j, qi in enumerate(picks):
        q = S["questions"][qi]
        # Shorts ve Reel kısa ve hızlı olsun: şıklar ekranda, sadece soru okunur
        out.append((f"q{j}", "host", T["step"].get(q.get("_lad") or q.get("lvl"), "") if fast else q["q"]))
        final = (j == n - 1)
        ig = S.get("_ig")
        if final and ig: txt = T["ans"].format(l=L[q["a"]], o=q["opts"][q["a"]])
        elif final and (level or lad): txt = T["open"]          # seviye Shorts'u: son soru açık uçlu, cevap uzun videoda
        elif final: txt = T["fin"]
        else: txt = T["ans"].format(l=L[q["a"]], o=q["opts"][q["a"]])
        out.append((f"a{j}", "co", txt))
    if fast: out.append(("end", "co", T["fast_end"].format(n=n, w=w[:1].upper() + w[1:])))
    elif S.get("_ig"): out.append(("end", "co", T["ig_end"].format(n=n, w=w[:1].upper() + w[1:])))
    elif lad: out.append(("end", "co", T["lad_end"].format(n=n, w=w[:1].upper() + w[1:])))
    elif level:
        out.append(("end", "co", T["end"].format(total=len(S["questions"]))))
    return out


_MEMO = {}
def _speak_memo(text, lang, role):
    """Aynı cümle (ör. YouTube ve Instagram sürümlerindeki ortak sorular) bir kez seslendirilir: ses kotası korunur."""
    k = (text, lang, role)
    if k not in _MEMO: _MEMO[k] = tts.speak(text, lang, role)
    return _MEMO[k]


def narrate_short(S, picks, level=None, workers=4):
    """reel.render_reel için: (vo, vod) ya da hata fırlatır."""
    if not (os.environ.get("GEMINI_TTS_KEY") or os.environ.get("GOOGLE_TTS_KEY")):
        return None, None
    items = short_script(S, picks, level)
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(lambda it: tts.speak(it[2], S["lang"], it[1]), items))
    vo = {k: x for (k, _, _), x in zip(items, res)}
    return vo, {k: round(len(x) / tts.SR, 3) for k, x in vo.items()}
