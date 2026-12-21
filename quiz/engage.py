"""Etkileşim araçları.
  --first-comments : yayına girmiş YouTube videolarına ve Instagram Reel/carousel'lerine kanalın kendi ilk yorumunu yazar
  --digest         : son 24 saatte gelen izleyici yorumlarının Markdown özetini yazdırır (akşam önizleme notuna eklenir)
Oynatma listeleri: add_to_playlist(), YouTube yüklemesinden hemen sonra runner tarafından çağrılır.
"""
import argparse, glob, json, os, random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Istanbul")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STATE = os.path.join(ROOT, "state")

FIRST = {
    ("tr", "video"): ["Kaç puan aldın? 🎯 Skorunu yaz; seni en çok hangi soru zorladı?",
                      "Kaç soru bildin? 👇 Skorunu yaz, bakalım kim birinci!",
                      "Skorun kaç? 🎯 Bir sonraki testte hangi konuyu görmek istersin?"],
    ("tr", "short"): ["Bu turda kaç doğru yaptın? 2/2 yapanlar yorumlara! 👇",
                      "Kaçını bildin? 👇 Testin tamamı kanalda!"],
    ("tr", "reel"): ["Son sorunun cevabı sence hangisi? A, B, C, D… yorumlara yaz! 👇",
                     "4 sorudan kaçını bildin? Son sorunun cevabını yaz, yarın açıklıyoruz! 👇"],
    ("tr", "carousel"): ["Kaç doğru yaptın? 5/5 yapanlar yorumlara! 👇"],
    ("en", "video"): ["What was your score? 🎯 Drop it below, which question got you?",
                      "What was your score? 👇 Post it and see who wins!",
                      "Your score? 🎯 Which topic should the next quiz cover?"],
    ("en", "short"): ["How many did you get this round? 2/2 club, comment below! 👇",
                      "How many did you get? 👇 The full quiz is on the channel!"],
    ("en", "reel"): ["What's your answer to the last one? A, B, C or D, comment below! 👇",
                     "How many of the 4 did you get? Drop your answer to the last one! 👇"],
    ("en", "carousel"): ["How many did you get right? 5/5 club, comment below! 👇"],
}

# Konuya göre oynatma listeleri (anahtar kelimeler tema adında aranır)
PLAYLISTS = [  # ilk eşleşen kazanır: seriler en üstte
    (("81 il serisi", "us states series"), "81 İl Serisi", "US States Series"),
    (("ülkeler serisi", "countries series"), "Ülkeler Serisi", "Countries Series"),
    (("futbol günü", "football sunday"), "Futbol Günü", "Football Sunday"),
    (("spor günü", "sports sunday"), "Spor Günü", "Sports Sunday"),
    (("takımlar serisi", "club series"), "Futbol Günü", "Football Sunday"),
    (("topluluklar serisi", "peoples series"), "Topluluklar Serisi", "Peoples Series"),
    (("oyuncular serisi", "ünlüler serisi", "movie stars series"), "Oyuncular Serisi", "Movie Stars Series"),
    (("şarkıcılar serisi", "music legends series"), "Şarkıcılar Serisi", "Music Legends Series"),
    (("bilim insanları serisi", "great minds series"), "Bilim İnsanları Serisi", "Great Minds Series"),
    (("tarihî şahsiyetler serisi", "tarihi şahsiyetler serisi", "history makers series"), "Tarihî Şahsiyetler Serisi", "History Makers Series"),
    (("yazarlar ve şairler serisi", "great writers series"), "Yazarlar ve Şairler Serisi", "Great Writers Series"),
    (("sporcular serisi", "sports legends series"), "Sporcular Serisi", "Sports Legends Series"),
    (("bu ülkeleri duydun", "have you heard of these"), "Bu Ülkeleri Duydun mu?", "Have You Heard of These Countries?"),
    (("yılbaşı", "yeni yıl", "bayram", "özel gün", "en uzun gece", "2026'nın özeti", "new year", "christmas", "santa", "noel", "year in review",
      "longest night"), "Özel Gün Testleri", "Special Day Quizzes"),
    (("dizi", "oyun testi", "video oyun", "şarkı", "emoji", "netflix", "movie", "video game", "sings", "pop hits", "film"),
     "Popüler Kültür Testleri", "Pop Culture Quizzes"),
    (("mantık", "zeka", "zihinden", "hesapla", "logic", "brain teaser", "mental math", "puzzle"), "Zeka ve Mantık Testleri",
     "Brain Teasers & Logic"),
    (("spor", "olimpiyat", "futbol", "sport", "olymp", "football"), "Spor Testleri", "Sports Quizzes"),
    (("coğrafya", "dağ", "şehir", "ülke", "nehir", "bayrak", "kutup", "geograph", "mountain", "cities", "countr", "river",
      "flag", "landmark", "capital", "başkent"), "Coğrafya Testleri", "Geography Quizzes"),
    (("tarih", "uygarlık", "osmanlı", "antik", "mitoloji", "imparator", "history", "ancient", "egypt", "civiliz", "empire", "myth"),
     "Tarih ve Mitoloji Testleri", "History & Mythology Quizzes"),
    (("bilim", "uzay", "vücut", "hayvan", "doğa", "icat", "keşif", "science", "space", "body", "animal", "nature", "invent"),
     "Bilim ve Doğa Testleri", "Science & Nature Quizzes"),
    (("sanat", "edebiyat", "müzik", "ressam", "atasöz", "deyim", "dil", "kelime", "art", "literat", "music", "paint",
      "idiom", "language", "word"), "Sanat, Dil ve Edebiyat Testleri", "Art, Language & Literature Quizzes"),
]
GENERAL = ("Genel Kültür Testleri", "General Knowledge Quizzes")
SHORTS = ("Kısa Testler (Shorts)", "Quick Quizzes (Shorts)")


def playlist_name(theme, lang, kind):
    i = 0 if lang == "tr" else 1
    if kind == "short":
        return SHORTS[i]
    for keys, tr, en in PLAYLISTS:  # takvimde oynatma listesi adı doğrudan yazılmışsa onu kullan
        if theme in (tr, en) or theme in GENERAL:
            return theme
    t = (theme or "").replace("İ", "i").replace("I", "ı").lower() if lang == "tr" else (theme or "").lower()
    for keys, tr, en in PLAYLISTS:
        if any(k in t for k in keys):
            return (tr, en)[i]
    return GENERAL[i]


def add_to_playlist(channel, video_id, theme, kind, log=print):
    from quiz.publish import youtube
    name = playlist_name(theme, channel, kind)
    p = os.path.join(STATE, f"playlists_{channel}.json")
    ids = json.load(open(p)) if os.path.exists(p) else {}
    yt = youtube.service(channel)
    if name not in ids:
        desc = ("Quiz Makinesi'nin konu konu bilgi yarışması testleri." if channel == "tr"
                else "Quiz Machine trivia quizzes, grouped by topic.")
        r = yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": name, "description": desc, "defaultLanguage": channel},
            "status": {"privacyStatus": "public"}}).execute()
        ids[name] = r["id"]
        json.dump(ids, open(p, "w"), ensure_ascii=False, indent=1)
        log(f"[youtube/{channel}] oynatma listesi açıldı: {name}")
    try:  # yeni açılan liste birkaç saniye görünmeyebilir; o durumda doğrudan ekle
        if yt.playlistItems().list(part="id", playlistId=ids[name], videoId=video_id).execute().get("items"):
            return
    except Exception:
        pass
    yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": ids[name], "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    log(f"[youtube/{channel}] '{name}' listesine eklendi: {video_id}")


def first_comments(log=print):
    """Yayına girmiş ama henüz ilk yorumu yazılmamış içeriklere yorum bırakır (son 3 günün kayıtları)."""
    import requests
    from quiz.publish import youtube, instagram as ig
    now = datetime.now(TZ)
    for p in sorted(glob.glob(os.path.join(STATE, "20*.json")))[-4:]:
        st = json.load(open(p, encoding="utf-8"))
        if st.get("cancelled"):
            continue
        changed = False
        day = os.path.basename(p)[:10]
        for k, v in st.get("done", {}).items():
            platform, ch, kind, when = k.split(":", 3)
            if platform == "youtube" and v.get("id") and not v.get("deleted") and not v.get("playlisted"):
                try:  # önceki yüklemeler için geriye dönük konu listesi
                    from quiz.publish.runner import theme_of
                    add_to_playlist(ch, v["id"], theme_of(day, ch, v.get("slot", "")), kind, log)
                    v["playlisted"] = True; changed = True
                except Exception as e:
                    log(f"[youtube/{ch}] oynatma listesi hatası: {e}")
            if v.get("commented") or v.get("deleted") or not v.get("id") or (platform, kind) == ("instagram", "story"):
                continue
            if datetime.fromisoformat(when) > now or now - datetime.fromisoformat(when) > timedelta(days=2):
                continue
            text = random.choice(FIRST.get((ch, kind), FIRST[(ch, "video")]))
            if platform == "youtube" and kind == "short":  # Shorts'tan uzun videoya yönlendirme
                long_id = next((d.get("id") for kk, d in st.get("done", {}).items()
                                if kk.startswith(f"youtube:{ch}:video:") and d.get("id") and not d.get("deleted")
                                and d.get("slot", "") == v.get("slot", "")), None)
                if long_id:
                    text += ("\n▶ Testin tamamı: " if ch == "tr" else "\n▶ Full quiz: ") + f"https://youtu.be/{long_id}"
            try:
                if platform == "youtube":
                    youtube.service(ch).commentThreads().insert(part="snippet", body={"snippet": {
                        "videoId": v["id"], "topLevelComment": {"snippet": {"textOriginal": text}}}}).execute()
                else:
                    _, tok = ig._creds(ch)
                    r = requests.post(f"{ig.HOST}/{ig.VER}/{v['id']}/comments",
                                      data={"message": text, "access_token": tok}, timeout=60).json()
                    if "error" in r:
                        raise RuntimeError(r["error"].get("message"))
                v["commented"] = now.isoformat(); changed = True
                log(f"[{platform}/{ch}] ilk yorum yazıldı: {kind} {v['id']}")
            except Exception as e:
                v["comment_error"] = str(e)[:200]; changed = True
                log(f"[{platform}/{ch}] ilk yorum yazılamadı ({kind} {v['id']}): {e}")
        if changed:
            json.dump(st, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def digest(hours=24):
    """Son 'hours' saatte gelen izleyici yorumları (kanalın kendi yorumları hariç), Markdown."""
    import requests
    from quiz.publish import youtube, instagram as ig
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    out = []
    for ch, flag in (("tr", "🇹🇷"), ("en", "🌍")):
        rows = []
        try:
            yt = youtube.service(ch)
            me = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
            r = yt.commentThreads().list(part="snippet", allThreadsRelatedToChannelId=me, maxResults=50,
                                         order="time", textFormat="plainText").execute()
            for t in r.get("items", []):
                c = t["snippet"]["topLevelComment"]["snippet"]
                if c.get("authorChannelId", {}).get("value") == me:
                    continue
                if datetime.fromisoformat(c["publishedAt"].replace("Z", "+00:00")) < since:
                    continue
                rows.append(f"- YouTube · **{c['authorDisplayName']}**: {c['textDisplay'][:200]} "
                            f"([yanıtla](https://www.youtube.com/watch?v={t['snippet']['videoId']}&lc={t['id']}))")
        except Exception as e:
            rows.append(f"- YouTube yorumları okunamadı: {str(e)[:120]}")
        try:
            uid, tok = ig._creds(ch)
            media = requests.get(f"{ig.HOST}/{ig.VER}/{uid}/media", params={
                "fields": "id,permalink,timestamp", "limit": 10, "access_token": tok}, timeout=60).json().get("data", [])
            me_name = requests.get(f"{ig.HOST}/{ig.VER}/{uid}", params={"fields": "username", "access_token": tok},
                                   timeout=60).json().get("username")
            for m in media:
                cs = requests.get(f"{ig.HOST}/{ig.VER}/{m['id']}/comments", params={
                    "fields": "text,username,timestamp", "limit": 50, "access_token": tok}, timeout=60).json().get("data", [])
                for c in cs:
                    if c.get("username") == me_name:
                        continue
                    if datetime.fromisoformat(c["timestamp"].replace("+0000", "+00:00")) < since:
                        continue
                    rows.append(f"- Instagram · **@{c.get('username')}**: {c.get('text', '')[:200]} ([gönderi]({m['permalink']}))")
        except Exception as e:
            rows.append(f"- Instagram yorumları okunamadı: {str(e)[:120]}")
        out.append(f"**{flag} {'Quiz Makinesi' if ch == 'tr' else 'Quiz Machine'}**")
        out += rows or ["- Yeni yorum yok."]
        out.append("")
    print("\n### 💬 Son 24 saatin yorumları\nYanıt vermek, yeni kanallarda takipçi kazanmanın en etkili yollarından biri.\n")
    print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-comments", action="store_true"); ap.add_argument("--digest", action="store_true")
    a = ap.parse_args()
    if a.first_comments: first_comments()
    if a.digest: digest()
