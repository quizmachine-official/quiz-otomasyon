"""Soru görselleri: Wikimedia Commons'tan ticari kullanıma uygun lisanslı fotoğraf bulur ve indirir.
Kabul edilen lisanslar: kamu malı, CC0, CC BY, CC BY-SA. Atıf bilgisi (yazar + lisans) döndürülür."""
import hashlib, html, json, os, re
import requests

UA = {"User-Agent": "QuizMakinesiBot/1.0 (https://quizmachine-official.github.io; quizmachine.official@gmail.com)"}
API = "https://commons.wikimedia.org/w/api.php"
OK_LIC = re.compile(r"^(public domain|pd|cc0|cc[- ]by(-sa)?( \d\.\d)?)", re.I)
BAD_WORDS = re.compile(r"\b(portrait|selfie|people|man|woman|girl|boy|person|crowd|face)\b", re.I)


def _clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def find(query, min_w=900):
    """En uygun görselin bilgisi: {url, credit, license, page} ya da None."""
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
         "gsrnamespace": 6, "gsrlimit": 15, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400}
    r = requests.get(API, params=p, headers=UA, timeout=30); r.raise_for_status()
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99))
    best = None
    dbg = os.environ.get("IMG_DEBUG")
    if dbg: print(f"[görsel-debug] '{query}': {len(pages)} sonuç")
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") or {}
        lic = _clean((md.get("LicenseShortName") or {}).get("value"))
        title = pg.get("title", "")
        desc = _clean((md.get("ImageDescription") or {}).get("value"))[:300]
        if dbg: print(f"   {title[:60]} | lic={lic} | w={ii.get('width')} | bad={bool(BAD_WORDS.search(title) or BAD_WORDS.search(desc))}")
        if not OK_LIC.match(lic or ""): continue
        if ii.get("width", 0) < min_w: continue
        if BAD_WORDS.search(title) or BAD_WORDS.search(desc): continue  # insan içeren görselleri ele
        ar = ii["width"] / max(1, ii["height"])
        score = -abs(ar - 1.5)
        if best is None or score > best[0]:
            best = (score, {"url": ii.get("thumburl") or ii["url"], "license": lic,
                            "credit": _clean((md.get("Artist") or {}).get("value"))[:80] or "Wikimedia Commons",
                            "page": ii.get("descriptionurl", ""), "title": title})
        if score > -0.2: break
    return best[1] if best else None


def fetch(query, out_dir):
    """Görseli indirir: {path, credit, license, page} ya da None (hata olursa sessizce None)."""
    if not query: return None
    os.makedirs(out_dir, exist_ok=True)
    key = hashlib.md5(query.encode()).hexdigest()[:12]
    meta = os.path.join(out_dir, key + ".json")
    if os.path.exists(meta):
        return json.load(open(meta))
    try:
        info = find(query)
        if not info: return None
        r = requests.get(info["url"], headers=UA, timeout=60); r.raise_for_status()
        ext = ".png" if info["url"].lower().endswith(".png") else ".jpg"
        path = os.path.join(out_dir, key + ext); open(path, "wb").write(r.content)
        info["path"] = path; info["query"] = query
        json.dump(info, open(meta, "w"), ensure_ascii=False)
        return info
    except Exception as e:
        print(f"[görsel] '{query}' alınamadı: {e!s:.120}")
        return None


def attach(S, out_dir, log=print):
    """Setteki 'img' / 'img_reveal' alanları için görselleri indirir, soru içine _img/_img_r yolunu yazar.
    Dönüş: açıklamaya eklenecek atıf satırları."""
    credits = []
    for q in S["questions"]:
        for fld, dst in (("img", "_img"), ("img_reveal", "_img_r")):
            info = fetch(q.get(fld), out_dir)
            if info:
                q[dst] = info["path"]
                c = f'{info["title"].replace("File:", "")} — {info["credit"]} ({info["license"]})'
                if c not in credits: credits.append(c)
    n = sum(1 for q in S["questions"] if q.get("_img"))
    log(f"[görsel] {n}/{len(S['questions'])} soruya görsel eklendi")
    return credits
