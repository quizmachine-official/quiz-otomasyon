"""Instagram Reels süre sınırı testi: videolar YÜKLENİR ve işlenir ama YAYINLANMAZ (kapsayıcı 24 saatte kendiliğinden silinir).
python -m quiz.tools.ig_sure_test <kaynak.mp4> <sn,sn,...>"""
import os, subprocess, sys
from quiz.publish import instagram as IG
from quiz.build_day import ig_safe

src, secs = sys.argv[1], [int(x) for x in sys.argv[2].split(",")]
for s in secs:
    out = f"/tmp/test_{s}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "3", "-i", src, "-t", str(s), "-c", "copy", out], check=True)
    if os.environ.get("KBPS"):   # boyut mu süre mi: düşük bit hızıyla aynı süre
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-c:v", "libx264", "-preset", "veryfast", "-b:v", os.environ["KBPS"] + "k",
                        "-maxrate", os.environ["KBPS"] + "k", "-bufsize", str(2 * int(os.environ["KBPS"])) + "k", "-r", "30", "-g", "60", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "96k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", out + ".k.mp4"], check=True); os.replace(out + ".k.mp4", out)
    else: ig_safe(out)
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
    import requests
    for mode in ("tek",):
        try:
            cid = IG._container("tr", "REELS")
            if mode == "tek": IG._upload("tr", cid, out)
            else:   # 1 MB'lık parçalar halinde (offset başlığıyla devam eden yükleme)
                _, tok = IG._creds("tr"); size = os.path.getsize(out); off = 0
                with open(out, "rb") as f:
                    while off < size:
                        chunk = f.read(1 << 20)
                        r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{IG.VER}/{cid}", headers={"Authorization": f"OAuth {tok}",
                                          "offset": str(off), "file_size": str(size)}, data=chunk, timeout=300)
                        if r.status_code >= 400: raise RuntimeError(f"parça {off}: {r.status_code} {r.text[:200]}")
                        off += len(chunk)
            IG._wait("tr", cid)
            print(f"SONUÇ {s} sn ({d}) [{mode}]: İŞLENDİ (yayınlanmadı) {cid} boyut {os.path.getsize(out)}", flush=True)
        except Exception as e:
            print(f"SONUÇ {s} sn ({d}) [{mode}]: REDDEDİLDİ boyut {os.path.getsize(out)} -> {e!s:.300}", flush=True)
