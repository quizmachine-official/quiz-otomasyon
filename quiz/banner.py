"""Kanal banner'ını günceller: python -m quiz.banner tr assets/brand/banner_tr.png"""
import sys
from googleapiclient.http import MediaFileUpload
from quiz.publish import youtube


def main(channel, path):
    yt = youtube.service(channel)
    url = yt.channelBanners().insert(media_body=MediaFileUpload(path, mimetype="image/png")).execute()["url"]
    ch = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    b = ch["brandingSettings"]  # mevcut başlık/açıklama/anahtar kelimeler korunur
    b.setdefault("image", {})["bannerExternalUrl"] = url
    yt.channels().update(part="brandingSettings", body={"id": ch["id"], "brandingSettings": b}).execute()
    print(f"[{channel}] banner güncellendi ({ch['id']})")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
