"""YouTube iznini GitHub içinde tamamlar: Google izin ekranından dönen tek kullanımlık kodu yenileme anahtarına
çevirir, hangi kanala ait olduğunu bulur (@quizmakinesi → TR, @quizmachinee → EN) ve anahtarı YT_CLIENT_SECRET'ten
türetilen anahtarla şifreleyip state/yt_token_<KANAL>.enc dosyasına yazar. Anahtar hiçbir yerde açık yazılmaz.

Kullanım (GitHub Actions): python -m quiz.yt_auth <kod>
"""
import base64, hashlib, json, os, sys
import requests

REDIRECT = "https://developers.google.com/oauthplayground"
HANDLES = {"@quizmakinesi": "TR", "@quizmachinee": "EN"}
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "..", "state")

def _key():
    return hashlib.sha256(("quiz-yt:" + os.environ["YT_CLIENT_SECRET"]).encode()).digest()

def encrypt(text):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return base64.b64encode(nonce + AESGCM(_key()).encrypt(nonce, text.encode(), None)).decode()

def decrypt(blob):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = base64.b64decode(blob)
    return AESGCM(_key()).decrypt(raw[:12], raw[12:], None).decode()

def stored_refresh_token(channel):
    p = os.path.join(STATE, f"yt_token_{channel.upper()}.enc")
    if os.path.exists(p) and os.environ.get("YT_CLIENT_SECRET"):
        return decrypt(open(p).read().strip())
    return None

def main(code):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, timeout=60)
    if r.status_code >= 400:
        sys.exit(f"Kod çevrilemedi: {r.json().get('error')} — {r.json().get('error_description')}")
    tok = r.json()
    if not tok.get("refresh_token"):
        sys.exit("Google yenileme anahtarı vermedi (izin ekranı 'consent' ile açılmalı).")
    ch = requests.get("https://www.googleapis.com/youtube/v3/channels",
                      params={"part": "snippet", "mine": "true"},
                      headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=60).json()
    items = ch.get("items", [])
    if not items:
        sys.exit("Bu hesapta YouTube kanalı bulunamadı; izin ekranında kanalı seçtiğinizden emin olun.")
    sn = items[0]["snippet"]
    handle = (sn.get("customUrl") or "").lower()
    lang = HANDLES.get(handle)
    print(f"Bağlanan kanal: {sn.get('title')} ({handle})")
    if not lang:
        sys.exit(f"Bu kanal tanınmadı ({handle}); beklenen: {', '.join(HANDLES)}")
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, f"yt_token_{lang}.enc"), "w") as f:
        f.write(encrypt(tok["refresh_token"]) + "\n")
    print(f"YouTube {lang} izni kaydedildi.")

if __name__ == "__main__":
    main(sys.argv[1].strip())
