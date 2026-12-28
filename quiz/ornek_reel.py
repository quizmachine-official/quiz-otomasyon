"""Dikey format örnekleri (merdiven, Instagram seviye Reels'i, YouTube seviye Shorts'u): python -m quiz.ornek_reel <gün[_b]> <çıktı>"""
import json, os, sys, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
from quiz import build_day as B, images
from quiz.narrate import narrate_short as voice
import reel, quiz_long, ig_cover, short_cover

day, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
slot = "b" if day.endswith("_b") else ""
G = json.load(open(f"sets/{day[:10]}_tr{'_b' if slot else ''}.json", encoding="utf-8"))
S = B.assemble(G, "tr", G.get("series", ""), G.get("theme", G.get("screen_title", "")))
images.attach(S, os.path.join(out, "img"), log=print)
S["_v3"] = True; S["_slot"] = slot
ch = B.mix_levels(B.slot_cfg("tr", slot), S, day[:10])
base = set()
b = quiz_long.pick_bonus(S)
if b is not None: base.add(b)
base.add(quiz_long.pick_impossible(S))
lvp = {sh["level"]: reel.best_picks(S, sh["level"], 3, base) for sh in ch["youtube"]["shorts"]}
imp = quiz_long.pick_impossible(S)
lp = reel.ladder_picks(S, base.union(*lvp.values()), imp)
for i in lp: S["questions"][i]["_lad"] = "impossible" if i == imp else S["questions"][i]["lvl"]
S["meta"]["reel_picks"] = lp; S["_short_picks"] = lvp; S["_lad_lv"] = [S["questions"][i]["_lad"] for i in lp]
lv = list(lvp)[0]; av = sorted(B.short_avoid(S))

def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
reel.render_ladder(S, lp, os.path.join(out, "merdiven_hizli_mod.mp4"), voice=voice)
if os.environ.get("SADECE") != "merdiven":
    reel.render_level_ig(S, lv, os.path.join(out, f"2_seviye_instagram_{lv}.mp4"), avoid=av, voice=voice)
    reel.render_level_short(S, lv, os.path.join(out, f"3_seviye_youtube_shorts_{lv}.mp4"), avoid=av, voice=voice)
lp = S.get("_final_picks") or lp
q0 = max(lp, key=lambda i: reel.cover_score(S["questions"][i]))
ig_cover.make(S, q0, S["questions"][q0]["lvl"], os.path.join(out, "kapak_merdiven.jpg"), "tr", n=len(lp), badge=__import__("reel_v3").lad_title(S, None))
if os.environ.get("SADECE") != "merdiven": ig_cover.make(S, lvp[lv][0], lv, os.path.join(out, f"kapak_seviye_{lv}.jpg"), "tr")
for f in sorted(os.listdir(out)):
    if f.endswith(".mp4"): print(f, round(dur(os.path.join(out, f)), 1), "sn")
print("merdiven:", [i + 1 for i in lp], "seviye", lv, [i + 1 for i in lvp[lv]])
