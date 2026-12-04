"""Persistent Character Vault and Episodic Memory Engine for PeakCut/Clipper.
Maintains ongoing Shows, Series, Character visual anchors, and Episode history
so the AI maintains 100% narrative and character continuity across episodes.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from studio import config

SERIES_DIR = config.DATA_DIR / "series"


def _slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", slug) or f"series-{int(time.time())}"


def _ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_json(file_path: Path, default=None):
    if not file_path.is_file():
        return default
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(file_path: Path, data):
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temp = file_path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(file_path)


def _guess_format(data: dict) -> str:
    from studio import formats
    return formats.guess(data.get("genre", ""), data.get("visual_style", ""))


# ---------------------------------------------------------------- Series Management

def list_series() -> list[dict]:
    """Lists all registered series profiles with summary stats."""
    _ensure_dir(SERIES_DIR)
    results = []
    for d in sorted(SERIES_DIR.iterdir()):
        if d.is_dir():
            s_file = d / "series.json"
            data = _load_json(s_file)
            if data and "id" in data:
                episodes = data.get("episodes", [])
                locs = data.get("locations", [])
                chars = data.get("characters", [])
                loc_dir = d / "locations"
                cover_loc = next((l.get("id") for l in locs if l.get("id") and loc_dir.is_dir() and any(loc_dir.glob(f"{l['id']}*.jpg"))), None)
                if not cover_loc:
                    cover_loc = next((l.get("id") for l in locs if l.get("id")), None)
                results.append({
                    "id": data["id"],
                    "title": data.get("title", d.name),
                    "genre": data.get("genre", "3D Animation"),
                    "format": data.get("format") or _guess_format(data),
                    "visual_style": data.get("visual_style", "3D Pixar CGI"),
                    "default_language": data.get("default_language", "en"),
                    "aspect_ratio": data.get("aspect_ratio", "16:9"),
                    "characters_count": len(chars),
                    "locations_count": len(locs),
                    "cast_avatars": [c.get("id") for c in chars[:4] if c.get("id")],
                    "cover_location": cover_loc,
                    "episodes_count": len(episodes),
                    "latest_episode": episodes[-1] if episodes else None,
                    "updated_at": data.get("updated_at", "")
                })
    return results


# a free AI's answer pasted as it is ("EPISODE 2 / Title: ... / Story: ..."): read into its title and story
_PASTED_TITLE = re.compile(r"(?:^|\n|EPISODE\s*\d+\s*)[ \t*#]*(?:Title|TITLE|नाम)\s*(?:\([^)]{0,20}\))?\s*:\s*(.+?)\s*"
                           r"(?=(?:^|\n|\s)[ \t*#]*(?:Story|STORY|कहानी)\s*(?:\([^)]{0,20}\))?\s*:)", re.S)
_PASTED_STORY = re.compile(r"(?:^|\n|\s)[ \t*#]*(?:Story|STORY|कहानी)\s*(?:\([^)]{0,20}\))?\s*:\s*(.+)$", re.S)


def split_pasted(title: str, premise: str) -> tuple[str, str, bool]:
    """A story that still has the free AI's headings in it (Title: ... Story: ...): its own title and the story
    alone. Returns (title, premise, was it a pasted answer)."""
    t, s = _PASTED_TITLE.search(premise or ""), _PASTED_STORY.search(premise or "")
    if t and s and t.start() < s.start() and t.group(1).strip() and s.group(1).strip():
        return t.group(1).strip().strip("*\"' ")[:100], s.group(1).strip(), True
    return title, premise, False


def clean_plan(raw) -> list[dict]:
    """Planned episodes made safe: [{num (1, 2...), title, premise, full, used}], one per episode number, in order.
    full: the premise is a whole episode story (not just a one-line idea still to grow); an old plan without the mark
    counts as full when its story is long. used: the episode with this number was written from this idea."""
    out: dict = {}
    for x in raw if isinstance(raw, list) else []:
        if not isinstance(x, dict):
            continue
        try:
            n = int(x.get("num") or 0)
        except (TypeError, ValueError):
            continue
        title, premise = str(x.get("title") or "").strip()[:100], str(x.get("premise") or "").strip()[:6000]
        title, premise, pasted = split_pasted(title, premise)
        if 1 <= n <= 500 and (title or premise):
            full = True if pasted else bool(x.get("full")) if "full" in x else len(premise) >= 300
            out[n] = {"num": n, "title": title, "premise": premise, "full": full, "used": bool(x.get("used"))}
    return [out[n] for n in sorted(out)][:100]


def get_series(series_id: str) -> dict | None:
    """Returns the full series record, including character vault and episode logs."""
    s_file = SERIES_DIR / series_id / "series.json"
    data = _load_json(s_file)
    if not data:
        return None
    # Normalize characters if any id is missing
    chars = data.get("characters", [])
    changed = False
    for c in chars:
        if not c.get("id"):
            c["id"] = _slugify(c.get("name", "character"))
            changed = True
        if not c.get("avatar_url"):
            c["avatar_url"] = f"/api/series/{series_id}/characters/{c['id']}/avatar.jpg"
            changed = True
    if changed:
        _save_json(s_file, data)
    return data


def create_series(
    title: str,
    genre: str = "3D Cartoon Adventure",
    visual_style: str = "high-gloss 3D Pixar toy CGI, octane render, soft volumetric lighting, vibrant primary colors, 8k",
    aspect_ratio: str = "16:9",
    default_language: str = "en",
    characters: list[dict] | None = None,
    series_id: str | None = None,
    format: str = "",
    brief: str = ""
) -> dict:
    """Creates a new ongoing series workspace."""
    sid = series_id or _slugify(title)
    s_dir = _ensure_dir(SERIES_DIR / sid)
    s_file = s_dir / "series.json"
    
    existing = _load_json(s_file)
    if existing:
        return existing

    # Ensure each character has an id and avatar_url
    norm_chars = []
    for c in (characters or []):
        cid = c.get("id") or _slugify(c.get("name", "character"))
        norm_c = dict(c)
        norm_c["id"] = cid
        norm_c["avatar_url"] = f"/api/series/{sid}/characters/{cid}/avatar.jpg"
        norm_chars.append(norm_c)

    record = {
        "id": sid,
        "title": title.strip(),
        "genre": genre.strip(),
        "format": format or _guess_format({"genre": genre, "visual_style": visual_style}),
        "visual_style": visual_style.strip(),
        "default_language": default_language.strip().lower() or "en",
        "aspect_ratio": aspect_ratio if aspect_ratio in ("16:9", "9:16") else "16:9",
        "characters": norm_chars,
        "brief": (brief or "").strip()[:8000],   # the creator's own idea, story and characters, followed by every episode
        "episodes": [],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }
    _save_json(s_file, record)
    return record


def update_series(series_id: str, updates: dict) -> dict | None:
    """Updates high-level settings for a series (language, title, genre, style)."""
    series = get_series(series_id)
    if not series:
        return None
    allowed = ["title", "genre", "visual_style", "default_language", "aspect_ratio", "format", "format_overrides", "brief",
               "look", "recipe", "continuity", "caption_script", "caption_font",
               "tune_instrument", "planned_episodes"]   # planned_episodes: [{num, title, premise}], the episodes the owner planned (their own idea, or a pasted plan), shown in the AI Pitches tab until made   # tune_instrument: the instrument the show's tune is played on (studio/instruments.py)   # caption_font: a Hindi show's caption font (render.HINDI_FONTS)   # caption_script: "native" (Hindi letters) or "roman" (Hinglish)   # continuity: "arc" (episodes follow each other) or "standalone"   # look: "real" (the film finish) or "toon"; recipe: the 6 choices (studio/recipes.py)
    for k in allowed:
        if k in updates:
            series[k] = updates[k]
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return series


# ---------------------------------------------------------------- Character Vault

def add_character(series_id: str, character: dict) -> dict | None:
    """Adds a character to the persistent character vault for this series."""
    series = get_series(series_id)
    if not series:
        return None
    
    char_id = character.get("id") or _slugify(character.get("name", "character"))
    chars = series.setdefault("characters", [])
    
    # Check if character already exists
    for i, c in enumerate(chars):
        if c.get("id") == char_id:
            chars[i].update(character)
            series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            _save_json(SERIES_DIR / series_id / "series.json", series)
            return chars[i]
            
    char_record = {
        "id": char_id,
        "name": character.get("name", "Unnamed"),
        "species": character.get("species", "Character"),
        "visual_anchor": character.get("visual_anchor", ""),
        "voice_id": character.get("voice_id", "en-US-ChristopherNeural"),
        "personality": character.get("personality", ""),
        "avatar_url": f"/api/series/{series_id}/characters/{char_id}/avatar.jpg"
    }
    # voice casting and 3D look; added_for = {"ep", "set"}: brought in while making that episode from that set of
    # pitches (deleting the set before the episode is finished takes the character away again)
    for extra in ("voice_rate", "voice_pitch", "toon", "model_3d", "look_seed", "look_history", "added_for"):
        if character.get(extra) is not None:
            char_record[extra] = character[extra]
    chars.append(char_record)
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return char_record


def remove_character(series_id: str, char_id: str) -> bool:
    """Takes a character out of the vault, with its portrait."""
    series = get_series(series_id)
    if not series:
        return False
    chars = series.get("characters") or []
    keep = [c for c in chars if c.get("id") != char_id]
    if len(keep) == len(chars):
        return False
    series["characters"] = keep
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    (SERIES_DIR / series_id / "characters" / f"{char_id}.jpg").unlink(missing_ok=True)
    return True


def rename_character(series_id: str, char_id: str, name: str) -> dict | None:
    """Gives a character a new name (3 December). The id, portrait, look and voice stay; the old name is kept in
    "aka" so scripts already written with it still find the same character. Raises ValueError for a name that is
    empty or already another character's."""
    series = get_series(series_id)
    if not series:
        return None
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:40]
    if not name:
        raise ValueError("Write a name")
    chars = series.get("characters") or []
    me = next((c for c in chars if c.get("id") == char_id), None)
    if not me:
        return None
    for c in chars:
        if c is not me and name.lower() in {str(c.get("name") or "").lower(), str(c.get("name_hi") or "").lower()}:
            raise ValueError(f"{c.get('name')} already has that name")
    old = str(me.get("name") or "").strip()
    if old and old != name:
        aka = [a for a in me.get("aka") or [] if a.lower() != name.lower()]
        if old.lower() not in {a.lower() for a in aka}:
            aka.append(old)
        me["aka"] = aka[-6:]
    me["name"] = name
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return me


def get_character_vault(series_id: str) -> list[dict]:
    """Returns all registered characters for this series."""
    series = get_series(series_id)
    return series.get("characters", []) if series else []


# ---------------------------------------------------------------- Episode History & Continuity

def add_episode(series_id: str, episode_data: dict) -> dict | None:
    """Logs a new episode (draft or completed) to the series history."""
    series = get_series(series_id)
    if not series:
        return None
    
    episodes = series.setdefault("episodes", [])
    ep_num = episode_data.get("episode_num") or (len(episodes) + 1)
    
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    ep_record = {
        "episode_num": ep_num,
        "title": episode_data.get("title", f"Episode {ep_num}"),
        "summary": episode_data.get("summary", ""),
        "unresolved_hook": episode_data.get("unresolved_hook", ""),
        "story_threads": episode_data.get("story_threads"),   # open threads, rivalries, standings after it
        "pitch": episode_data.get("pitch"),   # the pitch it was made from (studio/pitch_store.py)
        "featured_characters": episode_data.get("featured_characters", []),
        "status": episode_data.get("status", "draft"),  # draft, approved, rendering, completed
        "script": episode_data.get("script", []),
        "duration": episode_data.get("duration", 0),
        "video_file": episode_data.get("video_file", ""),
        "created_at": episode_data.get("created_at") or now_iso,
        "updated_at": now_iso
    }
    # extras kept when given: the format, the short, and how long it took to make (in total and per step)
    for extra in ("format", "short_file", "render_seconds", "render_steps", "narrative_walkthrough", "shape"):
        if episode_data.get(extra) is not None:
            ep_record[extra] = episode_data[extra]

    # Update existing episode if present
    for i, ep in enumerate(episodes):
        if ep.get("episode_num") == ep_num:
            if ep.get("created_at"):
                ep_record["created_at"] = ep["created_at"]
            episodes[i].update(ep_record)
            series["updated_at"] = now_iso
            _save_json(SERIES_DIR / series_id / "series.json", series)
            return episodes[i]
            
    episodes.append(ep_record)
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return ep_record


def get_episode(series_id: str, ep_num: int) -> dict | None:
    """Returns a specific episode by number."""
    series = get_series(series_id)
    if not series:
        return None
    for ep in series.get("episodes", []):
        if ep.get("episode_num") == ep_num:
            return ep
    return None


def update_episode(series_id: str, ep_num: int, updates: dict) -> dict | None:
    """Updates metadata (title, summary, hook) for an existing episode."""
    series = get_series(series_id)
    if not series:
        return None
    episodes = series.setdefault("episodes", [])
    for ep in episodes:
        if ep.get("episode_num") == ep_num:
            for k in ["title", "summary", "unresolved_hook"]:
                if k in updates and updates[k] is not None:
                    ep[k] = str(updates[k]).strip()
            ep["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            _save_json(SERIES_DIR / series_id / "series.json", series)
            return ep
    return None


def delete_series(series_id: str) -> bool:
    """Permanently deletes a series folder and all its episodes/characters."""
    import shutil
    s_dir = SERIES_DIR / series_id
    if s_dir.is_dir():
        shutil.rmtree(s_dir, ignore_errors=True)
        return True
    return False


def delete_episode(series_id: str, ep_num: int) -> bool:
    """Deletes an episode and its rendered media assets from a series."""
    import shutil
    series = get_series(series_id)
    if not series:
        return False
    episodes = series.setdefault("episodes", [])
    before_len = len(episodes)
    series["episodes"] = [ep for ep in episodes if ep.get("episode_num") != ep_num]
    if len(series["episodes"]) == before_len:
        return False
    
    # Remove rendered episode media files if they exist
    ep_dir = SERIES_DIR / series_id / "episodes" / f"ep_{ep_num:03d}"
    if ep_dir.is_dir():
        shutil.rmtree(ep_dir, ignore_errors=True)
        
    series["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return True


def get_continuity_context(series_id: str) -> dict:
    """Aggregates series lore, character roster, and past episode arcs
    specifically formatted for Gemini to analyze before writing the next episode."""
    series = get_series(series_id)
    if not series:
        return {}
    
    episodes = series.get("episodes", [])
    past_summaries = []
    for ep in episodes:
        past_summaries.append({
            "episode_num": ep.get("episode_num"),
            "title": ep.get("title"),
            "summary": ep.get("summary"),
            "unresolved_hook": ep.get("unresolved_hook"),
            # the story's shape (storyteller.EPISODE_SHAPES), so the next episode takes a different one
            "shape": ep.get("shape") or ((ep.get("pitch") or {}).get("shape") if isinstance(ep.get("pitch"), dict) else "") or ""
        })
        
    latest_hook = episodes[-1].get("unresolved_hook", "") if episodes else ""
    
    return {
        "series_id": series.get("id"),
        "title": series.get("title"),
        "genre": series.get("genre"),
        "format": series.get("format") or _guess_format(series),
        "visual_style": series.get("visual_style"),
        "default_language": series.get("default_language", "en"),
        "aspect_ratio": series.get("aspect_ratio", "16:9"),
        "characters": series.get("characters", []),
        "past_episodes": past_summaries,
        "latest_unresolved_hook": latest_hook,
        # the story so far: the threads left by the latest episode that recorded them
        "continuity": series.get("continuity") or "arc",
        "story_threads": next((e["story_threads"] for e in reversed(episodes) if isinstance(e.get("story_threads"), dict)), None),
        "brief": series.get("brief", ""),
        "locations": [loc.get("name") for loc in series.get("locations", []) or []],
        # the same places with what each is like and what stands there (its design), for pitches and scripts
        "places": [{"name": loc.get("name"), "about": str(loc.get("description") or "")[:200],
                    "things": [str(i.get("thing") or "") for i in ((loc.get("design") or {}).get("items") or [])
                               if i.get("thing")][:6]}
                   for loc in series.get("locations", []) or [] if loc.get("name")],
        "next_episode_num": _next_ep(series_id, len(episodes) + 1)
    }


def _next_ep(series_id: str, fallback: int) -> int:
    """The number the next episode gets, after the ones being made or queued too (studio/episode_queue.py)."""
    try:
        from studio import episode_queue
        return episode_queue.next_episode_number(series_id)
    except Exception:  # noqa: BLE001
        return fallback



# ---------------------------------------------------------------- Location Vault (places of the series)

def _loc_id(name: str) -> str:
    return _slugify(str(name or "place"))[:60]


def _loose_place(name: str) -> str:
    """A place name with what doesn't change the place left out: case, "the", "'s", brackets and punctuation
    ("The Old Banyan Tree" = "old banyan tree"; "Gullu's House" = "gullu house"). Hindi letters are kept whole."""
    t = str(name or "").lower().replace("’", "'")
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"'s\b", "", t)
    t = re.sub(r"[^\w\sऀ-ॿ]", " ", t)
    return " ".join(w for w in t.split() if w not in ("the", "a", "an"))


def find_location(series: dict, name: str) -> dict | None:
    """The saved place with this name (or a name it had before). A name written a little differently ("Gullu's
    House", "the old banyan tree") or one of the words its design keeps for it (English and Hindi) finds it too."""
    key = _loc_id(name)
    locs = series.get("locations", []) or []
    for loc in locs:
        if key in [loc.get("id"), _loc_id(loc.get("name", ""))] + [_loc_id(a) for a in loc.get("aliases", [])]:
            return loc
    loose = _loose_place(name)
    if not loose:
        return None
    for loc in locs:
        # a design's words count only when they name the place ("old banyan tree", "हाट बाज़ार"): a single word
        # like "boat" or "stairs" is something seen there, and must not pull another place into this one
        words = [w for w in ((loc.get("design") or {}).get("words") or []) if len(_loose_place(w).split()) >= 2]
        names = [loc.get("name", ""), *(loc.get("aliases") or []), *words]
        if loose in {_loose_place(n) for n in names if n}:
            return loc
    return None


def register_location(series_id: str, loc: dict) -> dict | None:
    """Remember a place the first time a scene uses it (an existing place, maybe fixed by the user, is kept)."""
    series = get_series(series_id)
    if not series or not str(loc.get("name") or "").strip():
        return None
    have = find_location(series, loc["name"])
    if have:
        # a place the owner never fixed follows the better set the reader now finds (its layout stays)
        if not have.get("edited") and loc.get("kit") and loc.get("kit") != have.get("kit"):
            have["kit"] = loc["kit"]
            _save_json(SERIES_DIR / series_id / "series.json", series)
        return have
    rec = {"id": _loc_id(loc["name"]), "name": str(loc["name"]).strip()[:80], "kit": loc.get("kit", ""),
           "era": loc.get("era", ""), "culture": loc.get("culture", ""), "seed": int(loc.get("seed") or 0),
           "landmarks": list(loc.get("landmarks") or [])[:6], "aliases": [],
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    series.setdefault("locations", []).append(rec)
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return rec


def save_location_design(series_id: str, name: str, design: dict) -> dict | None:
    """Keep the design of a new kind of place (one no set kit fits: studio/anim3d/places.py): its base set and the
    things that dress it. The place is remembered first if it is new; a set the owner fixed is kept."""
    loc = register_location(series_id, {"name": name, "kit": design.get("base", "")})
    series = get_series(series_id)
    if not loc or not series:
        return None
    for rec in series.get("locations", []) or []:
        if rec.get("id") == loc.get("id"):
            rec["design"] = design
            if not rec.get("edited"):
                rec["kit"] = design.get("base", rec.get("kit", ""))
            _save_json(SERIES_DIR / series_id / "series.json", series)
            return rec
    return None


def save_prop(series_id: str, prop: dict) -> dict | None:
    """Add a thing to the series' Prop Vault, or update the one with the same id (studio/anim3d/props.py)."""
    series = get_series(series_id)
    if not series or not prop.get("id"):
        return None
    props = series.setdefault("props", [])
    for i, p in enumerate(props):
        if p.get("id") == prop["id"]:
            props[i] = {**p, **prop}
            break
    else:
        props.append(dict(prop, created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return prop


def delete_prop(series_id: str, prop_id: str) -> bool:
    series = get_series(series_id)
    if not series:
        return False
    before = len(series.get("props") or [])
    series["props"] = [p for p in series.get("props") or [] if p.get("id") != prop_id]
    if len(series["props"]) == before:
        return False
    _save_json(SERIES_DIR / series_id / "series.json", series)
    return True


def delete_location(series_id: str, loc_id: str) -> bool:
    """Remove a place from the series' Location Vault, with its pictures. Episodes already made keep their look;
    a scene that names the place later simply makes it again."""
    series = get_series(series_id)
    if not series:
        return False
    locs = series.get("locations", []) or []
    keep = [x for x in locs if x.get("id") != loc_id]
    if len(keep) == len(locs):
        return False
    series["locations"] = keep
    _save_json(SERIES_DIR / series_id / "series.json", series)
    pics = SERIES_DIR / series_id / "locations"
    if pics.is_dir():
        for f in pics.glob(f"{loc_id}_*.jpg"):
            f.unlink(missing_ok=True)
    return True


def update_location(series_id: str, loc_id: str, updates: dict) -> dict | None:
    """Rename a place, change its set, era or culture, or give it a new layout."""
    series = get_series(series_id)
    if not series:
        return None
    for loc in series.get("locations", []) or []:
        if loc.get("id") == loc_id:
            if updates.get("previous_layout"):
                hist = loc.get("layout_history") or []
                if hist:
                    prev = hist.pop()
                    for k in ("seed", "kit", "era", "culture", "description"):
                        if k in prev:
                            loc[k] = prev[k]
                    loc["layout_history"] = hist
                    _save_json(SERIES_DIR / series_id / "series.json", series)
                return loc
            if updates.get("new_layout"):
                hist = loc.setdefault("layout_history", [])
                hist.append({k: loc.get(k, "") for k in ("seed", "kit", "era", "culture", "description")})
                if len(hist) > 10:
                    loc["layout_history"] = hist[-10:]
            new_name = str(updates.get("name") or "").strip()
            if new_name and new_name != loc["name"]:
                loc.setdefault("aliases", []).append(loc["name"])   # scenes that use the old name still find it
                loc["name"] = new_name[:80]
            for k in ("kit", "era", "culture"):
                if updates.get(k):
                    loc[k] = str(updates[k])[:40]
            if "description" in updates and updates["description"] is not None:
                loc["description"] = str(updates["description"]).strip()[:400]
            loc["edited"] = True          # the owner's choice: never changed by the reader again
            if updates.get("new_layout"):
                loc["seed"] = int(time.time() * 1000) % 2_000_000_000
            _save_json(SERIES_DIR / series_id / "series.json", series)
            return loc
    return None
