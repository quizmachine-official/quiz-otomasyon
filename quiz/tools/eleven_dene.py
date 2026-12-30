"""30 Ara (kullanıcı istedi): ElevenLabs Türkçe ses denemesi, Gemini ile karşılaştırma için.
Aynı cümleler: Gemini (şu anki) + ElevenLabs (Türkçe ses kütüphanesinden 2 erkek ses, v3 ve multilingual v2).
python -m quiz.tools.eleven_dene <çıktı_dizini>"""
import os, sys, json, requests, numpy as np, wave
CUMLELER = [
    "Adana Ulu Camii'ni yaptıran, Adana'yı merkez edinen Türkmen beyliği hangisidir?",
    "Kolaydan imkansıza beş basamak! Hazır mısın?",
    "Yeni yılı dokuz ton havai fişekle karşılayan şehir hangisi? Sidney. Liman Köprüsü'nden, Opera Binası'ndan ve sekiz platformdan toplam dokuz ton havai fişek atıldı.",
]
METIN = " ".join(CUMLELER)
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
key = os.environ.get("ELEVENLABS_API_KEY", "").strip(); H = {"xi-api-key": key}
print("ANAHTAR", "var" if key else "YOK", len(key))
_u = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers=H, timeout=60); print("ABONELIK", _u.status_code, _u.text[:200])

# Türkçe konuşan erkek sesler (paylaşılan kütüphane); yoksa hazır çok dilli sesler
sesler = []
try:
    r_ = requests.get("https://api.elevenlabs.io/v1/shared-voices", headers=H, timeout=60,
                     params={"language": "tr", "gender": "male", "page_size": 20, "sort": "usage_character_count_1y"})
    print("KUTUPHANE", r_.status_code, r_.text[:200]); r = r_.json()
    for v in r.get("voices", [])[:2]:
        try:
            requests.post(f"https://api.elevenlabs.io/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}", headers=H, timeout=60,
                          json={"new_name": v["name"][:40]})
            sesler.append((v["voice_id"], v["name"]))
        except Exception as e: print("ses eklenemedi", v.get("name"), e)
except Exception as e: print("kütüphane okunamadı", e)
if not sesler:
    r_ = requests.get("https://api.elevenlabs.io/v1/voices", headers=H, timeout=60); print("SESLISTESI", r_.status_code, r_.text[:200]); r = r_.json()
    sesler = [(v["voice_id"], v["name"]) for v in r.get("voices", []) if (v.get("labels") or {}).get("gender") == "male"][:2]
print("SESLER", sesler)
for model in ("eleven_v3", "eleven_multilingual_v2"):
    for vid, ad in sesler:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H, timeout=120,
                          params={"output_format": "mp3_44100_128"},
                          json={"text": METIN, "model_id": model, "language_code": "tr"})
        if r.status_code != 200:
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H, timeout=120,
                              params={"output_format": "mp3_44100_128"}, json={"text": METIN, "model_id": model})
        if r.status_code == 200:
            f = os.path.join(out, f"elevenlabs_{model.replace('eleven_', '')}_{''.join(c for c in ad if c.isalnum())[:20]}.mp3")
            open(f, "wb").write(r.content); print("TAMAM", f)
        else: print("HATA", model, ad, r.status_code, r.text[:200])
# Gemini (şu anki)
try:
    from quiz import tts
    x = np.concatenate([np.asarray(tts.speak(c, "tr", "host"), np.float32) for c in CUMLELER])
    p = os.path.join(out, "gemini_simdiki.wav")
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(tts.SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    print("TAMAM", p)
except Exception as e: print("gemini yok", e)
