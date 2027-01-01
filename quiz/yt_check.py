"""YouTube bağlantı kontrolü: her kanalın adı, telefon doğrulaması (uzun yükleme izni) ve son yüklemelerin durumu."""
import os
from quiz.publish import youtube

for ch in ("tr", "en"):
    try:
        yt = youtube.service(ch)
        c = yt.channels().list(part="snippet,status,contentDetails", mine=True).execute()["items"][0]
        st = c["status"]
        print(f"{ch.upper()}: {c['snippet']['title']} ({c['snippet'].get('customUrl')}) | "
              f"doğrulama (longUploadsStatus): {st.get('longUploadsStatus')}")
        up = c["contentDetails"]["relatedPlaylists"]["uploads"]
        items = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=12).execute().get("items", [])
        ids = [i["contentDetails"]["videoId"] for i in items] + [x for x in os.environ.get("EK_ID", "").split(",") if x]
        if ids:
            for v in yt.videos().list(part="snippet,status", id=",".join(ids)).execute()["items"]:
                s = v["status"]
                print(f"   - {v['snippet']['title'][:50]} | {s.get('privacyStatus')} | publishAt={s.get('publishAt')} "
                      f"| uploadStatus={s.get('uploadStatus')} | failure/reject={s.get('failureReason') or s.get('rejectionReason')}")
    except Exception as e:
        import traceback; print(f"{ch.upper()}: HATA {e!r}"); traceback.print_exc()
