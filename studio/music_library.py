"""The music library behind the Music page (Step 6 part A4, 2 December; plan 20 part H).

The tracks live in data/music/<mood>/ (the FreePD downloads and your own files). The Music page lists them by mood,
plays them, and lets you:

    turn a track off     it stays in its folder but is never picked (data/music/off.json); turn it on again any time
    move a track         to the mood it fits better (the file moves to that folder)
    add your own files   into a mood's folder (mp3, wav, m4a, ogg, flac)

Nothing is deleted from here. studio/soundtrack.music_track() skips the tracks turned off.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from studio import config

MUSIC_DIR = config.DATA_DIR / "music"
OFF_FILE = MUSIC_DIR / "off.json"
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg", ".flac")
NOT_MOODS = {"ambient", "sfx"}   # folders in data/music that are not music moods
MAX_ADD_MB = 60


def _moods() -> list[str]:
    from studio import soundtrack
    return list(soundtrack.MOODS)


def off() -> set[str]:
    """The tracks turned off, as "mood/name"."""
    try:
        return set(json.loads(OFF_FILE.read_text(encoding="utf-8"))) if OFF_FILE.is_file() else set()
    except (OSError, ValueError):
        return set()


def is_off(mood: str, name: str) -> bool:
    return f"{mood}/{name}" in off()


def _save_off(s: set[str]) -> None:
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    OFF_FILE.write_text(json.dumps(sorted(s), indent=1, ensure_ascii=False), encoding="utf-8")


def _credit_names() -> set[str]:
    """The FreePD downloads by name (the rest in the folders is the owner's own)."""
    try:
        from studio import fetch_assets
        return {f.lower() for tracks in fetch_assets.MUSIC_TRACKS.values() for _c, f in tracks}
    except Exception:  # noqa: BLE001
        return set()


def _ambient_kinds() -> list[str]:
    """Every ambient place/weather folder under data/music/ambient/."""
    amb = MUSIC_DIR / "ambient"
    if not amb.is_dir():
        return []
    return sorted(p.name for p in amb.iterdir() if p.is_dir() and not p.name.startswith("."))


def _safe_child(base_dir: Path, name: str) -> Path | None:
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    f = base_dir / name
    try:
        f.resolve().relative_to(base_dir.resolve())
    except ValueError:
        return None
    return f if f.is_file() and f.suffix.lower() in AUDIO_EXT else None


def track_file(mood: str, name: str) -> Path | None:
    """The file of one track, only inside its mood's folder."""
    if mood not in _moods():
        return None
    return _safe_child(MUSIC_DIR / mood, name)


def ambient_file(kind: str, name: str) -> Path | None:
    """The file of one ambient recording inside data/music/ambient/<kind>/."""
    if kind not in _ambient_kinds():
        return None
    return _safe_child(MUSIC_DIR / "ambient" / kind, name)


def ambient_listing() -> list[dict]:
    """Every ambient place/weather category with its recordings."""
    offs = off()
    out = []
    for k in _ambient_kinds():
        d = MUSIC_DIR / "ambient" / k
        tracks = sorted((p for p in d.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT),
                        key=lambda p: p.name.lower()) if d.is_dir() else []
        out.append({"kind": k, "tracks": [{
            "name": p.name, "size": p.stat().st_size, "off": f"ambient/{k}/{p.name}" in offs,
            "from": "BigSoundBank (CC0)" if p.name.lower().startswith("bsb_") else "Your own"} for p in tracks]})
    return out


def listing() -> dict:
    """Every mood and ambient category with its tracks: name, size, whether it is off, and where it came from."""
    offs, freepd = off(), _credit_names()
    moods = []
    for m in _moods():
        d = MUSIC_DIR / m
        tracks = sorted((p for p in d.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT),
                        key=lambda p: p.name.lower()) if d.is_dir() else []
        moods.append({"mood": m, "tracks": [{
            "name": p.name, "size": p.stat().st_size, "off": f"{m}/{p.name}" in offs,
            "from": "FreePD (CC0)" if p.name.lower() in freepd else "Your own"} for p in tracks]})
    return {"moods": moods, "ambient": ambient_listing()}


def set_off(mood: str, name: str, turn_off: bool) -> bool:
    if not track_file(mood, name):
        return False
    s = off()
    (s.add if turn_off else s.discard)(f"{mood}/{name}")
    _save_off(s)
    return True


def set_ambient_off(kind: str, name: str, turn_off: bool) -> bool:
    if not ambient_file(kind, name):
        return False
    s = off()
    (s.add if turn_off else s.discard)(f"ambient/{kind}/{name}")
    _save_off(s)
    return True


def move(mood: str, name: str, to: str) -> bool:
    """Move a track to another mood's folder (an "off" mark moves with it)."""
    f = track_file(mood, name)
    if not f or to not in _moods() or to == mood:
        return False
    dest = MUSIC_DIR / to / name
    if dest.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(f), str(dest))
    s = off()
    if f"{mood}/{name}" in s:
        s.discard(f"{mood}/{name}")
        s.add(f"{to}/{name}")
        _save_off(s)
    return True


def move_ambient(kind: str, name: str, to: str) -> bool:
    """Move an ambient file to another ambient place folder."""
    f = ambient_file(kind, name)
    if not f or to not in _ambient_kinds() or to == kind:
        return False
    dest = MUSIC_DIR / "ambient" / to / name
    if dest.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(f), str(dest))
    s = off()
    if f"ambient/{kind}/{name}" in s:
        s.discard(f"ambient/{kind}/{name}")
        s.add(f"ambient/{to}/{name}")
        _save_off(s)
    return True


def safe_name(name: str) -> str:
    stem, dot, ext = (name or "").rpartition(".")
    stem = re.sub(r"[^\w\- ()&'.,]+", "_", stem or "track", flags=re.UNICODE).strip(" ._")[:100] or "track"
    return f"{stem}.{ext.lower()}" if dot else stem


def _save_upload(d: Path, name: str, stream) -> str:
    clean = safe_name(name)
    if Path(clean).suffix.lower() not in AUDIO_EXT:
        raise ValueError("Add a sound file: mp3, wav, m4a, ogg or flac")
    d.mkdir(parents=True, exist_ok=True)
    dest, k = d / clean, 2
    while dest.exists():
        dest = d / f"{Path(clean).stem} ({k}){Path(clean).suffix}"
        k += 1
    part, size = dest.with_name(dest.name + ".part"), 0
    try:
        with part.open("wb") as f:
            while chunk := stream.read(1 << 20):
                size += len(chunk)
                if size > MAX_ADD_MB * 1024 * 1024:
                    raise ValueError(f"The file is bigger than {MAX_ADD_MB} MB")
                f.write(chunk)
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)
    return dest.name


def add(mood: str, name: str, stream) -> str:
    """Save an uploaded file into a mood's folder; returns its name. Raises ValueError when it cannot."""
    if mood not in _moods():
        raise ValueError("No such mood")
    return _save_upload(MUSIC_DIR / mood, name, stream)


def add_ambient(kind: str, name: str, stream) -> str:
    """Save an uploaded file into an ambient place folder; returns its name."""
    if kind not in _ambient_kinds():
        raise ValueError("No such ambient place")
    return _save_upload(MUSIC_DIR / "ambient" / kind, name, stream)
