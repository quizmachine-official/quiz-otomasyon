"""Kanal açıklamasını config/kanal_aciklama.yaml'dan günceller. Kullanım: python -m quiz.channel_desc tr|en|all"""
import os, sys, yaml
from quiz.publish import youtube

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def update(ch):
    text = yaml.safe_load(open(os.path.join(ROOT, "config", "kanal_aciklama.yaml"), encoding="utf-8"))[ch].strip()
    yt = youtube.service(ch)
    c = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    bs = c.get("brandingSettings", {}); bs.setdefault("channel", {})["description"] = text[:1000]
    yt.channels().update(part="brandingSettings", body={"id": c["id"], "brandingSettings": bs}).execute()
    print(f"[{ch}] kanal açıklaması güncellendi ({len(text)} karakter)")


if __name__ == "__main__":
    for ch in (["tr", "en"] if sys.argv[1] == "all" else [sys.argv[1]]):
        update(ch)
