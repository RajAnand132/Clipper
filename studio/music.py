"""Modern background music, made here with numpy: an arranged track per mood, not a short loop.

The old music was one 8-bar loop per mood, repeated under a whole scene, so it felt static. Each mood is now a
track of about 28 bars that moves through sections, the way produced music does:

    A (8 bars)      the groove starts: bass, hats, a light beat, the melody comes in
    B (8 bars)      the full beat, a second line answering the melody
    break (4 bars)  the drums drop out, the pads open, a riser and a drum roll build up
    drop (8 bars)   everything back with an impact, extra percussion and hat rolls

and then loops back to A with a fill, so a long scene keeps changing. Each mood has its own style:
lo-fi (calm), pop / future bass (playful, upbeat), cinematic (wonder, epic), music box (lullaby), trap-style
tension, synthwave (synth), chiptune, pizzicato (quirky), brushed jazz (noir) and dark drones (horror).

What makes it sound modern: a punchy kick with a click, a layered clap with reverb, hats with rolls, a deep 808
bass, wide detuned pads that pump with the kick (sidechain), arpeggios with echo, risers and impacts between
sections, and a reverb over the whole track.

Your own music still comes first: tracks in <data>/music/<mood>/ are used instead (studio/soundtrack.py).
"""
from __future__ import annotations

import numpy as np

SR = 32000

# chords (MIDI notes, one per bar), tempo, and the parts that play
STYLES = {
    "calm":      dict(bpm=84, chords=[[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]],
                      drums="lofi", lead="keys", pad="warm", bass="sub", pump=0.15, swing=0.14, crackle=True),
    "playful":   dict(bpm=108, chords=[[60, 64, 67], [65, 69, 72], [67, 71, 74], [60, 64, 67]],
                      drums="pop", lead="pluck", pad="saw", bass="pluck", pump=0.35, swing=0.0),
    "wonder":    dict(bpm=76, chords=[[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 67]],
                      drums="soft_cinema", lead="bell", pad="saw", bass="sub", pump=0.0, swing=0.0),
    "lullaby":   dict(bpm=64, chords=[[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]],
                      drums=None, lead="musicbox", pad="warm", bass=None, pump=0.0, swing=0.0),
    "epic":      dict(bpm=88, chords=[[50, 57, 62], [46, 53, 58], [48, 55, 60], [45, 52, 57]],
                      drums="cinema", lead="ostinato", pad="saw", bass="sub", pump=0.0, swing=0.0),
    "horror":    dict(bpm=60, chords=[[36, 37, 43], [36, 42, 48], [35, 36, 42], [36, 43, 44]],
                      drums="horror", lead="dissonant", pad="drone", bass=None, pump=0.0, swing=0.0),
    "tension":   dict(bpm=100, chords=[[45, 48, 52], [45, 48, 51], [44, 47, 51], [45, 48, 52]],
                      drums="trap", lead="ostinato", pad="drone", bass="808", pump=0.0, swing=0.0),
    "emotional": dict(bpm=72, chords=[[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]],
                      drums="lofi_soft", lead="keys", pad="warm", bass="sub", pump=0.1, swing=0.08),
    "upbeat":    dict(bpm=120, chords=[[60, 64, 67, 71], [55, 59, 62, 67], [57, 60, 64, 67], [53, 57, 60, 64]],
                      drums="pop", lead="pluck", pad="saw", bass="808", pump=0.5, swing=0.0),
    "synth":     dict(bpm=100, chords=[[45, 52, 57], [41, 48, 53], [43, 50, 55], [40, 47, 52]],
                      drums="synthwave", lead="arp", pad="saw", bass="pluck", pump=0.3, swing=0.0),
    "chiptune":  dict(bpm=132, chords=[[60, 64, 67], [57, 60, 64], [65, 69, 72], [67, 71, 74]],
                      drums="chip", lead="square", pad=None, bass="square", pump=0.0, swing=0.0),
    "quirky":    dict(bpm=104, chords=[[60, 63, 67], [62, 65, 69], [60, 63, 67], [58, 62, 65]],
                      drums="quirky", lead="pizz", pad="warm", bass="pluck", pump=0.1, swing=0.1),
    "jazz_noir": dict(bpm=70, chords=[[50, 53, 57, 60], [55, 59, 62, 65], [48, 52, 55, 59], [45, 49, 52, 55]],
                      drums="brush", lead="keys", pad="warm", bass="walk", pump=0.0, swing=0.2, crackle=True),
}
SECTIONS = [("A", 8), ("B", 8), ("break", 4), ("drop", 8)]


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- building blocks
_TABLES: dict = {}


def _table(kind: str, f: float) -> np.ndarray:
    """One cycle of a wave with only the harmonics that fit below the top of hearing (no harsh aliasing)."""
    top = max(1, min(40, int(14000 / max(f, 20))))
    key = (kind, top)
    if key not in _TABLES:
        ph = np.arange(2048) / 2048
        w = np.zeros(2048)
        for k in range(1, top + 1):
            if kind == "saw":
                w += np.sin(2 * np.pi * k * ph) / k
            elif kind == "square" and k % 2:
                w += np.sin(2 * np.pi * k * ph) / k
            elif kind == "tri" and k % 2:
                w += ((-1) ** ((k - 1) // 2)) * np.sin(2 * np.pi * k * ph) / (k * k)
        if kind == "sine":
            w = np.sin(2 * np.pi * ph)
        _TABLES[key] = w / (np.max(np.abs(w)) + 1e-9)
    return _TABLES[key]


def osc(kind: str, f: float, n: int, phase: float = 0.0) -> np.ndarray:
    tb = _table(kind, f)
    idx = ((phase + f * np.arange(n) / SR) % 1.0) * 2048
    return tb[idx.astype(np.int64) % 2048]


def env(n: int, a: float, d: float, sustain: float = 0.0, release: float = 0.02) -> np.ndarray:
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-np.maximum(0, t - a) / max(d, 1e-4)))
    r = int(release * SR)
    if 0 < r < n:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def band(x: np.ndarray, lo: float = 0.0, hi: float = 16000.0, soft: float = 2.0) -> np.ndarray:
    """Keep the frequencies between lo and hi, with gentle slopes (no ringing)."""
    n = len(x)
    if n < 8:
        return x
    sp = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if hi < SR / 2:
        g /= 1 + (f / hi) ** (2 * soft)
    if lo > 0:
        g *= 1 - 1 / (1 + (f / lo) ** (2 * soft))
    return np.fft.irfft(sp * g, n)


def noise(n: int, rng) -> np.ndarray:
    return rng.uniform(-1, 1, n)


def reverb(x: np.ndarray, sec: float, rng, bright: float = 6000.0) -> np.ndarray:
    """A hall: the sound convolved with a fading, darkening cloud of echoes."""
    n = int(sec * SR)
    ir = noise(n, rng) * np.exp(-np.arange(n) / SR * (6.9 / sec))
    ir = band(ir, 120, bright)
    ir[: int(0.012 * SR)] = 0   # a little pre-delay, so the dry sound stays clear
    m = len(x) + n
    size = 1 << (m - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x) + n]
    # the tail past the end wraps to the start, so the loop has no gap in its reverb
    out = y[: len(x)].copy()
    out[: n] += y[len(x):]
    return out / (np.sqrt(np.sum(ir ** 2)) * 6 + 1e-9)


def echo(x: np.ndarray, delay: float, fb: float = 0.35, taps: int = 3) -> np.ndarray:
    out = x.copy()
    d = int(delay * SR)
    for k in range(1, taps + 1):
        out += np.roll(band(x, 300, 5000), d * k) * fb ** k
    return out


def put(buf: np.ndarray, at: int, x: np.ndarray, g: float = 1.0) -> None:
    at %= len(buf)
    m = min(len(x), len(buf) - at)
    buf[at:at + m] += g * x[:m]
    if m < len(x):   # wraps round to the start: the track is a loop
        buf[: len(x) - m] += g * x[m:]


# ---------------------------------------------------------------- drums
def kick(rng, soft=False):
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 46 + 110 * np.exp(-t * 32)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (7 if soft else 5.5))
    click = band(noise(n, rng), 1500, 9000) * np.exp(-t * 400) * (0.15 if soft else 0.35)
    k = np.tanh((body + click) * (1.2 if soft else 1.8))
    return band(k, 0, 2500) if soft else k


def clap(rng):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for k, d in enumerate((0.0, 0.009, 0.019, 0.03)):
        a = int(d * SR)
        x[a:] += band(noise(n - a, rng), 900, 7000) * np.exp(-t[: n - a] * (90 if k < 3 else 16))
    return x * 0.8


def snare(rng, soft=False):
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    sn = band(noise(n, rng), 1200, 9000) * np.exp(-t * (22 if not soft else 30))
    return (0.6 * tone + sn) * (0.6 if soft else 1.0)


def hat(rng, open_=False, soft=False):
    n = int((0.3 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    return band(noise(n, rng), 7000, 15000) * np.exp(-t * (10 if open_ else 70)) * (0.5 if soft else 1.0)


def rim(rng):
    n = int(0.08 * SR)
    t = np.arange(n) / SR
    return band(noise(n, rng), 1400, 3200) * np.exp(-t * 90) + 0.4 * np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 120)


def shaker(rng):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    return band(noise(n, rng), 4000, 11000) * np.sin(np.pi * t / t[-1]) ** 2 * 0.6


def taiko(rng, low=True):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = (55 if low else 95) + 60 * np.exp(-t * 18)
    return np.tanh(1.5 * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
                          + 0.3 * band(noise(n, rng), 200, 2500) * np.exp(-t * 40)))


def brush(rng):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    return band(noise(n, rng), 2500, 9000) * np.sin(np.pi * t / t[-1]) * 0.5


def impact(rng):
    """The hit at the start of a drop: a deep boom and a crash."""
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(38 + 50 * np.exp(-t * 6)) / SR) * np.exp(-t * 1.6)
    crash = band(noise(n, rng), 3000, 14000) * np.exp(-t * 1.8) * 0.45
    return np.tanh(1.4 * boom) * 0.9 + crash


def riser(rng, sec):
    """Noise and a tone rising together into the next section."""
    n = int(sec * SR)
    t = np.arange(n) / SR
    u = t / sec
    lo = band(noise(n, rng), 300, 1200)
    hi = band(noise(n, rng), 2500, 10000)
    sweep = lo * (1 - u) + hi * u
    tone = np.sin(2 * np.pi * np.cumsum(200 * 2 ** (u * 2.5)) / SR) * 0.25
    return (sweep * 0.7 + tone) * u ** 2


def drum_bar(style: str, sec: str, bar_i: int, rng, step: float, swing: float, kit: dict):
    """[(step 0..15 within the bar, sound, gain)] for one bar of a style and section."""
    hits = []
    last = bar_i == 7 or (sec == "break" and bar_i == 3)
    full = sec in ("B", "drop")
    if style in ("pop", "synthwave", "quirky"):
        kicks = [0, 4, 8, 12] if style == "synthwave" or (style == "pop" and sec == "drop") else [0, 7, 10] if style == "quirky" else [0, 8, 10]
        hits += [(k, "kick", 1.0) for k in kicks]
        hits += [(k, "clap" if style != "synthwave" else "snare", 0.75) for k in (4, 12)] if full or style == "quirky" else []
        hits += [(k, "hat", 0.35 + 0.15 * (k % 4 == 2)) for k in range(0, 16, 2 if not full else 1) if style != "quirky" or k % 2 == 0]
        if style == "quirky":
            hits += [(k, "shaker", 0.5) for k in range(1, 16, 2)]
        if full and style == "pop":
            hits += [(14, "ohat", 0.35)]
        if sec == "drop" and bar_i % 2 == 1:   # hat roll into the next bar
            hits += [(14 + j / 3, "hat", 0.25 + 0.08 * j) for j in range(6)]
    elif style in ("lofi", "lofi_soft"):
        soft = style == "lofi_soft"
        if soft and sec == "A":
            hits += [(k, "hat", 0.22) for k in range(0, 16, 2)]
        else:
            hits += [(0, "softkick", 0.9), (7, "softkick", 0.55), (10, "softkick", 0.8)]
            hits += [(4, "rim" if sec == "A" else "softsnare", 0.6), (12, "rim" if sec == "A" else "softsnare", 0.65)]
            hits += [(k, "hat", 0.25 + 0.1 * (k % 4 == 0)) for k in range(0, 16, 2)]
    elif style == "trap":
        hits += [(0, "kick", 1.0), (7, "kick", 0.8), (11, "kick", 0.85)] if full or sec == "A" else []
        hits += [(8, "clap", 0.8)] if full else []
        hits += [(k, "hat", 0.3 + 0.12 * (k % 4 == 0)) for k in range(16)] if sec != "break" else [(k, "hat", 0.25) for k in range(0, 16, 4)]
        if full and bar_i % 2 == 1:   # the rolling triplet hats trap is known for
            hits += [(12 + j * 4 / 6, "hat", 0.22 + 0.05 * j) for j in range(6)]
    elif style in ("cinema", "soft_cinema"):
        soft = style == "soft_cinema"
        pat = [0, 6, 8, 11, 14] if full else [0, 8]
        hits += [(k, "taiko", (0.6 if soft else 1.0) * (1.0 if k in (0, 8) else 0.6)) for k in pat]
        if not soft and full:
            hits += [(k, "htaiko", 0.5) for k in (3, 10, 13)]
        if soft:
            hits += [(k, "shaker", 0.35) for k in range(2, 16, 4)] if full else []
    elif style == "chip":
        hits += [(k, "chipkick", 0.9) for k in (0, 8)] + [(k, "chipsnare", 0.7) for k in (4, 12)]
        hits += [(k, "hat", 0.25) for k in range(0, 16, 2)]
    elif style == "brush":
        hits += [(k, "brush", 0.45 + 0.2 * (k % 8 == 4)) for k in range(0, 16, 2)] + [(0, "softkick", 0.5), (10, "softkick", 0.35)]
    elif style == "horror":
        if bar_i % 4 == 0:
            hits += [(0, "taiko", 0.8)]
        if sec == "drop" and bar_i % 2 == 1:
            hits += [(8, "impact", 0.35)]
    if last and sec != "break" and style not in ("horror", "brush", None):   # a fill: a quick roll into what comes next
        hits = [h for h in hits if h[0] < 12] + [(12 + j, "snare" if style not in ("cinema", "soft_cinema") else "htaiko", 0.35 + 0.12 * j) for j in range(4)]
    if sec == "break":
        hits = [h for h in hits if h[1] in ("hat", "shaker")] if bar_i < 2 else []
        if bar_i >= 2 and style not in ("horror", "brush"):   # a snare roll that speeds up into the drop
            n = 8 if bar_i == 2 else 16
            hits += [(k * 16 / n, "snare", 0.2 + 0.5 * (k / n) * (bar_i - 1) / 2) for k in range(n)]
    out = []
    for s, name, g in hits:
        sw = swing * step if int(s) % 2 == 1 and s == int(s) else 0.0
        out.append((s * step + sw + rng.uniform(-0.004, 0.004), name, g * rng.uniform(0.9, 1.05)))
    return out


# ---------------------------------------------------------------- instruments
def pluck(f, n, rng, bright=1.0):
    x = osc("saw", f, n) * 0.6 + osc("square", f * 1.003, n) * 0.4
    e = env(n, 0.003, 0.18 * bright)
    return band(x, 80, 2500 + 4000 * bright) * e


def keys(f, n):
    """A soft electric piano: a few harmonics that fade at different speeds."""
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t * 1.6) + 0.4 * np.sin(4 * np.pi * f * t) * np.exp(-t * 3.5)
         + 0.15 * np.sin(6 * np.pi * f * t) * np.exp(-t * 6) + 0.08 * np.sin(2 * np.pi * f * 7.0 * t) * np.exp(-t * 18))
    return x * env(n, 0.004, 9, 0, 0.05)


def bell(f, n):
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 3) + 0.25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 6)
    return x * np.exp(-t * 2.2) * env(n, 0.002, 9, 0, 0.05)


def pizz(f, n, rng):
    x = osc("saw", f, n)
    return band(x, 100, 3000) * env(n, 0.002, 0.07)


def pad(chord, n, kind, rng):
    """Wide chords: several slightly detuned voices per note, softened."""
    x = np.zeros(n)
    for m in chord:
        f = hz(m)
        if kind == "saw":
            for d in (-0.11, -0.04, 0.04, 0.11):
                x += osc("saw", f * 2 ** (d / 12), n, rng.uniform())
        elif kind == "warm":
            for d in (-0.06, 0.06):
                x += osc("tri", f * 2 ** (d / 12), n, rng.uniform()) + 0.3 * osc("saw", f * 2 ** (d / 12), n, rng.uniform())
        elif kind == "drone":
            for d in (-0.15, 0.0, 0.15):
                x += osc("saw", f * 2 ** (d / 12) / 2, n, rng.uniform())
    top = {"saw": 2600, "warm": 1800, "drone": 900}[kind]
    return band(x, 60, top) / max(1, len(chord))


def bass_note(kind, f, n, rng):
    t = np.arange(n) / SR
    if kind == "808":
        ff = f * (1 + 0.5 * np.exp(-t * 40))
        return np.tanh(2.0 * np.sin(2 * np.pi * np.cumsum(ff) / SR)) * env(n, 0.003, 0.9, 0.0, 0.08)
    if kind == "sub":
        return np.sin(2 * np.pi * f * t) * env(n, 0.02, 1.5, 0.6, 0.12)
    if kind == "square":
        return osc("square", f, n) * env(n, 0.002, 0.15, 0.4, 0.02) * 0.5
    x = osc("saw", f, n) * 0.6 + np.sin(2 * np.pi * f * t)
    return band(x, 0, 900) * env(n, 0.004, 0.25, 0.2, 0.04)


# real instruments for the melody when the VCSL download is there (studio/instruments.py; Step 6 part A4): the
# electric piano is a real piano, the bells a glockenspiel (a vibraphone in jazz), the pizzicato a marimba
REAL_LEAD = {"keys": "piano", "bell": "glock", "musicbox": "glock", "pizz": "marimba"}


def real_lead(lead: str, mood: str, f: float, n: int) -> np.ndarray | None:
    from studio import instruments
    inst = "vibes" if mood == "jazz_noir" and lead == "keys" else REAL_LEAD.get(lead)
    if not inst or not instruments.have(inst):
        return None
    midi = 69 + 12 * np.log2(max(f, 1.0) / 440.0)
    return instruments.note(inst, midi, n / SR)


def uses_real() -> bool:
    """Whether made-here music now plays real instruments (its cached tracks are then made again, once)."""
    from studio import instruments
    return all(instruments.have(i) for i in set(REAL_LEAD.values()) | {"vibes"})


# ---------------------------------------------------------------- the whole track
# each version of a mood is its own track: another key, a little faster or slower, the chords in another order
VERSION_KEY = [0, 3, -2, 5, -4, 2, -5, 7]
VERSION_TEMPO = [1.0, 1.06, 0.95, 1.1, 0.92, 1.03, 0.97, 1.08]


def compose(mood: str, seed: int = 0) -> np.ndarray:
    st = STYLES.get(mood, STYLES["calm"])
    v = seed % len(VERSION_KEY)
    if v:
        ch = st["chords"]
        order = ch[v % len(ch):] + ch[:v % len(ch)]
        if v % 2:
            order = [order[0]] + order[1:][::-1]   # keep the home chord first, then go round the other way
        st = dict(st, bpm=st["bpm"] * VERSION_TEMPO[v], chords=[[n + VERSION_KEY[v] for n in c] for c in order])
    rng = np.random.default_rng(seed * 101 + sum(map(ord, mood)))
    beat = 60.0 / st["bpm"]
    bar = beat * 4
    step = bar / 16
    bars = sum(n for _, n in SECTIONS)
    N = int(round(bar * bars * SR))
    drums = np.zeros(N)
    music = np.zeros(N)   # pads, keys, leads: pumped by the kick
    bass = np.zeros(N)
    fx = np.zeros(N)
    kit = {"kick": kick(rng) * 0.6, "softkick": kick(rng, soft=True) * 0.6, "clap": clap(rng), "snare": snare(rng),
           "softsnare": snare(rng, soft=True), "hat": hat(rng), "ohat": hat(rng, open_=True), "rim": rim(rng),
           "shaker": shaker(rng), "taiko": taiko(rng) * 0.65, "htaiko": taiko(rng, low=False), "brush": brush(rng),
           "impact": impact(rng)}
    kit["chipkick"] = np.sign(kit["kick"]) * np.abs(kit["kick"]) ** 0.5 * 0.6
    kit["chipsnare"] = np.sign(kit["snare"]) * 0.4 * (np.abs(kit["snare"]) > 0.1)
    chords = st["chords"]
    # the melody: a two-bar idea from the chord tones, varied as the track goes on
    idea = [int(rng.integers(0, 4)) for _ in range(8)]
    rhythm = [0, 3, 6, 8, 10, 12, 14] if st["lead"] in ("pluck", "arp", "square") else [0, 4, 6, 8, 12]
    kicks_at: list[int] = []
    b = 0
    for sec, length in SECTIONS:
        for bi in range(length):
            s0 = int(b * bar * SR)
            chord = chords[(b if sec != "break" else b // 2) % len(chords)]
            root = chord[0]
            # drums
            if st["drums"]:
                for at, name, g in drum_bar(st["drums"], sec, bi, rng, step, st["swing"], kit):
                    put(drums, s0 + int(at * SR), kit[name], g)
                    if name in ("kick", "softkick", "taiko", "chipkick"):
                        kicks_at.append(s0 + int(at * SR))
            # pads: quiet at first in A, open in the break, full in the drop
            if st["pad"]:
                n = int(bar * SR) + int(0.3 * SR)
                p = pad(chord, n, st["pad"], rng) * env(n, 0.25 if sec != "drop" else 0.05, 9, 1.0, 0.3)
                g = {"A": 0.45, "B": 0.6, "break": 0.85, "drop": 0.75}[sec]
                if sec == "A" and b < 2:
                    p = band(p, 0, 500 + 700 * bi)   # the first bars open up slowly
                put(music, s0, p, g * 0.55)
            # bass
            if st["bass"] and sec != "break":
                if st["bass"] == "walk":
                    for k, m in enumerate([root - 12, root - 12 + 4, root - 12 + 7, root - 12 + 9]):
                        put(bass, s0 + int(k * beat * SR), bass_note("sub", hz(m), int(beat * SR * 0.95), rng), 0.5)
                elif st["bass"] in ("pluck", "square"):
                    for k in range(8):
                        m = root - 12 + (12 if k % 4 == 3 else 0)
                        put(bass, s0 + int(k * 2 * step * SR), bass_note(st["bass"], hz(m), int(step * 2 * SR * 0.9), rng), 0.45)
                else:
                    pat = [0, 7, 10] if st["bass"] == "808" else [0, 8]
                    for k, at in enumerate(pat):
                        dur = ((pat[k + 1] if k + 1 < len(pat) else 16) - at) * step
                        put(bass, s0 + int(at * step * SR), bass_note(st["bass"], hz(root - 12), int(dur * SR), rng), 0.6)
            # lead: comes in with A's second half, plays fully in B and the drop, high and sparse in the break
            lead = st["lead"]
            plays = sec in ("B", "drop") or (sec == "A" and bi >= 4) or sec == "break"
            if lead and plays:
                tones = sorted({m + 12 for m in chord} | {m + 24 for m in chord[:2]})
                var = (b // 8) % 3
                for j, at in enumerate(rhythm if sec != "break" else [0, 8]):
                    pick = (idea[(j + bi * 2) % len(idea)] + var * (j % 2)) % len(tones)
                    m = tones[pick] + (12 if sec == "break" else 0)
                    f = hz(m)
                    nlen = int(step * (16 - at if j == len(rhythm) - 1 else (rhythm[j + 1] - at if j + 1 < len(rhythm) else 4)) * SR) + int(0.6 * SR)
                    real = real_lead(lead, mood, f, nlen + int(1.2 * SR))
                    if real is not None:
                        x, g = real, {"keys": 0.34, "pizz": 0.4}.get(lead, 0.26)
                    elif lead == "pluck":
                        x, g = pluck(f, nlen, rng), 0.32
                    elif lead == "arp":
                        x, g = pluck(f, int(step * 2 * SR), rng, 0.6), 0.28
                    elif lead == "keys":
                        x, g = keys(f, nlen + int(1.2 * SR)), 0.35
                    elif lead in ("bell", "musicbox"):
                        x, g = bell(f * (2 if lead == "musicbox" else 1), nlen + int(1.5 * SR)), 0.22
                    elif lead == "pizz":
                        x, g = pizz(f, int(0.3 * SR), rng), 0.4
                    elif lead == "square":
                        x, g = osc("square", f, int(step * 1.8 * SR)) * env(int(step * 1.8 * SR), 0.002, 0.2, 0.5, 0.02), 0.18
                    elif lead == "ostinato":   # driving low strings in eighths: tension and epic
                        for k in range(8):
                            mm = root + (7 if k % 4 == 2 else 0) + (12 if k % 8 == 7 else 0)
                            put(music, s0 + int(k * 2 * step * SR), band(osc("saw", hz(mm), int(step * 1.8 * SR)), 60, 1800) * env(int(step * 1.8 * SR), 0.005, 0.12, 0.3, 0.03), 0.22 if sec != "A" else 0.14)
                        break
                    elif lead == "dissonant":   # a slow, uneasy high note now and then
                        if bi % 2 == 0 and j == 0:
                            x, g = band(osc("tri", hz(root + 25 + int(rng.integers(0, 3))), int(bar * SR)), 0, 3000) * env(int(bar * SR), 1.2, 9, 1.0, 0.8), 0.12
                        else:
                            continue
                    else:
                        continue
                    put(music, s0 + int(at * step * SR), x, g)
                if lead in ("arp", "square") and sec in ("B", "drop"):   # a fast arpeggio under the melody
                    for k in range(16):
                        m = chord[k % len(chord)] + 12 * (1 + (k // len(chord)) % 2)
                        x = pluck(hz(m), int(step * SR * 1.5), rng, 0.4) if lead == "arp" else osc("square", hz(m), int(step * SR * 0.8)) * env(int(step * SR * 0.8), 0.001, 0.08)
                        put(music, s0 + int(k * step * SR), x, 0.12)
            # risers into the drop, an impact on it
            if sec == "break" and bi == 2:
                put(fx, s0, riser(rng, bar * 2), 0.35 if st["drums"] else 0.2)
            if sec == "drop" and bi == 0 and st["drums"]:
                put(fx, s0, kit["impact"], 0.5)
            b += 1
    # the kick makes room for itself: pads and keys dip on every kick (the "pumping" of modern pop)
    if st["pump"] and kicks_at:
        g = np.ones(N)
        shape = 1 - st["pump"] * np.exp(-np.arange(int(beat * SR)) / SR / (beat * 0.22))
        for k in kicks_at:
            seg = shape[: N - (k % N)]
            g[k % N: k % N + len(seg)] = np.minimum(g[k % N: k % N + len(seg)], seg)
        music *= g
        bass *= 0.5 + 0.5 * g
    if st["lead"] in ("pluck", "arp", "bell", "musicbox", "keys"):
        music = echo(music, beat * 0.75, 0.28)   # a dotted-eighth echo on the melody
    wet = reverb(music * 0.6 + drums * 0.18 + fx * 0.5, 2.6 if mood not in ("horror", "wonder", "lullaby") else 4.0, rng)
    mix = drums * 0.75 + music * 1.5 + bass * 0.45 + fx + wet * 0.55   # balanced so the melody and pads carry, not the low end
    if st.get("crackle"):   # lo-fi: a little vinyl dust
        cr = np.zeros(N)
        for at in rng.integers(0, N, size=int(N / SR * 6)):
            put(cr, int(at), np.array([rng.uniform(-1, 1), rng.uniform(-0.5, 0.5)]), 0.08)
        mix += cr + band(noise(N, rng), 800, 6000) * 0.004
    mix = band(mix, 30, 16000)
    mix = np.tanh(mix / (np.percentile(np.abs(mix), 99.5) + 1e-9) * 0.9)   # glue it together like a mastering limiter
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.7).astype(np.float32)
