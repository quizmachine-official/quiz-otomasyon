"""Git birleştirme sürücüsü: state/*.json gibi kayıt dosyalarında iki tarafın eklediklerini birleştirir.
Kullanım (git): python3 quiz/tools/json_union.py %O %A %B  → sonucu %A'ya yazar."""
import json, sys


def merge(o, a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        o = o if isinstance(o, dict) else {}
        out = dict(a)
        for k, v in b.items():
            if k not in a: out[k] = v
            elif a[k] != v: out[k] = merge(o.get(k), a[k], v)
        for k in list(out):  # bir tarafın bilerek sildiği anahtar (ör. yeniden üretimde silinen video) silinmiş kalsın
            if k in o and (k not in a or k not in b) and o[k] == (a.get(k, b.get(k))): out.pop(k, None)
        return out
    if isinstance(a, list) and isinstance(b, list):
        return a + [x for x in b if x not in a]
    return b if a == o else a


def main(op, ap, bp):
    load = lambda p: json.load(open(p, encoding="utf-8")) if open(p, encoding="utf-8").read().strip() else {}
    try:
        res = merge(load(op), load(ap), load(bp))
    except Exception as e:
        print("json_union:", e); return 1
    json.dump(res, open(ap, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
