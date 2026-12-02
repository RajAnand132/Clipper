"""Mouth shapes from the voice (plan 20 part N, 2 December): Rhubarb Lip Sync (github.com/DanielSWolf/rhubarb-lip-sync,
MIT licence) listens to a scene's voice track and says, moment by moment, which of nine mouth shapes is being made:

    A closed (m, b, p)   B a little open (k, s, t, ee)   C open (e)   D wide open (a)   E rounded (o)
    F puckered (u, w)    G teeth on lip (f, v)           H tongue up (l)            X at rest

Its "phonetic" listener works for any language (Hindi too), so the mouths open and close with the real sounds
instead of a general talking movement. Downloaded by `python -m studio.fetch_assets lipsync` (part of the full
download); without it the mouths move from the words' timings as before."""
from __future__ import annotations

import json
import logging
import platform
import shutil
import subprocess
from pathlib import Path

from studio import config

log = logging.getLogger("peakcut.lipsync")

VERSION = "1.14.0"
DIR = config.MODELS_DIR / "rhubarb"
URL = ("https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v{v}/Rhubarb-Lip-Sync-{v}-{os}.zip")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SHAPES = "ABCDEFGHX"


def download_url() -> str:
    os_name = {"Windows": "Windows", "Darwin": "macOS"}.get(platform.system(), "Linux")
    return URL.format(v=VERSION, os=os_name)


def program() -> Path | None:
    """The rhubarb program, when it is downloaded."""
    if not DIR.is_dir():
        return None
    for name in ("rhubarb.exe", "rhubarb"):
        hit = next(iter(DIR.rglob(name)), None)
        if hit and hit.is_file():
            return hit
    return None


def cues(audio: Path, timeout: float = 300) -> list[list]:
    """[[start, end, shape], ...] for a voice track (any sound file ffmpeg reads), or [] when Rhubarb is not there
    or could not read it."""
    exe = program()
    if not exe or not Path(audio).is_file():
        return []
    wav = Path(audio).resolve().with_suffix(".lipsync.wav")   # (a full path: Rhubarb runs in its own folder)
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000", str(wav)],
                       check=True, timeout=120, creationflags=NO_WINDOW)
        # the result goes to a file, read after (2 December: read from its printed output with -q, it came back empty)
        res = wav.with_suffix(".json")
        p = subprocess.run([str(exe.resolve()), "-f", "json", "-r", "phonetic", "--extendedShapes", "GHX",
                            "-o", str(res), str(wav)],
                           capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW,
                           cwd=str(exe.parent))
        if p.returncode != 0 or not res.is_file():
            log.warning("mouth shapes could not be read from %s: %s", Path(audio).name, (p.stderr or "")[-300:])
            return []
        data = json.loads(res.read_text(encoding="utf-8") or "{}")
        res.unlink(missing_ok=True)
        out = [[round(float(c["start"]), 3), round(float(c["end"]), 3), str(c["value"])]
               for c in data.get("mouthCues") or [] if str(c.get("value")) in SHAPES]
        if not out:   # it ran but gave nothing: say what it printed, so the reason can be found
            log.warning("no mouth shapes from %s (exit %s). Output: %r. Messages: %r", Path(audio).name, p.returncode,
                        (p.stdout or "")[:300], (p.stderr or "")[-300:])
        return out
    except Exception as e:  # noqa: BLE001  (the mouths then move from the words' timings)
        log.warning("mouth shapes for %s: %s", Path(audio).name, e)
        return []
    finally:
        wav.unlink(missing_ok=True)
        wav.with_suffix(".json").unlink(missing_ok=True)


def unpack(zip_path: Path) -> None:
    """Put a downloaded Rhubarb zip in place (only its plain files, inside the folder)."""
    import zipfile
    work = DIR.parent / "_rhubarb_unpack"
    shutil.rmtree(work, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            name = m.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/"):
                continue
            z.extract(m, work)
    inner = next((d for d in work.iterdir() if d.is_dir()), work)
    shutil.rmtree(DIR, ignore_errors=True)
    inner.replace(DIR)
    shutil.rmtree(work, ignore_errors=True)
    exe = program()
    if exe and platform.system() != "Windows":
        exe.chmod(0o755)
