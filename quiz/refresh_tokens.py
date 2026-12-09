"""Instagram erişim anahtarlarını (60 gün geçerli) yeniler ve GitHub Secrets'a geri yazar.
Ayda bir otomatik çalışır. Gerekli: GH_PAT (bu depo için 'Secrets: read and write' izinli anahtar)."""
import base64, os, requests
from quiz.publish import instagram

def put_secret(name, value):
    from nacl import encoding, public
    repo, pat = os.environ["GITHUB_REPOSITORY"], os.environ["GH_PAT"]
    h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
    k = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=60).json()
    box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))
    enc = base64.b64encode(box.encrypt(value.encode())).decode()
    r = requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/{name}", headers=h,
                     json={"encrypted_value": enc, "key_id": k["key_id"]}, timeout=60)
    r.raise_for_status()

if __name__ == "__main__":
    for ch in ("TR", "EN"):
        tok = os.environ.get(f"IG_TOKEN_{ch}")
        if not tok:
            continue
        new = instagram.refresh_token(tok)
        if new is None:
            print(f"IG_TOKEN_{ch}: süresi dolmayan anahtar, yenileme gerekmiyor"); continue
        put_secret(f"IG_TOKEN_{ch}", new)
        print(f"IG_TOKEN_{ch} yenilendi")
