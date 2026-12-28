"""Uzun video v2 format örneği: python -m quiz.ornek_v2 <set tarihi> <imkansız soru no> <çıktı klasörü>"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
from quiz import build_day as B, images
from quiz.narrate import narrate
import quiz_long

day, imp, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
os.makedirs(out, exist_ok=True)
G = json.load(open(f"sets/{day}_tr.json" if not day.endswith("_b") else f"sets/{day[:-2]}_tr_b.json", encoding="utf-8"))
S = B.assemble(G, "tr", G.get("series", ""), G.get("theme", G.get("screen_title", "")))
S["meta"]["imkansiz_q"] = imp
images.attach(S, os.path.join(out, "img"), log=print)
S["music_seed"] = 4242; S["_slot"] = ""
quiz_long.prepare_v2(S)
S["_v3"] = os.environ.get("V3") == "1"
S["_next"] = B.next_video(__import__("datetime").date.fromisoformat(day[:10]), "b" if day.endswith("_b") else "", "tr")
print("sıradaki:", S["_next"])
print("İMKANSIZ:", S["questions"][-1]["q"], "| görsel:", S["questions"][-1].get("_img"))
if os.environ.get("ILK"):   # yalnız açılış: kanca + ilk bölüm + ilk 2 soru (hızlı önizleme)
    S["_n_total"] = len(S["questions"]); S["questions"] = S["questions"][:2] + S["questions"][-1:]
vo, vod = narrate(S, log=print)
if vod: S["_vod"] = vod
quiz_long.init(S.get("bg_motif"), S.get("_v3"))
quiz_long.render_video(S, os.path.join(out, "ornek_v2.mp4"), workers=4, vo=vo)
sc = quiz_long.timeline(S); t = 0; marks = []
for kind, d, kw in sc:
    marks.append((round(t, 2), kind, kw.get("qi"))); t += d
json.dump(marks, open(os.path.join(out, "timeline.json"), "w"))
print("süre", round(t, 1))
