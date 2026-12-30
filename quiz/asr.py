"""Seslendirme denetimi (28 Ara 2026, kullanıcı: "kelime harf yutma olmasın").
Üretilen sesi faster-whisper ile yazıya döker ve gönderilen metinle kelime kelime karşılaştırır.
Yutulan, kesilen ya da bozuk okunan kelime varsa çağıran taraf sesi yeniden ürettirir.
faster-whisper kurulu değilse (yerel deneme) denetim sessizce atlanır."""
import difflib, os, re, threading

import numpy as np

_M, _LOCK, _OFF = None, threading.Lock(), False


def _model():
    global _M, _OFF
    if _M is None and not _OFF:
        try:
            from faster_whisper import WhisperModel
            _M = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8",
                              cpu_threads=max(1, (os.cpu_count() or 2)))
        except Exception as e:
            print(f"[asr] denetim kapalı: {e!s:.120}"); _OFF = True
    return _M


def _low(s, lang):
    if lang == "tr": s = s.replace("I", "ı").replace("İ", "i")
    s = s.lower().replace("’", "'")
    s = re.sub(r"(?<=\w)'[a-zçğıöşü]+", "", s)          # kesme işaretli ekler: Listemetre'de → listemetre
    s = re.sub(r"[^\w\s]", " ", s).replace("virgül beş", "buçuk")
    if lang == "tr": s = re.sub(r"\bkm\b", "kilometre", s); s = s.replace("ch", "ç").replace("sh", "ş").replace("w", "v").replace("x", "ks")   # Whisper yabancı yazım → Türkçe
    return s.split()


def words(text, lang):
    if lang == "tr":
        try:
            from lm.tts import rakamlari_oku
        except Exception:
            try: from quiz.tts import rakamlari_oku
            except Exception: rakamlari_oku = lambda x: x
        text = rakamlari_oku(text)
    return _low(text, lang)


def _sim(a, b):
    # Whisper kısa seslerde ı/i ve c/ç'yi karıştırıyor; bunlar okuma hatası sayılmaz
    import re as _r
    def f(x):   # sıra sayısı ↔ sayı ("dördüncü" ↔ Whisper'ın "4." yazımı → "dört") aynı sayılır
        x = _r.sub(r"(inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)$", "", x) if len(x) > 5 else x
        return x.replace("dörd", "dört").replace("ı", "i").replace("ç", "c").replace("ğ", "g")
    return difflib.SequenceMatcher(None, f(a), f(b)).ratio()


def check(audio, sr, refs, lang):
    """audio: float dizi; refs: aynı cümlenin kabul edilen yazımları (gönderilen + ekrandaki).
    Döner: (puan 0–1, sorunlu kelimeler) ya da denetim yoksa None."""
    m = _model()
    if m is None: return None
    x = np.asarray(audio, np.float32)
    if sr != 16000:
        t = np.arange(int(len(x) * 16000 / sr)) / 16000
        x = np.interp(t, np.arange(len(x)) / sr, x).astype(np.float32)
    with _LOCK:
        # Whisper kısa seslerde bazen ilk cümleden sonra durur: son kelimeden sonra hâlâ konuşma varsa kalan kısım ayrıca yazıya dökülür
        txt, off = [], 0
        for _ in range(3):
            segs, _ = m.transcribe(x[off:], language=lang[:2], beam_size=5, vad_filter=False,
                                   condition_on_previous_text=False, word_timestamps=True)
            segs = list(segs); ws = [w for sg in segs for w in (sg.words or [])]
            txt.append(" ".join(sg.text for sg in segs))
            if not ws: break
            end = off + int((ws[-1].end + 0.15) * 16000)
            rest = x[end:]
            if len(rest) < 8000 or float(np.sqrt(np.mean(rest ** 2))) < 0.01: break
            off = end
        hyp = words(" ".join(txt), lang)
    best = None
    for ref in refs:
        rw = words(ref, lang)
        if not rw: continue
        bad = []
        for i, w in enumerate(rw):
            if len(w) < 3: continue
            # konumuna yakın pencerede en iyi eşleşme (Whisper birleşik/ayrık yazabilir: bitişik çiftleri de dene)
            lo, hi = max(0, i - 4), min(len(hyp), i + 5)
            cand = hyp[lo:hi] + [a + b for a, b in zip(hyp[lo:hi], hyp[lo + 1:hi + 1])]
            thr = 0.75 if len(w) >= 5 else 0.67
            if cand and max(_sim(w, c) for c in cand) >= thr: continue
            # bitişik/ayrık yazım farkı: "kaya kartalı" ↔ "kayakartalı"
            pair = [rw[i - 1] + w] if i else []
            pair += [w + rw[i + 1]] if i + 1 < len(rw) else []
            if cand and pair and max(_sim(p_, c) for p_ in pair for c in cand) >= 0.8: continue
            bad.append(w)
        long_ = [w for w in rw if len(w) >= 3]
        score = 1 - len(bad) / max(1, len(long_))
        if best is None or score > best[0]: best = (score, bad, rw)
    if best is None: return None
    score, bad, rw = best
    # ilk ve son kelime (kesilmeye en açık yerler) mutlaka doğru olmalı; tekrar okuma: metinden çok uzun yazı
    edge = [w for w in (rw[0], rw[-1]) if w in bad and len(w) >= 3]
    if edge: score = min(score, 0.5)
    # tekrar okuma: duyulan metin gönderilenden belirgin uzunsa ya da metnin ikinci yarısı baştan yeniden duyuluyorsa
    rep = len(hyp) > 1.3 * len(rw) + 2
    if not rep and len(rw) >= 4:
        head = " ".join(rw[:4]); joined = " ".join(hyp)
        rep = joined.count(head) >= 2 or _sim(" ".join(hyp[len(rw):len(rw) + 4]), head) > 0.8
    if not rep and len(rw) <= 25 and len(hyp) > len(rw):   # 30 Ara: kısa cümlede sondaki tekrar ("Hazır mısın? Hazır mısın?")
        # yalnız kısa cümlelerde ve metinde BİR kez geçen bir ikili seste art arda (en çok 2 kelime arayla) yinelenirse;
        # uzun anlatımda Whisper'ın parça birleştirmesi yanlış alarm veriyordu
        for i in range(len(hyp) - 3):
            for j in range(i + 2, min(len(hyp) - 1, i + 5)):
                if _sim(hyp[i] + hyp[i + 1], hyp[j] + hyp[j + 1]) > 0.85 and len(hyp[i] + hyp[i + 1]) >= 6:
                    n_ref = sum(_sim(hyp[i] + hyp[i + 1], rw[k] + rw[k + 1]) > 0.85 for k in range(len(rw) - 1))
                    if n_ref == 1: rep = True
    if rep: score = min(score, 0.4); bad = bad + ["<tekrar>"]
    if hyp[:2] in (["türkçe", "oku"], ["read", "this"]) or any(w in hyp for w in ("telaffuzla", "talimat", "abartısız", "host")):
        score = 0.0; bad = bad + ["<talimat okundu>"]
    if score < OK: print(f"[asr] duyulan: {' '.join(hyp)[:160]}")
    return score, bad


def transcribe(audio, sr, lang):
    m = _model()
    x = np.asarray(audio, np.float32)
    t = np.arange(int(len(x) * 16000 / sr)) / 16000
    x = np.interp(t, np.arange(len(x)) / sr, x).astype(np.float32)
    out, off = [], 0
    for _ in range(4):   # Whisper erken durursa kalan sesi de çöz
        segs, _ = m.transcribe(x[off:], language=lang[:2], beam_size=5, condition_on_previous_text=False, word_timestamps=True)
        ws = [w for sg in segs for w in (sg.words or [])]
        out += [(off / 16000 + w.start, off / 16000 + w.end, w.word) for w in ws]
        if not ws: break
        end = off + int((ws[-1].end + 0.15) * 16000); rest = x[end:]
        if len(rest) < 8000 or float(np.sqrt(np.mean(rest ** 2))) < 0.01: break
        off = end
    return out


OK = 0.92   # bu puanın altı yeniden üretilir
