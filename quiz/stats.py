"""Kontrol paneli verisi: YouTube + Instagram istatistikleri, yayın planı ve durumu, takvim, sistem sağlığı.

Çıktı: dashboard/data.json (panelin okuduğu tek dosya) ve dashboard/history.json (günlük anlık görüntüler).
Kullanım (GitHub Actions): python -m quiz.stats
Her bölüm ayrı denenir; biri hata verirse panel yine diğer verilerle üretilir.
"""
import csv, glob, json, os, re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import yaml

TZ = ZoneInfo("Europe/Istanbul")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "dashboard")
CH = {"tr": {"name": "Quiz Makinesi", "yt": "@QuizMakinesi", "ig": "quizmakinesi"},
      "en": {"name": "Quiz Machine", "yt": "@QuizMachinee", "ig": "quizmachinee"}}
LEVEL = {"easy": "Kolay", "medium": "Orta", "hard": "Zor", "expert": "Uzman"}


def now():
    return datetime.now(TZ)


def iso_dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def youtube_stats(ch, errors):
    from quiz.publish import youtube
    try:
        yt = youtube.service(ch)
        c = yt.channels().list(part="snippet,statistics,contentDetails,status", mine=True).execute()["items"][0]
        st = c["statistics"]
        up = c["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, tok = [], None
        while len(ids) < 150:
            r = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50, pageToken=tok).execute()
            ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
            tok = r.get("nextPageToken")
            if not tok:
                break
        vids = []
        for k in range(0, len(ids), 50):
            for v in yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(ids[k:k + 50])).execute()["items"]:
                s, vs, stt = v["snippet"], v.get("statistics", {}), v["status"]
                dur = iso_dur(v["contentDetails"].get("duration"))
                vids.append({
                    "id": v["id"], "title": s["title"], "published": s.get("publishedAt"),
                    "publish_at": stt.get("publishAt"), "privacy": stt.get("privacyStatus"),
                    "views": int(vs.get("viewCount", 0)), "likes": int(vs.get("likeCount", 0)),
                    "comments": int(vs.get("commentCount", 0)), "duration": dur,
                    "short": dur <= 180 or "#shorts" in s["title"].lower(),
                    "url": f"https://www.youtube.com/watch?v={v['id']}",
                })
        return {"title": c["snippet"]["title"], "handle": c["snippet"].get("customUrl"),
                "subs": int(st.get("subscriberCount", 0)), "views": int(st.get("viewCount", 0)),
                "videos": int(st.get("videoCount", 0)), "verified": c["status"].get("longUploadsStatus") == "allowed",
                "list": vids}
    except Exception as e:
        errors.append(f"YouTube {ch.upper()}: {e!s:.160}")
        return None


def youtube_analytics(ch, errors):
    """Ortaklık Programı ölçütleri (YouTube Analytics; veriler 1-2 gün gecikmeli):
    son 365 günde uzun video izlenme saati, son 90 günde Shorts izlenmesi."""
    from quiz.publish import youtube
    try:
        ya = youtube.service(ch, ("youtubeAnalytics", "v2"))
        end = now().date(); out = {"as_of": str(end - timedelta(days=2))}
        def q(days, metrics):
            r = ya.reports().query(ids="channel==MINE", startDate=str(end - timedelta(days=days)), endDate=str(end),
                                   metrics=metrics, dimensions="creatorContentType").execute()
            hdr = [h["name"] for h in r.get("columnHeaders", [])]
            return {row[0]: dict(zip(hdr[1:], row[1:])) for row in r.get("rows", []) or []}
        y = q(365, "views,estimatedMinutesWatched")
        out["long_watch_hours_365"] = round(sum(v.get("estimatedMinutesWatched", 0) for k, v in y.items()
                                                if k.lower() in ("videoondemand", "livestream")) / 60, 1)
        out["long_views_365"] = int(sum(v.get("views", 0) for k, v in y.items() if k.lower() == "videoondemand"))
        try:
            n = q(90, "views,engagedViews"); key = "engagedViews"
        except Exception:
            n = q(90, "views"); key = "views"
        out["shorts_views_90"] = int(sum(v.get(key, 0) for k, v in n.items() if k.lower() == "shorts"))
        out["shorts_metric"] = key
        try:  # video başına izlenme oranı (son 90 gün, en çok izlenen 50)
            r = ya.reports().query(ids="channel==MINE", startDate=str(end - timedelta(days=90)), endDate=str(end),
                                   metrics="views,averageViewDuration,averageViewPercentage", dimensions="video",
                                   sort="-views", maxResults=50).execute()
            out["videos"] = {row[0]: {"avd": round(row[2]), "avp": round(row[3], 1)} for row in r.get("rows", []) or []}
        except Exception as e:
            errors.append(f"YouTube Analytics {ch.upper()} (video): {e!s:.120}")
        return out
    except Exception as e:
        det = getattr(e, "content", b"")
        det = det.decode("utf-8", "ignore") if isinstance(det, bytes) else str(det)
        import re as _re
        m = _re.search(r'"message":\s*"([^"]+)"', det)
        errors.append(f"YouTube Analytics {ch.upper()}: {(m.group(1) if m else str(e))[:300]}")
        return None


def youtube_retention(ch, yt_list, errors, n=10):
    """Uzun videolarda izleyicinin videonun neresinde çıktığı (YouTube Analytics 'audience retention').
    Dönüş: {video_id: [[konum oranı 0-1, izlemeye devam eden oran], ...]}. Az izlenen videolarda YouTube veri vermez."""
    from quiz.publish import youtube
    vids = [v for v in (yt_list or []) if not v.get("short") and v.get("privacy") == "public" and (v.get("views") or 0) >= 1]
    vids = sorted(vids, key=lambda v: v.get("publish_at") or v.get("published") or "", reverse=True)[:n]
    out = {}
    if not vids:
        return out
    try:
        ya = youtube.service(ch, ("youtubeAnalytics", "v2")); end = now().date()
        for v in vids:
            try:
                r = ya.reports().query(ids="channel==MINE", startDate="2026-12-01", endDate=str(end),
                                       metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
                                       filters=f"video=={v['id']}").execute()
                rows = r.get("rows") or []
                if rows:
                    out[v["id"]] = [[round(a, 2), round(b, 3)] for a, b in rows]
            except Exception as e:
                errors.append(f"İzleyici tutma {ch.upper()} {v['id']}: {e!s:.100}")
        try:  # tüm uzun videoların birleşik eğrisi (tek tek veri az olduğunda)
            r = ya.reports().query(ids="channel==MINE", startDate="2026-12-01", endDate=str(end),
                                   metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
                                   filters="video==" + ",".join(v["id"] for v in vids)).execute()
            rows = r.get("rows") or []
            if rows: out["_all"] = [[round(a, 2), round(b, 3)] for a, b in rows]
        except Exception as e:
            errors.append(f"İzleyici tutma {ch.upper()} (birleşik): {e!s:.120}")
    except Exception as e:
        errors.append(f"İzleyici tutma {ch.upper()}: {e!s:.120}")
    return out


def instagram_stats(ch, errors):
    import requests
    from quiz.publish import instagram as ig
    try:
        uid, tok = ig._creds(ch)
        base = f"{ig.HOST}/{ig.VER}"
        a = requests.get(f"{base}/{uid}", params={"fields": "username,followers_count,follows_count,media_count",
                                                  "access_token": tok}, timeout=60).json()
        if "error" in a:
            raise RuntimeError(a["error"].get("message"))
        m = requests.get(f"{base}/{uid}/media", params={
            "fields": "id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink",
            "limit": 50, "access_token": tok}, timeout=60).json().get("data", [])
        posts = [{"id": p["id"], "type": p.get("media_product_type") or p.get("media_type"),
                  "caption": (p.get("caption") or "")[:90], "time": p.get("timestamp"),
                  "likes": p.get("like_count", 0), "comments": p.get("comments_count", 0),
                  "url": p.get("permalink")} for p in m]
        return {"username": a.get("username"), "followers": a.get("followers_count", 0),
                "following": a.get("follows_count", 0), "posts": a.get("media_count", 0), "list": posts}
    except Exception as e:
        errors.append(f"Instagram {ch.upper()}: {e!s:.160}")
        return None


def calendar_rows():
    with open(os.path.join(ROOT, "config", "calendar.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_states():
    done, errs, cancelled = {}, {}, set()
    for p in glob.glob(os.path.join(ROOT, "state", "20*.json")):
        st = json.load(open(p))
        done.update(st.get("done", {}))
        for e in st.get("errors", []):
            k = e.split(": ", 1)[0]; errs[k] = e[len(k) + 2:][:160]
        if st.get("cancelled"):
            cancelled.add(st.get("date"))
    return done, errs, cancelled


def plan(day, cfg, cal, states):
    """Bu takvim gününde (Türkiye saati) yayınlanacak paylaşımlar ve durumları.
    Bir günün içeriği ertesi güne taşan saatler de içerdiği için dünkü ve bugünkü içerik birlikte taranır."""
    from quiz.build_day import at
    done, errs, cancelled = states
    items = []
    for cday in (day - timedelta(days=1), day):
        if str(cday) < "2026-12-09":  # yayın 9 Aralık'ta başladı
            continue
        row = cal.get(str(cday), {})
        carousel = "carousel" in (row.get("instagram") or "").lower()
        for lang in ("tr", "en"):
            y, i = cfg["channels"][lang]["youtube"], cfg["channels"][lang]["instagram"]
            if str(cday) <= "2026-12-09":  # ilk gün eski saatlerle zamanlanmıştı
                y = {"tr": {"video_time": "20:00", "shorts": [{"level": None, "time": "13:00"}]},
                     "en": {"video_time": "02:00", "shorts": [{"level": None, "time": "21:00"}]}}[lang]
            rows = [("youtube", "video", None, y["video_time"])]
            rows += [("youtube", "short", s["level"], s["time"]) for s in y.get("shorts", [])]
            if str(cday) <= "2026-12-10":  # 11 Aralık'tan önce tek soru + tek cevap
                rows += [("instagram", "story", "soru", i["story_question_time"]), ("instagram", "story", "cevap", i["story_answer_time"]),
                         ("instagram", "story", "yeni video", i["story_new_video_time"])]
            else:
                from quiz.build_day import story_slots
                rows += [("instagram", "story", sub, t) for sub, t in story_slots(i, int(i.get("story_questions", 1)))]
            rows.append(("instagram", "reel", None, i["reel_time"]))
            if carousel:
                rows.append(("instagram", "carousel", None, i["carousel_time"]))
            for platform, kind, sub, t in rows:
                when = at(cday, t)
                wdt = datetime.fromisoformat(when)
                if wdt.date() != day:
                    continue
                key = f"{platform}:{lang}:{kind}:{when}"
                d = done.get(key)
                if str(cday) in cancelled: status = "iptal"
                elif key in errs: status = "hata"
                elif d: status = "yayında" if (platform == "instagram" or wdt <= now()) else "zamanlandı"
                else: status = "bekliyor" if wdt > now() else "kaçtı"
                items.append({"lang": lang, "platform": platform, "kind": kind, "sub": LEVEL.get(sub, sub),
                              "theme": row.get("tr_theme" if lang == "tr" else "en_theme"),
                              "at": when, "status": status, "id": (d or {}).get("id"), "error": errs.get(key)})
    items.sort(key=lambda x: x["at"])
    row = cal.get(str(day), {})
    return {"date": str(day), "theme_tr": row.get("tr_theme"), "theme_en": row.get("en_theme"), "items": items}


def actions_health(errors):
    import requests
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok):
        return []
    out = []
    for wf, name in (("build.yml", "Günlük üretim"), ("publish.yml", "Paylaşım"), ("stats.yml", "İstatistik")):
        try:
            r = requests.get(f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs", params={"per_page": 1},
                             headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()
            run = (r.get("workflow_runs") or [None])[0]
            if run:
                out.append({"name": name, "status": run.get("conclusion") or run.get("status"),
                            "at": run.get("created_at"), "url": run.get("html_url")})
        except Exception as e:
            errors.append(f"GitHub {wf}: {e!s:.100}")
    return out


ACTIONS_FREE_MIN = 2000  # GitHub Free, gizli depo: ayda 12 $ hak (= 2.000 dk standart Linux)
ACTIONS_FREE_USD = 12.0
RATE = {"slim": 0.002, "std": 0.006}  # $/dk: ubuntu-slim (1 çekirdek) ve standart Linux (2 çekirdek)


def actions_usage(errors):
    """Bu takvim ayında (UTC) GitHub Actions dakika kullanımı. GitHub her işi yukarı yuvarlanmış dakikayla sayar.
    Biten çalıştırmalar dashboard/actions_usage.json'da önbelleklenir; her seferinde yalnız yeniler sorulur."""
    import math, requests
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok):
        return None
    H = {"Authorization": f"Bearer {tok}"}
    utc = datetime.now(timezone.utc); month = utc.strftime("%Y-%m")
    cp = os.path.join(OUT, "actions_usage.json")
    cache = json.load(open(cp)) if os.path.exists(cp) else {}
    if cache.get("month") != month:
        cache = {"month": month, "runs": {}}
    try:
        page = 1
        while True:
            r = requests.get(f"https://api.github.com/repos/{repo}/actions/runs", headers=H, timeout=30,
                             params={"per_page": 100, "page": page, "created": f">={month}-01"}).json()
            runs = r.get("workflow_runs") or []
            for run in runs:
                rid = str(run["id"])
                if rid in cache["runs"] or run.get("status") != "completed":
                    continue
                jobs = requests.get(f"https://api.github.com/repos/{repo}/actions/runs/{rid}/jobs", headers=H,
                                    timeout=30).json().get("jobs", [])
                mins = 0; usd = 0.0
                for j in jobs:
                    if j.get("started_at") and j.get("completed_at"):
                        sec = (datetime.fromisoformat(j["completed_at"].replace("Z", "+00:00"))
                               - datetime.fromisoformat(j["started_at"].replace("Z", "+00:00"))).total_seconds()
                        m = max(1, math.ceil(sec / 60)) if sec > 0 else 0
                        mins += m
                        usd += m * RATE["slim" if "ubuntu-slim" in (j.get("labels") or []) else "std"]
                cache["runs"][rid] = {"wf": run.get("name"), "min": mins, "usd": round(usd, 4), "at": run.get("created_at")}
            if len(runs) < 100:
                break
            page += 1
    except Exception as e:
        errors.append(f"GitHub dakika: {e!s:.100}")
    json.dump(cache, open(cp, "w"), ensure_ascii=False)
    used = sum(v["min"] for v in cache["runs"].values())
    usd = lambda v: v.get("usd", v["min"] * RATE["std"])
    used_usd = sum(usd(v) for v in cache["runs"].values())
    by = {}
    for v in cache["runs"].values():
        by[v["wf"]] = by.get(v["wf"], 0) + v["min"]
    # tahmin: son 7 günün (ya da ilk çalıştırmadan bu yana geçen sürenin) günlük ortalaması
    ats = [datetime.fromisoformat(v["at"].replace("Z", "+00:00")) for v in cache["runs"].values() if v.get("at")]
    start = max(min(ats), utc - timedelta(days=7)) if ats else utc
    span = max(1.0, (utc - start).total_seconds() / 86400)
    per_day = sum(v["min"] for v, a in zip(cache["runs"].values(), ats) if a >= start) / span if ats else 0
    per_day_usd = sum(usd(v) for v, a in zip(cache["runs"].values(), ats) if a >= start) / span if ats else 0
    import calendar as _c
    days_in = _c.monthrange(utc.year, utc.month)[1]
    left_days = days_in - utc.day + (1 - (utc.hour * 60 + utc.minute) / 1440)
    return {"month": month, "used": used, "limit": ACTIONS_FREE_MIN,
            "used_usd": round(used_usd, 2), "limit_usd": ACTIONS_FREE_USD, "per_day_usd": round(per_day_usd, 3),
            "projected_usd": round(used_usd + per_day_usd * left_days, 2), "per_month_usd": round(per_day_usd * days_in, 2), "per_day": round(per_day),
            "projected": round(used + per_day * left_days), "per_month_at_pace": round(per_day * days_in),
            "by_workflow": dict(sorted(by.items(), key=lambda x: -x[1])),
            "resets": f"{utc.year + (utc.month == 12)}-{(utc.month % 12) + 1:02d}-01",
            "billing_url": "https://github.com/settings/billing/usage"}


def main():
    os.makedirs(OUT, exist_ok=True)
    errors = []
    cfg = yaml.safe_load(open(os.path.join(ROOT, "config", "channels.yaml"), encoding="utf-8"))
    rows = calendar_rows()
    cal = {r["date"]: r for r in rows}
    today = now().date()

    data = {"updated": now().isoformat(), "channels": {}, "errors": errors}
    for lang in ("tr", "en"):
        data["channels"][lang] = {**CH[lang], "youtube": youtube_stats(lang, errors), "instagram": instagram_stats(lang, errors),
                                  "ypp": youtube_analytics(lang, errors)}
        data["channels"][lang]["retention"] = youtube_retention(lang, (data["channels"][lang]["youtube"] or {}).get("list"), errors)

    # günlük geçmiş (her gün tek satır, gün içinde güncellenir)
    hp = os.path.join(OUT, "history.json")
    hist = json.load(open(hp)) if os.path.exists(hp) else []
    snap = {"date": str(today)}
    for lang, c in data["channels"].items():
        if c["youtube"]:
            snap[f"{lang}_yt_subs"] = c["youtube"]["subs"]; snap[f"{lang}_yt_views"] = c["youtube"]["views"]
            snap[f"{lang}_yt_short_views"] = sum(v["views"] for v in c["youtube"]["list"] if v["short"])
            snap[f"{lang}_yt_long_views"] = sum(v["views"] for v in c["youtube"]["list"] if not v["short"])
        if c.get("ypp"):
            snap[f"{lang}_watch_hours"] = c["ypp"]["long_watch_hours_365"]; snap[f"{lang}_shorts_90"] = c["ypp"]["shorts_views_90"]
        if c["instagram"]:
            snap[f"{lang}_ig_followers"] = c["instagram"]["followers"]
            snap[f"{lang}_ig_likes"] = sum(p["likes"] or 0 for p in c["instagram"]["list"])
    old = next((h for h in hist if h["date"] == snap["date"]), None)
    if old:
        old.update(snap)
    else:
        hist.append(snap)
    hist = sorted(hist, key=lambda h: h["date"])[-400:]
    json.dump(hist, open(hp, "w"), ensure_ascii=False, indent=0)
    data["history"] = hist

    states = load_states()
    data["plan"] = [plan(today, cfg, cal, states), plan(today + timedelta(days=1), cfg, cal, states)]
    data["calendar"] = [{"date": r["date"], "series": r["series"], "tr": r["tr_theme"], "en": r["en_theme"],
                         "special": r.get("special"), "instagram": r.get("instagram"),
                         "playlist_tr": r.get("playlist_tr"), "playlist_en": r.get("playlist_en"), "questions": r.get("questions")}
                        for r in rows if "2026-12-09" <= r["date"] <= str(today + timedelta(days=50))]
    cb = os.path.join(ROOT, "config", "calendar_b.csv")
    if os.path.exists(cb):
        with open(cb, encoding="utf-8") as f:
            data["calendar_b"] = [{"date": r["date"], "tr": r["tr_theme"], "en": r["en_theme"], "playlist_tr": r.get("playlist_tr"),
                                   "playlist_en": r.get("playlist_en"), "questions": r.get("questions")}
                                  for r in csv.DictReader(f) if str(today) <= r["date"] <= str(today + timedelta(days=50))]
    tp = os.path.join(ROOT, "config", "todos.yaml")
    data["todos"] = yaml.safe_load(open(tp, encoding="utf-8")) if os.path.exists(tp) else []
    sets = sorted(os.path.basename(p)[:10] for p in glob.glob(os.path.join(ROOT, "sets", "*_tr.json")))
    ahead = [d for d in sets if d > str(today)]
    up = os.path.join(ROOT, "data", "used_questions.jsonl")
    data["system"] = {
        "sets_ready_until": ahead[-1] if ahead else None, "sets_ahead_days": len(ahead),
        "questions_used": sum(1 for _ in open(up, encoding="utf-8")) if os.path.exists(up) else 0,
        "runs": actions_health(errors),
        "actions_usage": actions_usage(errors),
        "tts": __import__("quiz.tts", fromlist=["summary"]).summary(),
        "links": {"repo": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'quizmachine-official/quiz-otomasyon')}",
                  "cancel": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'quizmachine-official/quiz-otomasyon')}/actions/workflows/cancel.yml",
                  "previews": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'quizmachine-official/quiz-otomasyon')}/issues?q=label%3Aonizleme"},
    }
    data["goals"] = {"ypp_subs": 1000, "ypp_watch_hours": 8000, "ypp_short_views_90d": 20_000_000,  # 1 Şubat 2027 sonrası yeni başvurular
                     "ypp_lite": {"subs": 500, "uploads_90d": 3, "watch_hours": 3000, "short_views_90d": 3_000_000},
                     "ig_milestones": [100, 1000, 10000]}
    json.dump(data, open(os.path.join(OUT, "data.json"), "w"), ensure_ascii=False, indent=1)
    print(f"panel verisi yazıldı; hatalar: {errors or 'yok'}")


if __name__ == "__main__":
    main()
