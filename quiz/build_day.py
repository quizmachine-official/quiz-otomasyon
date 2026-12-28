"""Bir günün tüm içeriğini üretir: sorular → doğrulama → videolar ve görseller → yayın listesi (manifest).

Kullanım:
  python -m quiz.build_day                       # yarının içeriği (Türkiye saatine göre)
  python -m quiz.build_day --date 2026-12-14
  python -m quiz.build_day --date 2026-12-14 --offline-set data/ornek_set_tr.json --langs tr   # yapay zekasız test
"""
import argparse, csv, json, os, sys, time, traceback
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "quiz", "render"))
from . import db  # noqa: E402

CFG = yaml.safe_load(open(os.path.join(ROOT, "config", "channels.yaml"), encoding="utf-8"))
STR = yaml.safe_load(open(os.path.join(ROOT, "config", "strings.yaml"), encoding="utf-8"))
TZ = ZoneInfo(CFG.get("timezone", "Europe/Istanbul"))

AUTO_THEMES = [  # takvimde gün yoksa sırayla kullanılır
    ("Bilim: Kimya ve Elementler", "Science: Chemistry & Elements"), ("Tarih: Orta Çağ", "History: The Middle Ages"),
    ("Coğrafya: Başkentler ve Şehirler", "Geography: Capitals & Cities"), ("Hayvanlar: Okyanus Canlıları", "Animals: Ocean Life"),
    ("Mucitler ve İcatlar", "Inventors & Inventions"), ("Sanat ve Mimari", "Art & Architecture"),
    ("Genel Kültür (karışık)", "General Knowledge (mixed)"), ("Spor Tarihi", "Sports History"),
    ("Uzay ve Astronomi", "Space & Astronomy"), ("Dünya Mutfakları", "World Cuisines"),
    ("Türkiye: Doğa ve Coğrafya", "Europe: Nature & Geography"), ("Dil ve Kelimeler", "Language & Words"),
    ("İnsan Vücudu", "The Human Body"), ("Bitkiler Dünyası", "The Plant World"),
]

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def calendar_row(day, slot=""):
    """slot "" = günün ana videosu (calendar.csv), "b" = ikinci video (calendar_b.csv)."""
    fn = "calendar.csv" if not slot else f"calendar_{slot}.csv"
    path = os.path.join(ROOT, "config", fn)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["date"] == str(day):
                    return r
    if slot:
        return None
    tr, en = AUTO_THEMES[day.toordinal() % len(AUTO_THEMES)]
    series = "Kolaydan Zora" if day.weekday() == 0 else "Temalı Test"
    return {"date": str(day), "series": series, "tr_theme": tr, "en_theme": en, "special": "",
            "instagram": "Reel + Carousel" if day.weekday() in (1, 4) else "Reel + Story", "tr_title": "", "en_title": ""}

def next_video(day, slot, lang="tr"):
    """Bitiş ekranında duyurulacak sıradaki uzun video: (ne zaman, konu) ya da None."""
    import datetime as _dt
    d = day if not isinstance(day, str) else _dt.date.fromisoformat(day)
    try:
        if slot == "b": r, when = calendar_row(d, ""), ("Bu akşam 20:00'de" if lang == "tr" else "Tonight")
        else: r, when = calendar_row(d + _dt.timedelta(days=1), "b") or calendar_row(d + _dt.timedelta(days=1), ""), ("Yarın" if lang == "tr" else "Tomorrow")
        th = (r or {}).get("tr_theme" if lang == "tr" else "en_theme")
        return (when, th) if th else None
    except Exception:
        return None


def music_for(series, theme):
    m = CFG["music"]; t = theme.lower()
    for k, v in m["by_keyword"].items():
        if k in t: return v
    return m["by_series"].get(series, m["default"])

def motif_for(theme):
    t = theme.lower()
    return "geo" if any(k in t for k in ("coğrafya", "geography", "nehir", "river", "dağ", "mountain", "şehir", "cities")) else None

def assemble(G, lang, series, theme):
    """Üretilen içerik + sabit metinler → video şablonunun beklediği set."""
    s = STR[lang]; n = len(G["questions"])
    rows = ([["0–10", ""], ["11–20", ""], ["21–26", ""], ["27–30", ""]] if n > 20
            else [["0–7", ""], ["8–13", ""], ["14–17", ""], ["18–20", ""]])
    for r, lab in zip(rows, G.get("score_labels", [])): r[1] = lab
    S = {
        "lang": lang, "theme": theme, "brand": CFG["channels"][lang]["brand"], "title": G.get("screen_title", theme.upper())[:24],
        "intro_big": s["intro_big"].format(n=n), "intro_sub": s["intro_sub"], "intro_note": s["intro_note"],
        "intro_bubble": G.get("intro_bubble", ""), "q_label": s["q_label"], "section_range": s["section_range"],
        "score_title": s["score_title"], "score_rows": rows, "score_cta": s["score_cta"],
        "outro_1": s["outro_1"], "outro_2": s["outro_2"], "fact_title": s["fact_title"], "levels": s["levels"],
        "section_bubbles": G.get("section_bubbles", {}), "music": music_for(series, theme),
        "reel_music": "neseli" if music_for(series, theme) != "neseli" else "yarisma",
        "bg_motif": motif_for(theme), "questions": G["questions"],
        "meta": {k: G.get(k) for k in ("youtube_title", "youtube_intro", "tags", "thumb_top", "thumb_badge", "thumb_img", "thumb_style",
                                       "thumb_hook", "thumb_q", "thumb_vs", "thumb_img2", "thumb_sticker", "thumb_kart", "thumb_img_onay", "thumb_dosya", "thumb_kicker", "imkansiz_q", "bonus_q",
                                       "reel_caption", "carousel_caption", "reel_picks", "carousel_picks", "story_pick")},
    }
    return S

def at(day, hhmm):
    """'20:00' o gün; '+1 11:00' ertesi gün. 06:00'dan önceki saatler zaten ertesi güne düşer."""
    plus = 0
    if hhmm.startswith("+"):
        p, hhmm = hhmm.split(None, 1); plus = int(p[1:])
    h, m, *sec = map(int, hhmm.split(":"))
    d = (day if h >= 6 else day + timedelta(days=1)) + timedelta(days=plus)
    return datetime(d.year, d.month, d.day, h, m, sec[0] if sec else 0, tzinfo=TZ).isoformat()

LV_ORDER = ("easy", "medium", "hard", "expert")

def story_picks(S, ch):
    """Seri story soruları: kolaydan zora birer soru; Reel, carousel ve Shorts'ta kullanılmayanlardan."""
    m = S["meta"]; n = int(ch["instagram"].get("story_questions", 1)); qs = S["questions"]
    used = set(m.get("reel_picks") or []) | set(m.get("carousel_picks") or []) | short_avoid(S)
    for sh in ch["youtube"].get("shorts", []):  # reel.render_level_short ile aynı seçim
        import reel
        used |= set((S.get("_short_picks") or {}).get(sh["level"]) or reel.best_picks(S, sh["level"], 3, m.get("reel_picks") or ()))
    levels = [l for l in LV_ORDER if any(q.get("lvl") == l for q in qs)]
    want = (levels[:n] if n <= len(levels) else levels + levels[:n - len(levels)])
    out = []
    for lv in want:
        cand = [i for i, q in enumerate(qs) if q.get("lvl") == lv and i not in out]
        free = [i for i in cand if i not in used]
        out.append((free or cand or [i for i in range(len(qs)) if i not in out])[-1])
    return out

def story_slots(ig, n):
    """(alt tür, saat) listesi: n soru hikâyesi aynı dakikada (1'er sn arayla, aynı yayın turunda sırayla çıkar),
    tek cevap hikâyesi, yeni video hikâyesi."""
    q = ig["story_question_time"]
    slots = [(f"soru {k + 1}/{n}", f"{q}:{k:02d}") for k in range(n)]
    return slots + [("cevaplar", ig["story_answer_time"]), ("yeni video", ig["story_new_video_time"])]

def ig_kapak(S, lv, files, p, lang, log=log):
    """Seviye Reels'i için Instagram kapağı (ig_cover, I tasarımı). Kapak fotoğrafı sayfanın kimliği (kullanıcı 28 Ara):
    konuyla doğrudan ilgili, en kaliteli, NET fotoğraf seçilir. Öncelik: set meta.ig_kapak[lv] (elle seçilen soru no, 1'den)
    > o Reels'in sorularından onaylı ve cevabı ele vermeyen (net kullanılabilen) en yüksek çözünürlüklü fotoğraf
    > bulanık zorunlu olanlar > maskot."""
    try:
        import ig_cover
        from PIL import Image
        qs = S["questions"]; man = ((S.get("meta") or {}).get("ig_kapak") or {}).get(lv)
        picks = (S.get("_short_picks") or {}).get(lv) or []
        def score(i):
            q = qs[i]; pth = q.get("_img")
            if not pth or q.get("_ph") or not os.path.exists(pth): return -1
            try: w, h = Image.open(pth).size
            except Exception: return -1
            net = q.get("img_acik") is True or bool(q.get("_konu"))
            onay = bool(q.get("img_onay") or q.get("konu_onay"))
            return (4 if net else 0) + (2 if onay else 0) + min(2.0, w * h / 2.0e6) - (3 if min(w, h) < 700 else 0)
        if man: qi = int(man) - 1
        else:
            cand = [c for c in picks if 0 <= c < len(qs)]   # yalnız o Reels'teki sorular: kapak videonun içeriğini anlatmalı
            qi = max(cand, key=score) if cand and max(map(score, cand)) >= 0 else (picks[0] if picks else next(i for i, q in enumerate(qs) if q.get("lvl") == lv))
        log(f"[{lang}] {lv} reel kapağı: soru {qi + 1} fotoğrafı")
        return ig_cover.make(S, qi, lv, p(f"reel_{lv}_kapak.jpg"), lang)
    except Exception as e:
        log(f"[{lang}] {lv} reel kapağı üretilemedi: {e!s:.120}"); return files.get(f"short_{lv}_kapak")

def cover_ms(path):
    """reel.py'nin yazdığı Instagram kapak anı (ms); reel_<lv>.mp4 kopyası için kaynak short_<lv>.mp4'ün değeri."""
    for c in (path, os.path.join(os.path.dirname(path), os.path.basename(path).replace("reel_", "short_", 1))):
        try: return int(open(c + ".kapak_ms").read().strip())
        except Exception: pass
    return None

def ig_safe(path, log=log, max_mb=90, cover=None):
    """Instagram Reel kurallarına uygun yeniden kodlama: 30 fps sabit, kapalı GOP (2 sn), en çok ~5 Mbps,
    AAC 128 kbps 48 kHz, moov başta, 90 sn üstü kırpılmaz ama boyut 90 MB altında tutulur.
    cover: kapak görseli (1080x1920). Instagram API özel kapağı yalnız herkese açık adresten alıyor (depo gizli);
    bu yüzden kapak videonun EN SONUNA 0,2 sn eklenir ve thumb_offset o kareyi gösterir (döngüde fark edilmez)."""
    import subprocess, json as _j
    dur = float(_j.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                                        capture_output=True, text=True).stdout)["format"]["duration"])
    kbps = int(min(5000, max(1500, (max_mb * 8000) / max(dur, 1) - 160)))
    tmp = path + ".ig.mp4"
    if cover and os.path.exists(cover):
        inp = ["-i", path, "-loop", "1", "-framerate", "30", "-t", "0.2", "-i", cover, "-f", "lavfi", "-t", "0.2", "-i", "anullsrc=r=48000:cl=stereo"]
        fc = ("[0:v]fps=30,scale=1080:1920,setsar=1,format=yuv420p[v0];[1:v]fps=30,scale=1080:1920,setsar=1,format=yuv420p[v1];"
              "[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];[2:a]aformat=sample_rates=48000:channel_layouts=stereo[a1];"
              "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
        mp = ["-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
    else:
        inp, mp = ["-i", path], []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inp, *mp, "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-r", "30", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0", "-flags", "+cgop",
                    "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", tmp], check=True)
    if cover and os.path.exists(cover):
        with open(path + ".kapak_ms", "w") as f: f.write(str(int((dur + 0.1) * 1000)))
    os.replace(tmp, path)
    log(f"[ig] reel Instagram'a uygun hale getirildi: {dur:.0f} sn, {os.path.getsize(path) / 1e6:.1f} MB")


def slot_cfg(lang, slot=""):
    """Kanal ayarlarının o yuva (slot) için hali. slot "b": *_b anahtarları kullanılır; hikâye/carousel yok."""
    import copy
    ch = copy.deepcopy(CFG["channels"][lang])
    if not slot:
        return ch
    yt, ig = ch["youtube"], ch["instagram"]
    yt["video_time"] = yt.get(f"video_time_{slot}", yt["video_time"]); yt["shorts"] = yt.get(f"shorts_{slot}", [])
    ig["reel_time"] = ig.get(f"reel_time_{slot}", ig["reel_time"]); ig["extra_reels"] = ig.get(f"extra_reels_{slot}", [])
    ig["no_stories"] = True
    return ch


def short_avoid(S):
    """Shorts/Reels/story'ye girmeyecek sorular: ana Reels'tekiler, İMKANSIZ (uzun videonun kancası) ve BONUS
    (cevabı videoda yok, 2 gün sonra yorumda açıklanır)."""
    av = set((S.get("meta") or {}).get("reel_picks") or ())
    try:
        import quiz_long
        b = quiz_long.pick_bonus(S)
        if b is not None: av.add(b)
        if S["lang"] in (CFG.get("long_v2") or {}).get("langs", []):
            av.add(quiz_long.pick_impossible(dict(S, questions=[dict(q, lvl="_x") if k == b else q for k, q in enumerate(S["questions"])])))
    except Exception: pass
    return av

def mix_levels(ch, S, day):
    """Shorts/ek Reels seviyeleri karışık (28 Ara, kullanıcı isteği): kolay/orta/zor/uzman günden güne ve videodan videoya
    rastgele; aynı videonun Shorts'ları farklı seviyede. Tohum gün+yuva+dil: yeniden üretimde aynı seçim çıkar."""
    import random, zlib
    av = short_avoid(S)
    have = [l for l in LV_ORDER if sum(q.get("lvl") == l and i not in av for i, q in enumerate(S["questions"])) >= 3]  # Shorts 3 soru
    sh = ch["youtube"].get("shorts", [])
    if len(have) < 2 or not sh: return ch
    rng = random.Random(zlib.crc32(f'{day}|{S.get("_slot", "")}|{S["lang"]}'.encode()))
    er_ = ch["instagram"].get("extra_reels", [])
    need = max(len(sh), len(er_))
    pool = []
    while len(pool) < need: pool += rng.sample(have, len(have))
    for x, lv in zip(sh, pool): x["level"] = lv
    for x, lv in zip(er_, pool): x["level"] = lv   # Instagram seviye Reels'leri: ilkleri Shorts'la aynı seviye, kalanlar farklı
    return ch

def render_all(S, day, outdir, row, log=log):
    import quiz_long, reel, thumb, social
    lang = S["lang"]; m = S["meta"]; s = STR[lang]; slot = S.get("_slot", ""); ch = slot_cfg(lang, slot); ch = mix_levels(ch, S, day)
    tag = lang + (f"_{slot}" if slot else "")
    p = lambda name: os.path.join(outdir, f"{day}_{tag}_{name}")
    files = {}
    reuse = os.environ.get("QUIZ_REUSE") == "1"  # geliştirme: var olan videoyu yeniden üretme
    log(f"[{lang}] uzun video")
    if not (reuse and os.path.exists(p("video.mp4"))):
        V = S
        if lang in (CFG.get("long_v2") or {}).get("langs", []):  # v2 format (27 Ara): kanca, puan, İMKANSIZ soru — Shorts/Reel etkilenmez
            import copy
            V = quiz_long.prepare_v2(copy.deepcopy(S)); V["_next"] = next_video(day, slot, lang)
            V["_v3"] = bool((CFG.get("long_v2") or {}).get("v3"))
            log(f"[{lang}] uzun video v2, İMKANSIZ: {V['questions'][-1]['q'][:60]}")
        vo = None
        if CFG.get("voiceover", {}).get("enabled"):
            from quiz.narrate import narrate
            vo, vod = narrate(V, log=log)
            if vod:
                V["_vod"] = vod
                V["_note0"] = V["intro_note"]
                V["intro_note"] = V["intro_note"].replace("7", "5")  # sesliyse okunduktan sonra 5 sn
        try:
            quiz_long.render_video(V, p("video.mp4"), workers=4, vo=vo)
        except Exception as e:
            if not vo:
                raise
            log(f"[{lang}] seslendirmeli video başarısız ({e!s:.120}), seslendirmesiz yeniden üretiliyor")
            V.pop("_vod", None); V["intro_note"] = V.get("_note0", V["intro_note"])
            quiz_long.render_video(V, p("video.mp4"), workers=4)
        if V is not S: S["_chapters"] = V.get("_chapters")
        S.pop("_vod", None); S["intro_note"] = S.pop("_note0", S["intro_note"])  # Shorts/Reel şimdilik eski (seslendirmesiz) zamanlamayla
    files["video"] = p("video.mp4")
    log(f"[{lang}] kapak")
    try:  # Pro+ kapak (soru fotoğrafı ya da emoji ile)
        import thumb_pro
        thumb_pro.make(S, p("thumbnail.jpg"), lang); files["thumbnail"] = p("thumbnail.jpg")
    except Exception as e:
        log(f"[{lang}] yeni kapak üretilemedi ({e!s:.120}), eski şablon kullanılıyor")
        thumb.main(m.get("thumb_top") or S["title"], s["thumb_n"].format(n=len(S["questions"])),
                   m.get("thumb_badge") or s["thumb_badge_default"], p("thumbnail.png")); files["thumbnail"] = p("thumbnail.png")
    log(f"[{lang}] reel/shorts")
    if lang in (CFG.get("long_v2") or {}).get("langs", []) and (CFG.get("long_v2") or {}).get("v3"):
        S["_v3"] = True   # Shorts/Reels de uzun videoyla aynı v3 görünümde
    voice = None
    if CFG.get("voiceover", {}).get("enabled"):
        from quiz.narrate import narrate_short as voice
    ladder = bool(S.get("_v3"))
    if ladder:   # Merdiven (28 Ara): önce seviye Shorts'larının soruları ayrılır, merdiven kalanlardan; ikisi çakışmaz
        base = set()
        try:
            import quiz_long
            b = quiz_long.pick_bonus(S); base |= ({b} if b is not None else set())
            base.add(quiz_long.pick_impossible(dict(S, questions=[dict(q, lvl="_x") if k == b else q for k, q in enumerate(S["questions"])])))
        except Exception: pass
        lvp = {sh["level"]: reel.best_picks(S, sh["level"], 3, base) for sh in ch["youtube"].get("shorts", [])}
        used = set(base).union(*lvp.values()) if lvp else set(base)
        imp = None
        try: imp = quiz_long.pick_impossible(dict(S, questions=[dict(q, lvl="_x") if k == b else q for k, q in enumerate(S["questions"])]))
        except Exception: pass
        import zlib
        lp = reel.ladder_picks(S, used, imp, seed=zlib.crc32(f'lad|{day}|{S.get("_slot", "")}|{lang}'.encode()))
        if len(lp) >= 3:
            for i in lp: S["questions"][i]["_lad"] = "impossible" if i == imp else S["questions"][i]["lvl"]
            m["reel_picks"] = lp; S["_short_picks"] = lvp; S["_lad_lv"] = [S["questions"][i]["_lad"] for i in lp]
        else: ladder = False
    if not (reuse and os.path.exists(p("reel.mp4"))):
        (reel.render_ladder if ladder else reel.render_reel)(S, m["reel_picks"], p("reel.mp4"), voice=voice)
        rk = None
        try:  # Instagram kapağı: Reel'in ilk sorusu (merdivende rozet "KOLAYDAN UZMANA")
            import ig_cover
            if ladder and S.get("_final_picks"): m["reel_picks"] = S["_final_picks"]   # süre yüzünden basamak düştüyse
            q0 = (max(m["reel_picks"], key=lambda i: reel.cover_score(S["questions"][i])) if ladder else m["reel_picks"][0])
            rk = ig_cover.make(S, q0, S["questions"][q0].get("lvl", "easy"), p("reel_kapak.jpg"), lang, n=len(m["reel_picks"]),
                               badge=__import__("reel_v3").lad_title(S, None) if ladder else None)
        except Exception as e:
            log(f"[{lang}] reel kapağı üretilemedi: {e!s:.120}")
        ig_safe(p("reel.mp4"), log, cover=rk)
        import subprocess as _sp
        _d = float(_sp.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p("reel.mp4")], capture_output=True, text=True).stdout or 0)
        if ladder and _d > reel.IG_MAX_SEC:   # 28 Ara: 3 basamak sığmadıysa hızlı modda (spiker soruyu okumaz) yeniden
            log(f"[{lang}] merdiven {_d:.0f} sn, hızlı modda yeniden üretiliyor")
            reel.render_ladder(S, m["reel_picks"], p("reel.mp4"), voice=voice, fast=True); ig_safe(p("reel.mp4"), log, cover=rk)
    files["reel"] = p("reel.mp4")
    av = sorted(short_avoid(S))
    for sh in ch["youtube"].get("shorts", []):
        lv = sh["level"]; log(f"[{lang}] shorts: {lv}")
        if not (reuse and os.path.exists(p(f"short_{lv}.mp4"))):
            reel.render_level_short(S, lv, p(f"short_{lv}.mp4"), avoid=av, voice=voice)
        files[f"short_{lv}"] = p(f"short_{lv}.mp4")
        try:  # Shorts kapağı (dikey, soru + şıklar): Shorts'un ilk sorusu
            import short_cover
            pk = reel.best_picks(S, lv, 3, av)   # Shorts'taki sorularla birebir aynı (en etkili görselliler)
            S.setdefault("_short_picks", {})[lv] = pk
            if pk: files[f"short_{lv}_kapak"] = short_cover.make(S, pk[0], lv, p(f"short_{lv}_kapak.jpg"), lang)
        except Exception as e:
            log(f"[{lang}] shorts kapağı ({lv}) üretilemedi: {e!s:.120}")
    for er in ch["instagram"].get("extra_reels", []) if ch["instagram"].get("enabled") else []:
        lv = er["level"]; src = None
        try:  # Instagram sürümü ayrı üretilir (28 Ara): aynı sorular, son soru da cevaplı, YouTube'a yönlendirme yok
            ig_av = sorted(set(av) - set((S.get("_short_picks") or {}).get(lv) or []))
            reel.render_level_ig(S, lv, p(f"igreel_{lv}.mp4"), avoid=ig_av, voice=voice); src = p(f"igreel_{lv}.mp4")
        except Exception as e:
            log(f"[{lang}] Instagram seviye reel'i ({lv}) üretilemedi: {e!s:.120}"); src = files.get(f"short_{lv}")
            if not src: continue
        try:  # Instagram'a uygun kodlanır; 46 sn'yi aşarsa atlanır
            import shutil, subprocess
            dst = p(f"reel_{lv}.mp4"); shutil.copy(src, dst); ig_safe(dst, log, cover=ig_kapak(S, lv, files, p, lang, log))
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst],
                                     capture_output=True, text=True).stdout or 0)
            if d > reel.IG_MAX_SEC:   # 3 soru sığmadıysa en iyi görselli 2 soruyla yeniden (atlamak yerine)
                log(f"[{lang}] ek reel ({lv}) {d:.0f} sn, 2 soruyla yeniden üretiliyor")
                reel.render_level_ig(S, lv, p(f"igreel_{lv}.mp4"), n=2, avoid=ig_av, voice=voice)
                shutil.copy(p(f"igreel_{lv}.mp4"), dst); ig_safe(dst, log, cover=ig_kapak(S, lv, files, p, lang, log))
                d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst],
                                         capture_output=True, text=True).stdout or 0)
            if d > reel.IG_MAX_SEC:
                log(f"[{lang}] ek reel ({lv}) {d:.0f} sn, Instagram sınırını aşıyor, atlandı"); continue
            files[f"reel_{lv}"] = dst
        except Exception as e:
            log(f"[{lang}] ek reel ({lv}) hazırlanamadı: {e!s:.120}")
    if ch["instagram"].get("no_stories"):
        return files
    log(f"[{lang}] story'ler")
    ig = ch["instagram"]; picks = story_picks(S, ch); n = len(picks)
    qt, atime = ig["story_question_time"], ig["story_answer_time"]
    gap = round(((int(atime[:2]) * 60 + int(atime[3:])) - (int(qt[:2]) * 60 + int(qt[3:]))) % 1440 / 60)
    foot = social.T[lang]["foot_at"].format(t=atime, h=gap)
    for k, i in enumerate(picks, 1):
        social.story_q(S, i, p(f"story{k}.jpg"), num=k, total=n, foot=foot)
    social.story_answers(S, picks, p(f"story{n + 1}.jpg"))
    social.story_new(S, files["thumbnail"], p(f"story{n + 2}.jpg"))
    for k in range(1, n + 3):
        social.image_to_video(p(f"story{k}.jpg"), p(f"story{k}.mp4"), dur=7, music_style=S.get("reel_music", "neseli"),
                             seed=(S.get("music_seed") or 0) + 100 + k)
        files[f"story{k}"] = p(f"story{k}.mp4")
    if "carousel" in row.get("instagram", "").lower():
        log(f"[{lang}] carousel")
        cdir = p("carousel"); social.carousel(S, m["carousel_picks"], cdir)
        slides = []
        for f in sorted(os.listdir(cdir)):
            if f.endswith(".jpg"):
                v = os.path.join(cdir, f[:-4] + ".mp4")
                social.image_to_video(os.path.join(cdir, f), v, dur=5, music_style=S.get("reel_music", "neseli"), zoom=False,
                                     seed=(S.get("music_seed") or 0) + 200)
                slides.append(v)
        files["carousel"] = slides
    return files

def manifest_entries(S, files, day, row):
    lang = S["lang"]; m = S["meta"]; s = STR[lang]; ch = slot_cfg(lang, S.get("_slot", "")); ch = mix_levels(ch, S, day)
    title = (row.get(f"{lang}_title") if row.get("_series_native") else "") or m.get("youtube_title") or S["title"]
    from quiz import images
    cr = images.credit_block(S, lang=lang)
    chap = ""
    if S.get("_chapters"):  # YouTube bölümleri: ilki 00:00, her biri en az 10 sn, en az 3 tane
        def ts(x):
            x = int(x); return f"{x // 60:02d}:{x % 60:02d}"
        L = {"intro": "Giriş" if lang == "tr" else "Intro", "score": "Puan tablosu" if lang == "tr" else "Score table"}
        lines = []
        for t0, kind, lvl, a, b in S["_chapters"]:
            if kind == "section":
                nm = s["levels"].get(lvl, lvl)
                label = ("Bonus soru" if lang == "tr" else "Bonus question") if lvl == "bonus" else ("İmkansız soru" if lang == "tr" else "Impossible question") if lvl == "impossible" else (f"{nm.title()} sorular ({a}–{b})" if lang == "tr" else f"{nm.capitalize()} questions ({a}–{b})")
            else:
                label = L[kind]
            if lines and t0 - lines[-1][0] < 10:  # 10 sn'den kısa bölüm olmaz: öncekinin yerine geçer
                lines[-1] = (lines[-1][0], label); continue
            lines.append((t0, label))
        if len(lines) >= 3:
            chap = ("Bölümler:" if lang == "tr" else "Chapters:") + "\n" + "\n".join(f"{ts(t0)} {lb}" for t0, lb in lines)
    desc = f'{m.get("youtube_intro", "")}\n\n{s["description_tail"]}\n\n{" ".join(s["hashtags"])}'.strip()
    if chap: desc = desc + "\n\n" + chap
    bcev = bold = bnew = None
    try:
        import quiz_long
        bi = quiz_long.pick_bonus(S)
        if bi is not None and lang in (CFG.get("long_v2") or {}).get("langs", []):
            bq = S["questions"][bi]; opt = f'{"ABCD"[bq["a"]]}) {bq["opts"][bq["a"]]}'
            bcev = (f'BONUS sorunun cevabı: {opt}\nBilen herkesi tebrik ederiz, puanını {2 * quiz_long.POINTS.get(bq.get("lvl"), 10)} artır! '
                    f'Yeni videolarda yeni BONUS sorular seni bekliyor.' if lang == "tr" else
                    f'The BONUS answer: {opt}\nCongrats if you got it, add {2 * quiz_long.POINTS.get(bq.get("lvl"), 10)} points! More BONUS questions in the next videos.')
            if bq.get("fact"): bcev += "\n\n" + bq["fact"]
            bold = ("BONUS sorunun cevabı 2 gün sonra yorumlarda! Tahminini şimdiden yorumlara yaz." if lang == "tr" else
                    "The BONUS answer will be revealed in the comments in 2 days! Drop your guess now.")
            bnew = (f"BONUS SORUNUN CEVABI: {opt}" if lang == "tr" else f"BONUS ANSWER: {opt}")
            desc = bold + "\n\n" + desc
    except Exception as e:
        log(f"[{lang}] bonus cevabı hazırlanamadı: {e!s:.100}")
    if cr: desc = (desc + "\n\n" + cr)[:4900]
    tags = (m.get("tags") or [])[:15]
    E = []
    yt, ig = ch["youtube"], ch["instagram"]
    if yt.get("enabled"):
        E.append(dict(platform="youtube", channel=lang, kind="video", file=files["video"], thumbnail=files["thumbnail"],
                      title=title[:100], description=desc, tags=tags, category_id=yt["category_id"],
                      language=yt["default_language"], publish_at=at(day, yt["video_time"]), **({"bonus_cevap": bcev, "bonus_gun": 2, "bonus_desc_old": bold, "bonus_desc_new": bnew} if bcev else {})))
        base_t = (m.get("thumb_top") or S["title"]).strip()
        for sh in yt.get("shorts", []):
            lv = sh["level"]
            stitle = f'{base_t} | {s["short_round"].format(lv=s["levels"][lv].capitalize() if lang == "en" else s["levels"][lv].title())} #shorts'
            E.append(dict(platform="youtube", channel=lang, kind="short", level=lv, file=files[f"short_{lv}"], **({"thumbnail": files[f"short_{lv}_kapak"]} if files.get(f"short_{lv}_kapak") else {}),
                          title=stitle[:100], description=s["short_desc"].format(n=len(S["questions"])) + "\n{video_url}\n\n" + " ".join(s["hashtags"][:4])
                          + (("\n\n" + ("Görsel kaynakları ve lisansları ana videonun açıklamasında." if lang == "tr" else "Image sources and licences are in the main video's description.")) if cr else ""),
                          tags=tags, category_id=yt["category_id"], language=yt["default_language"], publish_at=at(day, sh["time"])))
    if ig.get("enabled"):
        cap = (m.get("reel_caption") or "") + "\n" + s["reel_tail"]
        rc = images.credit_block(S, m.get("reel_picks") or [], lang)
        if rc: cap = (cap + "\n\n" + rc)[:2150]
        E.append(dict(platform="instagram", channel=lang, kind="reel", file=files["reel"], caption=cap, publish_at=at(day, ig["reel_time"]),
                      **({"thumb_offset": cover_ms(files["reel"])} if cover_ms(files["reel"]) else {})))
        for er in ig.get("extra_reels", []):
            lv = er["level"]
            if not files.get(f"reel_{lv}"): continue
            lvn = s["levels"][lv]
            ecap = (f'{S["title"]} · {lvn.capitalize() if lang == "en" else lvn.title()} '
                    + ("seviye turu! Kaç tane bildin? 👇" if lang == "tr" else "level round! How many did you get? 👇")
                    + "\n" + s["reel_tail"])
            rc2 = images.credit_block(S, (S.get("_short_picks") or {}).get(lv) or [], lang)   # CC BY atfı doğrudan açıklamada
            if rc2: ecap = (ecap + "\n\n" + rc2)[:2150]
            elif cr: ecap += "\n\n" + ("Görsel kaynakları ve lisansları YouTube'daki ana videonun açıklamasında." if lang == "tr" else "Image sources and licences are in the main YouTube video's description.")
            E.append(dict(platform="instagram", channel=lang, kind="reel", sub=lv, file=files[f"reel_{lv}"],
                          caption=ecap, publish_at=at(day, er["time"]),
                          **({"thumb_offset": cover_ms(files[f"reel_{lv}"])} if cover_ms(files[f"reel_{lv}"]) else {})))
        n = int(ig.get("story_questions", 1)) if not ig.get("no_stories") else 0
        for k, (sub, t) in enumerate(story_slots(ig, n) if n else [], 1):
            E.append(dict(platform="instagram", channel=lang, kind="story", sub=sub, file=files[f"story{k}"], publish_at=at(day, t)))
        if files.get("carousel"):
            E.append(dict(platform="instagram", channel=lang, kind="carousel", files=files["carousel"],
                          caption=m.get("carousel_caption") or "", publish_at=at(day, ig["carousel_time"])))
    for e in E:
        e["slot"] = S.get("_slot", "")
    return E

def build(day, langs=("tr", "en"), offline_sets=None, out_root=None, record=True, slots=("", "b")):
    out = os.path.join(out_root or os.path.join(ROOT, "out"), str(day)); os.makedirs(out, exist_ok=True)
    manifest = None
    for slot in slots:  # günün ana videosu + ikinci video (calendar_b.csv / sets/*_b.json)
        row = calendar_row(day, slot)
        if row is None:
            continue
        mf = build_slot(day, slot, row, langs, offline_sets if not slot else None, out, record)
        if manifest is None:
            manifest = mf
        else:
            manifest["entries"] += mf["entries"]; manifest["warnings"] += mf["warnings"]; manifest["sets"].update(mf["sets"])
            manifest["row_b"] = row
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"bitti: {len(manifest['entries'])} paylaşım hazır -> {out}")
    return manifest


def build_slot(day, slot, row, langs, offline_sets, out, record):
    from . import generate, verify
    sfx = f"_{slot}" if slot else ""
    series_native = row["series"]
    series = CFG["series_fallback"].get(series_native, series_native)
    row["_series_native"] = series == series_native
    manifest = {"date": str(day), "series": series, "row": row, "entries": [], "warnings": [], "sets": {}}
    for lang in langs:
        if slot and CFG["channels"][lang]["youtube"].get("second_video") is False:
            continue  # bu kanalda günde tek uzun video
        theme = row[f"{lang}_theme"]
        log(f"[{lang}] tema: {theme} ({series})")
        if offline_sets and lang in offline_sets:
            S = json.load(open(offline_sets[lang], encoding="utf-8"))
            S.setdefault("meta", {"reel_picks": [7, 14, 21, 28], "carousel_picks": [4, 9, 14, 21, 26], "story_pick": 0,
                                  "youtube_title": row.get(f"{lang}_title") or S["title"], "youtube_intro": "", "tags": [],
                                  "reel_caption": "", "carousel_caption": ""})
        else:
            pre = os.path.join(ROOT, "sets", f"{day}_{lang}{sfx}.json")
            if os.path.exists(pre):
                # Haftalık görevin önceden yazdığı set (Claude üyeliğiyle, ek ücretsiz)
                log(f"[{lang}] hazır set kullanılıyor: {pre}")
                G = json.load(open(pre, encoding="utf-8"))
                errs = generate.check_set(G, lang)
                errs = [e for e in errs if "daha önce kullanılmış" not in e or not os.environ.get("QUIZ_IGNORE_DUP")]
                if errs:
                    manifest["warnings"].append(f"{lang}: hazır sette sorunlar: {errs[:5]}")
                S = assemble(generate.normalize(G, lang), lang, series, theme)
            elif os.environ.get("ANTHROPIC_API_KEY") and not slot:
                G = generate.generate(lang, theme, row.get("special", ""), series, CFG["models"]["generate"])
                S = assemble(G, lang, series, theme)
                S, unresolved = verify.verify_and_fix(S, lang, theme, CFG["models"]["verify"],
                                                      web_search=CFG["models"].get("verify_web_search", False), log=log)
                if unresolved:
                    manifest["warnings"].append(f"{lang}: {len(unresolved)} soru doğrulanamadı (soru no: {[i + 1 for i in unresolved]})")
                S = generate.normalize(S, lang) if not unresolved else S
            else:
                msg = f"{lang}{sfx}: {day} için soru seti yok (sets/{day}_{lang}{sfx}.json bulunamadı), atlandı"
                log(msg); manifest["warnings"].append(msg)
                continue
        # soru görselleri (Wikimedia, ticari kullanıma uygun lisans); hata olursa görselsiz devam
        try:
            from quiz import images
            images.attach(S, os.path.join(out, "img", lang + sfx), log=log)
        except Exception as e:
            log(f"[{lang}] görseller alınamadı: {e!s:.120}")
        # her gün (ve her dil) farklı müzik: tarihten türeyen tohum
        S["music_seed"] = int(str(day).replace("-", "")) * 10 + (1 if lang == "en" else 0) + (5 if slot else 0)
        S["_slot"] = slot
        set_path = os.path.join(out, f"{day}_{lang}{sfx}_set.json")
        json.dump(S, open(set_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        manifest["sets"][lang + sfx] = set_path
        files = render_all(S, day, out, row)
        rel = lambda x: os.path.relpath(x, out)
        for e in manifest_entries(S, files, day, row):
            for k in ("file", "thumbnail"):
                if k in e: e[k] = rel(e[k])
            if "files" in e: e["files"] = [rel(f) for f in e["files"]]
            manifest["entries"].append(e)
        if record:
            db.record(S, day)
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date"); ap.add_argument("--langs", default="tr,en")
    ap.add_argument("--offline-set", action="append", default=[], help="yapay zekasız test için hazır set (dil dosya adından)")
    ap.add_argument("--out"); ap.add_argument("--no-record", action="store_true")
    ap.add_argument("--slots", default=",b", help='üretilecek yuvalar: "" = ana video, "b" = ikinci video (ör. --slots "")')
    a = ap.parse_args()
    day = date.fromisoformat(a.date) if a.date else (datetime.now(TZ) + timedelta(days=CFG["review"]["build_days_ahead"])).date()
    offline = {}
    for pth in a.offline_set:
        offline["en" if "_en" in os.path.basename(pth) else "tr"] = pth
    build(day, tuple(a.langs.split(",")), offline or None, a.out, record=not a.no_record, slots=tuple(a.slots.split(",")))

if __name__ == "__main__":
    main()
