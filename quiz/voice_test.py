"""Seslendirmeli uzun video testi: belirli günün setinden ilk N soruyla kısa video üretir (yayın yok)."""
import json, os, sys, time, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
from quiz import build_day as B, generate
from quiz.narrate import narrate
import quiz_long


def shorts(day, lang, out):
    import reel
    from quiz.narrate import narrate_short
    d = datetime.date.fromisoformat(day); row = B.calendar_row(d)
    S = B.assemble(generate.normalize(json.load(open(f"sets/{day}_{lang}.json", encoding="utf-8"))),
                   lang, row["series"], row[f"{lang}_theme"])
    S["music_seed"] = int(day.replace("-", "")) * 10
    from quiz import images
    images.attach(S, "out/vt/img")
    t0 = time.time()
    a = reel.render_level_short(S, "medium", out.replace(".mp4", "_short.mp4"), avoid=S["meta"].get("reel_picks") or (), voice=narrate_short)
    b = reel.render_reel(S, S["meta"]["reel_picks"], out.replace(".mp4", "_reel.mp4"), voice=narrate_short)
    print(f"SONUC shorts {a:.0f} sn, reel {b:.0f} sn, süre {time.time()-t0:.0f} sn")


def main(day, lang, n, out):
    d = datetime.date.fromisoformat(day); row = B.calendar_row(d)
    S = B.assemble(generate.normalize(json.load(open(f"sets/{day}_{lang}.json", encoding="utf-8"))),
                   lang, row["series"], row[f"{lang}_theme"])
    S["questions"] = S["questions"][:n]
    from quiz import images
    print("ATIF", images.attach(S, "out/vt/img"))
    S["music_seed"] = int(day.replace("-", "")) * 10
    t0 = time.time(); vo, vod = narrate(S); t1 = time.time()
    from quiz.narrate import script
    for k, role, txt in script(S):
        if vod and k in vod: print(f"PARCA {k} {role} {len(txt)} kr {vod[k]:.1f} sn {len(txt)/max(vod[k],0.1):.1f} kr/sn | {txt[:60]}")
    if vod: S["_vod"] = vod; S["intro_note"] = S["intro_note"].replace("7", "5")
    dur = quiz_long.render_video(S, out, workers=4, vo=vo); t2 = time.time()
    print(f"SONUC ses {t1-t0:.0f} sn, çizim {t2-t1:.0f} sn, video {dur:.0f} sn")


def thumbs(days, lang, out):
    """Sadece kapak testi: virgülle ayrılmış günler için kapak üretir."""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "render"))
    import thumb_pro
    from quiz import images
    for day in days.split(","):
        d = datetime.date.fromisoformat(day); row = B.calendar_row(d)
        S = B.assemble(generate.normalize(json.load(open(f"sets/{day}_{lang}.json", encoding="utf-8"))),
                       lang, row["series"], row[f"{lang}_theme"])
        images.attach(S, "out/vt/img")
        thumb_pro.make(S, os.path.join(os.path.dirname(out), f"thumb_{day}_{lang}.jpg"), lang)
        print("SONUC kapak", day, S.get("_thumb_credit"))


if __name__ == "__main__":
    if sys.argv[3] == "-1":
        thumbs(sys.argv[1], sys.argv[2], sys.argv[4])
    elif sys.argv[3] == "0":
        shorts(sys.argv[1], sys.argv[2], sys.argv[4])
    else:
        main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4])
