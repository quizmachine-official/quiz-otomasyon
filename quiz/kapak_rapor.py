"""Kapak analizi için rapor: uzun videoların gösterim, tıklama oranı, izlenme ve kapak görselleri (tek seferlik).
Çıktı: out/rapor/rapor.json + kapak_<id>.jpg"""
import json, os, requests
from datetime import date, timedelta
from quiz.publish import youtube

OUT = "out/rapor"; os.makedirs(OUT, exist_ok=True)
rep = {}
for ch in ("tr", "en"):
    yt = youtube.service(ch); ya = youtube.service(ch, ("youtubeAnalytics", "v2"))
    end = date.today(); start = date(2026, 11, 1)
    r = {"ch": ch}
    def q(**kw):
        try: return ya.reports().query(ids="channel==MINE", startDate=str(start), endDate=str(end), **kw).execute()
        except Exception as e: return {"error": str(e)[:300]}
    r["by_video"] = q(metrics="views,averageViewPercentage,averageViewDuration,subscribersGained", dimensions="video", sort="-views", maxResults=200)
    r["imp_total"] = q(metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate")
    r["imp_day"] = q(metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate", dimensions="day")
    r["by_type"] = q(metrics="views,videoThumbnailImpressions,videoThumbnailImpressionsClickRate", dimensions="creatorContentType")
    r["traffic"] = q(metrics="views,estimatedMinutesWatched", dimensions="insightTrafficSourceType", sort="-views")
    r["traffic_long"] = q(metrics="views", dimensions="insightTrafficSourceType", filters="creatorContentType==videoOnDemand", sort="-views")
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while len(ids) < 200:
        x = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in x.get("items", [])]; tok = x.get("nextPageToken")
        if not tok: break
    meta = {}
    for k in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,contentDetails", id=",".join(ids[k:k + 50])).execute().get("items", []):
            meta[v["id"]] = {"title": v["snippet"]["title"], "pub": v["snippet"]["publishedAt"], "dur": v["contentDetails"]["duration"]}
            long_ = "#shorts" not in v["snippet"]["title"].lower() and ("M" in v["contentDetails"]["duration"] and not v["contentDetails"]["duration"].startswith("PT1M") or "H" in v["contentDetails"]["duration"])
            if long_:
                try: meta[v["id"]]["imp"] = ya.reports().query(ids="channel==MINE", startDate=str(start), endDate=str(end), metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate,views", filters=f"video=={v['id']}").execute().get("rows")
                except Exception as e: meta[v["id"]]["imp_err"] = str(e)[-200:]
                th = v["snippet"]["thumbnails"]; u = (th.get("maxres") or th.get("high") or th.get("medium"))["url"]
                try: open(f"{OUT}/kapak_{ch}_{v['id']}.jpg", "wb").write(requests.get(u, timeout=30).content)
                except Exception as e: print("kapak", e)
    r["meta"] = meta
    rep[ch] = r
json.dump(rep, open(f"{OUT}/rapor.json", "w"), ensure_ascii=False, indent=1)
print("tamam", {c: len(rep[c]["meta"]) for c in rep})
