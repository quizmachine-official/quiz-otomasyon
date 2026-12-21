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


def _commons_info(fname):
    p = {"action": "query", "format": "json", "titles": "File:" + fname, "prop": "imageinfo",
         "iiprop": "url|size|extmetadata", "iiurlwidth": 1400}
    r = requests.get(API, params=p, headers=UA, timeout=30); r.raise_for_status()
    pg = next(iter((r.json().get("query") or {}).get("pages", {}).values()), {})
    ii = (pg.get("imageinfo") or [{}])[0]
    if not ii.get("url"): return None
    md = ii.get("extmetadata") or {}
    lic = _clean((md.get("LicenseShortName") or {}).get("value"))
    return {"url": ii.get("thumburl") or ii["url"], "license": lic, "width": ii.get("width", 0), "height": ii.get("height", 1),
            "credit": _clean((md.get("Artist") or {}).get("value"))[:80] or "Wikimedia Commons",
            "page": ii.get("descriptionurl", ""), "title": pg.get("title", "File:" + fname),
            "desc": _clean((md.get("ImageDescription") or {}).get("value"))[:300]}


def find(query, min_w=800):
    """Konuyla ilgili Vikipedi maddesinin serbest lisanslı ana görseli (en alakalı sonuç).
    Dönüş: {url, credit, license, page, title} ya da None."""
    dbg = os.environ.get("IMG_DEBUG")
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": query, "gsrlimit": 4,
         "gsrnamespace": 0, "prop": "pageimages", "piprop": "name", "pilicense": "free", "redirects": 1}
    r = requests.get("https://en.wikipedia.org/w/api.php", params=p, headers=UA, timeout=30); r.raise_for_status()
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99))
    if dbg: print(f"[görsel-debug] '{query}': {[(pg.get('title'), pg.get('pageimage')) for pg in pages]}")
    for pg in pages:
        fname = pg.get("pageimage")
        if not fname: continue
        info = _commons_info(fname)
        if not info: continue
        if dbg: print(f"   {info['title'][:60]} | lic={info['license']} | w={info['width']}")
        if not OK_LIC.match(info["license"] or ""): continue
        if info["width"] < min_w: continue
        if BAD_WORDS.search(info["title"]) or BAD_WORDS.search(info["desc"]): continue  # insan içeren görselleri ele
        return info
    return find_commons(query, min_w)


def find_commons(query, min_w=800):
    """Yedek: Vikipedi maddesinde uygun görsel yoksa doğrudan Wikimedia Commons'ta ara."""
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
         "gsrnamespace": 6, "gsrlimit": 10, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400}
    try:
        r = requests.get(API, params=p, headers=UA, timeout=30); r.raise_for_status()
    except Exception:
        return None
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99))
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") or {}
        lic = _clean((md.get("LicenseShortName") or {}).get("value"))
        title = pg.get("title", ""); desc = _clean((md.get("ImageDescription") or {}).get("value"))[:300]
        if not OK_LIC.match(lic or "") or ii.get("width", 0) < min_w: continue
        if BAD_WORDS.search(title) or BAD_WORDS.search(desc): continue
        return {"url": ii.get("thumburl") or ii["url"], "license": lic, "width": ii.get("width", 0), "height": ii.get("height", 1),
                "credit": _clean((md.get("Artist") or {}).get("value"))[:80] or "Wikimedia Commons",
                "page": ii.get("descriptionurl", ""), "title": title, "desc": desc}
    return None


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
        for fld, dst in (("img", "_img"),):
            info = fetch(q.get(fld), out_dir)
            if info:
                q[dst] = info["path"]
                c = f'{info["title"].replace("File:", "")} — {info["credit"]} ({info["license"]})'
                if fld == "img": q["_credit"] = c
                if c not in credits: credits.append(c)
    tq = (S.get("meta") or {}).get("thumb_img") or S.get("thumb_img")
    if tq:  # kapak için merak uyandıran ayrı görsel
        info = fetch(tq, out_dir)
        if info:
            S["_thumb_img"] = info["path"]
            S["_thumb_credit"] = f'{info["title"].replace("File:", "")} — {info["credit"]} ({info["license"]})'
        else:
            log(f"[görsel] kapak görseli bulunamadı: \"{tq}\"")
    miss = [f'{i + 1}. soru ("{q["img"]}")' for i, q in enumerate(S["questions"]) if q.get("img") and not q.get("_img")]
    if miss: log(f"[görsel] bulunamadı: {', '.join(miss)}")
    n = sum(1 for q in S["questions"] if q.get("_img"))
    log(f"[görsel] {n}/{len(S['questions'])} soruya görsel eklendi")
    return credits


def credit_block(S, idx=None, lang="tr"):
    """Açıklamaya eklenecek atıf metni (idx verilirse sadece o sorular)."""
    qs = S["questions"] if idx is None else [S["questions"][i] for i in idx if 0 <= i < len(S["questions"])]
    cs = list(dict.fromkeys(([S["_thumb_credit"]] if idx is None and S.get("_thumb_credit") else [])
                            + [q["_credit"] for q in qs if q.get("_credit")]))
    if not cs: return ""
    head = "Görseller (Wikimedia Commons):" if lang == "tr" else "Images (Wikimedia Commons):"
    return head + "\n" + "\n".join("• " + c for c in cs)
