"""Claude API sarmalayıcı: istek gönderir, JSON cevabı güvenle ayıklar, hata olursa yeniden dener."""
import json, os, re, time

def _client():
    from anthropic import Anthropic  # GitHub Actions'ta requirements.txt ile kurulur
    return Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

def extract_json(text):
    """Cevaptaki ilk geçerli JSON nesnesini/dizisini bulur (```json bloklarını da tanır)."""
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.S)
    if m:
        return json.loads(m.group(1))
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("JSON bulunamadı")
    depth, in_str, esc = 0, False, False
    opener = text[start]; closer = "}" if opener == "{" else "]"
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': in_str = False
            continue
        if c == '"': in_str = True
        elif c == opener: depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("JSON kapanmadı")

def ask_json(system, user, model, max_tokens=12000, web_search=False, retries=3, temperature=None):
    """Modelden JSON ister. Ayrıştırma başarısız olursa hatayı geri besleyip yeniden dener."""
    client = _client()
    msgs = [{"role": "user", "content": user}]
    kwargs = dict(model=model, max_tokens=max_tokens, system=system, messages=msgs)
    if temperature is not None:
        kwargs["temperature"] = temperature
    if web_search:
        kwargs["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 6}]
    last_err = None
    for attempt in range(retries):
        try:
            resp = client.messages.create(**kwargs)
            text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
            return extract_json(text), resp.usage
        except (ValueError, json.JSONDecodeError) as e:
            last_err = e
            msgs = msgs[:1] + [{"role": "assistant", "content": text[-4000:] if 'text' in dir() else ""},
                               {"role": "user", "content": f"Cevabın geçerli JSON değildi ({e}). Aynı içeriği SADECE geçerli JSON olarak tekrar ver."}]
            kwargs["messages"] = msgs
        except Exception as e:  # ağ / aşırı yük hataları
            last_err = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Claude API isteği başarısız: {last_err}")
