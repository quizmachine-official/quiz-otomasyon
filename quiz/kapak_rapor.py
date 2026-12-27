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
    r["by_video"] = q(metrics="views,videoThumbnailImpressions,videoThumbnailImpressionsClickRate,averageViewPercentage,averageViewDuration,subscribersGained",
                      dimensions="video", sort="-videoThumbnailImpressions", maxResults=60)
    r["by_type"] = q(metrics="views,videoThumbnailImpressions,videoThumbnailImpressionsClickRate", dimensions="creatorContentType")
    r["traffic"] = q(metrics="views,estimatedMinutesWatched", dimensions="insightTrafficSourceType", sort="-views")
    r["traffic_long"] = q(metrics="views", dimensions="insightTrafficSourceType", filters="creatorContentType==videoOnDemand", sort="-views")
    ids = [row[0] for row in (r["by_video"].get("rows") or [])]
    meta = {}
    for k in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,contentDetails", id=",".join(ids[k:k + 50])).execute().get("items", []):
            meta[v["id"]] = {"title": v["snippet"]["title"], "pub": v["snippet"]["publishedAt"], "dur": v["contentDetails"]["duration"]}
            if "#shorts" not in v["snippet"]["title"].lower() and ch == "tr" or ch == "en" and "#shorts" not in v["snippet"]["title"].lower():
                th = v["snippet"]["thumbnails"]; u = (th.get("maxres") or th.get("high") or th.get("medium"))["url"]
                try: open(f"{OUT}/kapak_{ch}_{v['id']}.jpg", "wb").write(requests.get(u, timeout=30).content)
                except Exception as e: print("kapak", e)
    r["meta"] = meta
    rep[ch] = r
json.dump(rep, open(f"{OUT}/rapor.json", "w"), ensure_ascii=False, indent=1)
print("tamam", {c: len(rep[c]["meta"]) for c in rep})
