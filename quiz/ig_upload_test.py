"""Instagram Reel yükleme testi (yayınlamaz): farklı yükleme biçimlerini dener."""
import os, sys, time, requests
from quiz.publish import instagram as I


def try_upload(channel, path, mode):
    uid, token = I._creds(channel)
    cid = I._container(channel, "REELS", "test")
    size = os.path.getsize(path); data = open(path, "rb").read()
    st0 = requests.get(f"{I.HOST}/{I.VER}/{cid}", params={"fields": "status_code,status", "access_token": token}).json()
    if mode == "bytes":
        h = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}
    elif mode == "bytes_ct":
        h = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size), "Content-Type": "application/octet-stream"}
    else:  # instagram host
        h = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}
    ver = mode.split(":")[1] if ":" in mode else I.VER
    url = f"https://rupload.facebook.com/ig-api-upload/{ver}/{cid}" if ver != "none" else f"https://rupload.facebook.com/ig-api-upload/{cid}"
    r = requests.post(url, headers=h, data=data, timeout=600)
    print(f"IGTEST {mode}: container {cid} önce={st0} yükleme={r.status_code} {r.text[:300]}")
    if r.ok:
        for _ in range(30):
            s = requests.get(f"{I.HOST}/{I.VER}/{cid}", params={"fields": "status_code,status", "access_token": token}).json()
            if s.get("status_code") in ("FINISHED", "ERROR"): break
            time.sleep(10)
        print(f"IGTEST {mode}: durum {s}")


if __name__ == "__main__":
    ch = sys.argv[1]
    lim = requests.get(f"{I.HOST}/{I.VER}/{I._creds(ch)[0]}/content_publishing_limit", params={"fields": "quota_usage,config", "access_token": I._creds(ch)[1]}).json()
    print("IGTEST limit", lim)
    for p in sys.argv[2:]:
        print("IGTEST dosya", p, os.path.getsize(p))
        try: try_upload(ch, p, "bytes")
        except Exception as e: print(f"IGTEST HATA {e!s:.300}")
