"""Kokoro: an extra set of offline voices (Hindi and English), only used when you pick one by hand.

Automatic casting never chooses these voices; they show at the end of the voice list when the model folder is
there (data/models/kokoro-int8-multi-lang-v1_0, about 180 MB, Apache-2.0). They need no internet.

Kokoro reads sounds, not letters. The engine we run it with (sherpa-onnx) only knows how English and Chinese words
sound, so Hindi words are turned into sounds here, by the rules of Devanagari: every letter has one sound, and the
short "a" after a consonant is dropped where Hindi speakers drop it ("कमल" is kamal, not kamala).
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import threading
import unicodedata
from pathlib import Path

from studio import config
from studio.concat import NO_WINDOW

log = logging.getLogger("peakcut.kokoro")

MODEL_DIR = Path(config.env("PEAKCUT_KOKORO_MODEL") or config.MODELS_DIR / "kokoro-int8-multi-lang-v1_0")
PREFIX = "kokoro:"

# voice name -> (speaker number in the model, language, gender, what it sounds like)
VOICES = {
    "hf_alpha": (31, "hi", "female", "Alpha (Hindi Female, offline)"),
    "hf_beta": (32, "hi", "female", "Beta (Soft Hindi Female, offline)"),
    "hm_omega": (33, "hi", "male", "Omega (Hindi Male, offline)"),
    "hm_psi": (34, "hi", "male", "Psi (Young Hindi Male, offline)"),
    "af_heart": (3, "en", "female", "Heart (Warm US Female, offline)"),
    "am_michael": (16, "en", "male", "Michael (US Male, offline)"),
    "bf_emma": (21, "en", "female", "Emma (British Female, offline)"),
    "bm_george": (26, "en", "male", "George (British Male, offline)"),
}


def available() -> bool:
    return (MODEL_DIR / "model.int8.onnx").is_file() and (MODEL_DIR / "voices.bin").is_file()


def catalog() -> list[dict]:
    """These voices as entries for the voice list (marked "extra": automatic casting leaves them out)."""
    if not available():
        return []
    return [{"id": PREFIX + k, "name": v[3], "lang": v[1], "gender": v[2], "extra": True} for k, v in VOICES.items()]


def is_kokoro(voice_id: str) -> bool:
    return str(voice_id or "").startswith(PREFIX)


# ---------------------------------------------------------------- Hindi letters -> sounds
CONS = {
    "क": "k", "ख": "kʰ", "ग": "ɡ", "घ": "ɡʰ", "ङ": "ŋ",
    "च": "ʧ", "छ": "ʧʰ", "ज": "ʤ", "झ": "ʤʰ", "ञ": "ɲ",
    "ट": "ʈ", "ठ": "ʈʰ", "ड": "ɖ", "ढ": "ɖʰ", "ण": "ɳ",
    "त": "t", "थ": "tʰ", "द": "d", "ध": "dʰ", "न": "n",
    "प": "p", "फ": "pʰ", "ब": "b", "भ": "bʰ", "म": "m",
    "य": "j", "र": "ɾ", "ल": "l", "व": "ʋ", "श": "ʃ", "ष": "ʃ", "स": "s", "ह": "h", "ळ": "l",
}
NUKTA = {"क": "q", "ख": "x", "ग": "ɣ", "ज": "z", "फ": "f", "ड": "ɽ", "ढ": "ɽʰ", "य": "j"}
VOWEL = {"अ": "ə", "आ": "aː", "इ": "ɪ", "ई": "iː", "उ": "ʊ", "ऊ": "uː", "ऋ": "ɾɪ", "ए": "eː", "ऐ": "ɛː",
         "ओ": "oː", "औ": "ɔː", "ऑ": "ɔ", "ऍ": "ɛ"}
MATRA = {"ा": "aː", "ि": "ɪ", "ी": "iː", "ु": "ʊ", "ू": "uː", "ृ": "ɾɪ", "े": "eː", "ै": "ɛː", "ो": "oː",
         "ौ": "ɔː", "ॉ": "ɔ", "ॅ": "ɛ"}
VIRAMA, ANUSVARA, CANDRA, VISARGA, NUKTA_SIGN = "्", "ं", "ँ", "ः", "़"
# the nasal an anusvara turns into before a consonant of each group (संग: saŋg, चंपा: ʧampaː)
NASAL_BEFORE = [("kɡŋqxɣ", "ŋ"), ("ʧʤɲ", "ɲ"), ("ʈɖɳɽ", "ɳ"), ("tdn", "n"), ("pbm", "m")]
INHERENT = "ə"
DEVANAGARI = re.compile(r"[ऀ-ॿ]+")


def _units(word: str) -> list[dict]:
    """A word as syllable pieces: {c: consonant sound or "", v: vowel sound ("" after a virama), nasal}."""
    w = unicodedata.normalize("NFD", word.replace("ज्ञ", "ग्य"))   # ज्ञ is said "gya" in Hindi
    out: list[dict] = []
    i = 0
    while i < len(w):
        ch = w[i]
        if ch in CONS:
            c = CONS[ch]
            if i + 1 < len(w) and w[i + 1] == NUKTA_SIGN:
                c = NUKTA.get(ch, c)
                i += 1
            out.append({"c": c, "v": INHERENT, "nasal": False, "own": False})
        elif ch in VOWEL:
            out.append({"c": "", "v": VOWEL[ch], "nasal": False, "own": True})
        elif ch in MATRA and out:
            out[-1]["v"], out[-1]["own"] = MATRA[ch], True
        elif ch == VIRAMA and out:
            out[-1]["v"], out[-1]["own"] = "", True
        elif ch in (ANUSVARA, CANDRA) and out:
            out[-1]["nasal"] = ch
        elif ch == VISARGA and out:
            out.append({"c": "h", "v": "", "nasal": False, "own": True})
        i += 1
    return out


def _drop_schwas(u: list[dict]) -> None:
    """Hindi drops the short "a" at the end of a word, and in the middle where a vowel is before it and a
    consonant with a vowel after it (समझना: samajhnaa). Done from the end, never two in a row."""
    if len(u) > 1 and u[-1]["c"] and u[-1]["v"] == INHERENT and not u[-1]["own"] and not u[-1]["nasal"]:
        u[-1]["v"] = ""
    i = len(u) - 2
    while i >= 1:
        cur, nxt, prv = u[i], u[i + 1], u[i - 1]
        if (cur["c"] and cur["v"] == INHERENT and not cur["own"] and not cur["nasal"]
                and nxt["c"] and nxt["v"] and prv["v"]):
            cur["v"] = ""
            i -= 2
            continue
        i -= 1


def hindi_sounds(word: str) -> str:
    """One Hindi word as Kokoro's sound symbols, e.g. "कमल" -> "kˈəməl"."""
    u = _units(word)
    if not u:
        return ""
    _drop_schwas(u)
    parts = []
    stressed = False
    for k, x in enumerate(u):
        s = x["c"]
        if x["v"]:
            s += ("" if stressed else "ˈ") + x["v"]
            stressed = True
            if x["nasal"]:
                nxt = next((y["c"] for y in u[k + 1:k + 2] if y["c"]), "")
                nasal = next((n for group, n in NASAL_BEFORE if nxt and nxt[0] in group), "")
                s += nasal if (x["nasal"] == ANUSVARA and nasal) else "̃"
        parts.append(s)
    return "".join(parts)


def _tokens(sounds: str) -> str:
    """Sound symbols as the space-separated tokens a lexicon line holds."""
    return " ".join(ch for ch in sounds if ch.strip())


# ---------------------------------------------------------------- the engine
_lock = threading.Lock()
_state: dict = {"engine": None, "words": set()}


def _lexicon_file() -> Path:
    return config.TMP_DIR / "kokoro_hindi_lexicon.txt"


def _engine_for(text: str):
    """The engine, made again (a second or two) only when the text has Hindi words it has not seen yet."""
    import sherpa_onnx
    words = set(DEVANAGARI.findall(text))
    if _state["engine"] is not None and words <= _state["words"]:
        return _state["engine"]
    known = _state["words"] | words
    lines = []
    for w in sorted(known):
        t = _tokens(hindi_sounds(w))
        if t:
            lines.append(f"{w} {t}")
    lex = _lexicon_file()
    lex.parent.mkdir(parents=True, exist_ok=True)
    lex.write_text("\n".join(lines) + "\n", encoding="utf-8")
    m = MODEL_DIR
    cfg = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(m / "model.int8.onnx"), voices=str(m / "voices.bin"), tokens=str(m / "tokens.txt"),
                data_dir=str(m / "espeak-ng-data"), dict_dir=str(m / "dict"),
                lexicon=f"{m / 'lexicon-us-en.txt'},{lex}"),
            num_threads=max(1, min(8, os.cpu_count() or 4)), provider="cpu"),
        max_num_sentences=1)
    _state["engine"] = sherpa_onnx.OfflineTts(cfg)
    _state["words"] = known
    return _state["engine"]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("।", ".").replace("॥", ".")).strip()


def _word_times(text: str, dur: float) -> list[dict]:
    """Kokoro does not say when each word is spoken, so each word gets a share of the time by how many sounds it
    has, with a pause after a comma or a full stop. Close enough for captions and the mouth."""
    toks = re.findall(r"[^\s]+", text)
    if not toks:
        return []
    weight = []
    for t in toks:
        core = re.sub(r"[^\wऀ-ॿ]", "", t)
        n = len(hindi_sounds(core)) if DEVANAGARI.fullmatch(core or "-") else len(core)
        pause = 3 if re.search(r"[.!?।]$", t) else 1.5 if re.search(r"[,;:—]$", t) else 0
        weight.append((max(1, n), pause))
    weight[-1] = (weight[-1][0], 0)   # nothing is waiting after the last word
    total = sum(n + p for n, p in weight) or 1
    per = dur / total
    out, t0 = [], 0.0
    for tok, (n, p) in zip(toks, weight):
        e = t0 + n * per
        out.append({"w": tok, "s": round(t0, 3), "e": round(e, 3)})
        t0 = e + p * per
    return out


def synthesize(text: str, voice_id: str, out_audio: Path, rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    """Speak text with a Kokoro voice into out_audio (mp3 or wav). Returns the words with their times."""
    import numpy as np
    import soundfile as sf
    name = str(voice_id)[len(PREFIX):]
    sid = VOICES.get(name, VOICES["hf_alpha"])[0]
    shown = re.sub(r"\s+", " ", text).strip()   # the words as written, for the captions (with their ।)
    text = _clean(text)
    if not text:
        return []
    speed = 1 + max(-50, min(50, int(str(rate).replace("%", "") or 0))) / 100
    shift = max(-40, min(40, int(str(pitch).lower().replace("hz", "") or 0)))
    with _lock:
        eng = _engine_for(text)
        a = eng.generate(text, sid=sid, speed=speed)
    samples, sr = np.asarray(a.samples, dtype=np.float32), a.sample_rate
    if not len(samples):
        log.error("Kokoro made no sound for: %.40s", text)
        return []
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    raw = out_audio.with_suffix(".kokoro.wav")
    sf.write(str(raw), samples, sr, subtype="PCM_16")
    # a pitch change in Hz like the other voices take: about 2.5 Hz per percent at a speaking voice's pitch
    f = 1 + shift / 250
    filt = ["-af", f"asetrate={int(sr * f)},aresample={sr},atempo={1 / f:.4f}"] if shift else []
    codec = ["-c:a", "libmp3lame", "-b:a", "128k"] if out_audio.suffix.lower() == ".mp3" else []
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), *filt, *codec, str(out_audio)],
                       capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW)
    raw.unlink(missing_ok=True)
    if r.returncode != 0:
        log.error("Kokoro audio could not be saved: %s", r.stderr[-300:])
        return []
    return _word_times(shown, len(samples) / sr)   # (the pitch change keeps the length)
