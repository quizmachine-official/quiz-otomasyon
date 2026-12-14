"""Seslendirme denemesi: Piper sesleriyle 2 soruluk ~30 sn örnek klipler üretir.
python -m quiz.voice_demo out/voice  (GitHub Actions'ta çalışır; sesleri Hugging Face'ten indirir)"""
import json, os, subprocess, sys, wave, urllib.request
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
from quiz import build_day as B, generate
import social, music2

BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
SR = music2.SR
LET = "ABCD"


def get_voices(cache):
    os.makedirs(cache, exist_ok=True)
    meta = json.load(urllib.request.urlopen(BASE + "voices.json"))
    tr = sorted(k for k in meta if k.startswith("tr_TR"))
    en = [k for k in ("en_US-ryan-high", "en_US-amy-medium") if k in meta]
    print("Türkçe sesler:", tr)
    out = {}
    for k in tr + en:
        for f in meta[k]["files"]:
            if f.endswith((".onnx", ".onnx.json")):
                dst = os.path.join(cache, os.path.basename(f))
                if not os.path.exists(dst):
                    urllib.request.urlretrieve(BASE + f, dst)
        out[k] = os.path.join(cache, k + ".onnx")
    return out


STYLE = {"tr": "Enerjik, samimi ve heyecanlı bir bilgi yarışması sunucusu gibi oku. Doğal tonlama, gülümseyen bir ses, akıcı ve canlı bir tempo.",
         "en": "Read like an energetic, warm and excited game-show host. Natural intonation, a smiling voice, lively and fluent pace."}


STYLE2 = {"tr": "Bir TV bilgi yarışması sunucusu gibi, doğal, samimi ve enerjik ama abartısız konuş. Kelimeleri uzatma, yapay vurgu yapma; normal bir insan gibi akıcı oku:",
          "en": "Speak like a TV quiz-show host: natural, warm and energetic but not over the top. Don't stretch words; read fluently like a real person:"}


def vertex_tts(voice, text, path):
    """Gemini TTS, Vertex AI üzerinden (hesaba bağlı anahtar). voice: 'vertex:tr:Achird'."""
    import base64, requests
    _, lang, name = voice.split(":")
    body = {"contents": [{"role": "user", "parts": [{"text": f"{STYLE2[lang]} {text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": name}}}}}
    last = None
    for model in ("gemini-2.5-flash-tts", "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-tts"):
        r = requests.post(f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent",
                          params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=180)
        if r.ok:
            part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = np.frombuffer(base64.b64decode(part["data"]), np.int16).astype(np.float32) / 32768
            sr = 24000
            if "rate=" in part.get("mimeType", ""):
                sr = int(part["mimeType"].split("rate=")[1].split(";")[0])
            t = np.arange(int(len(pcm) * SR / sr)) / SR
            return np.interp(t, np.arange(len(pcm)) / sr, pcm)
        last = f"{model}: {r.status_code} {r.text[:200]}"
        print("Vertex TTS hata:", last)
    raise RuntimeError(last)


def calm(text):
    """Chirp için: ünlem ve üç noktayı yumuşat (abartılı uzatmaları azaltır)."""
    return text.replace("...", ",").replace("!", ".")


def gtts(voice, text, path, speed=1.0):
    """Google Cloud Text-to-Speech. voice: 'tr-TR-Chirp3-HD-Charon' (Chirp 3 HD) ya da 'gemini:tr-TR:Charon' (Gemini TTS)."""
    import base64, requests
    if voice.startswith("gemini:"):
        _, lc, name = voice.split(":")
        body = {"input": {"text": text, "prompt": STYLE[lc[:2]]},
                "voice": {"languageCode": lc, "name": name, "modelName": "gemini-2.5-flash-tts"},
                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR}}
    else:
        body = {"input": {"text": text}, "voice": {"languageCode": voice[:5], "name": voice},
                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR, "speakingRate": speed}}
    r = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize",
                      params={"key": os.environ["GOOGLE_TTS_KEY"]}, timeout=120, json=body)
    if r.status_code >= 400:
        print("TTS hata:", r.status_code, r.text[:300])
    r.raise_for_status()
    open(path, "wb").write(base64.b64decode(r.json()["audioContent"]))
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def tts(model, text, path, speed=1.0):
    if model.startswith("vertex:"):
        return vertex_tts(model, text, path)
    if model.startswith("calm:"):
        return gtts(model[5:], calm(text), path, speed)
    if model.startswith(("tr-TR-", "en-US-", "gemini:")):
        return gtts(model, text, path, speed)
    from piper import PiperVoice
    v = PiperVoice.load(model)
    with wave.open(path, "wb") as w:
        try:
            from piper import SynthesisConfig
            v.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=1 / speed))
        except ImportError:
            v.synthesize(text, w, length_scale=1 / speed)
    with wave.open(path) as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    t = np.arange(int(len(x) * SR / sr)) / SR
    return np.interp(t, np.arange(len(x)) / sr, x)


def beep(f=880, d=0.07, v=0.25):
    t = np.arange(int(d * SR)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 30) * v


def mi(word):
    """Türkçe soru eki: ünlü uyumuna göre mı/mi/mu/mü."""
    for ch in reversed(word.lower()):
        if ch in "aı": return "mı"
        if ch in "ei": return "mi"
        if ch in "ou": return "mu"
        if ch in "öü": return "mü"
    return "mi"


def lively(q, lang, k, S=None, prev_lvl=None, duo=False):
    """Konuşma diline uygun, enerjik metin. Eski videodaki robotun konuşma balonları da spikere okutulur."""
    o = q["opts"]; L = "ABCD"
    pre = []
    if S is not None:
        if k == 0 and S.get("intro_bubble"):
            pre.append(S["intro_bubble"])
        sb = (S.get("section_bubbles") or {}).get(q.get("lvl"))
        if sb and q.get("lvl") != prev_lvl:
            pre.append(sb)
    if lang == "tr":
        intro = q.get("bubble_ask") or ["Hadi başlıyoruz! İlk soru:", "Sıradaki soru geliyor!", "Bakalım bunu bilecek misin?"][k % 3]
        opts = " ".join(f"{L[j]}, {x}." for j, x in enumerate(o))
        ans = f"Ve doğru cevap... {L[q['a']]}, {o[q['a']]}!"
        say = "Beş saniyen var!"
    else:
        intro = q.get("bubble_ask") or ["Let's go! First question:", "Here comes the next one!", "Let's see if you know this one!"][k % 3]
        opts = " ".join(f"{L[j]}, {x}." for j, x in enumerate(o))
        ans = f"And the answer is... {L[q['a']]}, {o[q['a']]}!"
        say = "You've got five seconds!"
    if q.get("bubble_reveal"):
        ans += " " + q["bubble_reveal"]
    if duo:
        return " ".join(pre), " ".join([intro, q["q"], opts]), say, ans
    return " ".join(pre + [intro, q["q"], opts]), say, ans


def clip(S, lang, model, idxs, out, tmp, style="lively", speed=1.0):
    W = {"tr": dict(n=["bir", "iki", "üç"], soru="Soru {n}.", dogru="Doğru cevap: {l}, {o}!", say="Süreniz başladı!"),
         "en": dict(n=["one", "two", "three"], soru="Question {n}.", dogru="The answer is {l}: {o}!", say="Your time starts now!")}[lang]
    segs, voice = [], []  # (görsel, süre), (başlangıç, ses)
    t = 0.0
    for k, i in enumerate(idxs):
        q = S["questions"][i]
        qi, ai = f"{tmp}/q{k}.jpg", f"{tmp}/a{k}.jpg"
        social.story_q(S, i, qi, num=k + 1, total=len(idxs), foot=" ")
        social.story_answer(S, i, ai)
        seg0 = t
        host = co = model
        if isinstance(model, (list, tuple)):
            host, co = model
        prev = S["questions"][idxs[k - 1]].get("lvl") if k else None
        if host != co:  # iki sunucu: kadın açılış/yorum + cevap, erkek soru
            pre, txt, say, dog = lively(q, lang, k, S, prev, duo=True)
            if pre:
                p0 = tts(co, pre, f"{tmp}/v.wav", speed); voice.append((t + 0.3, p0)); t += 0.3 + len(p0) / SR + 0.2
        elif style == "lively":
            txt, say, dog = lively(q, lang, k, S, prev)
        else:
            txt = W["soru"].format(n=W["n"][k]) + " " + q["q"] + " " + " ".join(f"{LET[j]}: {o}." for j, o in enumerate(q["opts"]))
            say, dog = W["say"], W["dogru"].format(l=LET[q["a"]], o=q["opts"][q["a"]])
        a = tts(host, txt, f"{tmp}/v.wav", speed); voice.append((t + 0.3, a))
        b = tts(host, say, f"{tmp}/v.wav", speed); tb = t + 0.3 + len(a) / SR + 0.3; voice.append((tb, b))
        cd = tb + len(b) / SR + 0.2
        for s in range(5):
            voice.append((cd + s, beep(1320 if s == 4 else 880)))
        qdur = cd + 5.2 - seg0
        segs.append((qi, qdur)); t = seg0 + qdur
        c = tts(co, dog + " " + q.get("why", ""), f"{tmp}/v.wav", speed)
        voice.append((t + 0.2, c))
        adur = 0.2 + len(c) / SR + 1.0
        segs.append((ai, adur)); t += adur
    total = t
    vo = np.zeros(int((total + 1) * SR)); duck = np.zeros_like(vo)
    for st, x in voice:
        s = int(st * SR); vo[s:s + len(x)] += x[:len(vo) - s]
        if len(x) > SR * 0.3: duck[s:s + len(x)] = 1
    k = int(0.25 * SR); duck = np.convolve(duck, np.ones(k) / k, mode="same")  # yumuşak kısma
    mus = music2.render(S.get("music", "neseli"), total + 0.5, seed=20261211)[:len(vo)]
    mus = np.pad(mus, (0, len(vo) - len(mus)))
    mix = vo * 1.0 + mus * (0.55 - 0.38 * duck)
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    with wave.open(f"{tmp}/mix.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    lst = f"{tmp}/list.txt"
    with open(lst, "w") as f:
        for img, d in segs:
            f.write(f"file '{os.path.abspath(img)}'\nduration {d:.3f}\n")
        f.write(f"file '{os.path.abspath(segs[-1][0])}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", f"{tmp}/mix.wav",
                    "-vf", "scale=720:1280,format=yuv420p", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", out], check=True)
    print(f"{out}: {total:.1f} sn")


def main(outdir):
    os.makedirs(outdir, exist_ok=True); tmp = os.path.join(outdir, "tmp"); os.makedirs(tmp, exist_ok=True)
    if os.environ.get("GOOGLE_TTS_KEY"):
        # (ad, model, hız): enerjik metin; Chirp 3 HD biraz hızlı + Gemini TTS sunucu üslubuyla
        V = {"tr_ikili_Achird_Aoede": (("vertex:tr:Achird", "vertex:tr:Aoede"), 1.0),
             "en_ikili_Achird_Aoede": (("vertex:en:Achird", "vertex:en:Aoede"), 1.0)}
    else:
        V = get_voices(os.path.join(outdir, "voices"))
    import datetime
    day = datetime.date(2026, 12, 11); row = B.calendar_row(day)
    for lang in ("tr", "en"):
        S = B.assemble(generate.normalize(json.load(open(f"sets/2026-12-11_{lang}.json", encoding="utf-8"))),
                       lang, row["series"], row[f"{lang}_theme"])
        idxs = B.story_picks(S, B.CFG["channels"][lang])[:2]
        for name, model in V.items():
            if name[:2] != lang:
                continue
            spd = 1.0
            if isinstance(model, tuple):
                model, spd = model
            try:
                clip(S, lang, model, idxs, os.path.join(outdir, f"ornek_{name}.mp4"), tmp, speed=spd)
            except Exception as e:
                print(f"{name} başarısız: {e}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/voice")
