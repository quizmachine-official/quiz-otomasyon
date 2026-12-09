"""Özgün arka plan müziği - farklı tarzlar.
Kullanım: python3 music2.py STIL out.wav SÜRE_SN
Stiller: yarisma, neseli, gerilim, lofi, retro, uzay
"""
import sys, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(11)

def hz(n): return 440.0 * 2 ** ((n - 69) / 12)

def adsr(n, a, d, s, r):
    e = np.full(n, s, dtype=np.float64)
    ai, di, ri = int(a * SR), int(d * SR), int(r * SR)
    ai = min(ai, n); e[:ai] = np.linspace(0, 1, max(ai, 1))[:ai]
    de = min(ai + di, n)
    if de > ai: e[ai:de] = np.linspace(1, s, de - ai)
    if 0 < ri < n: e[-ri:] *= np.linspace(1, 0, ri)
    return e

def osc(kind, f, n, t):
    if kind == "sine": return np.sin(2 * np.pi * f * t)
    if kind == "square": return np.sign(np.sin(2 * np.pi * f * t)) * 0.5
    if kind == "tri": return 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t))
    if kind == "saw": return 2 * (t * f - np.floor(0.5 + t * f)) * 0.5
    return np.sin(2 * np.pi * f * t)

# --- enstrümanlar
def epiano(f, dur, v):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2*np.pi*f*t) + 0.35*np.sin(4*np.pi*f*t)*np.exp(-3*t) + 0.12*np.sin(6*np.pi*f*t)*np.exp(-6*t)
    return v * x * (1 + 0.08*np.sin(2*np.pi*5*t)) * adsr(n, 0.004, 0.6, 0.35, 0.25)

def pad(f, dur, v):
    n = int(dur * SR); t = np.arange(n) / SR
    x = sum(np.sin(2*np.pi*f*(1 + dt)*t) for dt in (-0.004, 0, 0.005)) / 3
    x += 0.2 * np.sin(4*np.pi*f*t)
    return v * x * adsr(n, 0.5, 0.5, 0.8, 0.6)

def chip(f, dur, v):
    n = int(dur * SR); t = np.arange(n) / SR
    return v * osc("square", f, n, t) * adsr(n, 0.002, 0.08, 0.6, 0.03)

def pluck(f, dur, v, kind="sine"):
    n = int(dur * SR); t = np.arange(n) / SR
    x = osc(kind, f, n, t) + 0.3 * osc("sine", 2 * f, n, t)
    return v * x * np.exp(-8 * t)

def bell(f, dur, v):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2*np.pi*f*t) + 0.5*np.sin(2*np.pi*f*2.76*t)*np.exp(-4*t) + 0.25*np.sin(2*np.pi*f*5.4*t)*np.exp(-7*t)
    return v * x * np.exp(-2.5 * t)

def bass(f, dur, v, kind="sine", drive=1.5):
    n = int(dur * SR); t = np.arange(n) / SR
    x = osc(kind, f, n, t) + 0.3 * np.sin(4*np.pi*f*t)
    return v * np.tanh(drive * x) * adsr(n, 0.003, 0.12, 0.7, 0.04)

def kick(v):
    n = int(0.25 * SR); t = np.arange(n) / SR
    fr = 120 * np.exp(-25 * t) + 45
    return v * np.sin(2*np.pi*np.cumsum(fr)/SR) * np.exp(-12 * t)

def hit(dur, v, decay, hp=True):
    n = int(dur * SR); x = rng.standard_normal(n)
    if hp: x = np.diff(np.concatenate([[0], x]))
    return v * x * np.exp(-decay * np.arange(n) / SR)

def snare(v): return hit(0.2, v, 20, hp=False) * 0.7 + hit(0.2, v * 0.6, 28)
def clap(v):
    x = np.zeros(int(0.25 * SR))
    for k, o in enumerate((0, 0.012, 0.024)):
        h = hit(0.2, v * (0.8 if k < 2 else 1), 35); i = int(o * SR); x[i:i + len(h)] += h[:len(x) - i]
    return x

# --- tarzlar
STYLES = {
    "yarisma": dict(bpm=112, prog=[[57,60,64],[53,57,60],[48,52,55],[55,59,62]], roots=[45,41,36,43],
                    chord="epiano", chord_v=0.055, chord_hits=(0, 2.5), bass="eighths", drums="pop", arp="pluck", lead=None),
    "neseli": dict(bpm=124, prog=[[60,64,67],[55,59,62],[57,60,64],[53,57,60]], roots=[36,43,45,41],
                   chord="epiano", chord_v=0.05, chord_hits=(0, 1.5, 2.5, 3.5), bass="bounce", drums="clap", arp=None, lead="bell"),
    "gerilim": dict(bpm=96, prog=[[50,53,57],[46,50,53],[43,46,50],[45,49,52]], roots=[38,34,31,33],
                    chord="pad", chord_v=0.05, chord_hits=(0,), bass="pulse", drums="tick", arp="pluck_dark", lead=None),
    "lofi": dict(bpm=80, prog=[[53,57,60,64],[52,55,59,62],[50,53,57,60],[48,52,55,59]], roots=[41,40,38,36],
                 chord="epiano", chord_v=0.045, chord_hits=(0, 2.75), bass="lofi", drums="lofi", arp=None, lead="epiano_lead", vinyl=True),
    "retro": dict(bpm=140, prog=[[60,64,67],[57,60,64],[53,57,60],[55,59,62]], roots=[36,33,29,31],
                  chord=None, bass="chip", drums="chip", arp="chip", lead="chip"),
    "uzay": dict(bpm=72, prog=[[48,55,62,64],[45,52,59,60],[41,48,55,57],[43,50,57,59]], roots=[36,33,29,31],
                 chord="pad", chord_v=0.06, chord_hits=(0,), bass="long", drums=None, arp="bell", lead=None),
}

# --- günlük çeşitlilik: aynı tarz, her gün farklı parça (ton, tempo, akor dizisi, melodi, enstrüman)
MAJOR = {"I": (0, [0, 4, 7]), "ii": (2, [0, 3, 7]), "iii": (4, [0, 3, 7]), "IV": (5, [0, 4, 7]), "V": (7, [0, 4, 7]),
         "vi": (9, [0, 3, 7])}
MINOR = {"i": (0, [0, 3, 7]), "iv": (5, [0, 3, 7]), "v": (7, [0, 3, 7]), "V": (7, [0, 4, 7]), "III": (3, [0, 4, 7]),
         "VI": (8, [0, 4, 7]), "VII": (10, [0, 4, 7])}
PROGS_MAJ = [["I", "V", "vi", "IV"], ["vi", "IV", "I", "V"], ["I", "vi", "IV", "V"], ["IV", "I", "V", "vi"],
             ["I", "IV", "vi", "V"], ["I", "iii", "IV", "V"], ["ii", "V", "I", "vi"], ["I", "V", "IV", "IV"]]
PROGS_MIN = [["i", "VI", "III", "VII"], ["i", "iv", "VII", "III"], ["i", "VI", "iv", "V"], ["i", "VII", "VI", "V"],
             ["i", "iv", "v", "i"], ["VI", "VII", "i", "i"]]
MODE = {"yarisma": "maj", "neseli": "maj", "retro": "maj", "lofi": "maj", "gerilim": "min", "uzay": "min"}
EXTRA = {"lofi": [11], "uzay": [14]}  # lofi: maj7 renkleri, uzay: 9'lu açık akorlar

def variant(style, seed):
    """Tarzın karakterini koruyarak tohuma göre yeni bir parça tarifi üretir."""
    P = dict(STYLES[style])
    if seed is None:
        return P
    r = np.random.default_rng(seed)
    P["bpm"] = int(round(P["bpm"] * r.uniform(0.92, 1.08)))
    key = int(r.integers(-4, 5))
    bank, table = (PROGS_MAJ, MAJOR) if MODE[style] == "maj" else (PROGS_MIN, MINOR)
    prog_names = bank[int(r.integers(len(bank)))]
    base = 48 + key  # akorlar C3 civarı
    prog, roots = [], []
    for name in prog_names:
        deg, tri = table[name]
        notes = [base + deg + i for i in tri] + [base + deg + e for e in EXTRA.get(style, [])]
        notes = [n - 12 if n > 66 else n for n in notes]
        prog.append(sorted(notes)); roots.append(base + deg - 12 if base + deg - 12 >= 33 else base + deg)
    P["prog"], P["roots"] = prog, roots
    if P.get("chord") == "epiano":
        P["chord_hits"] = [(0, 2.5), (0, 1.5, 2.5, 3.5), (0, 2), (0, 0.75, 2, 2.75), (0, 3)][int(r.integers(5))]
    leads = {"yarisma": [None, "bell", "pluck_lead"], "neseli": ["bell", "epiano_lead", "pluck_lead"],
             "lofi": ["epiano_lead", "bell", None], "retro": ["chip"], "gerilim": [None, "pluck_lead"], "uzay": [None, "bell"]}
    P["lead"] = leads[style][int(r.integers(len(leads[style])))]
    P["arp_pat"] = int(r.integers(4))
    P["mel_seed"] = int(r.integers(1_000_000))
    return P

def render(style, total, seed=None):
    P = variant(style, seed); beat = 60 / P["bpm"]; bar = 4 * beat
    out = np.zeros(int((total + 3) * SR))
    def add(x, at):
        i = int(at * SR)
        if 0 <= i < len(out): out[i:i + len(x)] += x[:len(out) - i]
    bars = int(np.ceil(total / bar))
    melody_cache = {}
    for b in range(bars):
        t0 = b * bar; ch = P["prog"][b % 4]; root = P["roots"][b % 4]
        sec = (b // 8) % 2; intro = b < 2
        # akor
        if P.get("chord") == "epiano":
            for at in P["chord_hits"]:
                for m in ch: add(epiano(hz(m + 12), 1.4 * beat, P["chord_v"]), t0 + at * beat)
        elif P.get("chord") == "pad":
            for m in ch: add(pad(hz(m + 12), bar * 1.05, P["chord_v"]), t0)
        # bas
        bs = P["bass"]
        if bs == "eighths":
            for k in range(8): add(bass(hz(root if k % 4 != 3 else root + 12), beat / 2 * 0.9, 0.13), t0 + k * beat / 2)
        elif bs == "bounce":
            for k, (o, d) in enumerate([(0, 0.75), (0.75, 0.25), (1.5, 0.5), (2, 0.75), (3, 0.5), (3.5, 0.5)]):
                add(bass(hz(root + (12 if k in (1, 4) else 0)), d * beat * 0.9, 0.13), t0 + o * beat)
        elif bs == "pulse":
            for k in range(16): add(bass(hz(root), beat / 4 * 0.8, 0.10 if k % 4 else 0.14, "saw", 2.0), t0 + k * beat / 4)
        elif bs == "lofi":
            add(bass(hz(root), beat * 1.8, 0.14, "tri", 1.2), t0); add(bass(hz(root + 7), beat * 1.2, 0.11, "tri", 1.2), t0 + 2.5 * beat)
        elif bs == "chip":
            for k in range(8): add(bass(hz(root + (12 if k % 2 else 0)), beat / 2 * 0.7, 0.10, "tri", 1.0), t0 + k * beat / 2)
        elif bs == "long":
            add(bass(hz(root), bar, 0.10, "sine", 1.0) * adsr(int(bar * SR), 0.3, 0.2, 0.9, 0.5)[:int(bar*SR)], t0)
        # davul
        dr = P["drums"]
        sw = lambda k: (k * beat / 2) + (0.06 * beat if (dr == "lofi" and k % 2) else 0)
        if dr in ("pop", "clap"):
            for k in range(4):
                if not intro and (k in (0, 2) or (dr == "clap")): add(kick(0.45 if k in (0, 2) else 0.3), t0 + k * beat)
                if not intro and k in (1, 3): add(clap(0.12) if dr == "clap" else snare(0.12), t0 + k * beat)
            for k in range(8): add(hit(0.05, 0.035 if k % 2 else 0.05, 90), t0 + k * beat / 2)
        elif dr == "tick":
            for k in range(8): add(hit(0.03, 0.05 if k % 2 == 0 else 0.03, 140), t0 + k * beat / 2)
            if not intro: add(kick(0.4), t0); add(kick(0.3), t0 + 2.5 * beat)
        elif dr == "lofi":
            for k in range(8):
                if not intro and k in (0, 5): add(kick(0.42), t0 + sw(k))
                if not intro and k in (2, 6): add(snare(0.09), t0 + sw(k))
                add(hit(0.04, 0.025, 110), t0 + sw(k))
        elif dr == "chip":
            for k in range(8):
                if k in (0, 4): add(kick(0.35), t0 + k * beat / 2)
                if k in (2, 6): add(hit(0.08, 0.08, 45), t0 + k * beat / 2)
                add(hit(0.02, 0.03, 200), t0 + k * beat / 2)
        # arpej
        ar = P.get("arp")
        if ar and (sec == 1 or b % 4 == 3 or ar in ("bell", "chip", "pluck_dark")):
            pats = [[0, 1, 2, 4, 2, 1, 3, 2], [0, 2, 1, 2, 3, 2, 1, 2], [0, 1, 2, 3, 4, 3, 2, 1], [2, 1, 0, 1, 2, 4, 3, 1]]
            pool = [ch[0], ch[1], ch[2], ch[0] + 12, ch[1] + 12]
            seq = [pool[i] for i in pats[P.get("arp_pat", 0)]]
            for k, m in enumerate(seq):
                tt = t0 + k * beat / 2
                if ar == "pluck": add(pluck(hz(m + 12), beat / 2, 0.03), tt)
                elif ar == "pluck_dark": add(pluck(hz(m), beat / 2, 0.035, "saw"), tt)
                elif ar == "bell" and k % 2 == 0: add(bell(hz(m + 12), beat * 1.5, 0.025), tt)
                elif ar == "chip": add(chip(hz(m + 12), beat / 2 * 0.8, 0.018), tt)
        # melodi (ölçü başına akordan türeyen, 4 ölçüde tekrar eden motif)
        ld = P.get("lead")
        if ld and sec == 1 or (ld and b % 8 >= 4 and not intro):
            key = (b % 4, sec)
            if key not in melody_cache:
                r = np.random.default_rng((P.get("mel_seed", 3) + key[0] * 31 + key[1] * 7) % (2 ** 32))
                tones = sorted(ch + [m + 12 for m in ch])
                rhythms = [[(0, 1), (1, 0.5), (1.5, 0.5), (2, 1), (3, 1)], [(0, 1.5), (1.5, 0.5), (2, 2)],
                           [(0, 0.5), (0.5, 0.5), (1, 1), (2.5, 0.5), (3, 1)], [(0, 1), (1, 1), (2, 0.5), (2.5, 1.5)]]
                rhythm = rhythms[int(r.integers(len(rhythms)))]
                melody_cache[key] = [(o, d, int(r.choice(tones))) for o, d in rhythm]
            for o, d, m in melody_cache[key]:
                f = hz(m + 12); tt = t0 + o * beat
                if ld == "bell": add(bell(f, d * beat * 1.4, 0.03), tt)
                elif ld == "chip": add(chip(f, d * beat * 0.9, 0.022), tt)
                elif ld == "epiano_lead": add(epiano(f, d * beat * 1.2, 0.035), tt)
                elif ld == "pluck_lead": add(pluck(f, d * beat * 1.2, 0.04, "tri"), tt)
    out = out[:int(total * SR)]
    if P.get("vinyl"):
        crackle = (rng.random(len(out)) > 0.9993) * rng.standard_normal(len(out)) * 0.15
        out += crackle + rng.standard_normal(len(out)) * 0.004
    fi, fo = int(1.0 * SR), int(min(3.0, total / 4) * SR)
    out[:fi] *= np.linspace(0, 1, fi); out[-fo:] *= np.linspace(1, 0, fo)
    out /= np.max(np.abs(out)) + 1e-9
    return out * 0.8

if __name__ == "__main__":
    style, path, dur = sys.argv[1], sys.argv[2], float(sys.argv[3])
    x = render(style, dur)
    st = np.stack([x, np.roll(x, int(0.012 * SR))], axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    print("ok", style)
