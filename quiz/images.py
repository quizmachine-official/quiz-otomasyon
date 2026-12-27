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


OV = "https://api.openverse.org/v1/images/"
def _ov_info(r):
    lic = f'CC {str(r.get("license", "")).upper()} {r.get("license_version") or ""}'.replace("CC CC0", "CC0").strip()
    return {"url": r.get("url"), "license": lic, "width": r.get("width") or 0, "height": r.get("height") or 1,
            "credit": (r.get("creator") or "Openverse")[:80], "page": r.get("foreign_landing_url") or "",
            "title": "ov:" + str(r.get("id")), "desc": _clean(r.get("title") or "")[:300], "src": "openverse"}

def openverse(query, k=6, min_w=1000):
    """Yedek kaynak: Openverse (Flickr vb. serbest lisanslı milyonlarca fotoğraf). Yalnız ticari kullanıma ve değiştirmeye izinli lisanslar."""
    try:
        r = requests.get(OV, params={"q": query, "license_type": "commercial,modification", "page_size": 20, "mature": "false"},
                         headers=UA, timeout=30); r.raise_for_status()
    except Exception:
        return []
    out = []
    for x in r.json().get("results", []):
        info = _ov_info(x)
        if not info["url"] or info["width"] < min_w or info["width"] / max(1, info["height"]) < 0.6: continue
        if str(x.get("filetype") or "").lower() in ("svg", "gif"): continue
        if BAD_WORDS.search(info["desc"] + " " + " ".join(t.get("name", "") for t in (x.get("tags") or [])[:15])): continue
        out.append(info)
        if len(out) >= k: break
    return out

def candidates(query, min_w=800, k=6):
    """Bir arama için sırayla aday görseller: Vikipedi maddelerinin ana görselleri, sonra Commons sonuçları."""
    out, seen = [], set()
    try:
        p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": query, "gsrlimit": 4,
             "gsrnamespace": 0, "prop": "pageimages", "piprop": "name", "pilicense": "free", "redirects": 1}
        r = requests.get("https://en.wikipedia.org/w/api.php", params=p, headers=UA, timeout=30); r.raise_for_status()
        for pg in sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99)):
            fn = pg.get("pageimage"); info = _commons_info(fn) if fn else None
            if info and OK_LIC.match(info["license"] or "") and info["width"] >= min_w and not BAD_WORDS.search(info["title"] + " " + info["desc"]):
                if info["url"] not in seen: seen.add(info["url"]); out.append(info)
    except Exception: pass
    try:
        p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 10,
             "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400}
        r = requests.get(API, params=p, headers=UA, timeout=30); r.raise_for_status()
        for pg in sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99)):
            ii = (pg.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") or {}
            lic = _clean((md.get("LicenseShortName") or {}).get("value")); title = pg.get("title", "")
            desc = _clean((md.get("ImageDescription") or {}).get("value"))[:300]
            if not OK_LIC.match(lic or "") or ii.get("width", 0) < min_w or BAD_WORDS.search(title + " " + desc): continue
            url = ii.get("thumburl") or ii.get("url")
            if url and url not in seen:
                seen.add(url); out.append({"url": url, "license": lic, "width": ii.get("width", 0), "height": ii.get("height", 1),
                                           "credit": _clean((md.get("Artist") or {}).get("value"))[:80] or "Wikimedia Commons",
                                           "page": ii.get("descriptionurl", ""), "title": title, "desc": desc})
    except Exception: pass
    if len(out) < 3:   # Commons/Vikipedi yetersizse Openverse ile görsel havuzunu büyüt
        for info in openverse(query, k=k):
            if info["url"] not in seen: seen.add(info["url"]); out.append(info)
    return out[:k]


def download(info, out_dir):
    os.makedirs(out_dir, exist_ok=True); key = hashlib.md5(info["url"].encode()).hexdigest()[:12]
    path = os.path.join(out_dir, key + (".png" if info["url"].lower().endswith(".png") else ".jpg"))
    if not os.path.exists(path):
        r = requests.get(info["url"], headers=UA, timeout=60); r.raise_for_status(); open(path, "wb").write(r.content)
    return dict(info, path=path)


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


def _alt_queries(q):
    """Bulunamayan arama için sırayla denenecek daha genel ifadeler."""
    w = [x for x in re.split(r"[\s,()\-]+", q or "") if len(x) > 2]
    out = []
    if len(w) > 1:
        out += [" ".join(w[:-1]), " ".join(w[1:])]
        out += sorted(w, key=len, reverse=True)
    return [x for x in dict.fromkeys(out) if x and x != q]


MAPLIKE = re.compile(r"\b(map|karte|carte|satellite|locator|location|relief|topograph|orthographic|globe|harita)\b", re.I)
POLITICAL = re.compile(r"\b(flag|bayrak|banner|emblem|coat of arms|arma|seal|party|parti|protest|rally|kurdistan|pkk|ypg|propaganda|election)\b", re.I)


_GM = {}
GEMINI_MODELS = ["gemini-3-flash", "gemini-3-flash-preview", "gemini-3.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash-001"]


def _gemini_vision(b64, prompt):
    """Çalışan ilk Gemini modelini bulur (model adları zamanla değişiyor) ve görsel+metin sorar."""
    body = {"contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": b64}}, {"text": prompt}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 512}}
    names = [_GM["m"]] if _GM.get("m") else GEMINI_MODELS; last = None
    for m in names:
        import time
        for wait in (0, 15, 40, 80):
            if wait: time.sleep(wait)
            r = requests.post(f"https://aiplatform.googleapis.com/v1/publishers/google/models/{m}:generateContent",
                              params={"key": os.environ["GEMINI_TTS_KEY"]}, json=body, timeout=60)
            if r.status_code not in (403, 429, 500, 503): break
        time.sleep(4)   # dakikalık kota: istekleri yay
        if r.status_code == 404: last = m; continue
        r.raise_for_status(); _GM["m"] = m
        parts = r.json()["candidates"][0]["content"].get("parts") or [{"text": ""}]
        return " ".join(p.get("text", "") for p in parts)
    raise RuntimeError(f"Gemini modeli bulunamadı (son: {last})")


def quality(path, info, log=print):
    """Görsel kalitesi: yeterli çözünürlük, makul en-boy oranı, bulanık/karanlık/şema olmayan fotoğraf."""
    from PIL import Image, ImageFilter, ImageStat
    t = (info.get("title") or "").lower()
    if t.endswith(".svg") or re.search(r"\b(diagram|chart|graph|plan|schema|logo|icon|svg)\b", t):
        log(f"[görsel] ✗ şema/logo: {t[:60]}"); return False
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        return False
    w, h = im.size
    if w < 900 or h < 500 or not (0.75 <= w / h <= 2.4):
        log(f"[görsel] ✗ boyut/oran uygun değil ({w}x{h}): {t[:50]}"); return False
    g = im.convert("L"); g.thumbnail((800, 800))
    st = ImageStat.Stat(g)
    if st.mean[0] < 35 or st.stddev[0] < 25:
        log(f"[görsel] ✗ çok karanlık/düz: {t[:50]}"); return False
    edge = ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES)).var[0]
    if edge < 120:
        log(f"[görsel] ✗ bulanık (keskinlik {edge:.0f}): {t[:50]}"); return False
    if len(set(im.resize((96, 96)).getdata())) < 600:
        log(f"[görsel] ✗ çizim/şema gibi az renkli: {t[:50]}"); return False
    return True


def relevant(path, q, info, log=print):
    if os.environ.get("GORSEL_KONTROL") == "0": return True   # yalnız önizleme: ilk adayı göster, insan karar verecek
    if q.get("img_onay") is False: return False
    """Görsel bu soruya uygun mu? Claude (görsel) ile kontrol: cevabı ya da sorunun konusunu gerçekten
    gösteriyor mu? Alakasız şehir sokağı, rastgele harita vb. reddedilir. Anahtar yoksa yalnız basit kurallar."""
    title = (info.get("title") or "") + " " + (info.get("desc") or "")
    if MAPLIKE.search(title) and not MAPLIKE.search(q.get("img", "") + " " + q.get("q", "")):
        return False
    if POLITICAL.search(title) and not re.search(r"bayra|flag", q.get("q", ""), re.I):  # bayrak/siyasi sembol: soru bayrak sormuyorsa ASLA
        return False
    if q.get("img_onay") is True and q.get("img_dosya") and \
            str(info.get("title", "")).replace("File:", "").strip().lower() == str(q["img_dosya"]).replace("File:", "").strip().lower():
        return True   # gözle onaylanan dosyanın TA KENDİSİ: yapay zekâ denetimi beklenmez (arama farklı dosya döndürürse denetim yine yapılır)
    import base64, io
    from PIL import Image
    try:
        im = Image.open(path).convert("RGB"); im.thumbnail((640, 640)); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
        b64 = base64.b64encode(b.getvalue()).decode()
    except Exception:
        return False
    ans = q["opts"][q["a"]] if isinstance(q.get("a"), int) else q.get("a")
    prompt = (f"Quiz sorusu: {q['q']}\nDoğru cevap: {ans}\nGörsel dosya adı: {info.get('title', '')}\n"
              "Görev: Bu fotoğrafı soruyla birlikte gören sıradan bir izleyici, hiçbir açıklama olmadan bağlantıyı hemen kurar mı?\n"
              "EVET yalnızca şu durumda: fotoğrafta cevabın KENDİSİ ya da soruda ADI GEÇEN yer/nesne/canlı/eser/yapı açıkça ve ana konu olarak görünüyor.\n"
              "HAYIR örnekleri (DOLAYLI bağlantı): romanın geçtiği şehir (Kürk Mantolu Madonna → Berlin), yazarın/şairin doğduğu ya da "
              "yaşadığı yer, olayın yaşandığı stadyum/kent/meydan, kurumun binası, aynı ülkenin başka bir simgesi, başka bir dönemin/devletin "
              "yapısı, benzer ama farklı nesne (bilardo masası ≠ snooker masası), kelime benzerliği, genel manzara/sokak.\n"
              "Ayrıca HAYIR: tanınabilir insan yüzü, bayrak, siyasi/etnik sembol, logo veya marka yazısı öne çıkıyorsa, harita/şema/grafik "
              "(soru bunları sormuyorsa), bulanık/düşük kaliteli görüntü. Emin değilsen HAYIR.\n"
              "İlk satıra yalnızca EVET ya da HAYIR yaz, ikinci satıra görselde ne gördüğünü 5-10 kelimeyle yaz.")
    verdicts = []
    def _claude():
        from quiz.ai import _client
        r = _client().messages.create(model=os.environ.get("IMG_CHECK_MODEL", "claude-sonnet-5-5"), max_tokens=60, messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}}, {"type": "text", "text": prompt}]}])
        return r.content[0].text
    checkers = []
    if os.environ.get("GEMINI_TTS_KEY"): checkers.append(("gemini", lambda: _gemini_vision(b64, prompt)))
    if os.environ.get("ANTHROPIC_API_KEY"): checkers.append(("claude", _claude))
    for name, fn in checkers:
        if _GM.get("off_" + name): continue   # kota bitti: bu çalıştırmada bir daha deneme (üretimi uzatmasın)
        try:
            txt = fn(); verdicts.append((name, txt.strip().upper().startswith("EVET"), " ".join(txt.split())[:80])); _GM["fail_" + name] = 0
        except Exception as e:
            _GM["fail_" + name] = _GM.get("fail_" + name, 0) + 1
            if _GM["fail_" + name] >= 4: _GM["off_" + name] = True
            log(f"::warning::[görsel] {name} kontrolü yapılamadı ({e!s:.80})")
    if not verdicts:
        if q.get("img_onay"):   # denetçi çalışmadı ama görsel elle onaylı: yalnız bu durumda kullan
            log(f"[görsel] (denetçi yok, elle onaylı) {q.get('img')}"); return True
        log("::warning::[görsel] uygunluk kontrolü yapılamadı — güvenli tarafta kalınıp görsel kullanılmıyor"); return False
    ok = all(v for _, v, _ in verdicts)
    log(f"[görsel] {'✓' if ok else '✗ alakasız'}: {q.get('img')} → {info.get('title', '')[:50]} | " + " ; ".join(f"{n}: {t}" for n, _, t in verdicts))
    return ok


def emoji_card(emojis, out_dir):
    """Emoji tahmin sorularında fotoğraf yerine emojilerin kendisi (soruyla birebir ilgili)."""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(out_dir, exist_ok=True); path = os.path.join(out_dir, "emoji_" + hashlib.md5(emojis.encode()).hexdigest()[:10] + ".png")
    if os.path.exists(path): return path
    f = ImageFont.truetype(os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "NotoColorEmoji.ttf"), 109)
    try:
        import regex as _re; chars = _re.findall(r"\X", emojis)
    except Exception:
        chars = list(emojis)
    chars = [c for c in chars if c.strip()]
    tiles = []
    for c in chars:
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((80, 80), c, font=f, embedded_color=True, anchor="mm"); tiles.append(im)
    W_ = max(1, len(tiles)) * 170 + 60; card = Image.new("RGB", (max(W_, 900), 520), (24, 36, 92)); d = ImageDraw.Draw(card)
    x = (card.width - len(tiles) * 170) // 2
    for im in tiles: card.paste(im, (x + 5, 180), im); x += 170
    card.save(path); return path


def images_exact(fname, out_dir):
    """Commons'taki (ya da "ov:<id>" ise Openverse'teki) belirli bir dosyayı indirir; lisansı uygun değilse None."""
    if str(fname).startswith("ov:"):
        r = requests.get(OV + fname[3:] + "/", headers=UA, timeout=30); r.raise_for_status()
        return download(_ov_info(r.json()), out_dir)
    info = _commons_info(fname.replace("File:", ""))
    if not info or not OK_LIC.match(info["license"] or ""): return None
    return download(info, out_dir)


def attach(S, out_dir, log=print):
    """Her soruya görsel bağlar; görsel soruyla ALAKALI olmak zorunda (kullanıcı isteği, 24 Ara). Sıra: sorunun 'img'
    araması → çok kelimeli daha genel ifadeler (tek kelimeye düşülmez) → her aday Claude ile uygunluk kontrolünden geçer →
    hiçbiri uymazsa setin konu (kapak) görseli → o da yoksa görselsiz.
    Soruya _img (yol) ve _credit (atıf) yazar."""
    def credit_of(info):
        return f'{info["title"].replace("File:", "")} — {info["credit"]} ({info["license"]})' + (f' {info.get("page", "")}' if info.get("src") == "openverse" else "")
    credits = []
    tq = (S.get("meta") or {}).get("thumb_img") or S.get("thumb_img")
    td = (S.get("meta") or {}).get("thumb_dosya") or S.get("thumb_dosya")
    tinfo = None
    if td:
        try: tinfo = images_exact(td, out_dir)
        except Exception as e: log(f"[görsel] onaylı kapak dosyası indirilemedi: {e!s:.80}")
    if not tinfo: tinfo = fetch(tq, out_dir) if tq else None
    if tinfo and str(tinfo.get("title", "")).lower().endswith((".svg", ".png.svg")):  # çizim/şema kapak olmaz
        log(f"[görsel] kapak görseli çizim (svg), kullanılmadı: {tinfo.get('title')}"); tinfo = None
    if tinfo:
        S["_thumb_img"] = tinfo["path"]; S["_thumb_credit"] = credit_of(tinfo)
    elif tq:
        log(f"[görsel] kapak görseli bulunamadı: \"{tq}\"")
    tq2 = (S.get("meta") or {}).get("thumb_img2") or S.get("thumb_img2")
    t2 = fetch(tq2, out_dir) if tq2 else None
    if t2 and str(t2.get("title", "")).lower().endswith(".svg"): t2 = None
    if t2: S["_thumb_img2"] = t2["path"]; S["_thumb_credit2"] = credit_of(t2)
    elif tq2: log(f"[görsel] VS ikinci kapak görseli bulunamadı: \"{tq2}\"")
    fallback_used = []
    for i, q in enumerate(S["questions"]):
        if q.get("emoji"):
            try:
                q["_img"] = emoji_card(q["emoji"], out_dir); q["_credit"] = "Emoji: Noto Color Emoji (Google, OFL)"; continue
            except Exception as e:
                log(f"[görsel] emoji kartı üretilemedi: {e!s:.80}")
        info = None; checks = 0
        if q.get("img_dosya"):   # elle seçilip onaylanmış Commons dosyası: doğrudan kullan, yapay zekâ denetimi beklenmez
            try:
                c = images_exact(q["img_dosya"], out_dir)
                if c and quality(c["path"], c, log):
                    q["_img"] = c["path"]; q["_credit"] = credit_of(c); continue
                log(f"::warning::[görsel] onaylı dosya kullanılamadı: {q['img_dosya']}")
            except Exception as e:
                log(f"::warning::[görsel] onaylı dosya indirilemedi ({q['img_dosya']}): {e!s:.80}")
        if tinfo and q.get("img") and q["img"].strip().lower() == str(tq).strip().lower():
            # kapaktaki fotoğrafla aynı konu: önce kapak fotoğrafını dene (kapaktaki görsel videoda da görünsün)
            if quality(tinfo["path"], tinfo, log) and relevant(tinfo["path"], q, tinfo, log):
                q["_img"] = tinfo["path"]; q["_credit"] = credit_of(tinfo); continue
        queries = ([q["img"]] + [a for a in _alt_queries(q["img"]) if len(a.split()) > 1]) if q.get("img") else []
        for cand_q in queries:
            for c in candidates(cand_q, k=4):
                if checks >= 6: break
                try: c = download(c, out_dir)
                except Exception: continue
                checks += 1
                if quality(c["path"], c, log) and relevant(c["path"], q, c, log):  # elle onay (img_onay) + yapay zekâ: çift kilit
                    info = c
                    if cand_q != q["img"]: fallback_used.append(f'{i + 1}. soru: "{q["img"]}" → "{cand_q}"')
                    break
            if info or checks >= 6: break
        if info:
            q["_img"] = info["path"]; q["_credit"] = credit_of(info)
    # aynı videoda aynı fotoğraf tekrar etmesin (kullanıcı isteği, 28 Ara): ikinci kullanım düşer
    used = set()
    for q in S["questions"]:
        if q.get("_img") and not q.get("emoji"):
            key = (q.get("_credit") or q["_img"]).split(" — ")[0]
            if key in used: q.pop("_img", None); q.pop("_credit", None)
            else: used.add(key)
    # görseli olmayan soru: sorunun KONUSUNU gösteren fotoğraf (konu_img araması; elle onaylı konu_dosya)
    preview = os.environ.get("GORSEL_KONTROL") == "0"
    for i, q in enumerate(S["questions"]):
        if q.get("_img") or q.get("emoji") or not (q.get("konu_img") or q.get("konu_dosya")): continue
        c = None
        try:
            if q.get("konu_dosya") and q.get("konu_onay"):
                c = images_exact(q["konu_dosya"], out_dir)
                if c and c["title"].replace("File:", "") in used: c = None
            elif preview and q.get("konu_img"):   # önizleme: onay için ilk uygun aday
                for cand in candidates(q["konu_img"], k=6):
                    if cand["title"].replace("File:", "") in used: continue
                    try: cand = download(cand, out_dir)
                    except Exception: continue
                    if quality(cand["path"], cand, log): c = cand; break
        except Exception as e:
            log(f"[görsel] konu görseli alınamadı ({i + 1}. soru): {e!s:.80}")
        if c:
            q["_img"] = c["path"]; q["_credit"] = credit_of(c); q["_konu"] = True; q["img_acik"] = True
            used.add(c["title"].replace("File:", ""))
    # uygun görsel bulunamayan soru: yalnız setin konu (kapak) görseli; başka sorunun görseli ASLA kullanılmaz (alakasız olur)
    for i, q in enumerate(S["questions"]):
        if not q.get("_img") and S.get("_thumb_img") and S.get("konu_gorseli_yedek"):
            q["_img"], q["_credit"] = S["_thumb_img"], S["_thumb_credit"]; fallback_used.append(f'{i + 1}. soru: konu görseli')
    for q in S["questions"]:
        if q.get("_credit") and q["_credit"] not in credits: credits.append(q["_credit"])
    distinct = len({q.get("_img") for q in S["questions"] if q.get("_img")})
    if distinct < max(3, len(S["questions"]) // 3):
        log(f"::warning::[görsel] UYARI: {len(S['questions'])} soruda sadece {distinct} farklı görsel var — setteki img aramalarını kontrol et")
    if fallback_used: log(f"[görsel] yedek kullanıldı: {'; '.join(fallback_used)}")
    n = sum(1 for q in S["questions"] if q.get("_img"))
    log(f"[görsel] {n}/{len(S['questions'])} soruya görsel eklendi")
    if n < len(S["questions"]):
        log("[görsel] UYARI: bazı sorular görselsiz (hiç görsel bulunamadı)")
    return credits


def credit_block(S, idx=None, lang="tr"):
    """Açıklamaya eklenecek atıf metni (idx verilirse sadece o sorular)."""
    qs = S["questions"] if idx is None else [S["questions"][i] for i in idx if 0 <= i < len(S["questions"])]
    cs = list(dict.fromkeys(([c for c in (S.get("_thumb_credit"), S.get("_thumb_credit2")) if c] if idx is None else [])
                            + [q["_credit"] for q in qs if q.get("_credit")]))
    if not cs: return ""
    head = "Görseller (Wikimedia Commons):" if lang == "tr" else "Images (Wikimedia Commons):"
    return head + "\n" + "\n".join("• " + c for c in cs)
