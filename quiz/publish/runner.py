"""Yayın yöneticisi.
  --youtube DATE   : o günün YouTube videolarını zamanlanmış olarak yükler (üretimden hemen sonra)
  --due            : saati gelmiş Instagram paylaşımlarını yapar (gün içinde birkaç kez çalışır)
  --cancel DATE    : o günü iptal eder (Instagram paylaşmaz, YouTube'daki zamanlanmış videoları siler)
Durum bilgisi state/DATE.json dosyasında tutulur ve depoya kaydedilir.
"""
import argparse, io, json, os, sys, zipfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TZ = ZoneInfo("Europe/Istanbul")
STATE = os.path.join(ROOT, "state")

def log(*a): print(*a, flush=True)

def load_state(day):
    p = os.path.join(STATE, f"{day}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"date": day, "done": {}, "errors": [], "cancelled": False}

def save_state(st):
    os.makedirs(STATE, exist_ok=True)
    json.dump(st, open(os.path.join(STATE, f"{st['date']}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def key(e):
    return f'{e["platform"]}:{e["channel"]}:{e["kind"]}:{e["publish_at"]}'

def fetch_artifact(day):
    """Üretim sırasında kaydedilen içerik paketini (content-DATE) GitHub'dan indirir."""
    out = os.path.join(ROOT, "out", day)
    if os.path.exists(os.path.join(out, "manifest.json")):
        return out
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        return None
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{repo}/actions/artifacts", params={"name": f"content-{day}", "per_page": 5},
                     headers=h, timeout=60).json()
    arts = [a for a in r.get("artifacts", []) if not a.get("expired")]
    if not arts:
        return None
    z = requests.get(arts[0]["archive_download_url"], headers=h, timeout=600)
    z.raise_for_status()
    os.makedirs(out, exist_ok=True)
    zipfile.ZipFile(io.BytesIO(z.content)).extractall(out)
    return out

def entries(day, base):
    m = json.load(open(os.path.join(base, "manifest.json"), encoding="utf-8"))
    for e in m["entries"]:
        if "file" in e: e["file"] = os.path.join(base, e["file"])
        if "thumbnail" in e: e["thumbnail"] = os.path.join(base, e["thumbnail"])
        if "files" in e: e["files"] = [os.path.join(base, f) for f in e["files"]]
    return m["entries"]

def theme_of(day, lang, slot=""):
    import csv
    fn = "calendar.csv" if not slot else f"calendar_{slot}.csv"
    if not os.path.exists(os.path.join(ROOT, "config", fn)):
        return ""
    with open(os.path.join(ROOT, "config", fn), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["date"] == str(day):
                return r.get(f"playlist_{lang}") or r["tr_theme" if lang == "tr" else "en_theme"]
    return ""

YT_SINIR = 10   # 30 Ara: TR kanalı 24 saatte 10 yüklemeden sonra "exceeded the number of videos" verdi

def _yukleme_bekle(channel, log=print, azami_dk=100):
    """Son 24 saatteki yüklemeler sınırdaysa en eskisi pencereden çıkana kadar bekler (en çok azami_dk)."""
    import glob, time
    bitis = time.time() + azami_dk * 60
    while True:
        zam = []
        for f in glob.glob(os.path.join(ROOT, "state", "*.json")):
            try: st_ = json.load(open(f))
            except Exception: continue
            for k, v in st_.get("done", {}).items():
                if k.startswith("youtube:") and v.get("channel") == channel and v.get("at"):
                    try: zam.append(datetime.fromisoformat(v["at"]).timestamp())
                    except Exception: pass
        simdi = time.time(); pencere = sorted(t for t in zam if t > simdi - 86400)
        if len(pencere) < YT_SINIR: return True
        bekle = pencere[len(pencere) - YT_SINIR] + 86400 + 90 - simdi
        if simdi + bekle > bitis:
            log(f"[youtube/{channel}] 24 saatlik sınır dolu ({len(pencere)}); {bekle / 60:.0f} dk beklemek gerekiyor, atlanıyor"); return False
        log(f"[youtube/{channel}] 24 saatlik sınır dolu ({len(pencere)}); {bekle / 60:.0f} dk bekleniyor"); time.sleep(max(30, bekle))

def do_youtube(day):
    from . import youtube
    from quiz.engage import add_to_playlist
    base = os.path.join(ROOT, "out", day)
    st = load_state(day)
    vids = {(v["channel"], v.get("slot", "")): v["id"] for k, v in st["done"].items() if k.startswith("youtube:") and ":video" in k}
    for e in entries(day, base):
        if e["platform"] != "youtube" or key(e) in st["done"] or st["cancelled"]:
            continue
        if not _yukleme_bekle(e["channel"], log):
            st["errors"].append(f"{key(e)}: 24 saat sınırı (bekleme süresi aşıldı)"); save_state(st); continue
        if "description" in e:
            vid = vids.get((e["channel"], e.get("slot", "")))
            e["description"] = e["description"].replace("{video_url}", f"https://www.youtube.com/watch?v={vid}" if vid else "")
        try:
            st["done"][key(e)] = {"id": youtube.upload(e, log), "channel": e["channel"], "slot": e.get("slot", ""),
                                  "at": datetime.now(TZ).isoformat()}
            if e["kind"] == "video": vids[(e["channel"], e.get("slot", ""))] = st["done"][key(e)]["id"]
            if e["kind"] == "video" and e.get("bonus_cevap"):   # BONUS cevabı: yayından 2 gün sonra kanal yorumu
                due = datetime.fromisoformat(e["publish_at"]) + timedelta(days=int(e.get("bonus_gun", 2)))
                st.setdefault("comments", []).append({"video": st["done"][key(e)]["id"], "channel": e["channel"], "slot": e.get("slot", ""),
                                                      "text": e["bonus_cevap"], "due": due.isoformat(),
                                                      "desc_old": e.get("bonus_desc_old"), "desc_new": e.get("bonus_desc_new")})
        except Exception as ex:
            st["errors"].append(f"{key(e)}: {ex}"); log("HATA", key(e), ex)
            save_state(st); continue
        save_state(st)
        try:  # konu oynatma listesine ekle (başarısız olursa yükleme yine geçerli)
            add_to_playlist(e["channel"], st["done"][key(e)]["id"], theme_of(day, e["channel"], e.get("slot", "")), e["kind"], log)
            st["done"][key(e)]["playlisted"] = True; save_state(st)
        except Exception as ex:
            log("oynatma listesi hatası:", ex)

def do_comments(now):
    """Vakti gelen BONUS cevap yorumlarını yazar (durum dosyalarından; 5 gün geriye bakar)."""
    from . import youtube
    for k in range(5):
        day = str(now.date() - timedelta(days=k)); p = os.path.join(ROOT, "state", f"{day}.json")
        if not os.path.exists(p): continue
        st = load_state(day); ch = False
        for c in st.get("comments", []):
            if c.get("done") or c.get("dropped"): continue
            due = datetime.fromisoformat(c["due"])
            if due > now or now - due > timedelta(hours=30): continue
            try:
                c["done"] = youtube.comment(c["channel"], c["video"], c["text"], log); ch = True
                if c.get("desc_new"):   # API yorumu sabitleyemiyor: cevap açıklamanın en üstüne de yazılır (her zaman görünür)
                    try: youtube.desc_replace(c["channel"], c["video"], c.get("desc_old"), c["desc_new"], log); c["desc_done"] = True
                    except Exception as ex2: st["errors"].append(f"açıklama {c['video']}: {ex2}"); log("HATA açıklama", ex2)
            except Exception as ex:
                st["errors"].append(f"yorum {c['video']}: {ex}"); log("HATA yorum", c["video"], ex); ch = True
        if ch: save_state(st)

def do_due():
    from . import instagram
    now = datetime.now(TZ)
    try: do_comments(now)
    except Exception as ex: log("yorum adımı hatası:", ex)
    for d in (now.date() - timedelta(days=1), now.date()):
        day = str(d); st = load_state(day)
        if st.get("cancelled"):
            continue
        base = fetch_artifact(day)
        if not base:
            continue
        for e in entries(day, base):
            if e["platform"] != "instagram" or key(e) in st["done"]:
                continue
            when = datetime.fromisoformat(e["publish_at"])
            late = float(os.environ.get("QUIZ_MAX_LATE_HOURS") or 6)
            if when > now or now - when > timedelta(hours=late):  # vakti gelmemiş ya da çok gecikmiş
                continue
            try:
                st["done"][key(e)] = {"id": instagram.publish(e, log), "channel": e["channel"], "at": now.isoformat()}
            except Exception as ex:
                st["errors"].append(f"{key(e)}: {ex}"); log("HATA", key(e), ex)
            save_state(st)

def do_cancel(day):
    from . import youtube
    st = load_state(day); st["cancelled"] = True
    for k, v in list(st["done"].items()):
        if k.startswith("youtube:"):
            try:
                youtube.delete(v["channel"], v["id"], log); st["done"][k]["deleted"] = True
            except Exception as ex:
                st["errors"].append(f"silinemedi {k}: {ex}")
    save_state(st); log(f"{day} iptal edildi")

def do_redo(day, slot="", lang="", kind=""):
    """Bir yuvanın YouTube videolarını siler ve durumdan çıkarır; ardından --youtube ile yenileri yüklenir. Instagram'a dokunmaz."""
    from . import youtube
    st = load_state(day)
    for k, v in list(st["done"].items()):
        if k.startswith("youtube:") and (v.get("slot") or "") == slot and (not lang or v.get("channel") == lang) and (not kind or f":{kind}:" in k):
            try:
                youtube.delete(v["channel"], v["id"], log)
            except Exception as ex:
                log("silinemedi", k, ex)
            st.setdefault("replaced", {})[k] = v["id"]; del st["done"][k]
    for c in st.get("comments", []):   # silinen videonun bekleyen yorumu düşer; yeni yüklemede yeniden eklenir
        if (c.get("slot") or "") == slot and (not lang or c.get("channel") == lang) and not c.get("done"): c["dropped"] = True
    save_state(st)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--youtube"); ap.add_argument("--due", action="store_true"); ap.add_argument("--cancel")
    ap.add_argument("--redo"); ap.add_argument("--slot", default=""); ap.add_argument("--lang", default=""); ap.add_argument("--kind", default="")
    a = ap.parse_args()
    if a.youtube: do_youtube(a.youtube)
    if a.due: do_due()
    if a.cancel: do_cancel(a.cancel)
    if a.redo: do_redo(a.redo, a.slot, a.lang, a.kind)
