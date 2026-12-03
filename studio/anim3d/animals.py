"""Animals that really move, for the animals a story names (plan 20 part G, Step 6 A2; 2 December).

Quaternius' animated animal packs (CC0, opengameart.org: Farm Animals and Animal Pack Vol.2): low-poly
animals with their own recorded movements (walk, run, idle, eat...). Downloaded once by
`python -m studio.fetch_assets animals` into <data>/assets/animals/<name>.fbx (only the FBX files of the animals used are
kept, about 4 MB). The 3D page reads them with three.js' FBX reader (web/studio3d/vendor/addons/loaders/FBXLoader.js).

A dog, a cow or a horse the story names (studio/anim3d/story.py: a thing that appears) is then this animal, standing
and breathing, running when it comes in or runs off, instead of the shape built from balls (cow, pig, sheep and zebra
are named in a story only with the download: they have no shape of their own). The
talking animal characters (a lion who speaks) keep their own cartoon bodies. Without the download, nothing changes."""
from __future__ import annotations

import zipfile
from pathlib import Path

from studio import config

DIR = config.DATA_DIR / "assets" / "animals"
BASE = "https://opengameart.org/sites/default/files/"
PACKS = {
    "farm": ("Farm%20Animals%20by%20%40Quaternius.zip", "Farm Animals by @Quaternius/FBX/"),
    "vol2": ("Animal%20Pack%20Vol.2%20by%20%40Quaternius.zip", "Animal Pack Vol.2 by @Quaternius/FBX/"),
}
# our name (the story's word, studio/anim3d/story.py) -> (pack, its file, how tall it stands in metres, its colours)
# Only the animals that come with their own colours (the farm pack), and the cat, whose parts are named so PeakCut
# paints them (Vol.2's other animals and Vol.1 lost their colours in their FBX files: plain white statues, not used).
# "dog" is the farm pack's pug: Vol.2's dog has no colours (no eyes, no nose).
ANIMALS = {
    "cow": ("farm", "Cow.fbx", 1.45, None), "horse": ("farm", "Horse.fbx", 1.75, None),
    "zebra": ("farm", "Zebra.fbx", 1.5, None), "pig": ("farm", "Pig.fbx", 0.8, None),
    "sheep": ("farm", "Sheep.fbx", 0.95, None), "dog": ("farm", "Pug.fbx", 0.55, None),
    "cat": ("vol2", "Cat.fbx", 0.42, {"Grey": "#e8923a", "Pink": "#f4a6b0", "White": "#fff4e6"}),
}


def have() -> dict:
    """{name: file name} of the animals on this computer."""
    return {n: f"{n}.fbx" for n in ANIMALS if (DIR / f"{n}.fbx").is_file()}


def missing() -> list[str]:
    return [n for n in ANIMALS if not (DIR / f"{n}.fbx").is_file()]


def for_story(name: str) -> dict | None:
    """What the 3D page needs for a story's animal: {"url", "height"}, when it is on this computer."""
    a = ANIMALS.get(name)
    if not a or not (DIR / f"{name}.fbx").is_file():
        return None
    return {"url": f"/animals/{name}.fbx", "height": a[2], **({"paint": a[3]} if a[3] else {})}


def fetch(download) -> None:
    """Download the packs that have animals missing, and keep only their FBX files (as <name>.fbx)."""
    need = {ANIMALS[n][0] for n in missing()}
    DIR.mkdir(parents=True, exist_ok=True)
    for pack in sorted(need):
        url, inner = PACKS[pack]
        z = DIR / f"_{pack}.zip"
        print(f"  animal pack {pack}", flush=True)
        download(BASE + url, z)
        with zipfile.ZipFile(z) as zf:
            names = set(zf.namelist())
            for ours, (p, fname, _h, _c) in ANIMALS.items():
                if p != pack or (inner + fname) not in names:
                    continue
                part = DIR / f"{ours}.fbx.part"
                part.write_bytes(zf.read(inner + fname))   # (only the files we name: nothing else leaves the archive)
                part.replace(DIR / f"{ours}.fbx")
        z.unlink(missing_ok=True)
