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

def client(channel=None):
    """Kanalın kendi Google projesi varsa (YT_CLIENT_ID_EN gibi) onu, yoksa ortak istemciyi döndürür."""
    ch = (channel or "").upper()
    if ch and os.environ.get(f"YT_CLIENT_ID_{ch}") and os.environ.get(f"YT_CLIENT_SECRET_{ch}"):
        return os.environ[f"YT_CLIENT_ID_{ch}"], os.environ[f"YT_CLIENT_SECRET_{ch}"]
    return os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")

def _key(secret):
    return hashlib.sha256(("quiz-yt:" + secret).encode()).digest()

def encrypt(text, secret):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return base64.b64encode(nonce + AESGCM(_key(secret)).encrypt(nonce, text.encode(), None)).decode()

def decrypt(blob, secret):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = base64.b64decode(blob)
    return AESGCM(_key(secret)).decrypt(raw[:12], raw[12:], None).decode()

def stored_refresh_token(channel):
    p = os.path.join(STATE, f"yt_token_{channel.upper()}.enc")
    _, secret = client(channel)
    if os.path.exists(p) and secret:
        return decrypt(open(p).read().strip(), secret)
    return None

def main(code):
    pairs = [client(c) for c in ("EN", "TR")]
    pairs = [p for i, p in enumerate(pairs) if p[0] and p not in pairs[:i]]
    r = None
    for cid, secret in pairs:  # kodu hangi istemci ürettiyse onunla çevrilir
        r = requests.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": cid, "client_secret": secret,
            "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, timeout=60)
        if r.status_code < 400:
            break
    if r is None or r.status_code >= 400:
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
    if client(lang)[0] != cid:
        sys.exit(f"Bu kanal ({lang}) için ayrı istemci tanımlı; izin o istemciyle alınmalı.")
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, f"yt_token_{lang}.enc"), "w") as f:
        f.write(encrypt(tok["refresh_token"], secret) + "\n")
    print(f"YouTube {lang} izni kaydedildi.")

if __name__ == "__main__":
    main(sys.argv[1].strip())
