"""E-posta bildirimleri (Gmail + uygulama şifresi).
  --preview DATE : hazırlanan içeriğin özeti (veto penceresi)
  --report DATE  : o günün paylaşım raporu
Gerekli: MAIL_USER (gmail adresi), MAIL_APP_PASSWORD, MAIL_TO (bildirimlerin gideceği adres)
"""
import argparse, json, os, smtplib
from email.message import EmailMessage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def send(subject, body, attachments=()):
    user, pw = os.environ.get("MAIL_USER"), os.environ.get("MAIL_APP_PASSWORD")
    if not user or not pw:
        print("E-posta ayarı yok, bildirim atlandı."); return
    msg = EmailMessage(); msg["Subject"] = subject; msg["From"] = user; msg["To"] = os.environ.get("MAIL_TO", user)
    msg.set_content(body)
    for p in attachments:
        if os.path.exists(p):
            msg.add_attachment(open(p, "rb").read(), maintype="image", subtype="jpeg" if p.endswith(".jpg") else "png", filename=os.path.basename(p))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pw); s.send_message(msg)

def preview(day):
    base = os.path.join(ROOT, "out", day)
    m = json.load(open(os.path.join(base, "manifest.json"), encoding="utf-8"))
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    lines = [f"{day} için içerik hazır. Hiçbir şey yapmazsanız saatinde otomatik yayınlanacak.", ""]
    if m.get("warnings"):
        lines += ["⚠️ UYARILAR:"] + [f"- {w}" for w in m["warnings"]] + [""]
    thumbs = []
    for lang, sp in m["sets"].items():
        S = json.load(open(sp, encoding="utf-8"))
        lines += [f"=== {lang.upper()} — {S['meta'].get('youtube_title') or S['title']} ==="]
        for i, q in enumerate(S["questions"], 1):
            lines.append(f"{i:2}. {q['q']}  →  {q['opts'][q['a']]}")
        lines.append("")
        for ext in ("jpg", "png"):
            tp = os.path.join(base, f"{day}_{lang}_thumbnail.{ext}")
            if os.path.exists(tp):
                thumbs.append(tp); break
    lines += ["Paylaşım saatleri:"] + [f"- {e['publish_at'][11:16]}  {e['platform']} / {e['channel']} / {e['kind']}" for e in m["entries"]]
    lines += ["", "Bir şeyi beğenmediyseniz bu günü iptal etmek için:",
              f"https://github.com/{repo}/actions/workflows/cancel.yml  →  'Run workflow'  →  tarih: {day}"]
    send(f"[Quiz] {day} içeriği hazır", "\n".join(lines), thumbs)

def report(day):
    p = os.path.join(ROOT, "state", f"{day}.json")
    st = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"done": {}, "errors": []}
    lines = [f"{day} raporu", f"Yapılan paylaşım: {len(st['done'])}"] + [f"- {k}" for k in st["done"]]
    if st.get("errors"):
        lines += ["", "HATALAR:"] + [f"- {e}" for e in st["errors"]]
    send(f"[Quiz] {day} raporu" + (" ⚠️ hata var" if st.get("errors") else " ✅"), "\n".join(lines))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--preview"); ap.add_argument("--report")
    a = ap.parse_args()
    if a.preview: preview(a.preview)
    if a.report: report(a.report)
