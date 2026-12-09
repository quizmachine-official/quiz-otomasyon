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

def _post(url, token, **data):
    r = requests.post(url, data={**data, "access_token": token}, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram API hatası {r.status_code}: {r.text[:400]}")
    return r.json()

def _container(channel, media_type, caption=None, carousel_item=False):
    uid, token = _creds(channel)
    data = {"media_type": media_type, "upload_type": "resumable"}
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
    while time.time() - t0 < timeout:
        r = requests.get(f"{HOST}/{VER}/{container_id}", params={"fields": "status_code,status", "access_token": token}, timeout=60).json()
        st = r.get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram işleme hatası: {r}")
        time.sleep(10)
    raise RuntimeError("Instagram video işleme zaman aşımı")

def _publish(channel, creation_id):
    uid, token = _creds(channel)
    return _post(f"{HOST}/{VER}/{uid}/media_publish", token, creation_id=creation_id)["id"]

def _video(channel, path, media_type, caption=None, carousel_item=False):
    cid = _container(channel, media_type, caption, carousel_item)
    _upload(channel, cid, path); _wait(channel, cid)
    return cid

def publish(entry, log=print):
    ch, kind = entry["channel"], entry["kind"]
    if kind == "reel":
        mid = _publish(ch, _video(ch, entry["file"], "REELS", entry.get("caption")))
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
