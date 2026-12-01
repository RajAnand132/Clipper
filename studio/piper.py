"""Piper voices that work without the internet (plan 19 Ext 3D).

Piper (github.com/rhasspy/piper) voices, converted for sherpa-onnx (the same library that speaks the Kokoro voices,
studio/kokoro.py), downloaded by `python -m studio.fetch_assets piper` into <data>/assets/voices/piper/. Only voices
whose recordings may be used commercially are offered (checked on each voice's MODEL_CARD, 1 December 2026):

- es_ES davefx (medium): dataset CC0, trained from the CC0 "rdh" voice
- es_MX ald (medium): dataset Unlicense (public domain), trained from the CC0 "rdh" voice

The Hindi Piper voices (pratham, priyamvada) and the US English ones checked are for non-commercial use only, and
the small French and German ones are trained from a non-commercial voice, so they are not offered. Offline Hindi
and English come from Kokoro.

They are in the voice picker's offline list, and they speak a line when the online voice service cannot be
reached (studio/tts.py synthesize_scene_voice)."""
from __future__ import annotations

import logging
import os
import re
import subprocess
import threading
from pathlib import Path

from studio import config

log = logging.getLogger("peakcut.piper")
NO_WINDOW = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
DIR = Path(config.env("PEAKCUT_PIPER_DIR") or config.DATA_DIR / "assets" / "voices" / "piper")
PREFIX = "piper:"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-{}.tar.bz2"

# voice -> (language, gender, what it sounds like, licence of its recordings)
VOICES = {
    "es_ES-davefx-medium": ("es", "male", "Davefx (Spanish, offline)", "CC0"),
    "es_MX-ald-medium": ("es", "male", "Ald (Mexican Spanish, offline)", "Unlicense (public domain)"),
}
_lock = threading.Lock()
_engines: dict = {}


def folder(name: str) -> Path:
    return DIR / f"vits-piper-{name}"


def downloaded(name: str) -> bool:
    f = folder(name)
    return (f / f"{name}.onnx").is_file() and (f / "tokens.txt").is_file()


def phonemizer() -> bool:
    """sherpa-onnx 2.0 no longer turns text into speech sounds for Piper voices itself: the piper_phonemize package
    (pip install piper-phonemize-fix) does it. Without it the voices are not offered."""
    import importlib.util   # only looked for, never loaded here (see _sounds: it would break the other voices)
    return importlib.util.find_spec("piper_phonemize") is not None


# piper_phonemize carries its own older copy of the onnxruntime library. Loaded into PeakCut's own process before
# sherpa-onnx, it makes every speech model (Kokoro, Piper, speech-to-text) crash the whole program. So it only ever
# runs in a separate small Python process, one per line, that turns the text into speech sounds and ends.
_PHONEMIZE = ("import json, sys\n"
              "from piper_phonemize import phonemize_espeak\n"
              "a = json.loads(sys.stdin.read())\n"
              "print(json.dumps([''.join(s) for s in phonemize_espeak(a['text'], a['voice'])]))\n")


def _sounds(text: str, espeak: str) -> list[str]:
    """The speech sounds of each sentence of text, made by piper_phonemize in its own process."""
    import json
    import sys
    r = subprocess.run([sys.executable, "-c", _PHONEMIZE], input=json.dumps({"text": text, "voice": espeak}),
                       capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"the speech sounds could not be made: {r.stderr.strip()[-200:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def ready(name: str) -> bool:
    """Downloaded and able to speak."""
    return downloaded(name) and phonemizer()


def available() -> bool:
    return any(ready(n) for n in VOICES)


def catalog() -> list[dict]:
    """The downloaded voices as entries for the voice list (marked "extra": automatic casting leaves them out)."""
    return [{"id": PREFIX + k, "name": v[2], "lang": v[0], "gender": v[1], "extra": True}
            for k, v in VOICES.items() if ready(k)]


def is_piper(voice_id: str) -> bool:
    return str(voice_id or "").startswith(PREFIX)


def for_language(lang: str) -> str | None:
    """A downloaded Piper voice for a language ("es"), or None."""
    return next((PREFIX + k for k, v in VOICES.items() if v[0] == lang and ready(k)), None)


def _engine(name: str):
    import sherpa_onnx
    if name not in _engines:
        f = folder(name)
        cfg = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=str(f / f"{name}.onnx"), tokens=str(f / "tokens.txt"),
                                                           data_dir=str(f / "espeak-ng-data")),
                num_threads=max(1, min(8, os.cpu_count() or 4)), provider="cpu"),
            max_num_sentences=1)
        _engines[name] = sherpa_onnx.OfflineTts(cfg)
    return _engines[name]


def synthesize(text: str, voice_id: str, out_audio: Path, rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    """Speak text with a Piper voice into out_audio (mp3 or wav). Returns the words with their times."""
    import numpy as np
    import soundfile as sf
    from studio import kokoro   # (its word timing: each word a share of the time by its length)
    name = str(voice_id)[len(PREFIX):]
    if name not in VOICES or not ready(name):
        raise FileNotFoundError(f"Piper voice {name} is not downloaded (python -m studio.fetch_assets piper)")
    shown = re.sub(r"\s+", " ", text).strip()
    if not shown:
        return []
    speed = 1 + max(-50, min(50, int(str(rate).replace("%", "") or 0))) / 100
    shift = max(-40, min(40, int(str(pitch).lower().replace("hz", "") or 0)))
    import json
    import sherpa_onnx
    meta = folder(name) / f"{name}.onnx.json"
    espeak = "es"
    try:   # the voice's own espeak language ("es", "es-419"), from the file that comes with it
        espeak = json.loads(meta.read_text(encoding="utf-8")).get("espeak", {}).get("voice") or espeak
    except (OSError, ValueError):
        pass
    sentences = _sounds(shown, espeak)   # speech sounds, per sentence (in their own process)
    with _lock:
        gen = sherpa_onnx.GenerationConfig()
        gen.sid, gen.speed = 0, speed
        gen.phoneme_codepoints = [[ord(ch) for ch in sounds] for sounds in sentences if sounds]
        a = _engine(name).generate(shown, gen)
    samples, sr = np.asarray(a.samples, dtype=np.float32), a.sample_rate
    if not len(samples):
        log.error("Piper made no sound for: %.40s", text)
        return []
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    raw = out_audio.with_suffix(".piper.wav")
    sf.write(str(raw), samples, sr, subtype="PCM_16")
    f = 1 + shift / 250
    filt = ["-af", f"asetrate={int(sr * f)},aresample={sr},atempo={1 / f:.4f}"] if shift else []
    codec = ["-c:a", "libmp3lame", "-b:a", "128k"] if out_audio.suffix.lower() == ".mp3" else []
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), *filt, *codec, str(out_audio)],
                       capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW)
    raw.unlink(missing_ok=True)
    if r.returncode != 0:
        log.error("Piper audio could not be saved: %s", r.stderr[-300:])
        return []
    return kokoro._word_times(shown, len(samples) / sr)
