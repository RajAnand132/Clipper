"""Real photo skies and real ground and floor surfaces for the 3D scenes (plan 20 part I, Step 6; 2 December).

All from Poly Haven (polyhaven.com, CC0: free for any use, no credit needed), downloaded once by
`python -m studio.fetch_assets photoreal` into the data folder:

  <data>/assets/skies/<id>.jpg           a sky photo all the way round (4096 x 2048), made smaller from Poly Haven's
                                         tone-mapped picture; skies.json says, for each one, where its sun is, how
                                         bright it is and the colour along its horizon (measured once, here)
  <data>/assets/surfaces/<id>/diff.jpg   a ground or floor surface (1K): its colours, its bumps (nor.jpg) and how
                                         shiny it is (rough.jpg); surfaces.json says how big one tile is in metres
                                         and its average colour

The scene keeps its own light (sun, sky light, fog: tuned per time of day and weather), so only what is seen gets
real: the sky behind (matched to the scene's brightness, its sun turned to where the scene's sun is, melting into the
scene's fog at the horizon) and the ground or floor (the place keeps its own colour; the surface adds the real
detail: grass blades, leaves, sand, planks, tiles). Same place, time and weather: the same sky.

Used only in the film look ("cinematic"); the toon look, the studio, space, underwater and horror's dark scenes stay
as they were. Without the download, everything stays as it was."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from studio import config

ROOT = config.DATA_DIR / "assets"
SKY_DIR = ROOT / "skies"
SURF_DIR = ROOT / "surfaces"
SKY_URL = "https://dl.polyhaven.org/file/ph-assets/HDRIs/extra/Tonemapped%20JPG/{}.jpg"
SURF_URL = "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{0}/{0}_{1}_1k.jpg"
INFO_URL = "https://api.polyhaven.com/info/{}"
FILES_URL = "https://api.polyhaven.com/files/{}"

# the skies, by the scene's time of day and weather ("puresky": only sky, no land; the scene has its own ground)
SKIES = {
    "dawn": ["qwantani_dawn_puresky", "qwantani_sunrise_puresky", "syferfontein_0d_clear_puresky"],
    "morning": ["qwantani_morning_puresky", "qwantani_mid_morning_puresky", "syferfontein_18d_clear_puresky",
                "rustig_koppie_puresky"],
    "noon": ["qwantani_noon_puresky", "kloofendal_48d_partly_cloudy_puresky", "kloppenheim_05_puresky",
             "sunflowers_puresky", "farm_field_puresky", "kloofendal_43d_clear_puresky"],
    "golden": ["qwantani_late_afternoon_puresky", "lonely_road_afternoon_puresky", "qwantani_afternoon_puresky"],
    "dusk": ["qwantani_sunset_puresky", "qwantani_dusk_2_puresky", "belfast_sunset_puresky", "kloppenheim_06_puresky"],
    "night": ["qwantani_night_puresky", "kloppenheim_02_puresky", "qwantani_moonrise_puresky"],
    "overcast": ["kloofendal_overcast_puresky", "overcast_soil_puresky", "mud_road_puresky"],
    "overcast_evening": ["kloppenheim_01_puresky"],
    "overcast_night": ["kloppenheim_07_puresky"],
    "fog": ["kloofendal_misty_morning_puresky", "kloofendal_28d_misty_puresky"],
    "snow": ["snow_field_puresky", "snow_field_2_puresky"],
}

# the surfaces, by kind (two or three of each, so places of the same kind are not all alike)
SURFACES = {
    "grass": ["grass_ground", "forrest_ground_01", "leafy_grass"],
    "leaves": ["forest_floor", "dry_decay_leaves"],
    "jungle": ["forest_leaves_02", "leaves_forest_ground"],
    "dirt": ["dirt_floor"],
    "dry": ["dry_ground_01", "withered_grass"],
    "mud": ["brown_mud_leaves_01"],
    "sand": ["coast_sand_01", "dense_sand"],
    "desert": ["sand_01"],
    "snow": ["snow_02", "snow_01"],
    "rock": ["rock_ground", "rocky_terrain"],
    "cobble": ["cobblestone_floor_01"],
    "asphalt": ["asphalt_02"],
    "concrete": ["concrete_floor_02", "concrete_pavers"],
    "stone": ["red_sandstone_pavement"],
    "wood": ["wood_floor_worn", "oak_wood_planks"],
    "parquet": ["herringbone_parquet"],
    "tiles": ["floor_tiles_06", "large_floor_tiles_02"],
    "white_tiles": ["long_white_tiles"],
    "terrazzo": ["terrazzo_tiles"],
}

# the ground outdoors, by set (sets.js kits and the older worlds in runtime.js); a set not here keeps its plain ground
GROUND = {
    "forest_green": "grass", "forest_autumn": "leaves", "night": "grass", "village": "grass", "beach": "sand",
    "snow": "snow", "stadium": "grass", "farm": "grass", "temple": "stone", "palace": "stone", "ruins": "dry",
    "ghat": "stone", "bazaar": "dirt", "city_street": "asphalt", "highway": "dry", "station": "concrete",
    "mountain": "rock", "desert": "desert", "river": "grass", "rooftop": "concrete", "playground": "grass",
    "garden": "grass", "lake": "grass", "waterfall": "grass", "jungle": "jungle", "field": "grass", "haveli": "stone",
    "mela": "dirt", "castle": "grass", "haunted_house": "mud", "graveyard": "mud", "bus_stop": "concrete",
    "downtown": "concrete", "airport": "asphalt", "market": "cobble", "castle_town": "cobble", "pirate_cove": "sand",
}
# the floor of a room (sets.js walls()), by set
FLOOR = {"school": "terrazzo", "hospital": "white_tiles", "kitchen": "tiles", "bedroom": "wood", "office": "parquet",
         "cafe": "wood", "library": "parquet", "lab": "white_tiles"}
NO_SKY = {"studio_plain", "space", "space_station", "planet", "underwater", "sky_world", "future_city"}


def _read(f: Path) -> dict:
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def skies() -> dict:
    """{id: {"file", "sun_u", "sun_v", "lum", "horizon", "top"}} for the skies on this computer."""
    return {k: v for k, v in _read(SKY_DIR / "skies.json").items() if (SKY_DIR / v.get("file", "")).is_file()}


def surfaces() -> dict:
    """{id: {"size", "avg"}} for the surfaces on this computer."""
    return {k: v for k, v in _read(SURF_DIR / "surfaces.json").items() if (SURF_DIR / k / "diff.jpg").is_file()}


def all_skies() -> list[str]:
    return sorted({s for ids in SKIES.values() for s in ids})


def all_surfaces() -> list[str]:
    return sorted({s for ids in SURFACES.values() for s in ids})


def missing() -> list[str]:
    """What is not downloaded (and prepared) yet."""
    have_sky, have_surf = skies(), surfaces()
    return [s for s in all_skies() if s not in have_sky] + [s for s in all_surfaces() if s not in have_surf]


def _pick(ids: list[str], have: dict, *key) -> str | None:
    ok = [i for i in ids if i in have]
    if not ok:
        return None
    return ok[int(hashlib.md5("|".join(str(k) for k in key).encode("utf-8")).hexdigest()[:8], 16) % len(ok)]


def sky_group(time: str, weather: str) -> str:
    """Which list of skies fits the time of day and weather."""
    night = time in ("night", "midnight")
    evening = time in ("dusk", "golden", "dawn")
    if weather in ("overcast", "rain", "storm"):
        return "overcast_night" if night else "overcast_evening" if evening else "overcast"
    if weather == "fog":
        return "overcast_night" if night else "fog"
    if weather == "snow":
        return "overcast_night" if night else "snow"
    return "night" if night else time if time in SKIES else "morning"


def pick(world: dict) -> dict:
    """What a scene's world gets: {"sky": {...}, "ground": {...}, "floor": {...}}, each only when it fits the place
    and is on this computer. The same place, time and weather always get the same sky and surfaces."""
    out: dict = {}
    preset = str(world.get("preset") or "")
    seed = world.get("seed") or world.get("place") or preset
    mood = world.get("mood") or "day"
    from studio.anim3d import sets
    if preset not in sets.INDOOR and preset not in NO_SKY and mood not in ("dark", "space"):
        have = skies()
        sid = _pick(SKIES[sky_group(str(world.get("time") or ""), str(world.get("weather") or "clear"))], have,
                    seed, world.get("time"), world.get("weather"))
        if sid:
            out["sky"] = {"id": sid, "url": f"/skies/{have[sid]['file']}",
                          **{k: have[sid][k] for k in ("sun_u", "sun_v", "lum", "horizon", "top")}}
    have_s = surfaces()
    for where, table in (("ground", GROUND), ("floor", FLOOR)):
        kind = table.get(preset)
        sid = _pick(SURFACES.get(kind, []), have_s, seed, where) if kind else None
        if sid:
            out[where] = {"id": sid, "url": f"/surfaces/{sid}/", "size": have_s[sid]["size"], "avg": have_s[sid]["avg"]}
    return out


# ---------------------------------------------------------------- preparing the downloads (fetch_assets photoreal)
def prepare_sky(src: Path, sid: str) -> dict:
    """A downloaded sky photo made 4096 x 2048 and measured: where its sun is (the brightest spot, as a place on
    the picture: u round, v down), how bright it is (linear, 0..1) and the colours of its horizon and its top."""
    import numpy as np
    from PIL import Image, ImageFilter
    Image.MAX_IMAGE_PIXELS = None   # (the photos are 16K wide: our own downloads, not anyone's upload)
    im = Image.open(src)
    im.draft("RGB", (4096, 2048))   # a JPEG opens straight at a quarter or an eighth of its size: little memory
    im = im.convert("RGB").resize((4096, 2048), Image.LANCZOS)
    SKY_DIR.mkdir(parents=True, exist_ok=True)
    out = SKY_DIR / f"{sid}.jpg"
    im.save(out.with_suffix(".part.jpg"), quality=88, optimize=True)
    out.with_suffix(".part.jpg").replace(out)
    small = np.asarray(im.resize((512, 256), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    lin = np.where(small <= 0.04045, small / 12.92, ((small + 0.055) / 1.055) ** 2.4)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    upper = lum[:128]
    v, u = np.unravel_index(int(np.argmax(upper)), upper.shape)
    hex_of = lambda rgb: "#" + "".join(f"{int(max(0, min(255, round(c * 255)))):02x}" for c in rgb)  # noqa: E731
    return {"file": out.name, "sun_u": round((u + 0.5) / 512, 4), "sun_v": round((v + 0.5) / 256, 4),
            "lum": round(float(upper[8:].mean()), 4), "horizon": hex_of(small[112:128].reshape(-1, 3).mean(0)),
            "top": hex_of(small[8:40].reshape(-1, 3).mean(0))}


def prepare_surface(folder: Path, size_m: float) -> dict:
    """A downloaded surface measured: its average colour (linear, so the runtime can keep the place's own colour)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(folder / "diff.jpg").convert("RGB").resize((64, 64)), dtype=np.float32) / 255.0
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return {"size": round(float(size_m), 2), "avg": [round(float(c), 4) for c in lin.reshape(-1, 3).mean(0)]}


def fetch(download) -> None:
    """Download and prepare whatever is missing. `download(url, dest)` is fetch_assets' safe download."""
    import httpx
    sky_index = _read(SKY_DIR / "skies.json")
    for sid in all_skies():
        if sid in sky_index and (SKY_DIR / sky_index[sid]["file"]).is_file():
            continue
        print(f"  sky {sid}", flush=True)
        tmp = SKY_DIR / "_download" / f"{sid}.jpg"
        download(SKY_URL.format(sid), tmp)
        sky_index[sid] = prepare_sky(tmp, sid)
        tmp.unlink(missing_ok=True)
        (SKY_DIR / "skies.json").write_text(json.dumps(sky_index, indent=1), encoding="utf-8")
    try:
        (SKY_DIR / "_download").rmdir()
    except OSError:
        pass
    surf_index = _read(SURF_DIR / "surfaces.json")
    for sid in all_surfaces():
        if sid in surf_index and (SURF_DIR / sid / "diff.jpg").is_file():
            continue
        print(f"  surface {sid}", flush=True)
        folder = SURF_DIR / sid
        files = {}
        try:   # each surface's own file addresses (their names differ from surface to surface)
            files = httpx.get(FILES_URL.format(sid), headers={"User-Agent": "Mozilla/5.0 (PeakCut asset fetcher)"},
                              timeout=30).json()
        except Exception:  # noqa: BLE001  (the usual names instead)
            pass
        for ours, theirs, usual in (("diff", ("Diffuse", "diff"), "diff"), ("nor", ("nor_gl",), "nor_gl"),
                                    ("rough", ("Rough", "rough", "arm"), "rough")):
            url = next((files[k]["1k"]["jpg"]["url"] for k in theirs
                        if isinstance(files.get(k), dict) and "jpg" in (files[k].get("1k") or {})), None)
            if (folder / f"{ours}.jpg").is_file():
                continue
            try:
                download(url or SURF_URL.format(sid, usual), folder / f"{ours}.jpg")
            except Exception:  # noqa: BLE001  (bumps or shine missing: the colours alone still work)
                if ours == "diff":
                    raise
        size = 2.5
        try:   # how big one tile is (Poly Haven gives it in millimetres)
            dims = httpx.get(INFO_URL.format(sid), headers={"User-Agent": "Mozilla/5.0 (PeakCut asset fetcher)"},
                             timeout=30).json().get("dimensions") or []
            size = max(0.5, min(12.0, float(dims[0]) / 1000.0)) if dims else size
        except Exception:  # noqa: BLE001  (a usual size instead)
            pass
        surf_index[sid] = prepare_surface(folder, size)
        SURF_DIR.mkdir(parents=True, exist_ok=True)
        (SURF_DIR / "surfaces.json").write_text(json.dumps(surf_index, indent=1), encoding="utf-8")
