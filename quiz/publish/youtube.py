"""YouTube'a resmi API ile yükleme. Her kanalın kendi yenileme anahtarı (refresh token) vardır.

Gerekli ortam değişkenleri (GitHub Secrets):
  YT_CLIENT_ID, YT_CLIENT_SECRET; kanal izni YT_REFRESH_TOKEN_TR/EN ya da şifreli state/yt_token_TR/EN.enc (quiz.yt_auth)
Not: Google Cloud projesi YouTube denetiminden geçene kadar yüklenen videolar gizli kalır.
"""
import os

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/youtube.force-ssl"]

def service(channel, api=("youtube", "v3")):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from quiz.yt_auth import stored_refresh_token, client
    cid, csecret = client(channel)
    rt = os.environ.get(f"YT_REFRESH_TOKEN_{channel.upper()}") or stored_refresh_token(channel)
    if not rt:
        raise RuntimeError(f"YouTube {channel.upper()} izni yok (YT_REFRESH_TOKEN_{channel.upper()} ya da state/yt_token_{channel.upper()}.enc)")
    creds = Credentials(None, refresh_token=rt,
                        client_id=cid, client_secret=csecret,
                        token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    return build(api[0], api[1], credentials=creds, cache_discovery=False)

def upload(entry, log=print):
    """Videoyu 'gizli + zamanlanmış' olarak yükler; YouTube publish_at saatinde kendisi yayınlar."""
    from googleapiclient.http import MediaFileUpload
    yt = service(entry["channel"])
    from datetime import datetime, timezone
    publish_at = datetime.fromisoformat(entry["publish_at"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    body = {
        "snippet": {"title": entry["title"], "description": entry["description"], "tags": entry.get("tags", []),
                    "categoryId": entry.get("category_id", "27"), "defaultLanguage": entry.get("language"),
                    "defaultAudioLanguage": entry.get("language")},
        "status": {"privacyStatus": "private", "publishAt": publish_at, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True},   # 28 Ara: gerçekçi yapay seslendirme -> "değiştirilmiş içerik" beyanı
    }
    if datetime.fromisoformat(entry["publish_at"]).astimezone(timezone.utc) < datetime.now(timezone.utc).replace(microsecond=0):
        body["status"].pop("publishAt"); body["status"]["privacyStatus"] = "public"  # saati geçmiş (yeniden yükleme): hemen yayınla
    media = MediaFileUpload(entry["file"], chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    log(f"[youtube/{entry['channel']}] {entry['kind']} yüklendi: {vid} (yayın: {entry['publish_at']})")
    if entry.get("thumbnail"):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(entry["thumbnail"], mimetype="image/jpeg" if entry["thumbnail"].endswith(".jpg") else "image/png")).execute()
        except Exception as e:  # kanal telefonla doğrulanmadıysa kapak yüklenemez
            log(f"[youtube/{entry['channel']}] kapak yüklenemedi: {e}")
    return vid

def comment(channel, video_id, text, log=print):
    """Kanal adına videoya üst düzey yorum (BONUS sorunun cevabı). Sabitleme API'de yok."""
    r = service(channel).commentThreads().insert(part="snippet", body={"snippet": {"videoId": video_id,
        "topLevelComment": {"snippet": {"textOriginal": text}}}}).execute()
    log(f"[youtube/{channel}] yorum yazıldı: {video_id} -> {r['id']}"); return r["id"]

def desc_replace(channel, video_id, old, new, log=print):
    """Video açıklamasında bir satırı değiştirir (BONUS cevabı açıklamanın en üstüne). Diğer alanlar korunur."""
    yt = service(channel); r = yt.videos().list(part="snippet", id=video_id).execute()["items"][0]; sn = r["snippet"]
    d = sn.get("description", "")
    d2 = d.replace(old, new, 1) if old and old in d else (new + "\n\n" + d)
    body = {"id": video_id, "snippet": {k: sn[k] for k in ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
    body["snippet"]["description"] = d2[:5000]
    yt.videos().update(part="snippet", body=body).execute(); log(f"[youtube/{channel}] açıklama güncellendi: {video_id}")

def delete(channel, video_id, log=print):
    service(channel).videos().delete(id=video_id).execute()
    log(f"[youtube/{channel}] silindi: {video_id}")
