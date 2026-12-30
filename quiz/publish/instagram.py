"""Instagram'a resmi API ile paylaşım (Instagram API with Unified Login; süresi dolmayan sistem kullanıcısı anahtarı).
Story ve carousel görselleri kısa video olarak yüklenir; böylece dosyaların herkese açık bir adreste
barındırılması gerekmez (doğrudan Meta sunucularına yüklenir).

Gerekli ortam değişkenleri: IG_TOKEN_TR, IG_TOKEN_EN. IG_USER_ID_TR/EN isteğe bağlı: verilmezse
anahtarın eriştiği hesaplar arasından kullanıcı adına göre (quizmakinesi / quizmachinee) otomatik bulunur.
Eski "Instagram Login" anahtarı kullanılıyorsa IG_API_HOST=https://graph.instagram.com verin.
Story paylaşımı için hesapların İşletme (Business) hesabı olması gerekir. Çıkartmalar API ile atılamaz.
"""
import os, time
import requests

VER = os.environ.get("IG_API_VERSION", "v26.0")
HOST = os.environ.get("IG_API_HOST", "https://graph.facebook.com")
USERNAMES = {"TR": "quizmakinesi", "EN": "quizmachinee"}
_ids = {}

def accounts(token):
    """Anahtarın eriştiği Instagram hesapları: [{'id':..., 'username':...}]"""
    if "graph.instagram.com" in HOST:
        r = requests.get(f"{HOST}/{VER}/me", params={"fields": "user_id,username", "access_token": token}, timeout=60).json()
        return [{"id": r.get("user_id") or r.get("id"), "username": r.get("username")}]
    r = requests.get(f"{HOST}/{VER}/me/assigned_instagram_accounts",
                     params={"fields": "id,username", "access_token": token}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram hesap listesi alınamadı {r.status_code}: {r.text[:400]}")
    return r.json().get("data", [])

def _creds(channel):
    ch = channel.upper()
    token = os.environ[f"IG_TOKEN_{ch}"]
    uid = os.environ.get(f"IG_USER_ID_{ch}") or _ids.get(ch)
    if not uid:
        accs = accounts(token)
        want = USERNAMES.get(ch, "").lower()
        match = [a for a in accs if (a.get("username") or "").lower() == want]
        if not match and len(accs) == 1:
            match = accs
        if not match:
            raise RuntimeError(f"{ch} için Instagram hesabı bulunamadı; anahtarın eriştiği hesaplar: "
                               f"{[a.get('username') for a in accs]}")
        uid = _ids[ch] = str(match[0]["id"])
    return uid, token

def _limited(r):
    return r.status_code in (403, 429) and ('"code":4' in r.text or '"code":17' in r.text or '"code":32' in r.text)

def _post(url, token, **data):
    for wait in (0, 60, 180):  # uygulama istek sınırına takılırsa bekleyip tekrar dene
        time.sleep(wait)
        r = requests.post(url, data={**data, "access_token": token}, timeout=120)
        if not _limited(r): break
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram API hatası {r.status_code}: {r.text[:400]}")
    return r.json()

def _container(channel, media_type, caption=None, carousel_item=False, thumb_offset=None):
    uid, token = _creds(channel)
    data = {"media_type": media_type, "upload_type": "resumable"}
    if thumb_offset is not None and media_type == "REELS": data["thumb_offset"] = str(int(thumb_offset))  # kapak karesi (ms)
    if caption: data["caption"] = caption
    if carousel_item: data["is_carousel_item"] = "true"
    return _post(f"{HOST}/{VER}/{uid}/media", token, **data)["id"]

def _upload(channel, container_id, path):
    _, token = _creds(channel)
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{VER}/{container_id}",
                          headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                          data=f, timeout=600)
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram yükleme hatası {r.status_code}: {r.text[:400]}")

def _wait(channel, container_id, timeout=600):
    _, token = _creds(channel)
    t0 = time.time()
    delay = 15
    while time.time() - t0 < timeout:
        time.sleep(delay); delay = min(45, delay + 10)  # seyrek sorgu: uygulama istek sınırını korur
        resp = requests.get(f"{HOST}/{VER}/{container_id}", params={"fields": "status_code,status", "access_token": token}, timeout=60)
        if _limited(resp): delay = 90; continue
        r = resp.json(); st = r.get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram işleme hatası: {r}")
    raise RuntimeError("Instagram video işleme zaman aşımı")

def _publish(channel, creation_id):
    uid, token = _creds(channel)
    return _post(f"{HOST}/{VER}/{uid}/media_publish", token, creation_id=creation_id)["id"]

def _sure(path):
    """MP4 süresi (sn), ffprobe gerektirmeden: 'mvhd' kutusundan (yayın iş akışında ffmpeg kurulu değil)."""
    import struct
    try:
        with open(path, "rb") as f: data = f.read(8 << 20) if os.path.getsize(path) < (8 << 20) else f.read()
        i = data.find(b"mvhd")
        if i < 0: return 0.0
        v = data[i + 4]
        if v == 1: ts, du = struct.unpack(">IQ", data[i + 24:i + 36])
        else: ts, du = struct.unpack(">II", data[i + 16:i + 24])
        return du / ts if ts else 0.0
    except Exception: return 0.0

def _gecici_adres(path):
    """30 Ara: doğrudan dosya yüklemesi ~46 sn üstünü reddediyor; 'video_url' yöntemi 90 sn'yi kabul etti (test).
    Dosya, herkese açık depodaki geçici bir sürüm ekine konur; paylaşımdan sonra silinir. (adres, ek_id) döner."""
    repo, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/ig-gecici", headers=h, timeout=60)
    if r.status_code == 404:
        r = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=h, timeout=60,
                          json={"tag_name": "ig-gecici", "name": "geçici Instagram yüklemeleri", "prerelease": True,
                                "body": "Instagram paylaşımı için birkaç dakikalık geçici dosyalar; paylaşımdan sonra silinir."})
    r.raise_for_status(); rel = r.json()
    ad = f"{int(time.time())}_{os.path.basename(path)}"
    with open(path, "rb") as f:
        a = requests.post(f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets", params={"name": ad},
                          headers={**h, "Content-Type": "video/mp4"}, data=f, timeout=600)
    a.raise_for_status(); a = a.json()
    return a["browser_download_url"], a["id"]

def _gecici_sil(ek_id):
    try:
        repo, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        requests.delete(f"https://api.github.com/repos/{repo}/releases/assets/{ek_id}", timeout=60,
                        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    except Exception: pass

def _video_url(channel, path, media_type, caption=None, thumb_offset=None):
    uid, token = _creds(channel)
    url, ek = _gecici_adres(path)
    try:
        for attempt in range(3):
            data = {"media_type": media_type, "video_url": url}
            if thumb_offset is not None and media_type == "REELS": data["thumb_offset"] = str(int(thumb_offset))
            if caption: data["caption"] = caption
            cid = _post(f"{HOST}/{VER}/{uid}/media", token, **data)["id"]
            try: _wait(channel, cid); return cid, ek
            except RuntimeError as e:
                if attempt == 2: raise
                time.sleep(45 * (attempt + 1))
    except Exception:
        _gecici_sil(ek); raise

def _video(channel, path, media_type, caption=None, carousel_item=False, thumb_offset=None):
    """Yükleme sunucusu ara sıra 'ProcessingFailedError' veriyor; yeni kapsayıcıyla 3 kez denenir.
    44 sn'den uzun Reels 'video_url' yöntemiyle gider (geçici adres paylaşımdan sonra silinir)."""
    if media_type == "REELS" and not carousel_item and _sure(path) > 44 and os.environ.get("GITHUB_TOKEN"):
        cid, ek = _video_url(channel, path, media_type, caption, thumb_offset); _GECICI.append(ek); return cid
    for attempt in range(3):
        cid = _container(channel, media_type, caption, carousel_item, thumb_offset)
        try:
            _upload(channel, cid, path); _wait(channel, cid)
            return cid
        except RuntimeError as e:
            if attempt == 2 or not any(k in str(e) for k in ("ProcessingFailed", "işleme hatası", "zaman aşımı")): raise
            time.sleep(45 * (attempt + 1))

_GECICI = []

def publish(entry, log=print):
    ch, kind = entry["channel"], entry["kind"]
    if kind == "reel":
        try: mid = _publish(ch, _video(ch, entry["file"], "REELS", entry.get("caption"), thumb_offset=entry.get("thumb_offset")))
        finally:
            while _GECICI: _gecici_sil(_GECICI.pop())
    elif kind == "story":
        mid = _publish(ch, _video(ch, entry["file"], "STORIES"))
    elif kind == "carousel":
        kids = [_video(ch, f, "VIDEO", carousel_item=True) for f in entry["files"]]
        uid, token = _creds(ch)
        parent = _post(f"{HOST}/{VER}/{uid}/media", token, media_type="CAROUSEL", children=",".join(kids),
                       caption=entry.get("caption", ""))["id"]
        _wait(ch, parent)
        mid = _publish(ch, parent)
    else:
        raise ValueError(kind)
    log(f"[instagram/{ch}] {kind} yayınlandı: {mid}")
    return mid

def refresh_token(token):
    """Eski Instagram Login anahtarını 60 gün uzatır. Unified Login anahtarının süresi dolmaz; o durumda None."""
    if "graph.instagram.com" not in HOST:
        return None
    r = requests.get(f"{HOST}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=60)
    r.raise_for_status()
    return r.json()["access_token"]


if __name__ == "__main__":
    # Kontrol: python -m quiz.publish.instagram  → her kanal için anahtarın geçerli olduğunu ve hesap eşleşmesini gösterir
    ok = True
    for ch in ("TR", "EN"):
        if not os.environ.get(f"IG_TOKEN_{ch}"):
            print(f"{ch}: IG_TOKEN_{ch} tanımlı değil"); ok = False; continue
        try:
            uid, tok = _creds(ch)
            info = requests.get(f"{HOST}/{VER}/{uid}", params={"fields": "username,followers_count,media_count",
                                                                "access_token": tok}, timeout=60).json()
            print(f"{ch}: OK → @{info.get('username')} (id {uid}, {info.get('followers_count')} takipçi, "
                  f"{info.get('media_count')} gönderi)")
        except Exception as e:
            print(f"{ch}: HATA → {e}"); ok = False
    raise SystemExit(0 if ok else 1)
