"""Seslendirme: Gemini (Vertex AI) önce, aylık sınır aşılırsa ya da hata olursa ücretsiz Chirp 3 HD.
Her çağrı state/tts_usage.json'a yazılır; panel bu dosyadan aylık harcamayı gösterir."""
import base64, json, os
from datetime import datetime, timezone

import numpy as np

SR = 44100
USAGE = os.path.join(os.path.dirname(__file__), "..", "state", "tts_usage.json")

MONTHLY_CAP_USD = float(os.environ.get("TTS_MONTHLY_CAP_USD", "20"))  # aşılırsa ay sonuna kadar Chirp
PRICE_AUDIO_PER_M = 10.0   # Gemini 2.5 Flash TTS: 1M ses jetonu (25 jeton/sn) başına $
PRICE_TEXT_PER_M = 0.50    # 1M metin jetonu başına $
TOKENS_PER_SEC = 25
CHIRP_FREE_CHARS = 1_000_000
TRIAL_END = "2027-03-14"   # Google Cloud ücretsiz deneme (300 $) bitişi
TRIAL_CREDIT_USD = 300

# iki sunucu: host (erkek) soruyu sorar, co (kadın) açılış, yorum ve cevabı söyler
VOICES = {"tr": {"host": ("Achird", "tr-TR-Chirp3-HD-Achird"), "co": ("Aoede", "tr-TR-Chirp3-HD-Aoede")},
          "en": {"host": ("Achird", "en-US-Chirp3-HD-Achird"), "co": ("Aoede", "en-US-Chirp3-HD-Aoede")}}
import threading
_LOCK = threading.Lock()
STYLE = {"tr": "Bir TV bilgi yarışması sunucusu gibi, doğal, samimi ve enerjik ama abartısız konuş. Kelimeleri uzatma, yapay vurgu yapma; normal bir insan gibi akıcı oku:",
         "en": "Say in a natural, warm, energetic TV quiz-show host voice:"}


def _month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def load_usage():
    try:
        return json.load(open(USAGE))
    except Exception:
        return {}


def _record(engine, **kw):
  with _LOCK:
    u = load_usage(); m = u.setdefault(_month(), {"gemini_sec": 0.0, "gemini_usd": 0.0, "chirp_chars": 0, "calls": 0, "fallbacks": 0})
    m["calls"] += 1
    for k, v in kw.items():
        m[k] = round(m.get(k, 0) + v, 4)
    m["engine"] = engine
    os.makedirs(os.path.dirname(USAGE), exist_ok=True)
    json.dump(u, open(USAGE, "w"), indent=1)


def month_spend():
    return load_usage().get(_month(), {}).get("gemini_usd", 0.0)


def _resample(x, sr):
    t = np.arange(int(len(x) * SR / sr)) / SR
    return np.interp(t, np.arange(len(x)) / sr, x)


def _gemini(text, lang, voice):
    import requests
    body = {"contents": [{"role": "user", "parts": [{"text": f"{STYLE[lang]} {text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    if not _NO_LANG[0]:   # 28 Ara: dil sabit; yoksa model İngilizce kökenli kelimede aksan değiştiriyor
        body["generationConfig"]["speechConfig"]["languageCode"] = {"tr": "tr-TR", "en": "en-US"}[lang]
    r = requests.post("https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash-tts:generateContent",
                      params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=180)
    if r.status_code == 400 and "language" in r.text.lower() and not _NO_LANG[0]:
        print("[tts] languageCode desteklenmedi, onsuz devam:", r.text[:150]); _NO_LANG[0] = True
        return _gemini(text, lang, voice)
    r.raise_for_status()
    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    sr = int(part.get("mimeType", "rate=24000").split("rate=")[-1].split(";")[0] or 24000)
    x = np.frombuffer(base64.b64decode(part["data"]), np.int16).astype(np.float32) / 32768
    sec = len(x) / sr
    n = len(text)
    if sec > 2.5 and n / sec < 6.5:  # olağandışı uzun: model cümleyi tekrarlamış olabilir
        _record("gemini", gemini_sec=sec, gemini_usd=sec * TOKENS_PER_SEC * PRICE_AUDIO_PER_M / 1e6)
        raise RuntimeError(f"şüpheli uzunluk {sec:.1f} sn / {n} karakter")
    usd = sec * TOKENS_PER_SEC * PRICE_AUDIO_PER_M / 1e6 + (len(body["contents"][0]["parts"][0]["text"]) / 4) * PRICE_TEXT_PER_M / 1e6
    _record("gemini", gemini_sec=sec, gemini_usd=usd)
    return _resample(x, sr)


def _chirp(text, lang, voice, speed=1.06):
    import requests, io, wave
    text = text.replace("...", ",").replace("!", ".")  # Chirp'te abartılı uzatmaları önler
    r = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize", params={"key": os.environ["GOOGLE_TTS_KEY"]},
                      json={"input": {"text": text}, "voice": {"languageCode": voice[:5], "name": voice},
                            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR, "speakingRate": speed}}, timeout=60)
    r.raise_for_status()
    with wave.open(io.BytesIO(base64.b64decode(r.json()["audioContent"]))) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    _record("chirp", chirp_chars=len(text))
    return x


_BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def _tr3(n):
    y, o, b = n // 100, n // 10 % 10, n % 10
    return " ".join(w for w in [("" if y == 1 else _BIR[y]) + (" yüz" if y else ""), _ON[o], _BIR[b]] if w.strip()).strip()


def sayi_tr(n):
    """Tam sayıyı Türkçe okunuşa çevirir: 1206 → 'bin iki yüz altı'."""
    if n == 0: return "sıfır"
    parts = []
    for val, ad in ((10 ** 9, "milyar"), (10 ** 6, "milyon"), (1000, "bin")):
        k = n // val; n %= val
        if k: parts.append("bin" if (val == 1000 and k == 1) else f"{_tr3(k)} {ad}")
    if n: parts.append(_tr3(n))
    return " ".join(parts).replace("  ", " ")


def rakamlari_oku(text):
    """Seslendirmede rakamlar parça parça okunmasın (1206 → 'on iki sıfır altı' değil): sayıları yazıya çevir.
    8.849 → binlik ayraç; 2,5 → 'iki virgül beş'; 1206'da → 'bin iki yüz altıda'."""
    import re
    def sira(m):  # 3. → üçüncü
        w = sayi_tr(int(m.group(1))); son = w.split()[-1]
        ek = {"bir": "inci", "iki": "nci", "üç": "üncü", "dört": "üncü", "beş": "inci", "altı": "ncı", "yedi": "nci", "sekiz": "inci",
              "dokuz": "uncu", "on": "uncu", "yirmi": "nci", "otuz": "uncu", "kırk": "ıncı", "elli": "nci", "altmış": "ıncı", "yetmiş": "inci",
              "seksen": "inci", "doksan": "ıncı", "yüz": "üncü", "bin": "inci", "milyon": "uncu", "milyar": "ıncı"}.get(son, "inci")
        if son == "dört": w = w[:-4] + "dörd"
        return w + ek
    text = re.sub(r"%\s?(\d)", r"yüzde \1", text)
    text = re.sub(r"(?<![\d.])(\d{1,2})[:.](\d{2})(?![\d])", lambda m: sayi_tr(int(m.group(1))) + " " + (sayi_tr(int(m.group(2))) if int(m.group(2)) else "sıfır sıfır"), text)
    text = re.sub(r"(?<![\w.,])(\d+)\.(?=\s+[a-zçğıöşü])", sira, text)
    def rep(m):
        num = m.group(1).replace(".", ""); dec = m.group(2); suf = m.group(3) or ""
        w = sayi_tr(int(num)) + (f" virgül {sayi_tr(int(dec))}" if dec else "")
        return w + suf
    return re.sub(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?:['’]([a-zçğıöşü]+))?(?![\w])", rep, text)


_NO_LANG = [False]

# 28 Ara: Türkçe cümle içindeki yabancı adlar Türkçe söylenişiyle yazılır; model aksan değiştirip
# ikinci (Türkçe) kelimeyi yabancı aksanla okumasın. Ekrandaki yazı değişmez. (Büyük/küçük harf duyarsız, tam kelime.)
FONETIK_TR = [
    ("National Geographic", "Neşınıl Ciyografik"), ("Guinness", "Ginis"), ("Smithsonian", "Smitsonyın"),
    ("BBC", "Bi Bi Si"), ("CNN", "Si En En"), ("Wildlife", "Vayldlayf"), ("Max Planck", "Maks Plank"),
    ("NASA", "Nasa"), ("UNESCO", "Unesko"), ("Discovery", "Diskıvıri"), ("Forbes", "Forbs"),
    ("Oxford", "Oksford"), ("Cambridge", "Keymbriç"), ("Harvard", "Harvırd"), ("Times", "Tayms"),
    ("IMDb", "Ay Em Di Bi"), ("Netflix", "Netfliks"), ("YouTube", "Yutub"), ("Google", "Gugıl"),
    ("Spotify", "Spotifay"), ("Billboard", "Bilbord"), ("World", "Vörld"), ("Records", "Rekırds"),
    ("Worldometer", "Vörldometır"), ("Statista", "Statista"), ("Burj Khalifa", "Burç Halife"),
    ("New York", "Nevyork"), ("Los Angeles", "Los Ancelıs"), ("Hollywood", "Holivud"), ("Disney", "Disni"),
    ("Marvel", "Marvıl"), ("Box Office Mojo", "Boks Ofis Moco"), ("Rotten Tomatoes", "Rotın Tometoz"),
    ("Michelin", "Mişlen"), ("TasteAtlas", "Teyst Atlas"), ("Smithsonian's", "Smitsonyın'ın"),
    ("Academy", "Akademi"), ("Emmy", "Emi"), ("Grammy", "Gremi"), ("Golden Globe", "Golden Glob"),
    ("springbok", "springbok"), ("pronking", "pronking"),
]


def _fonetik(text, lang):
    import re
    if lang != "tr": return text
    for a, b in sorted(FONETIK_TR, key=lambda x: -len(x[0])):
        text = re.sub(rf"(?<![\wçğıöşüÇĞİÖŞÜ]){re.escape(a)}(?![\wçğıöşüÇĞİÖŞÜ])", b, text, flags=re.I)
    return text




def speak(text, lang, role="host"):
    """Metni seslendirir, 44.1 kHz mono float dizi döndürür. Her ses yazıya dökülüp metinle karşılaştırılır
    (quiz/asr.py); yutulan/bozuk kelime ya da tekrar varsa yeniden üretilir. Olmazsa Chirp."""
    orig = text
    text = _fonetik(text, lang)
    if lang == "tr": text = rakamlari_oku(text)
    g, c = VOICES[lang][role]
    if os.environ.get("GEMINI_TTS_KEY") and month_spend() < MONTHLY_CAP_USD:
        best = None
        for attempt in range(5):  # kota (429) geçicidir: sesler karışmasın diye Chirp'e geçmeden önce sabırla bekle
            try:
                x = _gemini(text, lang, g)
                # 28 Ara: Gemini TTS ara sıra cümleyi iki kez okuyor ("3 soru geliyor" tekrarı). Süre metne göre çok
                # uzunsa (beklenenin ~1,7 katı) yeniden üretilir; 3 denemede düzelmezse en kısa olan kullanılır.
                exp = len(text) / 13.0 + 0.6
                long_ = len(x) / SR > 1.7 * exp + 0.5
                from quiz import asr
                r = None if long_ else asr.check(x, SR, [text, orig], lang)
                sc = 0.3 if long_ else (1.0 if r is None else r[0])
                if sc >= asr.OK: return x
                why = f"uzun ses {len(x) / SR:.1f} sn" if long_ else f"puan {sc:.2f}: {', '.join(r[1][:4])}"
                print(f"[tts] okuma hatası şüphesi ({why}), yeniden üretiliyor · {orig[:60]}")
                if best is None or sc > best[0]: best = (sc, x)
                if attempt >= 2:
                    if best[0] < 0.75: print(f"[tts] UYARI: 3 denemede temiz okuma yok, en iyisi ({best[0]:.2f}) · {orig[:60]}")
                    return best[1]
                continue
            except Exception as e:
                err = e
                import time; time.sleep((10, 20, 40, 60, 0)[attempt] if "429" in str(e) else 3 + attempt * 5)
        if best is not None: return best[1]
        print(f"[tts] Gemini hatası, Chirp'e geçiliyor: {err!s:.150}")
        _record("chirp", fallbacks=1)
    return _chirp(text, lang, c)


def summary():
    """Panel için özet."""
    u = load_usage(); m = u.get(_month(), {})
    total_usd = sum(x.get("gemini_usd", 0) for x in u.values())
    today = datetime.now(timezone.utc).date().isoformat()
    return {"month": _month(), "gemini_usd": round(m.get("gemini_usd", 0), 2), "cap_usd": MONTHLY_CAP_USD,
            "gemini_min": round(m.get("gemini_sec", 0) / 60, 1), "chirp_chars": m.get("chirp_chars", 0),
            "chirp_free": CHIRP_FREE_CHARS, "fallbacks": m.get("fallbacks", 0), "engine": m.get("engine", "—"),
            "trial_end": TRIAL_END, "trial_active": today < TRIAL_END,
            "trial_credit_left_est": round(TRIAL_CREDIT_USD - total_usd, 2)}


def _gemini_multi(pairs, lang):
    """29 Ara (deneme): iki sunucu tek çağrıda — Gemini çok konuşmacılı seslendirme. pairs: [(rol, metin)]."""
    import requests
    names = {"host": "Kerem", "co": "Elif"}
    dialog = "\n".join(f"{names[r]}: {t}" for r, t in pairs)
    spk = [{"speaker": names[r], "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICES[lang][r][0]}}} for r in ("host", "co")]
    body = {"contents": [{"role": "user", "parts": [{"text": f"{STYLE[lang]}\n{dialog}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": spk}}}}
    if not _NO_LANG[0]: body["generationConfig"]["speechConfig"]["languageCode"] = {"tr": "tr-TR", "en": "en-US"}[lang]
    r = requests.post("https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash-tts:generateContent",
                      params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=240)
    r.raise_for_status()
    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    sr = int(part.get("mimeType", "rate=24000").split("rate=")[-1].split(";")[0] or 24000)
    x = np.frombuffer(base64.b64decode(part["data"]), np.int16).astype(np.float32) / 32768
    sec = len(x) / sr
    _record("gemini", gemini_sec=sec, gemini_usd=sec * TOKENS_PER_SEC * PRICE_AUDIO_PER_M / 1e6)
    return _resample(x, sr)


def speak_take(items, lang, log=print):
    """items: [(anahtar, rol, metin)] → {anahtar: ses}. Satırlar ~600 karakterlik gruplar hâlinde, iki sunucu tek çağrıda
    okunur ve Whisper kelime zamanlarıyla bölünür. Bir grup bölünemezse o grup satır satır seslendirilir."""
    import difflib
    from quiz import asr
    out = {}
    groups, cur, n = [], [], 0
    for it in items:
        if cur and n + len(it[2]) > 600: groups.append(cur); cur, n = [], 0
        cur.append(it); n += len(it[2])
    if cur: groups.append(cur)
    for g in groups:
        texts = [_fonetik(t, lang) for _, _, t in g]
        if lang == "tr": texts = [rakamlari_oku(t) for t in texts]
        ok = False
        for attempt in range(3):
            try:
                full = _gemini_multi([(r, t) for (_, r, _), t in zip(g, texts)], lang).astype(np.float32)
                ws = asr.transcribe(full, SR, lang)
                hyp, idx = [], []
                for k, (a0, a1, w) in enumerate(ws):
                    for t in asr.words(w, lang): hyp.append(t); idx.append(k)
                ref, owner = [], []
                for li, (_, _, t) in enumerate(g):
                    for w in asr.words(t, lang): ref.append(w); owner.append(li)
                sm = difflib.SequenceMatcher(None, ref, hyp, autojunk=False); last = {}; hit = 0
                for blk in sm.get_matching_blocks():
                    hit += blk.size
                    for j in range(blk.size): last[owner[blk.a + j]] = idx[blk.b + j]
                if hit < 0.8 * len(ref) or len(hyp) > 1.3 * len(ref) + 3: raise RuntimeError(f"okuma eksik/fazla ({hit}/{len(ref)})")
                if len(last) < len(g) or any(last[i] >= last[i + 1] for i in range(len(g) - 1)): raise RuntimeError("hizalanamadı")
                cuts = [0]
                for li in range(len(g) - 1):
                    e = ws[last[li]][1]; nx = ws[min(len(ws) - 1, last[li] + 1)][0]
                    cuts.append(int(((e + nx) / 2 if nx > e else e + 0.05) * SR))
                cuts.append(len(full))
                for li, (k, _, _) in enumerate(g):
                    x = full[cuts[li]:cuts[li + 1]]; nz = np.where(np.abs(x) > 0.01)[0]
                    out[k] = x[max(0, nz[0] - int(0.05 * SR)):nz[-1] + int(0.12 * SR)] if len(nz) else x
                ok = True; break
            except Exception as e:
                log(f"[tek ses] grup denemesi {attempt + 1}: {e!s:.120}")
        if not ok:
            for k, r, t in g: out[k] = speak(t, lang, r)
    return out
