"""Tek cümle seslendirme denemesi: python -m quiz.tools.ses_dene <çıktı_dizini> "<cümle 1>" "<cümle 2>" ...
Her cümle 2 kez seslendirilir (yayın hattıyla aynı ayar, ASR denetimi dahil); Whisper dökümü yazdırılır."""
import os, sys, wave
import numpy as np
from quiz import tts
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for i, cumle in enumerate(sys.argv[2:]):
    for k in range(2):
        x = np.asarray(tts.speak(cumle, "tr", "host"), np.float32)
        p = os.path.join(out, f"cumle{i + 1}_deneme{k + 1}.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(tts.SR if hasattr(tts, "SR") else 44100)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
        try:
            from quiz import asr
            print("DÖKÜM", os.path.basename(p), "→", " ".join(w_ for _, _, w_ in asr.transcribe(x, tts.SR if hasattr(tts, "SR") else 44100, "tr")))
        except Exception as e: print("döküm yok", e)
