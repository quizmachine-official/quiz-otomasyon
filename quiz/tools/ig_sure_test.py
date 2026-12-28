"""Instagram Reels süre sınırı testi: videolar YÜKLENİR ve işlenir ama YAYINLANMAZ (kapsayıcı 24 saatte kendiliğinden silinir).
python -m quiz.tools.ig_sure_test <kaynak.mp4> <sn,sn,...>"""
import os, subprocess, sys
from quiz.publish import instagram as IG
from quiz.build_day import ig_safe

src, secs = sys.argv[1], [int(x) for x in sys.argv[2].split(",")]
for s in secs:
    out = f"/tmp/test_{s}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "3", "-i", src, "-t", str(s), "-c", "copy", out], check=True)
    ig_safe(out)
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
    try:
        cid = IG._container("tr", "REELS"); IG._upload("tr", cid, out); IG._wait("tr", cid)
        print(f"SONUÇ {s} sn ({d}): İŞLENDİ (yayınlanmadı) {cid}", flush=True)
    except Exception as e:
        print(f"SONUÇ {s} sn ({d}): REDDEDİLDİ -> {e!s:.300}", flush=True)
