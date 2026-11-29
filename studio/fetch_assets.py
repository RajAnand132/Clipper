"""Everything PeakCut downloads, in one command, for a new computer or a fresh install.

The data folder is never published, so a new computer starts without any of it. After
`pip install -r requirements.txt`, this one command gets the rest and checks the programs PeakCut needs:

    python -m studio.fetch_assets            everything that is missing (about 700 MB the first time)
    python -m studio.fetch_assets status     what is there, what is missing, and the programs
    python -m studio.fetch_assets 3d         only one group (speech, 3d, voices, motions, sounds)
    python -m studio.fetch_assets cmu        the big CMU motion-capture collection (about 1 GB, optional)

Groups:
- speech: the English speech-to-text model (about 480 MB) for finding clips (studio/fetch_model.py; the server
  would also fetch it on its first start). Other languages: Settings -> Speech models.
- 3d: the Kenney 3D model packs (CC0): trees, rocks, buildings, food, furniture, cars, boats... Unpacked into the
  model library (studio/anim3d/models.py).
- voices: the Kokoro voices (Apache-2.0), the extra voice option for Hindi and English (studio/kokoro.py).
- motions: the Quaternius animation libraries 1 and 2 (CC0): about 90 recorded movements, turned into the Motion
  Vault's library (studio/anim3d/motion_library.py, <data>/assets/motions/library.json; plan 14, Stage 5b).
- sounds: two transition sounds (swish, boom) from the HyperFrames library (Pixabay licence: free, no credit
  needed), made quieter to match the built-in ones (studio/sfx.py; without them the built-in ones are used).
- cmu: the CMU motion-capture collection in BVH form (free for any use): 2,548 recordings, of which about 80 acted
  ones (animal impressions, crying, laughing, music, everyday actions) join the Motion Vault's library. Large (1 GB
  download, about 3 GB unpacked), so it is only fetched when asked for.

Programs that cannot come from pip are checked and, if missing, how to get them is shown: ffmpeg (video and sound)
and Chrome or Edge (draws the 3D videos).

Each file is downloaded next to where it goes and moved into place only when whole, so a cut-off download never
leaves half a file behind. Anything already there is skipped."""
from __future__ import annotations

import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

import httpx

from studio import config

AGENT = {"User-Agent": "Mozilla/5.0 (PeakCut asset fetcher)"}
WAIT = 60   # seconds of silence from the connection before giving up

MODELS_ZIPS = config.DATA_DIR / "assets" / "models" / "_zips"
MOTIONS = config.DATA_DIR / "assets" / "motions" / "source"

KENNEY_PACKS = ["nature-kit", "city-kit-commercial", "city-kit-suburban", "city-kit-roads", "car-kit", "food-kit",
                "furniture-kit", "space-kit", "train-kit", "castle-kit", "pirate-kit", "holiday-kit", "survival-kit",
                "fantasy-town-kit", "graveyard-kit", "platformer-kit"]
KOKORO_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2"
QUATERNIUS = ["universal_animation_librarystandard", "universal_animation_library_2standard"]
QUATERNIUS_URL = "https://opengameart.org/sites/default/files/{}.zip"
CMU_URL = "https://github.com/sfd158/cmu-mocap/archive/refs/heads/master.zip"
SOUNDS_URL = "https://raw.githubusercontent.com/heygen-com/hyperframes/main/skills/media-use/audio/assets/sfx/"
SOUNDS = {"swish": ("whoosh-short", 0.46), "boom": ("impact-bass-1", 0.52)}   # ours: (theirs, how much quieter)
SOUNDS_DIR = config.DATA_DIR / "music" / "sfx"
SOUNDS_CREDITS = ("swish.wav (whoosh-short) and boom.wav (impact-bass-1, both made quieter to match the built-in "
                  "levels) come from the HyperFrames sound library\n(github.com/heygen-com/hyperframes, "
                  "skills/media-use/audio/assets/sfx), which took them from Pixabay.\nPixabay Content License: free for "
                  "commercial use, no attribution needed.\nDelete a file here to go back to the built-in sound of that name.\n")


def _download(url: str, dest: Path, headers: dict | None = None) -> None:
    """Fetch url into dest, through a temporary file that is renamed only when the download is whole."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with httpx.stream("GET", url, headers={**AGENT, **(headers or {})}, follow_redirects=True,
                      timeout=httpx.Timeout(WAIT, connect=30)) as r:
        r.raise_for_status()
        total, got, shown = int(r.headers.get("content-length") or 0), 0, -1
        with open(part, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                got += len(chunk)
                pct = int(got * 100 / total) if total else -1
                if pct >= 0 and pct // 10 != shown:
                    shown = pct // 10
                    print(f"    {dest.name}: {pct}%", flush=True)
    part.replace(dest)


def _kenney_url(pack: str) -> str:
    """Kenney's site hands out each pack's real file address from its download button."""
    code = ("assets/" + pack).encode().hex()
    r = httpx.get(f"https://kenney.nl/download-link/{code}", headers={**AGENT, "Referer": f"https://kenney.nl/assets/{pack}"},
                  follow_redirects=True, timeout=WAIT)
    r.raise_for_status()
    return r.json()["url"]


# ---------------------------------------------------------------- what is there
def have_3d() -> list[str]:
    return [p for p in KENNEY_PACKS if not (MODELS_ZIPS / f"{p}.zip").is_file()]


def have_voices() -> bool:
    from studio import kokoro
    return kokoro.MODEL_DIR.is_dir() and (kokoro.MODEL_DIR / "voices.bin").is_file()


def have_motions() -> list[str]:
    missing = [q for q in QUATERNIUS if not (MOTIONS / "quaternius" / q).is_dir()]
    from studio.anim3d import motion_library
    if not missing and not motion_library.LIBRARY.is_file():
        missing.append("library.json")   # downloaded, but not yet turned into movements
    return missing


def have_cmu() -> bool:
    return (MOTIONS / "cmu").is_dir() and any((MOTIONS / "cmu").rglob("*.bvh"))


def have_speech() -> bool:
    from studio import fetch_model
    return fetch_model.ready()


def have_sounds() -> list[str]:
    return [n for n in SOUNDS if not (SOUNDS_DIR / f"{n}.wav").is_file()]


def programs() -> dict:
    """The programs pip cannot install: where each one is, or None."""
    from studio.anim3d import worker
    return {"ffmpeg": shutil.which("ffmpeg"), "ffprobe": shutil.which("ffprobe"), "Chrome or Edge": worker.find_browser()}


HOW_TO_GET = {
    "ffmpeg": "Windows: winget install Gyan.FFmpeg (then open a new terminal); Mac: brew install ffmpeg; "
              "Linux: sudo apt install ffmpeg",
    "ffprobe": "comes with ffmpeg",
    "Chrome or Edge": "Windows has Edge already; otherwise install Google Chrome, or set PEAKCUT_CHROME to a "
                      "Chrome or Chromium program (Linux: sudo apt install chromium)",
}


def status() -> dict:
    """Each group: True when it is all there."""
    return {"speech": have_speech(), "3d": not have_3d(), "voices": have_voices(), "motions": not have_motions(),
            "sounds": not have_sounds(), "cmu": have_cmu()}


# ---------------------------------------------------------------- getting them
def fetch_3d() -> None:
    missing = have_3d()
    for p in missing:
        print(f"  3D pack {p}", flush=True)
        _download(_kenney_url(p), MODELS_ZIPS / f"{p}.zip", {"Referer": f"https://kenney.nl/assets/{p}"})
    from studio.anim3d import models
    if missing or not (models.LIB / "models.json").is_file():
        print("  unpacking the 3D model library", flush=True)
        models.unpack()


def fetch_voices() -> None:
    if have_voices():
        return
    from studio import kokoro
    tmp = config.MODELS_DIR / "kokoro.tar.bz2"
    print("  Kokoro voices (about 140 MB)", flush=True)
    _download(KOKORO_URL, tmp)
    work = config.MODELS_DIR / "_kokoro_unpack"
    shutil.rmtree(work, ignore_errors=True)
    with tarfile.open(tmp) as tf:
        members = [m for m in tf.getmembers()   # only plain files and folders that stay inside the unpacking folder
                   if (m.isfile() or m.isdir()) and not m.name.startswith(("/", "..")) and ".." not in m.name.split("/")]
        tf.extractall(work, members=members)
    inner = next(work.iterdir())
    if kokoro.MODEL_DIR.exists():
        shutil.rmtree(kokoro.MODEL_DIR)
    inner.replace(kokoro.MODEL_DIR)
    shutil.rmtree(work, ignore_errors=True)
    tmp.unlink(missing_ok=True)


def _unzip(z: Path, out: Path) -> None:
    """Unpack an archive into out (through a temporary folder, so it is whole or not there)."""
    work = out.with_name(out.name + ".part")
    shutil.rmtree(work, ignore_errors=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():   # nothing in an archive may write outside its folder
            target = (work / n).resolve()
            if not str(target).startswith(str(work.resolve())):
                raise ValueError(f"unsafe path in {z.name}: {n}")
        zf.extractall(work)
    if out.exists():
        shutil.rmtree(out)
    work.replace(out)


def fetch_motions() -> None:
    for q in have_motions():
        if q == "library.json":
            continue
        print(f"  motion library {q}", flush=True)
        z = MOTIONS / "quaternius" / f"{q}.zip"
        if not z.is_file():
            _download(QUATERNIUS_URL.format(q), z)
        _unzip(z, MOTIONS / "quaternius" / q)
    from studio.anim3d import motion_library   # the recordings turned into movements our characters can play
    if not motion_library.LIBRARY.is_file():
        print("  turning the recorded movements into the Motion Vault's library", flush=True)
        print(f"  {len(motion_library.build())} movements ready", flush=True)


def fetch_speech() -> None:
    from studio import fetch_model
    fetch_model.ensure()


def fetch_sounds() -> None:
    missing = have_sounds()
    if not missing:
        return
    ff = shutil.which("ffmpeg")
    if not ff:
        print("  the sounds need ffmpeg to be made quieter: install it, then run this again", flush=True)
        return
    import subprocess
    for ours in missing:
        theirs, vol = SOUNDS[ours]
        mp3 = SOUNDS_DIR / f"{ours}.mp3"
        print(f"  sound {ours}", flush=True)
        _download(SOUNDS_URL + theirs + ".mp3", mp3)
        part = SOUNDS_DIR / f"{ours}.part.wav"
        subprocess.run([ff, "-v", "error", "-y", "-i", str(mp3), "-af", f"volume={vol}", str(part)], check=True)
        part.replace(SOUNDS_DIR / f"{ours}.wav")
        mp3.unlink(missing_ok=True)
    (SOUNDS_DIR / "CREDITS.txt").write_text(SOUNDS_CREDITS, encoding="utf-8")


def fetch_cmu() -> None:
    if have_cmu():
        return
    print("  CMU motion capture (about 1 GB, this takes a while)", flush=True)
    z = MOTIONS / "cmu.zip"
    if not z.is_file():
        _download(CMU_URL, z)
    _unzip(z, MOTIONS / "cmu")
    z.unlink(missing_ok=True)
    inner = [d for d in (MOTIONS / "cmu").iterdir() if d.is_dir()]
    if len(inner) == 1 and (inner[0] / "data").is_dir():   # GitHub's zip keeps everything in one folder: lift it out
        for item in list(inner[0].iterdir()):
            item.replace(MOTIONS / "cmu" / item.name)
        inner[0].rmdir()
    from studio.anim3d import motion_library   # its acted movements join the Motion Vault's library
    print("  adding the CMU movements to the Motion Vault's library", flush=True)
    print(f"  {len(motion_library.build(force=True))} movements ready", flush=True)


GROUPS = {"speech": fetch_speech, "3d": fetch_3d, "voices": fetch_voices, "motions": fetch_motions,
          "sounds": fetch_sounds, "cmu": fetch_cmu}
EVERYTHING = ["speech", "3d", "voices", "motions", "sounds"]   # cmu only when asked for: it is large


def _report() -> bool:
    """Print what is there and what is missing. True when PeakCut has everything it needs."""
    ok = True
    for k, there in status().items():
        print(f"  {k:9} {'ready' if there else 'missing' + (' (optional)' if k == 'cmu' else '')}")
        ok = ok and (there or k == "cmu")
    for name, where in programs().items():
        print(f"  {name:9} {'found' if where else 'MISSING: ' + HOW_TO_GET[name]}")
        ok = ok and bool(where)
    return ok


def main() -> None:
    args = sys.argv[1:] or ["all"]
    if args == ["status"]:
        sys.exit(0 if _report() else 1)
    names = EVERYTHING if args == ["all"] else args
    failed = []
    for n in names:
        if n not in GROUPS:
            sys.exit(f"Unknown group {n!r}. Use one of: all, status, {', '.join(GROUPS)}")
        print(f"[{n}]", flush=True)
        try:
            GROUPS[n]()
        except Exception as e:  # noqa: BLE001  one group failing does not stop the others
            print(f"  could not get {n}: {e}", flush=True)
            failed.append(n)
    print("\nWhat PeakCut has now:")
    ready = _report()
    if failed:
        sys.exit(f"\nSome downloads did not finish ({', '.join(failed)}). Check the internet connection and run this again: "
                 "what is already there is kept.")
    print("\nAll set." if ready else "\nDownloads done; install the programs marked MISSING above.")


if __name__ == "__main__":
    main()
