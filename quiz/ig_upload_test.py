"""Instagram Reel yükleme testi: konteyner oluşturur, dosyayı yükler, işlenmesini bekler; YAYINLAMAZ."""
import sys
from quiz.publish import instagram as I


def main(channel, *paths):
    for p in paths:
        try:
            cid = I._container(channel, "REELS", "test")
            I._upload(channel, cid, p)
            I._wait(channel, cid, timeout=300)
            print(f"IGTEST {p}: OK (işlendi, yayınlanmadı)")
        except Exception as e:
            print(f"IGTEST {p}: HATA {e!s:.300}")


if __name__ == "__main__":
    main(sys.argv[1], *sys.argv[2:])
