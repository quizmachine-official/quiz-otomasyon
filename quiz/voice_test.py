"""Seslendirmeli uzun video testi: belirli günün setinden ilk N soruyla kısa video üretir (yayın yok)."""
import json, os, sys, time, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
from quiz import build_day as B, generate
from quiz.narrate import narrate
import quiz_long


def main(day, lang, n, out):
    d = datetime.date.fromisoformat(day); row = B.calendar_row(d)
    S = B.assemble(generate.normalize(json.load(open(f"sets/{day}_{lang}.json", encoding="utf-8"))),
                   lang, row["series"], row[f"{lang}_theme"])
    S["questions"] = S["questions"][:n]
    S["music_seed"] = int(day.replace("-", "")) * 10
    t0 = time.time(); vo, vod = narrate(S); t1 = time.time()
    from quiz.narrate import script
    for k, role, txt in script(S):
        if vod and k in vod: print(f"PARCA {k} {role} {len(txt)} kr {vod[k]:.1f} sn {len(txt)/max(vod[k],0.1):.1f} kr/sn | {txt[:60]}")
    if vod: S["_vod"] = vod; S["intro_note"] = S["intro_note"].replace("7", "5")
    dur = quiz_long.render_video(S, out, workers=4, vo=vo); t2 = time.time()
    print(f"SONUC ses {t1-t0:.0f} sn, çizim {t2-t1:.0f} sn, video {dur:.0f} sn")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4])
