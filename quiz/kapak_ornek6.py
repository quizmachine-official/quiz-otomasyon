"""Başlık rengi karşılaştırması: sarı (şimdiki), turuncu, karma (sarı başlık + turuncu marka öğeleri)."""
import os
from PIL import Image
from quiz.kapak_ornek4 import foto
from quiz.kapak_ornek3 import kart
OUT = "out/ornek"; os.makedirs(OUT, exist_ok=True)
m = foto("Mole poblano", ("mole",))
for p in ("gece", "turuncu", "karma"): kart(m, p, f"{OUT}/renk_{p}.jpg")
print("tamam")
