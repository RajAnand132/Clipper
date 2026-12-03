"""Real instrument sounds for the music made here (Step 6 part A4, 2 December).

The made-here music used plain synth tones. With the VCSL download (Versilian Community Sample Library, CC0: free,
no credit needed) it plays real recorded instruments instead: a piano, a glockenspiel, a marimba, a harp, a kalimba,
a vibraphone and a xylophone. Only what is needed is taken: one loudness of every recorded note (about 140 MB
downloaded once), cut to a few seconds, made mono and kept small (data/assets/instruments, about 12 MB).

    have() / missing()           whether the download is there
    note(inst, midi, seconds)    one note of a real instrument (the nearest recorded note, tuned to the one asked for)
    tune_for(base, theme)        which instrument a show's tune is played on when the show has not chosen one

Without the download every caller keeps its old synth sound (note() returns None).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import numpy as np

from studio import config

SR = 32000
DIR = config.DATA_DIR / "assets" / "instruments"
BASE = "https://raw.githubusercontent.com/sgossner/VCSL/master/"

# per instrument: its folder in VCSL, which files to take (one loudness), how long a note is kept, and its name
INSTRUMENTS = {
    "piano":   dict(path="Chordophones/Zithers/Upright Piano, Yamaha/Sustains/", take=r"_vl2_", keep=5.0, label="Piano"),
    "glock":   dict(path="Idiophones/Struck Idiophones/Glockenspiel/", take=r"glock_medium_", keep=3.5, label="Glockenspiel (music box)"),
    "marimba": dict(path="Idiophones/Struck Idiophones/Marimba/", take=r"_med_", keep=2.5, label="Marimba"),
    "harp":    dict(path="Chordophones/Composite Chordophones/Folk Harp/", take=r"_Normal_.*_v2_", keep=4.0, label="Harp"),
    "kalimba": dict(path="Idiophones/Plucked Idiophones/Kalimba, Tanzania/", take=r"pluck_Main", keep=3.0, label="Kalimba"),
    "vibes":   dict(path="Idiophones/Struck Idiophones/Vibraphone/Soft Mallets/", take=r"", keep=4.0, label="Vibraphone"),
    "xylo":    dict(path="Idiophones/Struck Idiophones/Xylophone/Soft Mallets/", take=r"", keep=2.0, label="Xylophone"),
}
# the choices for a show's tune (Show settings / the Music page): "" = chosen for the show, "synth" = the old sound
TUNE_CHOICES = [("", "Chosen for the show"), *[(k, v["label"]) for k, v in INSTRUMENTS.items()], ("synth", "Synth (the old sound)")]

# a show's tune when it has not chosen: by its base music first, then by its theme
BY_MOOD = {"lullaby": "glock", "wonder": "glock", "jazz_noir": "vibes", "world": "kalimba", "devotional": "harp",
           "playful": "marimba", "quirky": "xylo", "emotional": "piano", "calm": "piano", "epic": "harp",
           "horror": "piano", "tension": "piano", "upbeat": "marimba"}
BY_THEME = {"kids": "marimba", "comedy": "xylo", "bedtime": "glock", "horror": "piano", "thriller": "piano",
            "noir": "vibes", "epic": "harp", "doc": "piano", "drama": "piano", "motivation": "piano"}
SYNTH_MOODS = {"synth", "electronic", "chiptune"}   # these keep their electronic sound


def _note_midi(name: str) -> int | None:
    m = re.search(r"(?<![A-Za-z])([A-G])(#?)(-?\d)(?=[_.])", name)
    if not m:
        return None
    pc = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m.group(1)] + (1 if m.group(2) else 0)
    return (int(m.group(3)) + 1) * 12 + pc


def _meta() -> dict:
    f = DIR / "instruments.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        return {}


def missing() -> list[str]:
    m = _meta()
    return [k for k in INSTRUMENTS if not all((DIR / k / f).is_file() for f in (m.get(k) or {}).values()) or not m.get(k)]


def have(inst: str | None = None) -> bool:
    return not missing() if inst is None else inst in _meta() and inst not in missing()


def tune_for(base: str, theme: str = "") -> str:
    """The instrument a show's tune is played on when the show has not chosen one ("" = the old synth)."""
    if base in SYNTH_MOODS:
        return ""
    return BY_MOOD.get(base) or BY_THEME.get(theme) or "piano"


# ---------------------------------------------------------------- playing a note
def _resample(x: np.ndarray, ratio: float) -> np.ndarray:
    """x played `ratio` times faster (higher by 12*log2(ratio) semitones): read at fractional steps."""
    if abs(ratio - 1) < 1e-4:
        return x
    idx = np.arange(0, len(x) - 1, ratio)
    return np.interp(idx, np.arange(len(x)), x)


@lru_cache(maxsize=256)
def _sample(inst: str, midi: int) -> np.ndarray | None:
    import soundfile as sf
    f = (_meta().get(inst) or {}).get(str(midi))
    if not f:
        return None
    try:
        x, _sr = sf.read(str(DIR / inst / f), dtype="float32")
    except Exception:  # noqa: BLE001
        return None
    return x


def note(inst: str, midi: float, seconds: float, gain: float = 1.0) -> np.ndarray | None:
    """One note of a real instrument, `seconds` long (it rings out naturally, then fades), or None without it."""
    notes = sorted(int(k) for k in (_meta().get(inst) or {}))
    if not notes:
        return None
    near = min(notes, key=lambda k: (abs(k - midi), k < midi))   # the closest recorded note (pitching down sounds better)
    x = _sample(inst, near)
    if x is None or not len(x):
        return None
    y = _resample(x, 2 ** ((midi - near) / 12))
    n = max(1, int(seconds * SR))
    out = np.zeros(n, dtype=np.float32)
    k = min(n, len(y))
    out[:k] = y[:k]
    fade = min(k, int(0.06 * SR))
    if fade and k == n:
        out[n - fade:] *= np.linspace(1, 0, fade)
    return out * gain


# ---------------------------------------------------------------- getting them
def _pitch(x: np.ndarray) -> float:
    """The note a recording sounds (Hz), from a stretch just after its attack: the strongest of its low harmonics."""
    a = int(np.argmax(np.abs(x[: SR])))
    seg = x[a + int(0.03 * SR): a + int(0.03 * SR) + 16384]
    if len(seg) < 4096:
        seg = x[: 16384]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 65536))
    f = np.fft.rfftfreq(65536, 1 / SR)
    hps = spec.copy()
    for h in (2, 3):   # harmonic product: the fundamental lines up with its harmonics
        d = spec[::h]
        hps[: len(d)] *= d
    lo, hi = np.searchsorted(f, 40), np.searchsorted(f, 4200)
    return float(f[lo + int(np.argmax(hps[lo:hi]))])


def _prepare(src: Path, keep: float, named: int) -> tuple[np.ndarray, int]:
    """A downloaded note made ready: mono, 32 kHz, its silence before the attack cut, kept `keep` seconds with a
    fade, at a steady loudness; and how many semitones (whole octaves) the sound is from its name."""
    import soundfile as sf
    x, sr = sf.read(str(src), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != SR:
        n = int(round(len(x) * SR / sr))
        spec = np.fft.rfft(x)
        x = np.fft.irfft(spec[: n // 2 + 1], n) * (n / len(x))
    start = int(np.argmax(np.abs(x) > 0.02 * np.max(np.abs(x)))) if np.max(np.abs(x)) > 0 else 0
    x = x[max(0, start - int(0.004 * SR)): max(0, start - int(0.004 * SR)) + int(keep * SR)]
    fade = min(len(x), int(0.4 * SR))
    x[len(x) - fade:] *= np.linspace(1, 0, fade) ** 2
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    hz = _pitch(x)
    heard = 69 + 12 * np.log2(max(hz, 1.0) / 440.0)
    return x.astype(np.float32), int(round((heard - named) / 12.0)) * 12


def fetch(download) -> None:
    """Download the chosen notes of every instrument from VCSL's GitHub, prepare them, delete the raw downloads."""
    import httpx
    import soundfile as sf
    tree = httpx.get("https://api.github.com/repos/sgossner/VCSL/git/trees/master?recursive=1",
                     headers={"User-Agent": "PeakCut-assets"}, timeout=60, follow_redirects=True).json().get("tree", [])
    meta = _meta()
    raw = DIR / "_download"
    for inst, spec in INSTRUMENTS.items():
        if have(inst):
            continue
        files: dict[int, str] = {}
        for x in tree:
            p = x.get("path", "")
            if x.get("type") != "blob" or not p.startswith(spec["path"]) or "/" in p[len(spec["path"]):]:
                continue
            name = p.rsplit("/", 1)[-1]
            if not name.lower().endswith(".wav") or not re.search(spec["take"], name):
                continue
            m = _note_midi(name)
            if m is not None and m not in files:
                files[m] = p
        print(f"  instrument {spec['label']}: {len(files)} notes", flush=True)
        ready = []
        for named, p in sorted(files.items()):
            tmp = raw / inst / p.rsplit("/", 1)[-1]
            download(BASE + quote(p), tmp)
            x, shift = _prepare(tmp, spec["keep"], named)
            ready.append((named, x, shift))
            tmp.unlink(missing_ok=True)
        # the note names are right within an instrument, but VCSL's instruments number octaves differently (and a
        # bell's or a marimba's overtones fool a pitch reading now and then): the octave most notes agree on is used
        # for all of them
        shifts = [sh for _n, _x, sh in ready]
        common = max(set(shifts), key=shifts.count) if shifts else 0
        got: dict[str, str] = {}
        for named, x, _sh in ready:
            real = named + common
            if str(real) in got:
                continue
            out = DIR / inst / f"{real}.flac"
            out.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out), x, SR, subtype="PCM_16")
            got[str(real)] = out.name
        if got:
            meta[inst] = got
            (DIR / "instruments.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    (DIR / "LICENSE.txt").write_text(
        "Instrument notes from VCSL, the Versilian Community Sample Library (https://github.com/sgossner/VCSL).\n"
        "CC0 1.0: public domain, free to use with no credit needed.\n", encoding="utf-8")
    _sample.cache_clear()
    import shutil
    shutil.rmtree(raw, ignore_errors=True)
