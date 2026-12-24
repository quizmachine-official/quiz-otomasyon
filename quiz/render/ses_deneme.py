"""Seslendirme seçmelerini üretir: aynı metin, farklı ses/model/talimat; hepsine aynı stüdyo işlemesi (EQ, kompresör,
de-esser, -16 LUFS). Çıktı: tek mp4 (siyah ekran + başlık kartları) ve ayrı mp3'ler. Kullanım: python ses_deneme.py x.json out.mp4"""
import base64, os, subprocess, sys
import numpy as np, requests

TXT = ("Dünyanın en yüksek binası, sekiz yüz yirmi sekiz metreyle Dubai'deki Burj Halife. Peki ikinci sırada hangisi var? "
       "Kuala Lumpur'daki Merdeka yüz on sekiz. Şimdi sıra sende! Tamamen Türkiye topraklarında doğup denize dökülen en uzun nehir hangisidir? "
       "Cevap: Kızılırmak.")
DIR = ("Sen profesyonel bir Türk seslendirme sanatçısısın. Aşağıdaki metni bir TV belgeseli ve bilgi yarışması anlatıcısı gibi oku: "
       "sıcak, güvenli, net diksiyon, doğal Türkçe vurgu, cümle sonlarında doğal duraklar, soru cümlelerinde merak uyandıran ton. "
       "Sadece metni oku, bu talimatı okuma.\n\nMETİN:\n")
TRIALS = [("1_mevcut_flash_Achird", "gemini-2.5-flash-tts", "Achird", "Bir TV bilgi yarışması sunucusu gibi, doğal, samimi ve enerjik ama abartısız konuş. Kelimeleri uzatma, yapay vurgu yapma; normal bir insan gibi akıcı oku:"),
          ("2_pro_Achird", "gemini-2.5-pro-tts", "Achird", DIR),
          ("3_pro_Charon", "gemini-2.5-pro-tts", "Charon", DIR),
          ("4_pro_Orus", "gemini-2.5-pro-tts", "Orus", DIR),
          ("5_pro_Sadaltager", "gemini-2.5-pro-tts", "Sadaltager", DIR),
          ("6_pro_Iapetus", "gemini-2.5-pro-tts", "Iapetus", DIR),
          ("7_pro_Algieba", "gemini-2.5-pro-tts", "Algieba", DIR),
          ("8_pro_Gacrux_kadin", "gemini-2.5-pro-tts", "Gacrux", DIR),
          ("9_pro_Kore_kadin", "gemini-2.5-pro-tts", "Kore", DIR),
          ("10_pro_Sulafat_kadin", "gemini-2.5-pro-tts", "Sulafat", DIR)]
MASTER = "highpass=f=75,equalizer=f=200:t=q:w=1:g=-1.5,equalizer=f=3500:t=q:w=1.2:g=2.5,deesser=i=0.4,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,loudnorm=I=-16:TP=-1.5:LRA=7"


def tts(model, voice, prompt):
    body = {"contents": [{"role": "user", "parts": [{"text": f"{prompt} {TXT}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    for m in (model, model.replace("2.5", "3")):
        r = requests.post(f"https://aiplatform.googleapis.com/v1/publishers/google/models/{m}:generateContent",
                          params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=180)
        if r.status_code == 404: continue
        r.raise_for_status(); part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
        sr = int(part.get("mimeType", "rate=24000").split("rate=")[-1].split(";")[0] or 24000)
        return base64.b64decode(part["data"]), sr
    raise RuntimeError(f"model yok: {model}")


out = sys.argv[2]; d = "/tmp/ses"; os.makedirs(d, exist_ok=True); made = []
for name, model, voice, prompt in TRIALS:
    try:
        raw, sr = tts(model, voice, prompt); pcm = os.path.join(d, name + ".pcm"); open(pcm, "wb").write(raw)
        mp3 = os.path.join(d, name + ".mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", pcm, "-af", MASTER, "-ar", "44100", "-b:a", "192k", mp3], check=True)
        made.append((name, mp3)); print("ok", name)
    except Exception as e:
        print("HATA", name, e)
# hepsini sırayla tek videoda: her denemeden önce adını gösteren kart
parts = []
for name, mp3 in made:
    v = os.path.join(d, name + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x101a40:s=1280x720:r=30", "-i", mp3,
                    "-vf", f"drawtext=fontfile=assets/Outfit-Bold.ttf:text='{name.replace('_', ' ')}':fontcolor=white:fontsize=64:x=(w-tw)/2:y=(h-th)/2",
                    "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", v], check=True)
    parts.append(v)
open(os.path.join(d, "l.txt"), "w").write("".join(f"file '{p}'\n" for p in parts))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(d, "l.txt"), "-c", "copy", out], check=True)
print("tamam", len(made))
