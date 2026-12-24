"""Ses örneği: Quiz Makinesi Shorts'unu Listemetre'nin seslendirme ayarıyla (tek anlatıcı, talimatsız doğal okuma) üretir.
Kullanım: python quiz/render/ses_ornek.py set.json out.mp4"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quiz import build_day as B, generate, images, tts
from quiz.narrate import narrate_short
import reel

tts.STYLE["tr"] = ""                                     # Listemetre: stil talimatı yok, doğal okuma
tts.VOICES["tr"]["co"] = tts.VOICES["tr"]["host"]        # Listemetre: tek anlatıcı
G = json.load(open(sys.argv[1], encoding="utf-8"))
S = B.assemble(generate.normalize(G), "tr", "genel", G.get("theme", "Kış"))
images.attach(S, "/tmp/ses_img")
reel.init() if hasattr(reel, "init") else None
reel.render_level_short(S, "medium", sys.argv[2], voice=narrate_short)
print("tamam")
