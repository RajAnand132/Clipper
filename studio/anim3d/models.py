"""The 3D model library: real models (trees, houses, cars, food, furniture...) for the sets and the story things.

The models are free CC0 packs from Kenney (kenney.nl), downloaded once into <data>/assets/models/_zips.
unpack() puts each pack's models into <data>/assets/models/lib/<pack>/ (with the colour texture they share) and
writes a catalogue, models.json: every model's pack, name, file, size (width, height, depth in model units) and
the words it is known by. The 3D runtime gets the files from the render helper at /models/<pack>/<name>.glb.

Anything without a model is still built from shapes, so scenes render the same without the library.

    python -m studio.anim3d.models          # unpack the packs and write the catalogue (safe to run again)
"""
from __future__ import annotations

import json
import logging
import re
import struct
import zipfile
from functools import lru_cache
from pathlib import Path

from studio import config

log = logging.getLogger("peakcut.models")

ROOT = Path(config.env("PEAKCUT_MODEL_LIB") or config.DATA_DIR / "assets" / "models")
ZIPS = ROOT / "_zips"
LIB = ROOT / "lib"
CATALOG = LIB / "models.json"


def _glb_size(data: bytes) -> list[float] | None:
    """Width, height, depth of a .glb model, from the bounds its mesh positions carry (no 3D library needed)."""
    try:
        if data[:4] != b"glTF":
            return None
        n = struct.unpack("<I", data[12:16])[0]
        j = json.loads(data[20:20 + n])
        lo, hi = [1e9] * 3, [-1e9] * 3
        for mesh in j.get("meshes", []):
            for prim in mesh.get("primitives", []):
                acc = j["accessors"][prim["attributes"]["POSITION"]]
                if "min" in acc and "max" in acc:
                    lo = [min(a, b) for a, b in zip(lo, acc["min"])]
                    hi = [max(a, b) for a, b in zip(hi, acc["max"])]
        if lo[0] > hi[0]:
            return None
        return [round(hi[k] - lo[k], 3) for k in range(3)]
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- other CC0 packs (plan 19 Ext 3C)
# KayKit packs come as .gltf + .bin + one texture, in deeper folders, and in their own units. Each model is packed
# into one self-contained .glb (so the 3D runtime loads it like a Kenney model, no loader change) and scaled so the
# pack's models are as big as Kenney's of the same kind (a chair as big as a Kenney chair). Rigged characters are
# never taken (they belong to Phase 2).
# (measured 1 December: the middle height of each pack against Kenney's pack of the same kind — furniture 0.83 vs
# 0.42, graveyard 1.5 vs 0.62, space 1.0 vs 0.6, castle 1.96 vs 1.01; city builder already matches)
FOREIGN_SCALE = {"kaykit_city_builder": 1.0, "kaykit_furniture": 0.5, "kaykit_restaurant": 0.5,
                 "kaykit_halloween": 0.45, "kaykit_space_base": 0.6, "kaykit_dungeon": 0.5}
SKIP_FOREIGN = re.compile(r"character|rig|skeleton|anim|mannequin", re.I)


def gltf_to_glb(gltf: dict, read, scale: float = 1.0) -> bytes:
    """One .glb from a .gltf (its JSON), with its buffers and images read by read(uri) and packed inside; scale: the
    whole model made bigger or smaller (a parent node over its scene's nodes)."""
    import copy
    j = copy.deepcopy(gltf)
    blob = bytearray()
    starts = []
    for b in j.get("buffers", []):   # every buffer one after another in the binary chunk
        while len(blob) % 4:
            blob.append(0)
        starts.append(len(blob))
        blob += read(b["uri"]) if b.get("uri") else b""
    for v in j.get("bufferViews", []):
        v["byteOffset"] = v.get("byteOffset", 0) + starts[v.get("buffer", 0)]
        v["buffer"] = 0
    for im in j.get("images", []):   # textures inside the file too
        if im.get("uri") and not im["uri"].startswith("data:"):
            while len(blob) % 4:
                blob.append(0)
            data = read(im.pop("uri"))
            j.setdefault("bufferViews", []).append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
            im["bufferView"] = len(j["bufferViews"]) - 1
            im["mimeType"] = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
            blob += data
    while len(blob) % 4:
        blob.append(0)
    j["buffers"] = [{"byteLength": len(blob)}]
    if abs(scale - 1.0) > 1e-6:
        for sc in j.get("scenes", []):
            j.setdefault("nodes", []).append({"name": "peakcut_scale", "scale": [scale] * 3, "children": sc.get("nodes", [])})
            sc["nodes"] = [len(j["nodes"]) - 1]
    js = json.dumps(j, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (b"glTF" + struct.pack("<II", 2, total) + struct.pack("<I", len(js)) + b"JSON" + js
            + struct.pack("<I", len(blob)) + b"BIN\x00" + bytes(blob))


def _foreign_pack(zf, pack: str, out: Path, items: list) -> None:
    """A non-Kenney pack: every .gltf (or .glb) model in it, packed and scaled into the library."""
    import posixpath
    names = zf.namelist()
    scale = FOREIGN_SCALE.get(pack, 1.0)
    models = [n for n in names if n.lower().endswith((".gltf", ".glb")) and not SKIP_FOREIGN.search(n)]
    for n in models:
        base = n.rsplit("/", 1)[-1]
        stem = re.sub(r"(\.gltf)+$", "", base.rsplit(".", 1)[0], flags=re.I)   # ("banner.gltf.glb": banner)
        try:
            if base.lower().endswith(".glb"):
                data = zf.read(n)
            else:
                folder = posixpath.dirname(n)
                data = gltf_to_glb(json.loads(zf.read(n)),
                                   lambda uri, f=folder: zf.read(posixpath.normpath(posixpath.join(f, uri.replace("%20", " ")))),
                                   scale)
        except Exception as e:  # noqa: BLE001  (one odd model never stops the pack)
            log.info("model %s/%s skipped: %s", pack, stem, e)
            continue
        if any(i["id"] == f"{pack}/{stem}" for i in items):
            continue
        (out / f"{stem}.glb").write_bytes(data)   # file names only: nothing in an archive writes outside the library
        size = _glb_size(data)   # (the bounds as stored; the scale node makes it this much bigger)
        items.append({"id": f"{pack}/{stem}", "pack": pack, "name": stem, "file": f"{pack}/{stem}.glb",
                      "size": [round(v * scale, 3) for v in size] if size else None, "words": _words(stem),
                      "source": "kaykit", "scale": scale})


def _words(name: str) -> list[str]:
    """The words a model's file name holds: "tree_pineRoundA" → tree, pine, round; "building-skyscraper-a" → …"""
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    return [w for w in re.split(r"[\s_\-.]+", s.lower()) if w and not re.fullmatch(r"[a-z]|\d+", w)]


def unpack() -> dict:
    """Unpack every downloaded pack (only its .glb models and their colour texture) and write the catalogue."""
    LIB.mkdir(parents=True, exist_ok=True)
    items = []
    for z in sorted(ZIPS.glob("*.zip")):
        pack = z.stem.replace("-kit", "").replace("-", "_")
        out = LIB / pack
        (out / "Textures").mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
            if pack.startswith("kaykit_"):   # another maker's layout and units (plan 19 Ext 3C)
                _foreign_pack(zf, pack, out, items)
                continue
            folder = next((n.rsplit("/", 1)[0] for n in names if n.lower().endswith(".glb")), None)
            if folder is None:
                continue
            for n in names:
                base = n.rsplit("/", 1)[-1]   # file names only: nothing in an archive can write outside the library
                if n.rsplit("/", 1)[0] == folder and base.lower().endswith(".glb"):
                    data = zf.read(n)
                    (out / base).write_bytes(data)
                    stem = base[:-4]
                    items.append({"id": f"{pack}/{stem}", "pack": pack, "name": stem, "file": f"{pack}/{base}",
                                  "size": _glb_size(data), "words": _words(stem)})
                elif n == f"{folder}/Textures/{base}" and base.lower().endswith(".png"):
                    (out / "Textures" / base).write_bytes(zf.read(n))
    CATALOG.write_text(json.dumps({"models": items}, ensure_ascii=False), encoding="utf-8")
    catalog.cache_clear()
    log.info("model library: %d models from %d packs", len(items), len({i["pack"] for i in items}))
    return {"models": len(items), "packs": sorted({i["pack"] for i in items})}


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    """id → model, or {} when the library is not there (scenes are then built from shapes, as before)."""
    try:
        return {m["id"]: m for m in json.loads(CATALOG.read_text(encoding="utf-8"))["models"]}
    except (OSError, ValueError, KeyError):
        return {}


def available() -> bool:
    return bool(catalog())


def pick(pattern: str, pack: str | None = None) -> list[str]:
    """Model ids whose name matches a pattern ("^tree_", "skyscraper"), from one pack or all, in a fixed order."""
    rx = re.compile(pattern, re.I)
    return sorted(i for i, m in catalog().items() if (pack is None or m["pack"] == pack) and rx.search(m["name"]))


# the nature models the sets dress outdoor places with, by group (the runtime picks from a group by the set's
# palette: autumn trees in an autumn forest, dark ones in a jungle, pines where pines grow)
NATURE_GROUPS = {
    "tree": r"^tree_(default|oak|detailed|fat|simple|tall|small|plateau|thin)$",
    "tree_fall": r"^tree_(default|oak|detailed|fat|simple|tall|plateau|thin)_fall$",
    "tree_dark": r"^tree_(default|oak|detailed|fat|simple|tall|plateau|thin)_dark$",
    "pine": r"^tree_pine(Round[A-F]|Tall[A-D]|Default[AB])$",
    "palm": r"^tree_palm(Bend|DetailedShort|DetailedTall|Tall|Short)?$",
    "rock": r"^stone_(large[A-F]|tall[A-J])$",   # grey stones (the "rock_" ones are earth mounds)
    "bush": r"^plant_bush(Detailed|Large|Small)?$",
    "flower": r"^flower_(purple|red|yellow)[A-C]$",
    "grass": r"^grass(_large|_leafs|_leafsLarge)?$",
    "mushroom": r"^mushroom_(red|tan)(Group|Tall)?$",
}
NO_NATURE = {"snow", "space", "planet", "underwater", "space_station"}   # their own look (snowy pines, other worlds)


# the story things (studio/anim3d/story.py LEXICON) that have a real model; the rest are built from shapes.
# (Lanterns, candles and fire keep their shapes: those give off real light.)
PROP_MODELS = {
    "banana": "food/banana", "apple": "food/apple", "coconut": "food/coconut", "cake": "food/cake-birthday",
    "egg": "food/egg", "honey": "food/honey", "icecream": "food/ice-cream", "box": "survival/box",
    "gift": "holiday/present-a-cube", "treasure": "pirate/chest", "coin": "platformer/coin-gold",
    "key": "platformer/key", "jewel": "platformer/jewel", "car": "car/taxi", "boat": "pirate/boat-row-small",
    "ghost": "graveyard/character-ghost",
}


def prop_model(name: str) -> str | None:
    """The library model for a story thing, or None (it is then built from shapes)."""
    mid = PROP_MODELS.get(name)
    return mid if mid and mid in catalog() else None


# the places built from library models (web/studio3d/sets.js): the models each one places
_SKY = ["city_commercial/building-skyscraper-" + k for k in "abcde"]
KIT_MODELS = {
    "downtown": _SKY + ["city_commercial/building-" + k for k in "jklmn"] + [
        "fantasy_town/fountain-round-detail", "city_roads/light-curved", "car/sedan", "car/taxi", "car/suv",
        "car/delivery", "holiday/bench", "furniture/pottedPlant"],
    "future_city": _SKY + ["space/craft_speederA", "space/craft_speederB", "space/craft_speederD", "space/craft_racer",
                           "space/hangar_roundGlass", "car/race-future", "city_roads/light-square"],
    "sky_world": ["platformer/block-grass-large", "platformer/block-grass-large-tall", "platformer/tree",
                  "platformer/flowers", "platformer/flowers-tall", "platformer/flag"],
    "airport": ["city_commercial/building-n", "city_commercial/building-k", "car/delivery", "car/delivery-flat",
                "car/cone", "city_roads/light-square", "survival/box"],
    "ship_deck": ["pirate/mast-ropes", "pirate/cannon", "pirate/barrel", "pirate/crate", "pirate/crate-bottles",
                  "pirate/chest", "pirate/flag-pirate-high"],
    "market": ["fantasy_town/stall", "fantasy_town/stall-green", "fantasy_town/stall-red", "fantasy_town/cart",
               "fantasy_town/cart-high", "city_commercial/detail-parasol-a", "city_commercial/detail-parasol-b"]
              + ["city_commercial/building-" + k for k in "abcdh"]
              + ["food/" + f for f in ("apple", "banana", "orange", "watermelon", "pumpkin", "cabbage", "grapes",
                                       "tomato", "carrot", "pineapple")],
    "mall": ["city_commercial/building-" + k for k in "abdgh"] + [
        "furniture/benchCushion", "furniture/pottedPlant", "furniture/plantSmall1", "furniture/lampSquareFloor",
        "fantasy_town/fountain-round-detail"],
    "castle_town": ["castle/tower-square", "castle/tower-square-roof", "castle/tower-hexagon-base",
                    "castle/tower-hexagon-roof", "castle/wall", "castle/gate", "castle/flag-banner-long",
                    "fantasy_town/fountain-round-detail", "fantasy_town/cart", "fantasy_town/lantern",
                    "fantasy_town/banner-red", "fantasy_town/stall-red"],
    "pirate_cove": ["pirate/ship-pirate-large", "pirate/palm-detailed-bend", "pirate/palm-detailed-straight",
                    "pirate/chest", "pirate/barrel", "pirate/structure-platform-dock", "pirate/rocks-sand-a",
                    "pirate/flag-pirate", "pirate/boat-row-small"],
}


# the vehicles that drive past in each town (web/studio3d/life.js TRAFFIC; roadmap Step 1)
_CARS = ["car/sedan", "car/taxi", "car/suv", "car/van", "car/hatchback-sports", "car/delivery", "car/police"]
TRAFFIC = {
    "downtown": _CARS, "city_street": _CARS, "bus_stop": _CARS,
    "highway": ["car/truck", "car/delivery", "car/garbage-truck"] + _CARS,
    "village": ["car/tractor", "fantasy_town/cart"],
    "future_city": ["space/craft_speederA", "space/craft_speederB", "space/craft_speederD"],
}


def world_set(kit: str, indoor: bool) -> dict[str, list[str]]:
    """The model groups for a set: its own models (the places made from the library) and, outdoors, the nature
    groups. {} (other worlds, or no library) leaves the set built from shapes as before."""
    if not available():
        return {}
    out = {"kit": [i for i in KIT_MODELS.get(kit, []) if i in catalog()]} if kit in KIT_MODELS else {}
    if not indoor and kit not in NO_NATURE:
        out.update({g: pick(rx, "nature") for g, rx in NATURE_GROUPS.items()})
    if not indoor and kit in TRAFFIC:   # vehicles that drive past (life.js)
        out["traffic"] = [i for i in TRAFFIC[kit] if i in catalog()]
    return out


def spec_models(ids) -> list[dict]:
    """What the runtime needs to load a list of models: id, file and size."""
    c = catalog()
    return [{"id": i, "file": c[i]["file"], "size": c[i]["size"]} for i in sorted(set(ids)) if i in c]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(unpack())
