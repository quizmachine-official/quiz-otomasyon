"""Seslendirme: Gemini (Vertex AI) önce, aylık sınır aşılırsa ya da hata olursa ücretsiz Chirp 3 HD.
Her çağrı state/tts_usage.json'a yazılır; panel bu dosyadan aylık harcamayı gösterir."""
import base64, json, os
from datetime import datetime, timezone

import numpy as np

SR = 44100
USAGE = os.path.join(os.path.dirname(__file__), "..", "state", "tts_usage.json")

MONTHLY_CAP_USD = float(os.environ.get("TTS_MONTHLY_CAP_USD", "15"))  # aşılırsa ay sonuna kadar Chirp
PRICE_AUDIO_PER_M = 10.0   # Gemini 2.5 Flash TTS: 1M ses jetonu (25 jeton/sn) başına $
PRICE_TEXT_PER_M = 0.50    # 1M metin jetonu başına $
TOKENS_PER_SEC = 25
CHIRP_FREE_CHARS = 1_000_000
TRIAL_END = "2027-03-14"   # Google Cloud ücretsiz deneme (300 $) bitişi
TRIAL_CREDIT_USD = 300

VOICES = {"tr": {"gemini": "Achird", "chirp": "tr-TR-Chirp3-HD-Achird"},
          "en": {"gemini": "Achird", "chirp": "en-US-Chirp3-HD-Achird"}}
STYLE = {"tr": "Bir TV bilgi yarışması sunucusu gibi, doğal, samimi ve enerjik ama abartısız konuş. Kelimeleri uzatma, yapay vurgu yapma; normal bir insan gibi akıcı oku:",
         "en": "Speak like a TV quiz-show host: natural, warm and energetic but not over the top. Don't stretch words; read fluently like a real person:"}


def _month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def load_usage():
    try:
        return json.load(open(USAGE))
    except Exception:
        return {}


def _record(engine, **kw):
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
    r = requests.post("https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash-tts:generateContent",
                      params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=180)
    r.raise_for_status()
    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    sr = int(part.get("mimeType", "rate=24000").split("rate=")[-1].split(";")[0] or 24000)
    x = np.frombuffer(base64.b64decode(part["data"]), np.int16).astype(np.float32) / 32768
    sec = len(x) / sr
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


def speak(text, lang):
    """Metni seslendirir, 44.1 kHz mono float dizi döndürür."""
    v = VOICES[lang]
    if os.environ.get("GEMINI_TTS_KEY") and month_spend() < MONTHLY_CAP_USD:
        try:
            return _gemini(text, lang, v["gemini"])
        except Exception as e:
            print(f"[tts] Gemini hatası, Chirp'e geçiliyor: {e!s:.150}")
            _record("chirp", fallbacks=1)
    return _chirp(text, lang, v["chirp"])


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
