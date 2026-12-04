"""AI Storyteller & Episodic Director for PeakCut/Clipper.
Analyzes previous episodes, pitches smart continuation concepts,
and writes full multi-character scripts with 3D visual generation prompts.
"""
from __future__ import annotations

import itertools
import json
import logging
import random
import re
from pathlib import Path
from studio import ai, config, formats, memory, recipes, tts, usage

log = logging.getLogger("peakcut.storyteller")

# words spoken per second by the voices, pauses between lines included (measured: Hindi scenes 2.09 words/s)
WORDS_PER_SEC = {"hi": 2.1, "en": 2.5, "es": 2.4, "fr": 2.4, "de": 2.2, "ja": 3.0}


def words_for(seconds: float, lang: str) -> int:
    """How many spoken words fill this many seconds in this language."""
    return int(round(float(seconds) * WORDS_PER_SEC.get((lang or "en").lower(), 2.3)))


def spoken_words(scene: dict) -> int:
    """The words a scene's voices will say (its lines, else its 'Speaker: text' dialogue)."""
    lines = [str(x.get("text") or "") for x in scene.get("lines") or []]
    if not any(lines):
        lines = [row.split(":", 1)[-1] for row in str(scene.get("dialogue") or "").splitlines()]
    return sum(len(t.split()) for t in lines)


def _length_rule(seconds: float, lang: str) -> str:
    w = words_for(seconds, lang)
    # how many lines: a 10-second scene holds one or two, a minute six to twelve (long scenes as before)
    lines_lo = max(1 if seconds < 20 else 2 if seconds < 35 else 4, int(seconds / 9))
    lines_hi = max(2 if seconds < 15 else 4 if seconds < 35 else 7, int(seconds / 5))
    return (f"about {w} words in {lang.upper()} (between {int(w * 0.9)} and {int(w * 1.2)} words): the voices speak about "
            f"{WORDS_PER_SEC.get(lang.lower(), 2.3)} words per second, so fewer words make a SHORTER video. Spread them over "
            f"{lines_lo} to {lines_hi} lines")

PITCH_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "STRING"},
            "type": {"type": "STRING"},  # adventure, mystery, new_character
            "title": {"type": "STRING"},
            "logline": {"type": "STRING"},
            "hook": {"type": "STRING"},
            "featured_characters": {"type": "ARRAY", "items": {"type": "STRING"}},
            "places": {"type": "ARRAY", "items": {"type": "STRING"}},
            "shape": {"type": "STRING"},
            "story": {"type": "STRING"},
            "roles": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "name": {"type": "STRING"}, "role": {"type": "STRING"}}}},
            "outline": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "place": {"type": "STRING"}, "who": {"type": "ARRAY", "items": {"type": "STRING"}},
                "what": {"type": "STRING"}}}},
            "new_character": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "species": {"type": "STRING"},
                    "visual_anchor": {"type": "STRING"},
                    "voice_id": {"type": "STRING"},
                    "personality": {"type": "STRING"}
                }
            }
        },
        "required": ["id", "type", "title", "logline", "hook", "featured_characters"]
    }
}

LINES_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "speaker": {"type": "STRING"},
            "text": {"type": "STRING"},
            "emotion": {"type": "STRING"},
            "sfx": {"type": "ARRAY", "items": {"type": "STRING"}},
            "show": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "thing": {"type": "STRING"}, "how": {"type": "STRING"}}}}
        },
        "required": ["speaker", "text"]
    }
}

SHOTS_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "visual_prompt": {"type": "STRING"},
            "camera_motion": {"type": "STRING"}
        },
        "required": ["visual_prompt"]
    }
}

SCRIPT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "synopsis": {"type": "STRING"},
        "unresolved_hook": {"type": "STRING"},
        "story_threads": {"type": "OBJECT", "properties": {
            "open_threads": {"type": "ARRAY", "items": {"type": "STRING"}},
            "rivalries": {"type": "ARRAY", "items": {"type": "STRING"}},
            "standings": {"type": "STRING"}}},
        "walkthrough": {"type": "OBJECT", "properties": {
            "why_this_episode": {"type": "STRING"}, "bridge_from_last": {"type": "STRING"},
            "journey": {"type": "STRING"}, "next_teaser": {"type": "STRING"}}},
        "new_characters": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "species": {"type": "STRING"},
                    "visual_anchor": {"type": "STRING"},
                    "voice_id": {"type": "STRING"},
                    "personality": {"type": "STRING"}
                },
                "required": ["name", "visual_anchor", "voice_id"]
            }
        },
        "scenes": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "scene_num": {"type": "INTEGER"},
                    "duration_sec": {"type": "NUMBER"},
                    "setting": {"type": "STRING"},
                    "characters": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "speaker": {"type": "STRING"},
                    "dialogue": {"type": "STRING"},
                    "voice_id": {"type": "STRING"},
                    "camera_motion": {"type": "STRING"},
                    "visual_prompt": {"type": "STRING"},
                    "lines": LINES_SCHEMA,
                    "shots": SHOTS_SCHEMA,
                    "teaser": {"type": "BOOLEAN"},
                    "scene_kind": {"type": "STRING"},
                    "activity": {"type": "STRING"},
                    "music": {"type": "STRING"},
                    "set": {"type": "OBJECT", "properties": {
                        "place": {"type": "STRING"}, "kit": {"type": "STRING"}, "era": {"type": "STRING"},
                        "culture": {"type": "STRING"}, "time": {"type": "STRING"}, "weather": {"type": "STRING"},
                        "mood": {"type": "STRING"}, "landmarks": {"type": "ARRAY", "items": {"type": "STRING"}},
                        "location_name": {"type": "STRING"}},
                        # (required: without it a scene's place is only free text, and a saved place is not found)
                        "required": ["place", "kit", "location_name"]}
                },
                "required": ["scene_num", "duration_sec", "setting", "speaker", "dialogue", "visual_prompt", "set"]
            }
        },
        "music_mood": {"type": "STRING"},
        "shape": {"type": "STRING"}
    },
    "required": ["title", "synopsis", "scenes"]
}

SINGLE_SCENE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "scene_num": {"type": "INTEGER"},
        "duration_sec": {"type": "NUMBER"},
        "setting": {"type": "STRING"},
        "characters": {"type": "ARRAY", "items": {"type": "STRING"}},
        "speaker": {"type": "STRING"},
        "dialogue": {"type": "STRING"},
        "voice_id": {"type": "STRING"},
        "camera_motion": {"type": "STRING"},
        "visual_prompt": {"type": "STRING"}
    },
    "required": ["scene_num", "duration_sec", "setting", "speaker", "dialogue", "visual_prompt"]
}
# a scene written on its own names its place the same way a whole script does (so a saved place is found)
SINGLE_SCENE_SCHEMA["properties"]["set"] = SCRIPT_SCHEMA["properties"]["scenes"]["items"]["properties"]["set"]
SINGLE_SCENE_SCHEMA["required"] = SINGLE_SCENE_SCHEMA["required"] + ["set"]


# ---------------------------------------------------------------- no two episodes alike
# The shape of an episode's story: what drives it from start to end. Each episode of a show gets a different one
# (none repeats until the others fitting the show have been used), so a show is not the same talk-walk-solve every
# week. shape -> (what it means for the writer, the kinds of show it suits: light, dark, calm)
EPISODE_SHAPES = {
    "race_against_time": ("a deadline drives everything (the sun is setting, the train leaves at six, the guests arrive "
                          "soon); the scenes get quicker towards the end; the clock is seen and said", "light dark"),
    "chase": ("someone or something is chased, or the cast chases it, through several places; running, hiding, near "
              "misses in most scenes", "light dark"),
    "mystery_trail": ("clues found one by one in different places; each scene ends on a new clue or a wrong guess; the "
                      "answer surprises but was fair", "light dark calm"),
    "the_plan": ("the cast makes a clever plan and everyone gets a job; it goes wrong in the middle; they improvise and "
                 "win", "light dark"),
    "journey": ("a trip from one place to another with stops and obstacles on the way; the road itself is the story "
                "(walking, a boat, a cart, a bus), seen from above and beside", "light dark calm"),
    "competition": ("a race, match, contest or show: rivals, practice, a setback, the big event with a watching crowd",
                    "light"),
    "mix_up": ("a misunderstanding or a swap (the wrong box, a mixed-up message, look-alikes) snowballs into comedy "
               "until it is untangled", "light"),
    "rescue": ("someone or something is lost, trapped or in danger: the search, a brave act, the reunion",
               "light dark calm"),
    "build_or_invent": ("the cast makes something (a cart, a machine, a show, a garden, a boat); it fails, they improve "
                        "it, it works at the big moment", "light calm"),
    "new_arrival": ("a newcomer (an animal, a neighbour, a robot, a visitor) changes the usual day: first trouble or "
                    "fear, then friendship", "light dark calm"),
    "big_day": ("getting ready for an event (a festival, a birthday, a wedding, a launch) while things go wrong one "
                "after another", "light"),
    "secret": ("someone is hiding something; the others notice odd behaviour and follow; the reveal and what it "
               "changes", "light dark"),
    "role_swap": ("characters swap jobs, places or abilities for a day and learn what the other's life is like",
                  "light"),
    "two_groups": ("the cast splits into two groups on separate missions; scenes cut between them; they meet again at "
                   "the climax", "light dark"),
    "flashback_tale": ("something today opens a story from the past, shown as memories (thought bubbles), and the "
                       "ending comes back to today", "light dark calm"),
    "night_adventure": ("everything happens from dusk to dawn: lanterns, stars, night sounds, shadows that turn out to "
                        "be something else", "light dark calm"),
}
# the kind of show, from its music theme (recipes.theme): which shapes suit it; explainers and news keep their format
SHAPE_TONE = {"horror": "dark", "thriller": "dark", "noir": "dark", "drama": "dark", "bedtime": "calm"}
NO_SHAPES = {"doc", "motivation"}

# what each scene is, so an episode is a mix of moments and not people standing and talking
SCENE_KINDS = {
    "action": "something physical happens: climbing, carrying, fixing, falling, a storm hits",
    "chase": "running after or away from someone or something",
    "travel": "going from one place to another, on foot or in a vehicle",
    "discovery": "finding something: a clue, a hidden door, a creature, a map",
    "reveal": "a surprise is shown: who did it, what was inside, the real plan",
    "comedy": "a funny bit acted out: a slip, a mix-up, a gag, a silly face-off",
    "montage": "time passing in quick views: searching everywhere, practising, getting ready",
    "celebration": "a win, a festival, a dance, a feast",
    "quiet": "a calm or emotional moment between two characters",
    "talk": "mainly a conversation (a plan, an argument, an explanation)",
    "flashback": "a memory or a story told in thought bubbles",
}


def recent_shapes(ctx: dict, n: int = 6) -> list[str]:
    """The shapes of the show's latest episodes, newest last."""
    out = []
    for ep in (ctx.get("past_episodes") or [])[-n:]:
        sh = ep.get("shape") or ((ep.get("pitch") or {}).get("shape") if isinstance(ep.get("pitch"), dict) else "")
        if sh in EPISODE_SHAPES:
            out.append(sh)
    return out


def shapes_for(theme: str, recent: list, seed: str, k: int = 3) -> list[str]:
    """k different story shapes that suit the show's kind and were not used in its latest episodes (the oldest used
    come back first once every suitable one has been used). [] for explainers and news."""
    if theme in NO_SHAPES:
        return []
    tone = SHAPE_TONE.get(theme, "light")
    fit = [s for s, (_d, tones) in EPISODE_SHAPES.items() if tone in tones.split()]
    fresh = [s for s in fit if s not in recent]
    rnd = random.Random(seed)
    rnd.shuffle(fresh)
    used = [s for s in recent if s in fit]   # oldest first: those are the ones to bring back first
    pool = fresh + [s for s in dict.fromkeys(used) if s not in fresh]
    return pool[:k]


def _shape_rule(shape: str) -> str:
    if shape not in EPISODE_SHAPES:
        return ""
    return (f'STORY SHAPE OF THIS EPISODE: "{shape}" = {EPISODE_SHAPES[shape][0]}. Build the whole episode on it, in '
            f"this show's own tone, so it feels different from the show's other episodes.\n")


def variety_rule(n_scenes: int) -> str:
    """The rule that keeps an episode from being people standing and talking."""
    talk_max = max(1, n_scenes // 3)
    return f"""NOT TALKING HEADS (critical): an animated episode is mostly things HAPPENING, seen.
- Every scene sets "scene_kind", one of: {", ".join(f"{k} ({v})" for k, v in SCENE_KINDS.items())}.
- At most {talk_max} "talk" scenes in the whole episode, never two "talk" scenes in a row, and scene 1 is never
  "talk": open on something happening (an action, a chase, a discovery, a gag, the place coming alive).
- The episode includes at least one action or chase, one travel, one discovery or reveal, and one comedy, celebration
  or quiet moment. Neighbouring scenes are different kinds.
- Every scene sets "activity": what the characters are physically DOING in it, in English (e.g. "pushing a cart up
  the hill", "searching the market stalls", "building a raft", "running from the bees"), never "talking". Even in a
  "talk" scene they talk WHILE doing something (cooking, mending, walking, climbing, packing).
- Open scenes in different ways: mid-action, on a close-up of a thing, on a sound, on a wide view of the place, on a
  character entering, on a joke. Not every scene starts with the narrator describing the place.
- Mix scene lengths in feeling: quick punchy scenes for action and chases, slower ones for quiet moments.
"""


def variety_check(scenes: list) -> dict:
    """How varied the written episode is: the scene kinds, talk scenes in a row, and what is missing."""
    kinds = [str(s.get("scene_kind") or "").strip().lower() for s in scenes]
    talk = sum(1 for k in kinds if k == "talk")
    in_row = max((len(list(g)) for k, g in itertools.groupby(kinds) if k == "talk"), default=0)
    want = {"action or chase": {"action", "chase"}, "travel": {"travel"}, "discovery or reveal": {"discovery", "reveal"}}
    return {"kinds": kinds, "talk_scenes": talk, "talk_in_a_row": in_row,
            "missing": [name for name, ks in want.items() if not ks & set(kinds)],
            "no_activity": [i + 1 for i, s in enumerate(scenes) if not str(s.get("activity") or "").strip()]}


# ---------------------------------------------------------------- Pitches
# The angles rotate from episode to episode (plan 15 D): the show's own angle, a broader one, and always one that
# takes the cast somewhere new.
BROAD_ANGLES = ["adventure", "mystery", "comedy", "learn_something", "sci_fi_twist", "festival_or_event",
                "new_character"]


def _hi_name(c: dict, lang: str) -> str:
    """For a Hindi show: how the character's name is written inside the Hindi lines (studio/hindi_names.py), so the
    voice says it right and the captions stay in Hindi letters."""
    if (lang or "").lower()[:2] != "hi":
        return ""
    from studio import hindi_names
    h = hindi_names.name_hindi(c)
    return f" [in the Hindi lines always written: {h}]" if h and h != c.get("name") else ""


def pitch_angles(own: list, ep_num: int) -> list[str]:
    """3 angles for this episode's pitches: the format's/genre's angle, a broad one, and a journey somewhere new."""
    own = [a for a in own if a] or ["adventure"]
    first = own[(ep_num - 1) % len(own)]
    broad = [a for a in BROAD_ANGLES if a != first]
    second = broad[(ep_num - 1) % len(broad)]
    return [first, second, "journey_to_a_new_place"]


last_pitch_error = ""   # why the latest ideas request came back empty (shown on the page)


def pitch_next_episodes(series_id: str, scenes: int = 0, scene_sec: int = 0) -> list[dict]:
    """Analyzes prior episode history and returns 3 smart continuation pitches."""
    ctx = memory.get_continuity_context(series_id)
    if not ctx:
        return []

    ep_num = ctx.get("next_episode_num", 1)
    chars = ctx.get("characters", [])
    past = ctx.get("past_episodes", [])
    latest_hook = ctx.get("latest_unresolved_hook", "")
    lang = ctx.get("default_language", "en").lower()
    def_voice = tts.default_voice_for_lang(lang)

    char_desc = "\n".join([f"- {c['name']}{_hi_name(c, lang)} ({c.get('species', 'Character')}): {c.get('personality', '')}" for c in chars]) or "None yet."
    past_desc = "\n".join([f"Episode {p['episode_num']}: {p['title']} - Summary: {p['summary']} (Hook: {p.get('unresolved_hook', 'None')})" for p in past]) or "This is the series debut (Episode 1)."

    lang_inst = f"Language: Hindi. Write titles, loglines, and hooks in natural, friendly Hindi (Devanagari script or clean transliteration appropriate for kids/family animation). Assign Hindi voice_ids (e.g. '{def_voice}')." if lang == "hi" else f"Language: {lang.upper()}. Write titles, loglines, and hooks in this language with voice_id '{def_voice}'."

    series = memory.get_series(series_id)
    fmt = formats.resolve(series)
    rec = recipes.of_series(series)
    angles = pitch_angles(fmt["story"]["pitch_types"], ep_num)
    pool = recipes.place_pool(rec)
    been = {str(loc.get("kit") or "") for loc in (series or {}).get("locations") or []}
    if "mixed" in rec["worlds"]:   # a show that travels everywhere: "new" is a place it has not been to yet
        away = [k for k in recipes.KIT_NAMES if k not in been] or list(recipes.KIT_NAMES)
    else:
        away = [k for k in recipes.KIT_NAMES if k not in pool and k not in been] or list(recipes.KIT_NAMES)
    travel = f"""PLACES: each pitch happens in different places. Set "places" to 2-4 ids of the places it uses, from these
(the show's own world): {", ".join(pool)}.
The "{angles[2]}" pitch takes the cast SOMEWHERE NEW, outside their usual world, e.g. one of: {", ".join(away[:18])}
(the same characters, a new place: a jungle family can visit a future city and still be themselves).
{"CONTINUITY: the first pitch picks up the latest unresolved hook directly and pays it off (not just a mention)." if latest_hook and ctx.get("continuity") != "standalone" else ""}
{recipes.CURRENT_AFFAIRS_RULE if rec.get("genre") == "news" else ""}"""
    shapes = shapes_for(recipes.theme(rec), recent_shapes(ctx), f"{series_id}:{ep_num}")
    if shapes:   # three different story shapes, none used in the show's latest episodes
        travel += ("\nSTORY SHAPES: the three pitches are built on three DIFFERENT shapes, so this episode does not feel "
                   "like the last ones. Set \"shape\" on each, in order:\n"
                   + "\n".join(f'- pitch {i + 1}: "{s}" = {EPISODE_SHAPES[s][0]}' for i, s in enumerate(shapes)) + "\n")
    prompt = f"""You are the Lead Story Director for the series "{ctx.get('title')}".
Genre: {ctx.get('genre')}
{_brief_rule(ctx)}{SAFE_RULE}{_places_rule(ctx)}{_threads_rule(ctx)}{formats.story_brief(fmt)}
{lang_inst}

EXISTING CHARACTERS:
{char_desc}

PREVIOUS EPISODE HISTORY:
{past_desc}

LATEST UNRESOLVED HOOK / CLIFFHANGER:
{latest_hook or "Fresh start for the series."}

TASK:
Propose exactly 3 unique, compelling story concepts for upcoming Episode {ep_num}, one for each angle
(set "type" to the angle name): {", ".join(f'"{a}"' for a in angles)}.
Each must fit the format's tone and audience. Pick up prior hooks where it makes sense. Fill "new_character" only
when a new person or creature joins the cast.
{travel}
EVERY PITCH IS A COMPLETE STORY PLAN, rich enough to write the whole episode from it alone{
     f" (it will have {scenes} scenes of about {scene_sec} seconds, about {max(1, round(scenes * scene_sec / 60))} minutes)" if scenes and scene_sec else ""}:
- "logline": one or two sentences (the card's summary).
- "story": the whole episode in 5-8 sentences: how it starts, the problem, how it grows (a setback or twist), the
  climax, how it ends, and the hook for next time. Concrete events, not a vague promise.
- "featured_characters": 3-5 characters from the show (use their exact names), so many voices take part.
- "roles": for each featured character, what they do in THIS episode (who leads, who causes trouble, who solves it,
  who is funny), one line each.
- "places": 3-5 place ids where the story moves (from the list above): familiar ones of this show plus new ones.
- "outline": {f"{min(scenes, 12)} moments, one per scene" if scenes and scenes <= 12 else f"{min(12, max(6, (scenes or 12) // 2))} moments, one per scene or two" if scenes else "6-8 moments"} in order: "place" (a place id from "places"), "who" (names) and
  "what" happens there in one or two sentences, so the episode moves from place to place with a clear story.

Format output strictly according to the schema.
"""

    models = ai.models() or ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    why = ""
    for m in models:
        try:
            # three whole story plans with their outlines are a long answer: 30 s was too short (read timeouts)
            raw = usage.studio_call(m, prompt, PITCH_SCHEMA, "Studio: episode ideas", ctx.get("title", ""), timeout=90)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, list) and len(res) >= 2:
                # Ensure ids are populated; only places the 3D studio can build are kept
                for i, p in enumerate(res):
                    if not p.get("id"):
                        p["id"] = f"pitch_{i+1}"
                    p["places"] = [k for k in (p.get("places") or []) if k in recipes.KIT_NAMES][:4]
                    if p.get("shape") not in EPISODE_SHAPES:   # (a shape the list does not know: the one asked for)
                        p["shape"] = shapes[i] if i < len(shapes) else ""
                return res
        except Exception as e:
            log.warning("Storyteller pitch call failed on model %s: %s", m, e)
            why = "it took too long" if "timed out" in str(e).lower() or "timeout" in str(e).lower() else str(e)[:120]

    # The AI is set up but did not answer: say so plainly (the page shows it) instead of handing over the built-in
    # example ideas, which have nothing to do with this show. The examples are only for when no AI is set up at all.
    if ai.ready():
        global last_pitch_error
        last_pitch_error = f"The AI did not send the ideas back ({why or 'no usable answer'}). Press again: it usually works on the next try."
        return []
    rnd = random.Random(f"{series_id}-{ep_num}")
    home = rnd.sample(pool, min(len(pool), 4)) if pool else ["village", "farm"]
    out = _fallback_pitches(ep_num, chars)
    for i, (p, places) in enumerate(zip(out, [home[:2], home[2:4] or home[:1], rnd.sample(away, 2)])):
        p["places"] = places
        p["shape"] = shapes[i] if i < len(shapes) else ""
    return out


def _fallback_pitches(ep_num: int, chars: list) -> list[dict]:
    return [
        {
            "id": "pitch_1",
            "type": "adventure",
            "title": f"The Great Valley Expedition (Episode {ep_num})",
            "logline": "The team sets out on an exciting expedition to explore the lush sunflower valley.",
            "hook": "They spot a sparkling reflection high up on the old windmill.",
            "featured_characters": [c["name"] for c in chars[:2]] or ["Hero"]
        },
        {
            "id": "pitch_2",
            "type": "mystery",
            "title": f"The Mystery of the Whispering Windmill (Episode {ep_num})",
            "logline": "Curious sounds lead the gang to investigate the old mill at sunset.",
            "hook": "Inside the mill gears, they find a golden key wrapped in a mysterious map.",
            "featured_characters": [c["name"] for c in chars[:2]] or ["Hero"]
        },
        {
            "id": "pitch_3",
            "type": "new_character",
            "title": f"A Friendly New Companion (Episode {ep_num})",
            "logline": "A playful baby owl arrives looking for a warm place to rest, bringing secrets from the forest.",
            "hook": "The owl gestures towards a hidden pathway behind the barn.",
            "featured_characters": [c["name"] for c in chars[:2]] or ["Hero"],
            "new_character": {
                "name": "Oliver",
                "species": "Baby Owl",
                "visual_anchor": "cute 3d cartoon baby owl, soft feathery textures, large golden curious eyes, tiny scarf",
                "voice_id": "en-US-JennyNeural",
                "personality": "Gentle, shy, loves books and nighttime stargazing"
            }
        }
    ]


# ---------------------------------------------------------------- Script Generation

def takes_rule(other_takes: list | None) -> str:
    """Take 2, 3...: the takes already written from this idea, and the rule to tell it another way (same idea and
    characters, a different route: opening, trouble, twist, places, jokes and lines)."""
    takes = [t for t in other_takes or [] if isinstance(t, dict) and (t.get("title") or t.get("scenes"))]
    if not takes:
        return ""
    told = []
    for t in takes:
        head = f"- Take {t['take']}" if t.get("take") else "- An earlier take"
        told.append(f"{head}: \"{_safe_text(t.get('title'))}\". {_safe_text(t.get('synopsis'))}\n  Its scenes: "
                    + " | ".join(_safe_text(x) for x in t.get("scenes") or []))
    return ("\nANOTHER TAKE OF THIS IDEA: it was written before, like this:\n" + "\n".join(told) + "\n"
            "Write a CLEARLY DIFFERENT take. Keep the idea, its main characters and the kind of ending it promises, but "
            "tell it another way: a different opening moment, different trouble and obstacles in the middle, a "
            "different twist, other places where the story allows, and new jokes and lines. Do not reuse those scenes, "
            "their order or their lines, and give it a new title. If a STORY OUTLINE is given above, keep its key "
            "moments but reach them by different routes.\n")


def _safe_text(v) -> str:
    """A bit of an earlier script put into a prompt: one line, no quotes to break out of."""
    return str(v or "").replace("\n", " ").replace('"', "'").strip()


def generate_episode_script(
    series_id: str,
    pitch_or_idea: dict | str,
    target_scenes: int = 12,
    scene_duration: int = 60,
    target_duration_min: float | None = None,
    cast: list | None = None,
    newcomer: bool = False,
    other_takes: list | None = None
) -> dict:
    """Generates the full scene-by-scene script with dialogues and 3D visual generation prompts for long-form videos.
    cast: the Vault characters this episode must use (each gets real lines); newcomer: introduce one new character;
    other_takes: the takes already written from this same idea (studio/drafts.py earlier_takes): this one differs."""
    ctx = memory.get_continuity_context(series_id)
    if not ctx:
        return {}

    chars = ctx.get("characters", [])
    lang = ctx.get("default_language", "en").lower()
    def_narrator_voice = tts.default_voice_for_lang(lang)
    char_map = {c["name"].lower(): c for c in chars}
    char_desc = "\n".join([f"- {c['name']}{_hi_name(c, lang)} ({c.get('species', '')}; {c.get('personality', '')}) (Voice: {c.get('voice_id', def_narrator_voice)}): Visual: {c.get('visual_anchor', '')}" for c in chars]) or "None yet."
    cast = [str(n).strip() for n in (cast or []) if str(n).strip()]
    cast_rule = ""
    if cast:
        cast_rule = ("\nCAST FOR THIS EPISODE (the user chose them): " + ", ".join(cast) + ".\n"
                     "Every one of them MUST have meaningful spoken lines in at least two scenes and a clear part in the "
                     "story. Other Vault characters may appear only when the story really needs them.\n")
    if newcomer:
        cast_rule += ("NEW CHARACTER: introduce exactly ONE new character who fits this story and the format (not in the "
                      "Vault). Give them lines and a real part, and describe them in 'new_characters' (name, species, "
                      "visual_anchor with colours tied to clothes or fur, personality, voice_id).\n")

    if isinstance(pitch_or_idea, dict):
        pitch_text = f"Title: {pitch_or_idea.get('title')}\nPremise: {pitch_or_idea.get('logline')}\nHook: {pitch_or_idea.get('hook')}"
        if pitch_or_idea.get("story"):
            pitch_text += f"\nThe whole story: {pitch_or_idea['story']}"
        roles = [r for r in pitch_or_idea.get("roles") or [] if isinstance(r, dict) and r.get("name")]
        if roles:
            pitch_text += "\nWho does what: " + "; ".join(f"{r['name']}: {r.get('role', '')}" for r in roles)
        steps = [o for o in pitch_or_idea.get("outline") or [] if isinstance(o, dict) and o.get("what")]
        if steps:
            pitch_text += ("\nSTORY OUTLINE (follow it in order, spread over the scenes; each moment happens in its place):\n"
                           + "\n".join(f"{k + 1}. [{o.get('place', '')}] {', '.join(o.get('who') or [])}: {o['what']}"
                                        for k, o in enumerate(steps)))
        if pitch_or_idea.get("new_character"):
            nc = pitch_or_idea["new_character"]
            pitch_text += f"\nIntroduce New Character: {nc.get('name')} ({nc.get('species')}) - {nc.get('visual_anchor')}"
    else:
        pitch_text = f"User Premise: {pitch_or_idea}"
    take_rule = takes_rule(other_takes)

    lang_rule = (
        f"Language Requirement: HINDI. Write the episode title, synopsis, unresolved_hook, and character dialogues in natural, engaging Hindi (Devanagari script), e.g. 'अरे देखो! यहाँ क्या है!'. Default narrator voice_id: '{def_narrator_voice}'."
        if lang == "hi"
        else f"Language Requirement: {lang.upper()}. Write all dialogues, title, and synopsis in this language. Default narrator voice_id: '{def_narrator_voice}'."
    )

    if target_duration_min:
        target_min = int(round(target_duration_min))
        if not target_scenes or target_scenes < 3:
            target_scenes = max(3, min(25, int(round(target_min * 60 / scene_duration))))
    else:
        target_min = max(1, round(target_scenes * scene_duration / 60))
    fmt = formats.resolve(memory.get_series(series_id))
    # the story shape: the pitch's own, else a fresh one for this show (none of its latest episodes used it)
    theme = recipes.theme(recipes.of_series(memory.get_series(series_id)))
    shape = pitch_or_idea.get("shape") if isinstance(pitch_or_idea, dict) else ""
    if shape not in EPISODE_SHAPES:
        shape = next(iter(shapes_for(theme, recent_shapes(ctx), f"{series_id}:{ctx.get('next_episode_num', 1)}", 1)), "")
    prompt = f"""You are the Lead Screenwriter & Visual Director for the YouTube series "{ctx.get('title')}".
Genre: {ctx.get('genre')}
{_brief_rule(ctx)}{SAFE_RULE}{NARRATION_RULE}{_places_rule(ctx)}{_threads_rule(ctx)}{formats.story_brief(fmt)}
Aspect Ratio: {ctx.get('aspect_ratio', '16:9')}
{lang_rule}

CHARACTER VAULT & VISUAL ANCHORS:
{char_desc}

EPISODE PREMISE:
{pitch_text}
{take_rule}{cast_rule}
{_shape_rule(shape)}{variety_rule(target_scenes) if theme not in NO_SHAPES else ""}
TASK:
Write a complete, captivating, long-form YouTube episode script with EXACTLY {target_scenes} scenes (target duration: ~{target_min} minutes total).

MANDATORY RULES FOR LONG-FORM VIDEO & SCENE LENGTH:
1. SCENE DURATION & PACING:
   - Each of the {target_scenes} scenes represents ~{scene_duration} seconds ({max(5, round(scene_duration * 0.75))} to {round(scene_duration * 1.25)} seconds) of {"rich cinematic storytelling" if scene_duration >= 25 else "quick, punchy storytelling (one clear moment per scene)"}.
   - Set 'duration_sec': {scene_duration}.

2. SUBSTANTIAL SPOKEN DIALOGUE & NARRATION (CRITICAL FOR 1-MINUTE SCENES):
   - The 'dialogue' field is the voiceover track. Spoken aloud, it MUST naturally last ~{scene_duration} seconds!
   - {"Therefore, 'dialogue' CANNOT be a brief 1-line quip. Each scene MUST feature a substantial, multi-sentence narrative or character exchange" if scene_duration >= 25 else "These are short scenes: keep each one tight, a line or two that lands one moment"} ({_length_rule(scene_duration, lang)}).
   - For Narrator scenes: Provide evocative, atmospheric narrative descriptions that set up the environment, describe character thoughts, uncover clues, and build suspense or wonder.
   - For Character scenes: Provide extensive dialogue with expressive emotional reactions, lively conversational back-and-forth, humor, curiosity, and teamwork.
   - If a character is speaking, they can speak multiple sentences explaining their idea, reacting, asking questions, and advancing the scene.

3. Assign the correct 'voice_id' for each speaker based on the character vault (default narrator voice: '{def_narrator_voice}').
3c. 'set' on EVERY scene, describing where it happens so the 3D set fits the story:
    {{"place": "temple courtyard", "kit": one of {_kit_list()} (pick the closest: inside a train is
    train_interior, not station; inside a bus is bus_interior, not bus_stop; an old mansion or its courtyard is haveli; a fair is mela;
    "new" ONLY when the place is truly unlike all of these, e.g. a volcano lab, an ice palace, a candy land, inside a
    giant's pocket: the studio then designs that place once and keeps it), "era": ancient|modern|future, "culture": indian|western|japanese, "time": dawn|morning|noon|golden|
    dusk|night|midnight, "weather": clear|overcast|rain|storm|fog|snow, "mood": one or two words,
    "landmarks": 1-3 things seen there, "location_name": a short name for a place that may come back (e.g. "Dadi's
    house", "Lord's", "the old temple"), the SAME name every time the story returns there}}.
    Pick the time and weather that fit the moment (a scary scene at night in fog, a happy one in morning sun).
    THE STORY TRAVELS: an episode moves through 3 to 5 DIFFERENT places (different "kit"s), the way a real cartoon
    does: home, then the way there, then where the adventure happens, then somewhere new, then back. Never set every
    scene in the same place. Choose places that fit the story and the series' world; a modern or futuristic story
    uses city places (downtown, city_street, mall, market, airport, rooftop, office, cafe, lab, future_city for a
    high-tech world...), not a jungle; an adventure can travel by ship (ship_deck), to a pirate_cove, a castle_town or
    a sky_world above the clouds. Scenes in a
    row may share a place only when the action really stays there.
    SCENES CONNECT: the viewer must always know WHY the place changed. Every change of place is set up and told:
    the scene before ends with someone saying where they go next and why ("चलो, रुस्तम भाई की दुकान पर चाय पीते
    हैं!" / "Come on, to Rustam's stall!"), AND the new scene's first line (the Narrator, or a character arriving)
    says where they are now and what happened in between ("थोड़ी देर बाद, सब रुस्तम भाई की चाय की दुकान पर
    पहुँचे।" / "A little later, everyone reached Rustam's tea stall."). A jump in time is said aloud ("शाम तक..." /
    "By evening..."). Whoever arrives in a new place comes in with "(अंदर आते हुए)" / "(walks in)" on their first
    line. ONE EVENT, ONE PLACE: an event that runs over several scenes (a match, a race, a party, a search) stays
    in the same place, with the same kit and location_name, unless a line says they moved and why. Never write the
    same line twice.
3b. 'walkthrough' (the showrunner's notes, in the episode's language, 1-2 sentences each, specific to THIS episode and
    its format, never generic): why_this_episode = why viewers will relate to it or care (the real-life feeling,
    question, fear, history or lesson it touches); bridge_from_last = how it follows the previous episode (or, for the
    first one, what it sets up); journey = what happens, briefly; next_teaser = what the ending sets up next.
4. 'visual_prompt': Highly detailed image-generation prompt (in English) matching the VISUAL STYLE DNA above:
   - Must explicitly describe the characters in frame using their persistent visual anchors.
   - Specify spatial positioning (e.g., 'Character A on the left smiling, Character B on the right pointing...').
   - Describe environment, lighting, mood and lens so it matches the format (dark and foggy for horror, bright for kids...).
4b. 'lines': the scene's spoken track as separate lines, in order: [{{"speaker": "Narrator" or a character name,
    "text": "...", "emotion": one of calm|happy|excited|sad|scared|angry|whisper|mysterious}}].
    'dialogue' must contain exactly the same lines written as "Speaker: text", one per line.
    A speaker is always ONE name, exactly as it is in the cast, never two joined ("A और B", "A and B", "A, B"):
    when several say something together, give it to one of them, or write one short line for each.
4c. 'shots': 2 to 4 camera shots for the scene, each {{"visual_prompt": "...", "camera_motion": one of
    dolly_in|dolly_out|pan_left|pan_right|tilt_up|tilt_down|zoom_punch|creep_in|drift_left|drift_right|shake|static}}.
    Vary framing (wide, medium, close-up, detail). The first shot's visual_prompt equals 'visual_prompt'.
4d. Set "teaser": true on the ONE scene that would make the best 45-second vertical teaser (the most gripping moment).
4e. Set "music_mood" for the episode: one of calm|playful|wonder|lullaby|epic|horror|tension|emotional|upbeat|synth|chiptune|quirky|jazz_noir|devotional|world|electronic.
    EVERY scene sets its own "music" from the same list, chosen for what happens in it (a chase is tension or
    epic, a mystery is wonder or quirky, a sad goodbye is emotional, a festival or a win is upbeat, a journey is
    playful, bedtime is lullaby; and the place: a temple or prayer is devotional, a village, bazaar or desert is world,
    space, a lab or the future is synth, a modern city is electronic, an arcade is chiptune, a detective night is
    jazz_noir). Change the music when the feeling changes; do not give every scene the same one.
4f. A line may list sound effects heard as it is said, in "sfx": any of door_creak, knock, car_engine, car_horn,
    phone_ring, bell, thunder, wind_gust, clock_tick, bird, sparkle, heartbeat, horror_hit, whoosh, boing, pop,
    firework, splash, dog_bark, dog_growl, cat_meow, cow_moo, lion_roar, duck_quack, goat_baa, horse_neigh,
    elephant_trumpet, crow_caw, rooster, frog_croak, wolf_howl, snake_hiss, monkey, owl_hoot.
    An animal character's own noises are written in its line as the sound itself ("भौं-भौं!", "म्याऊँ!", "Woof!"),
    and the animation plays the real animal sound for them; stage directions go in brackets "(...)" and are not read.
    Stage directions also move the characters: "(अंदर आते हुए)" / "(walks in)" on someone's first line brings them
    in then, "(पास आकर)" steps closer, "(पीछे हटते हुए)" steps back, "(टहलते हुए)" paces, "(X के कंधे पर हाथ रखते
    हुए)" goes up to X, "(जाते हुए)" on their last line walks them off. Include 2-4 physical stage directions per scene
    so characters actively move, approach each other, react, and explore instead of standing still.
    NEVER write an action or a body movement in the spoken words: it would be read aloud and not acted. WRONG:
    "भौं-भौं! अपनी पूँछ हिलाते हुए मुझे तो यह जादुई फल लगता है!" RIGHT: "(अपनी पूँछ हिलाते हुए) भौं-भौं! मुझे तो यह
    जादुई फल लगता है!" The words a character really says stay spoken; what they do goes in the brackets.
    A CHARACTER'S "text" IS ONLY THE WORDS THEY SAY ALOUD, never a description of them in the third person (that is
    the narrator's job, or a bracket's). WRONG: "गाड़ी की सीट पर आराम से बैठते हुए बच्चों को समझाते हुए कहती हैं कि
    बेटा, रास्ता कठिन है" / "Dadi smiles at the children and says, Beta, the road is hard". RIGHT: "(गाड़ी की सीट पर
    आराम से बैठते हुए, बच्चों की ओर देखकर) बेटा, रास्ता कठिन है". Never "कहता है कि", "बोली कि", "चिल्लाता है कि",
    "says that" inside a character's own line.
    Use the sound effects only where the story needs them (a knock at the door, a car arriving), at most two per scene.
4g. The animation shows what the lines talk about. Write lines that name concrete things and happenings the viewer
    can see — including colors or sizes when descriptive (e.g. "गुलाबी केला" / "pink banana", "सुनहरा सेब" / "golden apple"):
    falling stars, rain, lightning, fireworks, a rainbow, the moon, birds, butterflies, magic sparkles, wind, a ghost,
    a car, a bicycle, a ball, a cake, a gift, a box, a treasure chest, a book, a letter, a map, a key, a phone, a clock,
    a lantern, a candle, a campfire, flowers, an apple, a banana, a coconut, laddoos, honey, ice cream, an egg, an
    umbrella, a drum, a crown, a kite, balloons, a glowing orb, a bell, a boat, a rocket, a monkey, a dog, a cat, an
    elephant, a parrot, a snake, a horse, a sword, a magic wand, a broom, coins, a rope, a stick, a jewel, a net, a
    torch, a shield, an arrow.
    A line may also say what to show in "show": [{{"thing": "kite", "how": "enter" or "bubble"}}]; "bubble" puts
    it in a thought bubble (memories, wishes, imagination). At most two per scene.
5. COMPLETE EPISODIC STORY ARC (DO NOT CUT OFF IN BETWEEN):
   - The episode MUST be a complete standalone adventure that resolves its main quest or mystery within these {target_scenes} scenes!
   - Scenes 1 to 3: The Setup & Inciting Incident (discovering the mystery or problem).
   - Scenes 4 to {max(4, target_scenes - 3)}: The Investigation & Journey (overcoming obstacles, exploring temples/locations, working together).
   - Scenes {max(5, target_scenes - 2)} to {max(5, target_scenes - 1)}: THE CLIMAX & COMPLETE RESOLUTION (solving the central mystery, restoring the lost items/stars, triumphant celebration).
   - Final Scene {target_scenes}: Warm emotional reflection, gratitude, and a thrilling surprise cliffhanger/hook ('unresolved_hook') that teases the next episode!
   - The 'synopsis' field MUST describe the COMPLETE story arc from initial incident to triumphant resolution, never ending abruptly mid-sentence.
6. STORY THREADS ('story_threads'): the state of the show AFTER this episode, for the next episodes to pick up:
   'open_threads' (questions still open: an unsolved clue, a promise, an injured player, a suspect), 'rivalries'
   (who is against whom, and why) and 'standings' (scores, the tournament table, case files, what was won or lost;
   empty when the show has none). Keep threads from earlier episodes that are still open; drop the ones solved now.
"""

    models = ai.models() or ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    why = ""
    # every model gets a second try: now and then a long answer comes back unreadable or too slow, and asking
    # again almost always works (a one-model setup would otherwise fall straight through)
    slow: set = set()
    for m in [x for x in models for _ in range(2)]:
        if m in slow:   # a model that ran out of time is not asked again (the same answer would be as long)
            continue
        try:
            # (the acting is added afterwards, scene by scene: write_acting.) A 12-scene, 12-minute Hindi episode is
            # one very long answer: 120 s ran out (1 December), so a long script gets up to 5 minutes
            wait = max(150, min(300, round(target_scenes * scene_duration * 0.45)))
            raw = usage.studio_call(m, prompt, SCRIPT_SCHEMA, "Studio: episode script", ctx.get("title", ""), timeout=wait,
                                    retry=False)   # (this loop already asks each model twice)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict) and "scenes" in res and len(res["scenes"]) >= 3:
                # Ensure voice_ids, default camera motions, and target durations
                for s in res["scenes"]:
                    spk = s.get("speaker", "").strip().lower()
                    if not s.get("voice_id"):
                        if spk in char_map and char_map[spk].get("voice_id"):
                            s["voice_id"] = char_map[spk]["voice_id"]
                        else:
                            s["voice_id"] = def_narrator_voice
                    _sync_legacy_fields(s)
                    if not s.get("camera_motion"):
                        s["camera_motion"] = "dolly_in"
                    if not s.get("duration_sec") or s.get("duration_sec") < 20:
                        s["duration_sec"] = float(scene_duration)
                _lengthen_short_scenes(res, scene_duration, lang, ctx.get("title", ""), char_desc)
                want = words_for(scene_duration, lang)
                said = [spoken_words(x) for x in res["scenes"]]
                res["length_check"] = {"target_sec": scene_duration * len(res["scenes"]),
                                       "estimated_sec": round(sum(said) / WORDS_PER_SEC.get(lang, 2.3) + 2 * len(said)),
                                       "short_scenes": [i + 1 for i, n in enumerate(said) if n < want * 0.75]}
                res["shape"] = shape   # (kept with the episode: the next ones take a different shape)
                for s in res["scenes"]:
                    k = str(s.get("scene_kind") or "").strip().lower()
                    s["scene_kind"] = k if k in SCENE_KINDS else ""
                res["variety_check"] = variety_check(res["scenes"])
                if res["variety_check"]["talk_in_a_row"] > 1 or res["variety_check"]["missing"]:
                    log.info("script variety for %s: %s", series_id, res["variety_check"])
                res["narrative_walkthrough"] = build_narrative_walkthrough(series_id, res, ep_num=len(ctx.get("episodes", [])) + 1)
                if cast:   # who the user chose, and anyone the AI still left without a line
                    res["cast"] = cast
                    res["cast_check"] = {"missing": missing_cast(res, cast)}
                return res
        except Exception as e:
            log.warning("Storyteller script generation failed on model %s: %s", m, e)
            why = "it took too long" if "timed out" in str(e).lower() or "timeout" in str(e).lower() else str(e)[:120]
            if why == "it took too long":
                slow.add(m)

    # The AI is set up but could not write it (twice): say so plainly rather than hand over an example story
    # that has nothing to do with the idea. The built-in example is only for when no AI is set up at all.
    if ai.ready():
        if why == "it took too long":
            return {"error": f"The AI took too long to write {target_scenes} scenes in one go. Press the button again, "
                             "or choose fewer scenes (or shorter ones) for this episode."}
        return {"error": f"The AI could not write this script ({why or 'no usable answer'}). Press the button again: "
                         "it usually works on the next try."}
    # Robust multi-scene episodic fallback (for long-form videos: up to 24 scenes). It is a farm story, so only
    # kids & family formats use it; any other format says plainly that the AI is needed.
    if fmt.get("category") != "Kids & Family":
        return {"error": f"The AI could not write this {fmt['name']} script. Check the AI page (key, model, limits) and try again."}
    res = _build_multi_scene_fallback(series_id, pitch_or_idea, target_scenes=target_scenes, scene_duration=scene_duration)
    if isinstance(res, dict):   # Script Review says plainly that this is the built-in example, and why
        res["fallback"], res["fallback_reason"] = True, why or "no usable answer"
    return res


def _build_multi_scene_fallback(series_id: str, pitch_or_idea: dict | str, target_scenes: int = 12, scene_duration: int = 55) -> dict:
    """Generates a complete multi-scene episodic story arc matching target_scenes and scene_duration."""
    ctx = memory.get_continuity_context(series_id) or {}
    chars = ctx.get("characters", [])
    lang = (ctx.get("default_language") or "en").lower()
    def_narrator_voice = tts.default_voice_for_lang(lang)
    vstyle = ctx.get("visual_style") or "high-gloss 3D Pixar toy CGI, octane render, soft volumetric lighting, vibrant primary colors, 8k"

    lead_name = chars[0]["name"] if chars else ("Roo" if lang != "hi" else "छोटू")
    lead_voice = chars[0].get("voice_id", def_narrator_voice) if chars else def_narrator_voice
    lead_anchor = chars[0].get("visual_anchor", f"cute 3D cartoon {lead_name}") if chars else f"cute 3D cartoon {lead_name}"

    pal_name = chars[1]["name"] if len(chars) > 1 else ("Barnaby" if lang != "hi" else "भालू भाई")
    pal_voice = chars[1].get("voice_id", def_narrator_voice) if len(chars) > 1 else lead_voice
    pal_anchor = chars[1].get("visual_anchor", f"cute 3D cartoon {pal_name}") if len(chars) > 1 else lead_anchor

    title_seed = "The Golden Clue Adventure"
    if isinstance(pitch_or_idea, dict) and pitch_or_idea.get("title"):
        title_seed = pitch_or_idea["title"]
    elif isinstance(pitch_or_idea, str) and pitch_or_idea.strip():
        title_seed = pitch_or_idea.strip()[:40]

    if lang == "hi":
        fallback_title = f"{title_seed}" if any(ord(c) > 127 for c in title_seed) else f"{lead_name} और {pal_name} की सुनहरी खोज"
        fallback_synopsis = f"{lead_name} और {pal_name} ने मिलकर खेत में एक अनोखी चाबी ढूँढी और एक जादुई रहस्य को सुलझाया।"
        fallback_hook = "दूर जंगल के छोर से एक धीमी जादुई घंटी बजी, और एक नया गुप्त रास्ता दिखा।"
        
        templates = [
            {"setting": "हरे-भरे खेत और लाल बाड़े का सुंदर दृश्य", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "pan_left",
             "dialogue": "सुप्रभात दोस्तों! आज की सुबह पंचतंत्र के इस जादुई हरे-भरे जंगल और पुराने खेत में बहुत ही अनोखी और रहस्यमयी है। पेड़ों की घनी डालियों से छनकर आती सुनहरी धूप पूरे रास्ते पर खिलते रंग-बिरंगे फूलों को चमका रही थी। हवा में एक मीठी सी खुशबू थी जो किसी बड़े रोमांच की तरफ इशारा कर रही थी। हमारे प्यारे जासूस, आज सुबह से ही कुछ नया और दिलचस्प खोजने के लिए पूरी तैयारी में थे।",
             "prompt": f"Wide establishing cinematic shot of sunny green farm, rustic wooden barn, golden volumetric sunbeams, {vstyle}"},
            {"setting": "बाड़े की लकड़ी की दीवार के पास", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "अरे भालू भाई, ज़रा यहाँ तो देखिए! इस पुरानी लकड़ी की बाड़ के ऊपर सुबह की धूप में कुछ बहुत तेज़ी से चमक रहा है। यह तो एक बहुत ही सुंदर और प्राचीन सुनहरी चाबी है! इस पर कुछ अजीब से जादुई निशान भी बने हुए हैं। क्या आपको लगता है कि यह वही चाबी है जिसका ज़िक्र जंगल की पुरानी कहानियों में आता था?",
             "prompt": f"Close-up 3D render of {lead_anchor} pointing excitedly at a glowing golden key resting on an old wooden fence, vibrant lighting, {vstyle}"},
            {"setting": "सुहावने सेब के बगीचे के रास्ते पर", "speaker": pal_name, "voice_id": pal_voice, "camera": "zoom_in",
             "dialogue": "छोटू, तुम बिल्कुल सही कह रहे हो! यह कोई मामूली चाबी नहीं है, बल्कि यह उस प्राचीन बगीचे के दरवाज़े की लग रही है जो सालों से बंद पड़ा है। अगर हम इस चाबी को उस पुराने दरवाज़े तक ले जाएं, तो शायद हमें वह खोया हुआ खज़ाना मिल जाए जिसके बारे में हमारे पुरखे बताया करते थे। चलो, बिना देर किए आगे का रास्ता ढूँढते हैं!",
             "prompt": f"Medium shot of {lead_anchor} and {pal_anchor} examining the mysterious golden key together with smiling curiosity, soft bokeh, {vstyle}"},
            {"setting": "फूलों से भरी पहाड़ी और बहती नदी के पास", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "pan_right",
             "dialogue": "दोनों बहादुर दोस्त अपने कदम आगे बढ़ाते हुए फूलों की घाटी और कल-कल बहती नदी के किनारे चलने लगे। रास्ते में उन्हें हवा की सरसराहट और परिंदों के चहकने की मधुर आवाज़ें सुनाई दे रही थीं। हर कदम के साथ उनका उत्साह बढ़ता जा रहा था, क्योंकि वे जानते थे कि सच्ची दोस्ती और हिम्मत से वे किसी भी बड़ी पहेली को आसानी से सुलझा सकते हैं।",
             "prompt": f"Dynamic tracking shot of {lead_anchor} and {pal_anchor} happily walking through rolling green hills and colorful wildflowers, Pixar CGI, {vstyle}"},
            {"setting": "पुराने लकड़ी के दरवाज़े के सामने", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "देखो भालू भाई, हम आखिरकार उस विशालकाय रहस्यमयी दरवाज़े तक पहुँच ही गए! इस पर जंगली बेलें और रंग-बिरंगे काई जमे हुए हैं, और बीच में ठीक उसी आकार का एक चाबी का छेद बना हुआ है। मेरी धड़कनें तेज़ हो रही हैं। मैं धीरे से इस सुनहरी चाबी को ताले में घुमाने जा रहा हूँ। सब कुछ ठीक रहेगा ना?",
             "prompt": f"Low-angle 3D view of cute characters looking up at an overgrown ancient wooden door with an ornate keyhole, magical particles, {vstyle}"},
            {"setting": "जादुई बगीचे के अंदर चमचमाती धूप", "speaker": pal_name, "voice_id": pal_voice, "camera": "zoom_out",
             "dialogue": "क्लिक की आवाज़ आई और भारी दरवाज़ा धीरे-धीरे अपने आप खुलने लगा! ज़रा अपनी आँखों पर यकीन करो छोटू, अंदर तो मीठे जादुई फलों, चमकती तितलियों और बहुरंगी फव्वारों का एक अद्भुत नज़ारा है! हमारी मेहनत और समझदारी रंग लाई, हमने जंगल का सबसे बड़ा खोया हुआ रहस्य आखिरकार खोल ही दिया!",
             "prompt": f"Joyful celebratory wide shot of {lead_anchor} and {pal_anchor} cheering as the gate opens to reveal a sunlit wonderland, colorful balloons and confetti, {vstyle}"},
            {"setting": "शाम के वक्त सुंदर खेत के बीच", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "orbit",
             "dialogue": "ढलती हुई शाम के साथ आसमान में नारंगी और गुलाबी रंग बिखरने लगे थे। हमारे दोनों प्यारे जासूस थके हुए लेकिन बेहद खुश थे। उन्होंने आज यह साबित कर दिखाया कि जब सच्चे दोस्त मिलकर किसी पहेली की तह तक जाने की ठान लेते हैं, तो नामुमकिन भी मुमकिन हो जाता है। पूरा जंगल आज उनकी समझदारी और बहादुरी के गीत गा रहा था।",
             "prompt": f"Warm twilight 3D render of happy friends sharing apples beside the cozy barn, soft purple and amber sky, high gloss render, {vstyle}"},
            {"setting": "दूर जंगल के छोर पर रहस्यमयी रोशनी", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "लेकिन ज़रा रुको भालू भाई! क्या तुमने वह देखा? दूर उस पुरानी पहाड़ी और पवनचक्की के ऊपर अचानक एक नीली जादुई रोशनी चमकने लगी है और हवा में एक नई धुन गूंज रही है! ऐसा लगता है कि आज का रहस्य तो सिर्फ एक शुरुआत थी, और कल एक और बहुत बड़ा रोमांच हमारा इंतज़ार कर रहा है!",
             "prompt": f"Atmospheric dusk shot of {lead_anchor} looking toward a distant glowing portal in the whispering woods, mysterious golden sparkles, {vstyle}"},
        ]
    else:
        fallback_title = title_seed or f"{lead_name}'s Great Discovery"
        fallback_synopsis = f"{lead_name} and {pal_name} discover a mysterious golden key on the farm and work together to unlock a forgotten garden treasure."
        fallback_hook = "A soft, melodic chime echoes from the distant windmill, revealing an ancient clue."
        
        templates = [
            {"setting": "Sunny green farmyard with red wooden barn", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "pan_left",
             "dialogue": "Good morning, explorers! It was a radiant, golden sunrise across the rolling green hills of the farm, where wildflowers swayed gently in the breeze. Warm sunbeams filtered through the tall apple trees, painting the rustic wooden barn in rich amber tones. Everything felt calm and peaceful, yet an undeniable sense of magic whispered through the morning air, hinting that today was not going to be an ordinary day.",
             "prompt": f"Wide establishing cinematic shot of sunny green farm, rustic wooden barn, golden volumetric sunbeams, {vstyle}"},
            {"setting": "Near the wooden fence and barn doors", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "Hey partner, come take a close look at this! Resting right here on the sunlit fence post is an ornate, glowing golden key with mysterious carvings etched along its spine. Someone must have left it here very recently, or maybe it has been waiting decades for us to uncover its secret. What incredible hidden lock do you think this unlocks?",
             "prompt": f"Close-up 3D render of {lead_anchor} pointing excitedly at a glowing golden key resting on an old wooden fence, rich depth of field, {vstyle}"},
            {"setting": "Along the sunlit orchard pathway", "speaker": pal_name, "voice_id": pal_voice, "camera": "zoom_in",
             "dialogue": "That looks remarkably like the key from the old valley legends our elders used to speak of! If the stories are true, this unlocks the overgrown iron arbor gate at the edge of the forgotten orchard. We have solved tricky puzzles before, and together there is nothing we cannot figure out. Let us follow the cobblestone path and see where it leads!",
             "prompt": f"Medium shot of {lead_anchor} and {pal_anchor} examining the mysterious golden key together with smiling curiosity, soft bokeh, {vstyle}"},
            {"setting": "Rolling wildflower hills and babbling brook", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "pan_right",
             "dialogue": "Side by side, our two adventurous friends marched happily through the vibrant sunflower fields and across the whispering wooden footbridge. The gentle burble of the stream matched the rhythm of their footsteps, and songbirds chirped cheerily overhead. Every turn of the trail brought new clues, reminding them that true discovery is sweetest when shared with a loyal companion.",
             "prompt": f"Dynamic tracking shot of {lead_anchor} and {pal_anchor} happily walking through rolling green hills and colorful wildflowers, Pixar CGI, {vstyle}"},
            {"setting": "Before the overgrown mossy garden gate", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "Here it is! An ancient, ivy-draped wooden gate with a gleaming brass keyhole nestled right in the center. My heart is beating with excitement! I am carefully inserting the golden key into the lock now. Let us turn it together on the count of three—one, two, three!",
             "prompt": f"Low-angle 3D view of cute characters looking up at an overgrown ancient wooden door with an ornate keyhole, magical particles, {vstyle}"},
            {"setting": "Inside the sunlit enchanted garden", "speaker": pal_name, "voice_id": pal_voice, "camera": "zoom_out",
             "dialogue": "With a crisp, satisfying click, the heavy gate swung wide open! Feast your eyes on this wondrous paradise—glowing crystalline fruits, fluttering rainbow butterflies, and a fountain of sparkling sweet water! All our hard work and deduction paid off, and we have revealed the valley's greatest wonder together!",
             "prompt": f"Joyful celebratory wide shot of {lead_anchor} and {pal_anchor} cheering as the gate opens to reveal a sunlit wonderland, colorful balloons and confetti, {vstyle}"},
            {"setting": "Cozy sunset pasture beside the barn", "speaker": "Narrator", "voice_id": def_narrator_voice, "camera": "orbit",
             "dialogue": "As golden dusk melted into a tranquil purple twilight, our triumphant heroes gathered beside the warm lantern light of the barn. Sharing sweet apples and recounting their favorite moments of the journey, they knew that true courage and teamwork had turned a simple mystery into an unforgettable triumph.",
             "prompt": f"Warm twilight 3D render of happy friends sharing apples beside the cozy barn, soft purple and amber sky, high gloss render, {vstyle}"},
            {"setting": "Edge of the forest at twilight", "speaker": lead_name, "voice_id": lead_voice, "camera": "dolly_in",
             "dialogue": "Wait just a second, partner! Did you catch that faint, shimmering melody drifting down from the old windmill on the far ridge? Look at those mysterious azure sparkles swirling in the evening breeze! Something tells me today's breakthrough was only chapter one, and tomorrow's quest will be even bigger!",
             "prompt": f"Atmospheric dusk shot of {lead_anchor} looking toward a distant glowing portal in the whispering woods, mysterious golden sparkles, {vstyle}"},
        ]

    count = max(3, min(int(target_scenes or 12), 25))
    scenes = []
    dur_target = float(scene_duration or 55.0)
    for i in range(count):
        idx = i % len(templates)
        t = templates[idx]
        sc_num = i + 1
        dur = dur_target
        scenes.append({
            "scene_num": sc_num,
            "duration_sec": dur,
            "setting": t["setting"],
            "characters": [lead_name, pal_name],
            "speaker": t["speaker"],
            "dialogue": t["dialogue"],
            "voice_id": t["voice_id"],
            "camera_motion": t["camera"],
            "visual_prompt": t["prompt"]
        })

    fallback_script = {
        "title": fallback_title,
        "synopsis": fallback_synopsis,
        "unresolved_hook": fallback_hook,
        "scenes": scenes
    }
    fallback_script["narrative_walkthrough"] = build_narrative_walkthrough(series_id, fallback_script, ep_num=len(ctx.get("episodes", [])) + 1)
    return fallback_script


def generate_single_scene(series_id: str, context: dict) -> dict:
    """Generates or auto-completes a single episodic scene based on full story context and prior scenes."""
    ctx = memory.get_continuity_context(series_id)
    if not ctx:
        return {}

    chars = ctx.get("characters", [])
    lang = (ctx.get("default_language") or "en").lower()
    def_narrator_voice = tts.default_voice_for_lang(lang)
    char_map = {c["name"].lower(): c for c in chars}
    char_desc = "\n".join([f"- {c['name']}{_hi_name(c, lang)} (Voice: {c.get('voice_id', def_narrator_voice)}): Visual: {c.get('visual_anchor', '')}" for c in chars]) or "None yet."

    title = context.get("title") or context.get("episode_title") or ctx.get("title") or "Episode"
    synopsis = context.get("synopsis") or "An exciting 3D adventure"
    scenes = context.get("scenes") or []
    target_scene_num = int(context.get("target_scene_num") or (len(scenes) + 1))
    target_dur = float(context.get("target_duration") or context.get("scene_duration") or 60)
    user_instruction = (context.get("instruction") or "").strip()

    prior_scenes_summary = []
    for sc in scenes:
        num = sc.get("scene_num") or 1
        if num < target_scene_num:
            dlg = (sc.get("dialogue") or "").strip()
            dlg_preview = (dlg[:160] + "...") if len(dlg) > 160 else dlg
            prior_scenes_summary.append(
                f"Scene {num} [{sc.get('setting', 'Unknown')}]: Speaker={sc.get('speaker', 'Narrator')}. Dialogue: \"{dlg_preview}\""
            )

    following_scenes_summary = []
    for sc in scenes:
        num = sc.get("scene_num") or 1
        if num > target_scene_num:
            dlg = (sc.get("dialogue") or "").strip()
            dlg_preview = (dlg[:120] + "...") if len(dlg) > 120 else dlg
            following_scenes_summary.append(
                f"Scene {num} [{sc.get('setting', 'Unknown')}]: Speaker={sc.get('speaker', 'Narrator')}. Dialogue: \"{dlg_preview}\""
            )

    prior_ctx_text = "\n".join(prior_scenes_summary) if prior_scenes_summary else "This is the opening scene (Scene 1) of the episode."
    following_ctx_text = f"\nSubsequent Scene Plans:\n" + "\n".join(following_scenes_summary) if following_scenes_summary else ""
    instruction_text = f"\nDirector's Specific Scene Direction: {user_instruction}\n" if user_instruction else ""

    lang_rule = (
        f"Language Requirement: HINDI. Write the 'dialogue' in natural, engaging Hindi (Devanagari script), e.g. 'अरे देखो! यहाँ क्या है!'. Default narrator voice_id: '{def_narrator_voice}'."
        if lang == "hi"
        else f"Language Requirement: {lang.upper()}. Write 'dialogue' in this language. Default narrator voice_id: '{def_narrator_voice}'."
    )

    prompt = f"""You are the Lead Screenwriter & Visual Director for the 3D animated series "{ctx.get('title')}".
Genre: {ctx.get('genre')}
{_brief_rule(ctx)}{SAFE_RULE}{NARRATION_RULE}{_places_rule(ctx)}Global 3D Visual Style: {ctx.get('visual_style')}
Aspect Ratio: {ctx.get('aspect_ratio', '16:9')}
{lang_rule}

CHARACTER VAULT & VISUAL ANCHORS:
{char_desc}

EPISODE PREMISE:
Title: {title}
Synopsis: {synopsis}

STORY CONTINUITY (PREVIOUS SCENES):
{prior_ctx_text}{following_ctx_text}{instruction_text}

TASK:
Write Scene {target_scene_num} directly continuing the narrative arc and story events from the preceding scenes!
If it happens somewhere other than the scene before, its first line says where they are now and how they got there
("थोड़ी देर बाद, सब बाज़ार पहुँचे..." / "A little later, they reached the market..."); an event that is still going
on (a match, a race, a party) stays where it was. Never repeat a line from the scenes before.

MANDATORY RULES:
1. SCENE DURATION & DIALOGUE LENGTH:
   - Target duration: {int(target_dur)} seconds.
   - The 'dialogue' is the spoken voiceover track. It MUST be substantial and take ~{int(target_dur)} seconds to speak aloud ({_length_rule(target_dur, lang)}).
   - If Narrator: Provide rich atmospheric scene-setting, suspense, curiosity, and emotional storytelling.
   - If Character: Express vibrant personality, emotion, dialogue, teamwork, and reaction to the unfolding events.
2. SPEAKER & VOICE:
   - Choose the speaker logically (Narrator or one of the characters from the Character Vault).
   - A speaker is always ONE name, never two joined ("A और B", "A and B"): something said together goes to one of them.
   - Assign their persistent 'voice_id' (Narrator: '{def_narrator_voice}').
3. 3D VISUAL PROMPT:
   - Detailed 3D prompt written in English for high-end Pixar/Octane CGI 3D image synthesis.
   - Include character visual anchors, camera perspective, lighting, rich textures, and dramatic 3D composition.
4. CAMERA MOTION:
   - Select the most cinematic camera movement: 'dolly_in', 'dolly_out', 'pan_left', 'pan_right', 'zoom_in', 'zoom_out', or 'orbit'.
5. PLACE ('set'): {{"place": what the place is, "kit": the closest of {_kit_list()} (indoors only when the scene
   is inside a room: a courtyard, आँगन, yard, garden or street is outdoors, e.g. village; "new" ONLY for a place unlike
   all of these), "location_name": the place's name, "era": ancient|modern|future, "culture": indian|western|japanese,
   "time": dawn|morning|noon|golden|dusk|night|midnight, "weather": clear|overcast|rain|storm|fog|snow, "mood": one or
   two words, "landmarks": 1-3 things seen there}} (time, weather, era and culture: exactly one of those words). When
   the scene happens in one of the KNOWN PLACES, use its exact name; when it stays where the scene before was, use that
   scene's place, time and weather.
6. 'setting': a short name for the scene (where it is and what happens), never "Scene N Setting".
"""

    models = ai.models() or ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    for m in models:
        try:
            raw = usage.studio_call(m, prompt, SINGLE_SCENE_SCHEMA, "Studio: one scene", ctx.get("title", ""), timeout=45)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict) and res.get("dialogue") and res.get("visual_prompt"):
                res["scene_num"] = target_scene_num
                res["duration_sec"] = float(res.get("duration_sec") or target_dur)
                spk = res.get("speaker", "").strip().lower()
                if not res.get("voice_id"):
                    if spk in char_map and char_map[spk].get("voice_id"):
                        res["voice_id"] = char_map[spk]["voice_id"]
                    else:
                        res["voice_id"] = def_narrator_voice
                if not res.get("camera_motion"):
                    res["camera_motion"] = "dolly_in"
                if not str(res.get("setting") or "").strip() or re.fullmatch(r"scene \d+ setting", str(res["setting"]).strip(), re.I):
                    st0 = res.get("set") if isinstance(res.get("set"), dict) else {}
                    res["setting"] = str(st0.get("place") or st0.get("location_name") or f"Scene {target_scene_num}")
                if isinstance(res.get("set"), dict):   # in the pickers' words (Night -> night, "Clear starry night" -> clear)
                    from studio.anim3d import sets as _sets
                    res["set"] = _sets.tidy_set(res["set"])
                if not res.get("characters"):
                    res["characters"] = [c["name"] for c in chars]
                try:
                    from studio import production as _prod
                    from studio.anim3d import director as _dir
                    if not res.get("lines") and res.get("dialogue"):   # "कबीर: …" lines: one line per speaker
                        # (the people of this scene and of the episode count too: a newcomer not in the vault yet,
                        # like चिपकू on 4 December, was given to the speaker before)
                        known = list(res.get("characters") or [])
                        for s0 in scenes:
                            known += list(s0.get("characters") or []) + [ln.get("speaker") for ln in s0.get("lines") or []
                                                                         if isinstance(ln, dict)]
                        res["lines"] = lines_from_dialogue(series_id, res, known)
                    for ln in res.get("lines") or []:
                        sp = (ln.get("speaker") or "").strip()
                        if _prod.is_narrator(sp):
                            ln["speaker"] = "Narrator"
                        else:
                            m_name = next((c["name"] for c in chars if _dir._same_name(sp, c.get("name", ""))), None)
                            if m_name:
                                ln["speaker"] = m_name
                    res = write_acting(series_id, res)
                except Exception as ae:
                    log.warning("Single scene acting prep failed: %s", ae)
                return res
        except Exception as e:
            log.warning("Storyteller single scene generation failed on %s: %s", m, e)

    # Procedural fallback if AI is offline
    return _build_single_scene_fallback(ctx, title, synopsis, scenes, target_scene_num, target_dur, lang, def_narrator_voice, char_map)


def _build_single_scene_fallback(
    ctx: dict,
    title: str,
    synopsis: str,
    scenes: list[dict],
    target_scene_num: int,
    target_dur: float,
    lang: str,
    def_narrator_voice: str,
    char_map: dict
) -> dict:
    """Procedural fallback to generate a coherent continuation scene when AI call is offline."""
    chars = ctx.get("characters", [])
    vstyle = ctx.get("visual_style") or "high-gloss 3D Pixar toy CGI, octane render, soft volumetric lighting, vibrant primary colors, 8k"

    lead_name = chars[0]["name"] if chars else ("Roo" if lang != "hi" else "वीर")
    lead_voice = chars[0].get("voice_id", def_narrator_voice) if chars else def_narrator_voice
    lead_anchor = chars[0].get("visual_anchor", f"cute 3D cartoon {lead_name}") if chars else f"cute 3D cartoon {lead_name}"

    pal_name = chars[1]["name"] if len(chars) > 1 else ("Barnaby" if lang != "hi" else "गोलू")
    pal_voice = chars[1].get("voice_id", def_narrator_voice) if len(chars) > 1 else lead_voice
    pal_anchor = chars[1].get("visual_anchor", f"cute 3D cartoon {pal_name}") if len(chars) > 1 else lead_anchor

    prev_scene = scenes[-1] if scenes else None
    prev_setting = prev_scene.get("setting", "") if prev_scene else ""
    prev_speaker = prev_scene.get("speaker", "") if prev_scene else ""

    if prev_speaker == lead_name:
        chosen_speaker = pal_name
        chosen_voice = pal_voice
    elif prev_speaker == pal_name:
        chosen_speaker = "Narrator"
        chosen_voice = def_narrator_voice
    else:
        chosen_speaker = lead_name
        chosen_voice = lead_voice

    camera_motions = ["dolly_in", "zoom_in", "pan_left", "orbit", "pan_right", "dolly_out"]
    chosen_cam = camera_motions[(target_scene_num - 1) % len(camera_motions)]

    if lang == "hi":
        fallback_setting = f"{prev_setting} से आगे का रास्ता" if prev_setting else f"दृश्य {target_scene_num} - रहस्यमयी स्थान"
        if chosen_speaker == "Narrator":
            dlg = f"कहानी के इस नए मोड़ पर, वातावरण और भी रोमांचक हो गया। हवा में एक हल्की सी सिहरन थी और चारों तरफ फैली रहस्यमयी रोशनी ने एक नया रास्ता दिखाया। हमारे बहादुर साथी बिना किसी डर के आगे बढ़ रहे थे, क्योंकि वे जानते थे कि हर पहेली का हल हिम्मत और समझदारी में छुपा होता है।"
        elif chosen_speaker == lead_name:
            dlg = f"अरे {pal_name}, ज़रा यहाँ देखो! मुझे लगता है कि हम अपनी मंजिल के बहुत करीब पहुँच चुके हैं। सामने जो चमकती हुई संरचना दिखाई दे रही है, वह ज़रूर किसी बड़े रहस्य का दरवाज़ा है। चलो मिलकर इसे ध्यान से देखते हैं और पता लगाते हैं कि आगे क्या छुपा है!"
        else:
            dlg = f"{lead_name}, तुम बिल्कुल सही कह रहे हो! यह नज़ारा सचमुच अद्भुत है। हमें बहुत सावधानी से कदम बढ़ाने होंगे ताकि कोई भी ज़रूरी सुराग हमसे छूट न जाए। मुझे पूरा भरोसा है कि हमारी दोस्ती और लगन से हम इस रहस्य को ज़रूर सुलझा लेंगे!"
        vprompt = f"Cinematic 3D render of {lead_anchor} and {pal_anchor} exploring {fallback_setting}, dynamic volumetric godrays, glowing atmospheric magical sparkles, octane render, {vstyle}"
    else:
        fallback_setting = f"Path advancing from {prev_setting}" if prev_setting else f"Scene {target_scene_num} - Enchanted Realm"
        if chosen_speaker == "Narrator":
            dlg = f"At this thrilling juncture of their adventure, the atmosphere grew even more enchanting. Soft luminous particles drifted through the air, highlighting a newly uncovered pathway ahead. Our courageous friends pressed forward with unwavering curiosity, determined to uncover every piece of the puzzle."
        elif chosen_speaker == lead_name:
            dlg = f"Look closely over there, {pal_name}! I believe we are closer to the heart of the mystery than ever before. That shimmering architecture in the distance must hold the answer we have been searching for. Let us work together and see what secrets it reveals!"
        else:
            dlg = f"You are absolutely right, {lead_name}! This is truly an astonishing sight. We must examine the clues carefully so we do not miss anything important. Together, with our teamwork, there is no challenge we cannot overcome!"
        vprompt = f"Cinematic 3D render of {lead_anchor} and {pal_anchor} exploring {fallback_setting}, dynamic volumetric godrays, glowing atmospheric magical sparkles, octane render, {vstyle}"

    return {
        "scene_num": target_scene_num,
        "duration_sec": float(target_dur),
        "setting": fallback_setting,
        "characters": [lead_name, pal_name],
        "speaker": chosen_speaker,
        "voice_id": chosen_voice,
        "camera_motion": chosen_cam,
        "dialogue": dlg,
        "visual_prompt": vprompt
    }


NARRATIVE_SCHEMA = {"type": "OBJECT", "properties": {
    "why_this_episode": {"type": "STRING"}, "bridge_from_last": {"type": "STRING"},
    "journey": {"type": "STRING"}, "next_teaser": {"type": "STRING"}},
    "required": ["why_this_episode", "bridge_from_last", "journey", "next_teaser"]}

# when no AI can write it: a "why" that fits the kind of show, not the same kids' line for every format
WHY_BY_CATEGORY = {
    "en": {"Kids & Family": "It turns a small everyday problem kids know into a fun adventure, with a feeling they recognise.",
           "Horror & Thriller": "It plays on a fear everyone shares: something familiar that turns out not to be safe.",
           "Documentary & Education": "It brings a real story from the past close, through the people who lived it.",
           "Anime & Stylised": "It gives the heroes a challenge that tests what they believe in.",
           "Cinematic Fiction": "It puts the characters in a choice viewers have faced themselves.",
           "Faceless Channels": "It speaks to a struggle many viewers are going through right now."},
    "hi": {"Kids & Family": "यह एपिसोड बच्चों की रोज़ की एक छोटी-सी परेशानी को मज़ेदार रोमांच में बदल देता है, जिससे वे खुद को जोड़ पाते हैं।",
           "Horror & Thriller": "यह उस डर को छूता है जो हम सब जानते हैं: कोई जानी-पहचानी चीज़ जो अचानक सुरक्षित नहीं लगती।",
           "Documentary & Education": "यह अतीत की एक सच्ची कहानी को उन लोगों के ज़रिए पास लाता है जिन्होंने उसे जिया।",
           "Anime & Stylised": "यह हमारे नायकों के सामने ऐसी चुनौती रखता है जो उनके विश्वास की परीक्षा लेती है।",
           "Cinematic Fiction": "यह किरदारों को ऐसे फ़ैसले के सामने खड़ा करता है जिसका सामना दर्शक खुद कर चुके हैं।",
           "Faceless Channels": "यह उस संघर्ष की बात करता है जिससे आज बहुत से दर्शक गुज़र रहे हैं।"},
}


def _clean_walk(w) -> dict:
    if not isinstance(w, dict):
        return {}
    keys = ("why_this_episode", "bridge_from_last", "journey", "next_teaser")
    return {k: str(w.get(k) or "").strip()[:600] for k in keys if str(w.get(k) or "").strip()}


def _walk_from_ai(s: dict, script_or_ep: dict, ep_num: int, prev_ep: dict | None) -> dict:
    """One AI call that writes the four notes from the episode itself (for episodes made before the script writer
    wrote them)."""
    if not ai.ready():
        return {}
    fmt = formats.resolve(s)
    lang = (s.get("default_language") or "en").lower()
    lines = []
    for sc in (script_or_ep.get("scenes") or script_or_ep.get("script") or [])[:10]:
        for ln in (sc.get("lines") or [])[:2]:
            if ln.get("text"):
                lines.append(f"{ln.get('speaker', '')}: {ln['text']}")
    prompt = f"""You are the showrunner of the YouTube series "{s.get('title', '')}" ({fmt['name']}, {fmt['category']};
audience {fmt['audience']}; tone: {fmt['story']['tone']}).
Write short notes about Episode {ep_num}: "{script_or_ep.get('title', '')}", in the language "{lang}"{' (Devanagari)' if lang == 'hi' else ''}.
What happens: {str(script_or_ep.get('synopsis') or script_or_ep.get('summary') or '')[:900]}
Some lines: {' | '.join(lines)[:900] or '-'}
Ending / hook: {script_or_ep.get('unresolved_hook') or '-'}
Previous episode: {(f"{prev_ep.get('title', '')}: {str(prev_ep.get('summary', ''))[:300]} (hook: {prev_ep.get('unresolved_hook', '')})") if prev_ep else 'none, this is the first episode'}

1-2 sentences each, specific to THIS episode and format, never generic: why_this_episode (why viewers will relate
to it or care: the real-life feeling, question, fear, history or lesson it touches), bridge_from_last, journey,
next_teaser.
"""
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, NARRATIVE_SCHEMA, "Studio: director's notes", s.get("title", ""),
                                    timeout=30, temperature=0.7)
            w = _clean_walk(raw[0] if isinstance(raw, tuple) else raw)
            if len(w) >= 3:
                return w
        except Exception as e:  # noqa: BLE001
            log.warning("director's notes from %s failed: %s", m, e)
    return {}


def build_narrative_walkthrough(series_id: str, script_or_ep: dict, ep_num: int | None = None) -> dict:
    """The Director's Narrative for an episode: why it was chosen (what makes it relatable), how it follows the last
    one, what happens, and what comes next, plus the same as one spoken text.

    Written for THIS episode: by the script writer along with the script (its 'walkthrough'), else by one AI call
    from the episode, else from the episode's own facts with a 'why' that fits the kind of show."""
    s = memory.get_series(series_id) or {}
    series_title = s.get("title", "3D Series")
    lang = (s.get("default_language") or "en").lower()
    episodes = s.get("episodes", [])
    fmt = formats.resolve(s)

    current_ep_num = ep_num or script_or_ep.get("episode_num") or (len(episodes) + 1)
    title = script_or_ep.get("title") or f"Episode {current_ep_num}"
    synopsis = script_or_ep.get("synopsis") or script_or_ep.get("summary") or ""
    hook = script_or_ep.get("unresolved_hook") or ""
    prev_ep = None
    if current_ep_num > 1 and episodes:
        prev_ep = next((e for e in episodes if e.get("episode_num") == current_ep_num - 1), None)

    w = _clean_walk(script_or_ep.get("walkthrough")) or _walk_from_ai(s, script_or_ep, current_ep_num, prev_ep)
    hi = lang == "hi"
    why = w.get("why_this_episode") or WHY_BY_CATEGORY["hi" if hi else "en"].get(fmt["category"]) or ""
    if w.get("bridge_from_last"):
        bridge = w["bridge_from_last"]
    elif prev_ep:
        bridge = (f"पिछले एपिसोड '{prev_ep.get('title', '')}' के अंत में: {prev_ep.get('unresolved_hook') or prev_ep.get('summary', '')}"
                  if hi else f"Last time, in '{prev_ep.get('title', '')}': {prev_ep.get('unresolved_hook') or prev_ep.get('summary', '')}")
    else:
        bridge = (f"'{series_title}' का पहला एपिसोड: यहीं से कहानी शुरू होती है।" if hi
                  else f"The first episode of '{series_title}': where the story begins.")
    journey = w.get("journey") or synopsis
    teaser = w.get("next_teaser") or hook
    if hi:
        spoken = (f"नमस्ते! '{series_title}' के एपिसोड {current_ep_num}, '{title}' में आपका स्वागत है। {bridge} "
                  f"{why} {journey} {teaser}").strip()
    else:
        spoken = (f"Welcome to Episode {current_ep_num} of {series_title}: '{title}'. {bridge} {why} {journey} "
                  f"{teaser}").strip()
    return {
        "episode_num": current_ep_num,
        "title": title,
        "context_motivation": why,
        "previous_bridge": bridge,
        "current_journey": journey,
        "next_teaser": teaser,
        "full_spoken_script": re.sub(r"\s+", " ", spoken).replace("।।", "।"),
        "written_by": "script" if script_or_ep.get("walkthrough") else ("ai" if w else "template"),
    }


def get_or_create_episode_narrative(series_id: str, ep_num: int) -> dict:
    """Returns or generates the narrative walkthrough for an existing episode."""
    ep = memory.get_episode(series_id, ep_num)
    if not ep:
        return {}
    nw = ep.get("narrative_walkthrough")
    if nw and nw.get("written_by") in ("script", "ai"):
        return nw
    walkthrough = build_narrative_walkthrough(series_id, ep, ep_num)
    ep["narrative_walkthrough"] = walkthrough
    memory.add_episode(series_id, ep)
    return walkthrough



def get_market_trends(country: str = "IN") -> list[dict]:
    """Returns curated and AI-analyzed viral 3D animation series concepts tailored to the selected country/market.

    Each blueprint includes title, genre, target audience, visual aesthetic, logline, viral hook, and character seeds.
    """
    country_code = (country or "IN").strip().upper()

    trends_map = {
        "IN": [
            {
                "id": "in_panchatantra_3d",
                "title": "Panchatantra 3D: Forest Detective Friends",
                "category": "🔥 140M+ Monthly Views Trend",
                "genre": "3D Moral Cartoon Fables",
                "target_audience": "Preschool & Kids (Ages 3-8)",
                "default_language": "hi",
                "logline": "In the enchanted forest of Naimisha, wise little Bhalu Bhai (Brown Bear) and his speedy bunny pal Chhotu solve daily animal mysteries using kindness, wits, and ancient moral fables.",
                "hook": "Every episode leaves a curious footprint or nature clue that unlocks the secret tree of wisdom.",
                "visual_style": "high-gloss 3D Pixar toy CGI, octane render, soft volumetric lighting, vibrant primary colors, 8k",
                "character_seed": [
                    {"name": "Bhalu Bhai", "species": "Brown Bear", "personality": "Wise, calm, loves sweet mangoes and problem solving", "visual_anchor": "cute chubby brown bear, bright yellow knit scarf, glossy Pixar eyes", "voice_id": "hi-IN-MadhurNeural"},
                    {"name": "Chhotu", "species": "White Bunny", "personality": "Brave, energetic, super-fast explorer", "visual_anchor": "tiny fluffy white bunny cub, sky blue bow tie, pink inner ears", "voice_id": "hi-IN-SwaraNeural"}
                ],
                "sample_episodes": ["The Mystery of the Vanishing Honey Pot", "The Singing River Riddle", "The Brave Little Firefly's Lantern"]
            },
            {
                "id": "in_mythology_wonder",
                "title": "Bal Veer & The Secret Sky Kingdom",
                "category": "Mythology Wonder 3D",
                "genre": "Mythological Fantasy 3D",
                "target_audience": "Kids & Family (Ages 5-11)",
                "default_language": "hi",
                "logline": "A spirited young Indian boy discovers magic feather sandals that let him hop across golden monsoon cloud temples, helping celestial baby critters solve playful cosmic puzzles.",
                "hook": "Collecting the 7 mystic glowing lotus petals hidden across ancient sacred groves.",
                "visual_style": "dreamy 3D cinematic animation, golden hour volumetric godrays, glowing celestial magic, vibrant Indian motifs, 8k",
                "character_seed": [
                    {"name": "Veer", "species": "Young Hero", "personality": "Playful, adventurous, compassionate and daring", "visual_anchor": "spirited 3d indian cartoon boy, crimson cape, glowing feather sneakers", "voice_id": "hi-IN-MadhurNeural"},
                    {"name": "Golu", "species": "Baby Cloud Critter", "personality": "Cute, giggly, floats around like cotton candy", "visual_anchor": "sparkling chubby baby cloud with rosy cheeks and tiny golden crown", "voice_id": "hi-IN-SwaraNeural"}
                ],
                "sample_episodes": ["The Golden Cloud Bridge", "The Mischievous Wind Sprite", "The Celestial Lotus Awakening"]
            },
            {
                "id": "in_gully_inventors",
                "title": "Gully Gang 3D: The Secret Toy Inventors",
                "category": "STEM & Town Adventures",
                "genre": "Modern Neighborhood 3D",
                "target_audience": "Kids (Ages 4-10)",
                "default_language": "hi",
                "logline": "Two clever neighborhood kids build hilarious DIY gadgets from recycled rickshaw bells and wooden gears, rescuing lost street puppies and fixing town mysteries.",
                "hook": "Their secret rooftop treehouse mailbox receives mystery envelopes from a mysterious neighbor.",
                "visual_style": "colorful 3D claymation aesthetic, stylized modern Indian streets, sunlit pastel buildings, warm textures",
                "character_seed": [
                    {"name": "Kabir", "species": "Kid Tinkerer", "personality": "Passionate inventor with a pocket full of tools", "visual_anchor": "spunky 3d boy with magnifying goggles and cool tool apron", "voice_id": "hi-IN-MadhurNeural"},
                    {"name": "Ananya", "species": "Tech Whiz", "personality": "Logical, witty, quick with puzzles", "visual_anchor": "bright girl with high ponytail, denim jacket and glowing smartwatch", "voice_id": "hi-IN-SwaraNeural"}
                ],
                "sample_episodes": ["The Flying Rickshaw Gadget", "The Case of the Missing Mangoes", "The Midnight Rooftop Signal"]
            },
            {
                "id": "in_aryavarta_detectives",
                "title": "Aryavarta 3D: Royal Palace Mysteries",
                "category": "🔥 Realistic Historical Human Drama Trend",
                "genre": "Cinematic Historical 3D Drama",
                "target_audience": "Family & Youth (Ages 10+)",
                "default_language": "hi",
                "logline": "In an ancient majestic Indian kingdom, wise scholar Acharya Dev and the quick-witted Princess Malini solve deep political riddles, lost relic thefts, and palace conspiracies.",
                "hook": "Every episode decodes an ancient Sanskrit cipher etched on copper temple plates.",
                "visual_style": "cinematic 3D live-action aesthetic, photorealistic human characters, natural golden hour lighting, rich ancient silk attire, 8k cinematic",
                "character_seed": [
                    {"name": "Acharya Dev", "species": "Human Royal Scholar", "personality": "Wise investigator of ancient secrets", "visual_anchor": "dignified Indian scholar with saffron robes, rudraksha mala, sharp expressive eyes", "voice_id": "hi-IN-MadhurNeural"},
                    {"name": "Princess Malini", "species": "Human Archer & Strategist", "personality": "Courageous, quick-witted, tactical", "visual_anchor": "brave Indian princess in royal silk armor with golden recurve bow", "voice_id": "hi-IN-SwaraNeural"}
                ],
                "sample_episodes": ["The Mystery of the Stolen Scepter", "The Whispering Stone Inscription", "The Siege of the Sun Temple"]
            },
            {
                "id": "in_dadi_bedtime",
                "title": "Dadi Ma's 3D Bedtime Jadoo",
                "category": "Cozy Bedtime / Lullaby",
                "genre": "Calm Bedtime 3D Fables",
                "target_audience": "Toddlers & Preschool (Ages 2-6)",
                "default_language": "hi",
                "logline": "Gentle, soothing nighttime stories where glowing moonlit forest creatures tuck into bed, learning sweet lessons of gratitude, kindness, and sweet dreams.",
                "hook": "Soft twinkling stars and calming melodies designed to relax kids into peaceful sleep.",
                "visual_style": "soft pastel 3D squishy toy aesthetic, cozy twilight glow, glowing stars, pillowy soft textures",
                "character_seed": [
                    {"name": "Dadi Ma", "species": "Warm Storyteller", "personality": "Loving, gentle, soothing bedtime voice", "visual_anchor": "kind smiling Indian grandmother with silver hair bun, warm pink shawl", "voice_id": "hi-IN-SwaraNeural"},
                    {"name": "Tara", "species": "Twinkling Star", "personality": "Sleepy, sweet baby star that glimmers softly", "visual_anchor": "glowing golden star with cute cartoon smile and nightcap", "voice_id": "hi-IN-SwaraNeural"}
                ],
                "sample_episodes": ["The Sleepy Moon Bear", "The River That Sings Lullabies", "Where Do Dreams Go?"]
            }
        ],
        "US": [
            {
                "id": "us_cyber_detectives",
                "title": "Cyber Detectives: Neo-Metropolis 2099",
                "category": "🔥 Realistic 3D Human Sci-Fi Trend",
                "genre": "Cinematic 3D Human Sci-Fi Drama",
                "target_audience": "Teens & Adults (Ages 13+)",
                "default_language": "en",
                "logline": "In a rain-slicked neon metropolis, human Cyber Detective Kabir and neural engineer Dr. Maya solve high-stakes technological mysteries and uncover rogue AI syndicates.",
                "hook": "Every crime scene contains a glitching memory shard that reveals a piece of the city's hidden conspiracy.",
                "visual_style": "hyper-realistic 3D Unreal Engine 5 render, cinematic lighting, realistic human skin textures, ray tracing, neon rain reflections, 8k photorealistic",
                "character_seed": [
                    {"name": "Inspector Kabir", "species": "Human Cyber Detective", "personality": "Sharp, observant, relentless truth seeker", "visual_anchor": "tall human detective in dark trenchcoat with neon collar glow, detailed realistic facial features", "voice_id": "en-US-ChristopherNeural"},
                    {"name": "Dr. Maya", "species": "Human Neural Scientist", "personality": "Brilliant, cautious, tech strategist", "visual_anchor": "sharp human female scientist with holographic glasses and lab tech suit", "voice_id": "en-US-JennyNeural"}
                ],
                "sample_episodes": ["The Ghost in the Hologram", "The Neon Blackout Mystery", "The Quantum Cipher Heist"]
            },
            {
                "id": "us_monster_trucks",
                "title": "Monster Truck Rescue Squad 3D",
                "category": "🔥 180M+ Monthly Views Phenomenon",
                "genre": "Vehicles & Teamwork 3D",
                "target_audience": "Toddlers & Preschool (Ages 2-6)",
                "default_language": "en",
                "logline": "Max the shiny red monster truck and his mini excavator pals build obstacle bridges, clear muddy roadways, and rescue stranded toy cars in Gearville.",
                "hook": "Every episode ends with an epic stunt ramp launch that solves a city challenge.",
                "visual_style": "high-gloss 3D Pixar toy CGI, shiny candy car paint, chunky rubber tires, vibrant primary colors, 8k",
                "character_seed": [
                    {"name": "Max", "species": "Monster Truck", "personality": "Brave, loud, cheerful leader", "visual_anchor": "candy red monster truck with big friendly cartoon eyes in windshield", "voice_id": "en-US-ChristopherNeural"},
                    {"name": "Pip", "species": "Mini Excavator", "personality": "Eager, energetic digger", "visual_anchor": "sunny yellow mini excavator with cute hard hat", "voice_id": "en-US-JennyNeural"}
                ],
                "sample_episodes": ["The Muddy Mountain Slide", "The Giant Ramp Rescue", "The Mystery Tunnel Bridge"]
            },
            {
                "id": "us_cosmo_critters",
                "title": "Cosmo Critters: Tiny Space Explorers",
                "category": "Space Discovery 3D",
                "genre": "Sci-Fi Kids 3D",
                "target_audience": "Kids (Ages 4-8)",
                "default_language": "en",
                "logline": "Four baby animal astronauts rocket across bouncy candy planets, collecting glowing cosmic stardust to power their spaceship's bubble engine.",
                "hook": "Each planet has a unique gravitational quirk (bouncy gravity, floating bubbles, color-changing ground).",
                "visual_style": "whimsical 3D cartoon, neon nebula volumetric glows, cute round astronaut suits, 8k",
                "character_seed": [
                    {"name": "Nova", "species": "Space Fox", "personality": "Clever navigator, loves stargazing", "visual_anchor": "orange fox in white NASA-style cartoon spacesuit with golden visor", "voice_id": "en-US-ChristopherNeural"},
                    {"name": "Orbit", "species": "Alien Puff", "personality": "Curious little floating alien pet", "visual_anchor": "sparkling turquoise fuzzy creature that glows when happy", "voice_id": "en-US-JennyNeural"}
                ],
                "sample_episodes": ["The Bouncy Jelly Asteroid", "The Lost Stardust Compass", "The Singing Ring of Saturn"]
            },
            {
                "id": "us_dino_daycare",
                "title": "Dino Daycare: Prehistoric Pals",
                "category": "Cute Dinosaurs",
                "genre": "Preschool 3D Fun",
                "target_audience": "Toddlers (Ages 2-5)",
                "default_language": "en",
                "logline": "Baby T-Rex and his gentle herbivore buddies learn sharing, roaring softly, and building gigantic block castles under the watchful eye of Mama Bronto.",
                "hook": "A volcano that erupts confetti and rainbow bubbles when the dinos clean up their toys.",
                "visual_style": "squishy 3D toy vinyl aesthetic, vibrant pastel prehistoric foliage, soft rounded edges",
                "character_seed": [
                    {"name": "Rexy", "species": "Baby T-Rex", "personality": "Excited, clumsy, learns to be gentle", "visual_anchor": "chubby emerald green baby dinosaur with tiny orange spots", "voice_id": "en-US-ChristopherNeural"},
                    {"name": "Penny", "species": "Baby Triceratops", "personality": "Thoughtful, loves stacking colorful blocks", "visual_anchor": "sweet lavender baby triceratops with soft pink horns", "voice_id": "en-US-JennyNeural"}
                ],
                "sample_episodes": ["Rexy's Gentle Roar", "The Big Block Tower", "The Rainbow Bubble Volcano"]
            },
            {
                "id": "us_backyard_detectives",
                "title": "Backyard Detective Club 3D",
                "category": "Mystery & Nature",
                "genre": "Adventure Mystery",
                "target_audience": "Kids (Ages 5-10)",
                "default_language": "en",
                "logline": "Two curious siblings shrink down with a magic looking-glass to explore the buzzing miniature society of garden bugs, frogs, and hedgehogs.",
                "hook": "Decoding miniature blueprints left by the Secret Squirrel Society.",
                "visual_style": "macro 3D depth of field, lush sunlit garden, vibrant dew drops, Pixar lighting",
                "character_seed": [
                    {"name": "Leo", "species": "Boy Explorer", "personality": "Observant, keeps a nature journal", "visual_anchor": "cute 3d boy in explorer vest with large magnifying glass", "voice_id": "en-US-ChristopherNeural"},
                    {"name": "Bella", "species": "Bug Whisperer", "personality": "Feisty, climbs everything, loves beetles", "visual_anchor": "energetic girl with braided pigtails and ladybug backpack", "voice_id": "en-US-JennyNeural"}
                ],
                "sample_episodes": ["The Mystery of the Acorn Vault", "The Firefly Traffic Jam", "The Secret Under the Flowerpot"]
            }
        ],
        "JP": [
            {
                "id": "jp_bento_town",
                "title": "Bento Town: Cute Food Spirits 3D",
                "category": "Chibi Anime 3D",
                "genre": "Whimsical Food Fantasy",
                "target_audience": "Kids & All Ages",
                "default_language": "ja",
                "logline": "In a cozy wooden bento box world, Onigiri-kun and Tamago-chan embark on cute culinary quests, helping hungry forest spirits find harmony.",
                "hook": "Secret delicious recipe magic that blooms into glowing sakura petals.",
                "visual_style": "chibi 3D anime, glossy porcelain glaze textures, kawaii expressions, pastel lighting",
                "character_seed": [
                    {"name": "Onigiri-kun", "species": "Rice Ball Spirit", "personality": "Loyal, cheerful, loves traveling", "visual_anchor": "smiling triangular rice ball with nori belt and blushing cheeks", "voice_id": "ja-JP-KeitaNeural"},
                    {"name": "Tamago-chan", "species": "Egg Roll Fairy", "personality": "Sweet, bubbly, dances gracefully", "visual_anchor": "golden sweet tamagoyaki fairy with tiny butter wings", "voice_id": "ja-JP-NanamiNeural"}
                ],
                "sample_episodes": ["The Golden Sesame Seed Quest", "The Sparkling Miso River", "The Great Cherry Blossom Feast"]
            },
            {
                "id": "jp_cloud_railway",
                "title": "Kitten Express: Cloud Railway 3D",
                "category": "Soothing Fantasy",
                "genre": "Gentle Adventure 3D",
                "target_audience": "Kids & Family",
                "default_language": "ja",
                "logline": "A fluffy calico kitten conducts a glowing miniature steam locomotive across floating cloud stations, delivering dreams and starlight letters.",
                "hook": "Mysterious golden tickets that take passengers to forgotten childhood memories.",
                "visual_style": "Studio Ghibli warmth meets 3D Pixar toy rendering, soft twilight atmosphere",
                "character_seed": [
                    {"name": "Conductor Mochi", "species": "Calico Kitten", "personality": "Polite, punctual, carries a pocket watch", "visual_anchor": "fluffy calico kitten in navy blue train conductor hat and brass whistle", "voice_id": "ja-JP-NanamiNeural"},
                    {"name": "Sparky", "species": "Firefly Lantern", "personality": "Gentle guiding light of the locomotive", "visual_anchor": "warm glowing firefly inside a brass vintage carriage lantern", "voice_id": "ja-JP-KeitaNeural"}
                ],
                "sample_episodes": ["The Sunset Cloud Station", "The Letter to the Moon", "The Whistle That Plays Melodies"]
            }
        ],
        "GB": [
            {
                "id": "gb_bramblewood",
                "title": "Bramblewood Hollow: Storybook Friends",
                "category": "Classic Storybook 3D",
                "genre": "Gentle Woodland Adventures",
                "target_audience": "Preschool & Kids (Ages 3-7)",
                "default_language": "en",
                "logline": "Barnaby the cozy badger and Pippa the hedgehog solve neighborly woodland conundrums, bake blackberry pies, and share afternoon tea.",
                "hook": "Finding hidden woodland treasures marked on Grandpa Badger's vintage map.",
                "visual_style": "Beatrix Potter-inspired 3D storybook, soft tactile felt & wood textures, warm teatime lighting",
                "character_seed": [
                    {"name": "Barnaby", "species": "Badger", "personality": "Wise, pipe-smoking gentleness, loves tea", "visual_anchor": "kind badgeman in tweed waistcoat and round brass spectacles", "voice_id": "en-GB-RyanNeural"},
                    {"name": "Pippa", "species": "Hedgehog", "personality": "Sprightly, carries an apron with blackberry stains", "visual_anchor": "cute hedgehog with soft quills and a gingham checked apron", "voice_id": "en-GB-SoniaNeural"}
                ],
                "sample_episodes": ["The Mystery of the Teapot Key", "The Autumn Blackberry Festival", "The Lost Windmill Sail"]
            }
        ]
    }

    # Return trends for matching country or fallback to India/US
    if country_code in trends_map:
        return trends_map[country_code]
    elif country_code in ("US", "CA", "AU"):
        return trends_map["US"]
    elif country_code in ("JP", "KR"):
        return trends_map["JP"]
    elif country_code in ("GB", "IE", "NZ"):
        return trends_map["GB"]
    else:
        return trends_map["IN"]



def _sync_legacy_fields(s: dict) -> None:
    """The script editor shows `speaker`, `dialogue` and `visual_prompt`; fill them from `lines` / `shots`
    so both views agree (production.normalize_scene treats an edit of the old fields as the new truth)."""
    lines = [x for x in (s.get("lines") or []) if (x.get("text") or "").strip()]
    if lines:
        s["dialogue"] = "\n".join(f"{x.get('speaker') or 'Narrator'}: {x['text'].strip()}" for x in lines)
        talkers = [x.get("speaker") for x in lines if (x.get("speaker") or "").lower() != "narrator"]
        s["speaker"] = talkers[0] if talkers else "Narrator"
        s["characters"] = sorted(set(s.get("characters") or []) | set(t for t in talkers if t))
    shots = [x for x in (s.get("shots") or []) if (x.get("visual_prompt") or "").strip()]
    if shots:
        if not (s.get("visual_prompt") or "").strip():
            s["visual_prompt"] = shots[0]["visual_prompt"]
        elif shots[0]["visual_prompt"].strip() != s["visual_prompt"].strip():
            shots.insert(0, {"visual_prompt": s["visual_prompt"], "camera_motion": s.get("camera_motion", "")})
        s["shots"] = shots


def missing_cast(script: dict, cast: list) -> list:
    """The chosen characters who got no line in the script."""
    said = set()
    for sc in script.get("scenes", []) or []:
        for ln in sc.get("lines") or []:
            said.add(str(ln.get("speaker") or "").strip().lower())
        if sc.get("speaker"):
            said.add(str(sc["speaker"]).strip().lower())
        for row in str(sc.get("dialogue") or "").splitlines():
            if ":" in row:
                said.add(row.split(":", 1)[0].strip().lower())
    return [n for n in cast if n.strip().lower() not in said]


LENGTHEN_SCHEMA = {"type": "OBJECT", "properties": {"scenes": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "scene_num": {"type": "INTEGER"},
    "lines": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "speaker": {"type": "STRING"}, "text": {"type": "STRING"}, "emotion": {"type": "STRING"}},
        "required": ["speaker", "text"]}}},
    "required": ["scene_num", "lines"]}}}, "required": ["scenes"]}


LENGTHEN_ONE_SCHEMA = {"type": "OBJECT", "properties": {"lines": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "speaker": {"type": "STRING"}, "text": {"type": "STRING"}, "emotion": {"type": "STRING"}},
    "required": ["speaker", "text"]}}}, "required": ["lines"]}


def _lengthen_one(sc: dict, num: int, scene_duration: float, lang: str, series_title: str, char_desc: str) -> None:
    """One short scene made as long as its chosen length: the same story with more back-and-forth, reactions and
    description. Tried twice when the first rewrite is still short."""
    want = words_for(scene_duration, lang)
    lines_lo, lines_hi = max(5, int(scene_duration / 8)), max(8, int(scene_duration / 4.5))
    for _attempt in range(2):
        have = spoken_words(sc)
        if have >= want * 0.85:
            return
        rows = [{"speaker": x.get("speaker"), "text": x.get("text"), "emotion": x.get("emotion", "")}
                for x in sc.get("lines") or []] or [{"speaker": sc.get("speaker", "Narrator"), "text": sc.get("dialogue", "")}]
        prompt = f"""Scene {num} of the series "{series_title}" is too short: its lines have {have} words, but the scene must
be spoken for {int(scene_duration)} seconds, which needs about {want} words in {lang.upper()} (the voices speak about
{WORDS_PER_SEC.get(lang, 2.3)} words per second). Rewrite its lines to between {int(want * 0.95)} and {int(want * 1.2)}
words in total, spread over {lines_lo} to {lines_hi} lines.
Keep its story, events, order, speakers and language exactly; add natural back-and-forth, reactions, questions,
feelings, small jokes and narrator description of what happens and how the place looks. Speakers may only be the ones
already in the scene, the Narrator, or these:
{char_desc}
Use "emotion" from calm|happy|excited|sad|scared|angry|whisper|mysterious|surprised.
Setting: {sc.get('setting', '')}
THE LINES NOW:
{json.dumps(rows, ensure_ascii=False)[:6000]}
"""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, LENGTHEN_ONE_SCHEMA, "Studio: lengthen scenes", series_title,
                                        timeout=60, temperature=0.6)
                res = raw[0] if isinstance(raw, tuple) else raw
                new = [x for x in (res or {}).get("lines", []) if str(x.get("text") or "").strip()]
                if new and sum(len(str(x["text"]).split()) for x in new) > have:
                    sc["lines"] = new
                    _sync_legacy_fields(sc)
                break
            except Exception as e:  # noqa: BLE001
                log.warning("lengthening scene %s with %s failed: %s", num, m, e)


def _lengthen_short_scenes(script: dict, scene_duration: float, lang: str, series_title: str, char_desc: str) -> None:
    """Scenes whose lines are too few for the chosen scene length (an AI often writes half) are made longer, one
    request per scene, four at a time: each request is small, so the AI really writes the length asked, and every
    scene is reached however many there are."""
    want = words_for(scene_duration, lang)
    scenes = script.get("scenes") or []
    short = [(i, sc) for i, sc in enumerate(scenes) if spoken_words(sc) < want * 0.85]
    if not short or not ai.ready():
        return
    import contextvars
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:   # (each keeps the user the AI calls are counted for)
        jobs = [pool.submit(contextvars.copy_context().run, _lengthen_one, sc, sc.get("scene_num") or i + 1,
                            scene_duration, lang, series_title, char_desc) for i, sc in short]
        for j in jobs:
            try:
                j.result()
            except Exception as e:  # noqa: BLE001
                log.warning("lengthening a scene failed: %s", e)


# every story is YouTube-safe and safe for children (plan 20 part J): our own characters, nothing a child could copy
# and get hurt by, nothing mean
SAFE_RULE = """YOUTUBE AND CHILD SAFETY (always): an original story with original characters only. Never use, copy or
imitate another show's characters, names, catchphrases, villages, songs or look (for example no Chhota Bheem, Motu
Patlu, Doraemon, Peppa Pig, Shiva). Nothing a child could copy and get hurt by: no playing with fire, matches, knives,
medicines, electricity or plastic bags, no climbing high places alone, no running into roads, no going off with
strangers. No real brands, no gore, no bullying shown as fun, no jokes about bodies, skin colour, caste or religion.
Kindness, courage and cleverness win.
"""
# narrator lines that can be shown (plan 20 part M2): the 3D director acts what they say
NARRATION_RULE = """NARRATOR LINES: say what can be SHOWN, who does what, where, with what ("राजू दौड़कर नदी की ओर गया",
"मीरा ने पेड़ से आम तोड़ा", "Meera picked up the ball"), and how they feel ("सब खुश हो गए"), not abstract summaries;
never repeat what a character has just said.
"""


def _brief_rule(ctx: dict) -> str:
    """The creator's own concept for the series (pasted when it was created): every idea and script follows it."""
    b = str(ctx.get("brief") or "").strip()
    return f"SERIES CONCEPT FROM THE CREATOR (follow its world, characters, tone and facts):\n{b[:4000]}\n" if b else ""



def _threads_rule(ctx: dict) -> str:
    """The story so far (plan 15 J): threads still open, rivalries and standings after the latest episode."""
    if ctx.get("continuity") == "standalone":   # chosen in New 3D Series: no episode continues another
        return ("CONTINUITY: this show's episodes stand alone: each is a new, complete adventure with the same "
                "characters; do not continue earlier cliffhangers or threads.\n")
    t = ctx.get("story_threads") or {}
    parts = []
    if t.get("open_threads"):
        parts.append("open threads: " + "; ".join(str(x) for x in t["open_threads"][:8]))
    if t.get("rivalries"):
        parts.append("rivalries: " + "; ".join(str(x) for x in t["rivalries"][:6]))
    if str(t.get("standings") or "").strip():
        parts.append("standings: " + str(t["standings"])[:400])
    return ("STORY SO FAR (pick these up and pay them off over the coming episodes; never contradict them): "
            + " | ".join(parts) + "\n") if parts else ""


def _places_rule(ctx: dict) -> str:
    """Places the series already has (Location Vault): the story reuses their exact names when it goes back there."""
    names = [n for n in (ctx.get("locations") or []) if n][:30]
    if not names:
        return ""
    info = {str(p.get("name") or "").lower(): p for p in (ctx.get("places") or []) if isinstance(p, dict)}
    rows = []
    for n in names:
        p = info.get(str(n).lower()) or {}
        about = str(p.get("about") or "").strip()
        things = ", ".join(t for t in (p.get("things") or []) if t)
        rows.append(f"- {n}" + (f": {about}" if about else "") + (f" (what stands there: {things})" if things else ""))
    # the show's home places: most scenes happen there, so the show feels like one world; a few new ones are fine
    return ("KNOWN PLACES of this series (the show's own world; when a scene happens in one of them, use its exact name "
            "as the set's location_name, and describe it as it is below):\n" + "\n".join(rows) + "\n"
            "Set most scenes (at least 3 in 4) in these places. Use at most 2 NEW places in this episode, each with a "
            "short proper name, only where the story truly goes somewhere else.\n")



# the acting of one scene (plan 14, Stage 3): asked for scene by scene after the script is written, several at a
# time, so the script itself is as quick as before and one slow scene never holds up the rest
ACTING_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "setup": {"type": "OBJECT", "properties": {
            "things": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "thing": {"type": "STRING"}, "color": {"type": "STRING"}, "count": {"type": "INTEGER"},
                "size": {"type": "STRING"}, "where": {"type": "STRING"}}}},
            "start": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "who": {"type": "STRING"}, "where": {"type": "STRING"}}}}}},
        "lines": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "i": {"type": "INTEGER"},
            "do": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "who": {"type": "STRING"}, "act": {"type": "STRING"}, "target": {"type": "STRING"},
                "at": {"type": "STRING"}, "while_talking": {"type": "BOOLEAN"}}}},
            "camera": {"type": "OBJECT", "properties": {
                "shot": {"type": "STRING"}, "on": {"type": "STRING"}, "with": {"type": "STRING"}}},
            "react": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "who": {"type": "STRING"}, "to": {"type": "STRING"}, "face": {"type": "STRING"}, "at": {"type": "STRING"}}}}},
            "required": ["i"]}},
        # everything the lines mention that a viewer would expect to see (What's on screen compares it with the picture)
        "mentions": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "what": {"type": "STRING"}, "kind": {"type": "STRING"}, "said": {"type": "STRING"}, "line": {"type": "INTEGER"},
            "who": {"type": "STRING"}}, "required": ["what", "kind"]}},
    },
    "required": ["lines"],
}


def lines_from_dialogue(series_id: str, scene: dict, known: list | None = None) -> list:
    """A scene written as one block of text ("Narrator: …
कबीर: …") as its lines, one per speaker: the way
    production splits it (production._split_dialogue), knowing the cast in both spellings (Kabeer and कबीर)."""
    from studio import production as _prod
    ser = memory.get_series(series_id) or {}
    index = _prod._char_index(ser)
    for c in ser.get("characters") or []:
        if str(c.get("name_hi") or "").strip():
            index.setdefault(str(c["name_hi"]).strip().lower(), c)
    for n in list(scene.get("characters") or []) + list(known or []):   # people of the scene not in the vault yet
        n = str(n or "").strip()
        if n and not _prod.is_narrator(n):
            index.setdefault(n.lower(), {"name": n})
    return [{"speaker": who, "text": text} for who, text in _prod._split_dialogue(
        str(scene.get("dialogue") or ""), scene.get("speaker", "Narrator"), index)]


def write_acting(series_id: str, scene: dict) -> dict:
    """The acting for one scene of a script: what is in the place, where everyone starts, and for its lines who
    does what (from which word), the camera's shot and who reacts. Returns the scene with it filled in, or
    {"error": ...}. Only uses what the 3D studio can act out (studio/anim3d/acting.py)."""
    if not scene.get("lines") and str(scene.get("dialogue") or "").strip():   # (one block of text: its lines first;
        scene = dict(scene, lines=lines_from_dialogue(series_id, scene))       # a scene "Generate Next Scene" added)
    lines = [ln for ln in (scene.get("lines") or []) if isinstance(ln, dict) and str(ln.get("text") or "").strip()]
    if not lines:
        return {"error": "This scene has no lines to act"}
    s = memory.get_series(series_id) or {}
    chars = {c.get("name", ""): c for c in s.get("characters", []) if c.get("name")}
    who = sorted({ln.get("speaker") for ln in lines if ln.get("speaker") and ln.get("speaker", "").lower() != "narrator"}
                 | {str(n) for n in (scene.get("characters") or [])})
    cast = "\n".join(f"- {n} ({chars.get(n, {}).get('species', 'character')})" for n in who) or "- (only the narrator)"
    numbered = "\n".join(f"{k}. {ln.get('speaker', 'Narrator')}: {str(ln.get('text', ''))[:400]}" for k, ln in enumerate(lines))
    st = scene.get("set") if isinstance(scene.get("set"), dict) else {}
    kind = str(scene.get("scene_kind") or "").strip().lower()
    doing = str(scene.get("activity") or "").strip()[:160]
    what = (f"WHAT THIS SCENE IS: {kind} ({SCENE_KINDS[kind]})." if kind in SCENE_KINDS else "") + \
           (f" What they are doing: {doing}. Act it all through the scene (walking, carrying, searching, picking up, "
            f"running...), on the lines where it fits." if doing else "")
    if kind in ("action", "chase", "travel"):
        what += (" Keep the characters moving: walk_to, run, climb, look_around on most lines, not standing still"
                 + ("; \"travel\" (target: where they are going) on the line where they set off." if kind == "travel" else "."))
    prompt = f"""You direct the acting of ONE scene of the animated series "{s.get('title', '')}" ({s.get('genre', '')}).
The lines are spoken as written; you only decide what the characters DO while they are said, so the video shows
people doing things and not only talking.
PLACE: {scene.get('setting', '')} {('(' + str(st.get('place') or st.get('kit') or '') + ')') if st else ''}
{what}
CHARACTERS IN THE SCENE:
{cast}
THE LINES (numbered):
{numbered}

Write:
- "setup": "things" already in the place at the start, each with "thing" (in English: "banana", "basket", "treasure
  chest"), "color", "count", "size" (small/big) and "where"; and "start": where each character stands at the start
  ("left", "center", "right" or "back").
- "lines": for the line numbers ("i") that need it: "do" (what a character does: "who" = the character's name,
  "act" from the list below only, "target" = the character or thing it is towards, "at" = ONE word copied exactly
  from that line, the word it starts on, "while_talking" = true when they keep doing it while speaking); "camera"
  only where the moment needs a special shot ("shot" from the list, "on" who or what is seen, "with" the second
  character); "react" (listeners: "who", "face" from the list, "to" whom or what they look at, "at" a word).
- Give most character lines one action, and narrator lines the actions they describe ("Chiki ran up to Balu" →
  who Chiki, act walk_to, target Balu). Keep it natural: not everyone moves all the time.
- "camera" on 2 or 3 lines of the scene at most (its key moments); leave the rest to the director.
- "walk_out" ONLY when a line says the character leaves; at the end of a scene everyone simply stays.
- "jump", "bounce" and "dance" are short moments of joy, never "while_talking".
- "target" only for walk_to, come_closer, hug, touch, point and look_at.
- Setup "things" ONLY from this list (the 3D studio can show these; leave out anything else): {_things_list()}
- Prefer these (the 3D studio acts them out best; when a character picks, holds, eats, gives or opens a
  thing, name the thing in "target" and, if it is not already in the place, put it in "setup"):
  {_acting_list()}
- Any other clear body action the story needs is allowed too ("pour", "salute", "stretch", "cry", "bow", "knock"):
  write it as one short English verb in "act" (snake_case for two words). The studio learns each new movement once
  and keeps it. Do not use it for things a body cannot show (thinking a thought, remembering).
- A character cannot act before they have walked in, or after they have walked out.
- "mentions": EVERYTHING the lines say that a viewer would expect to SEE, whether or not you acted it: each thing,
  animal, food or vehicle ("kind": "thing"), each action a body does ("action": "what" as one short English verb,
  "who" = the character who does it), each place gone to or named ("place"), each character named ("character"),
  weather or sky things like rain, a rainbow, stars, the moon ("weather"), and time ("time": night, morning, later).
  "what" in plain English (1 to 3 words), "said" = the word(s) exactly as written in the line, "line" = its number.
  Not feelings, thoughts or sounds.
"""
    for m in ai.models() or ["gemini-2.5-flash", "gemini-3.5-flash-lite"]:
        try:
            # a long scene (60 s of Hindi lines, every line's acting and the mentions) is a long answer: 60 s ran out
            # for many scenes (1 December), so it gets up to 150 s; the page tries a scene up to 3 times
            raw = usage.studio_call(m, prompt, ACTING_SCHEMA, "Studio: scene acting", s.get("title", ""), timeout=150)
            res = raw[0] if isinstance(raw, tuple) else raw
            if not isinstance(res, dict):
                continue
            out = dict(scene)
            out["lines"] = [dict(ln) for ln in (scene.get("lines") or [])]
            names = [str(c.get("name")) for c in s.get("characters") or [] if c.get("name")] + list(who)
            real = [k for k, ln in enumerate(out["lines"]) if isinstance(ln, dict) and str(ln.get("text") or "").strip()]
            for item in res.get("lines") or []:
                try:
                    k = real[int(item.get("i"))]
                except (TypeError, ValueError, IndexError):
                    continue
                for f, v in _clean_acting_line(item, names).items():
                    out["lines"][k][f] = v
            if isinstance(res.get("setup"), dict):
                out["setup"] = _clean_setup(res["setup"], names)
            mentions = []
            for m0 in (res.get("mentions") or [])[:40]:
                if not isinstance(m0, dict) or not str(m0.get("what") or "").strip():
                    continue
                k = str(m0.get("kind") or "thing").lower()
                if k not in ("thing", "action", "place", "character", "weather", "time"):
                    continue
                what_ = str(m0["what"]).strip()
                if what_.lower().replace(" ", "_") in _NO_ACTION or len(what_.split()) > 6:
                    continue   # ("None", or a sentence of the AI's own thinking: not something the lines mention)
                rec = {"what": what_[:40], "kind": k, "said": str(m0.get("said") or "").strip()[:40]}
                if m0.get("who") and _who(m0["who"], names):   # (only a real name of the scene)
                    rec["who"] = _who(m0["who"], names)
                try:
                    rec["line"] = real[int(m0.get("line"))]
                except (TypeError, ValueError, IndexError):
                    pass
                mentions.append(rec)
            out["mentions"] = mentions
            return out
        except Exception as e:  # noqa: BLE001
            log.warning("scene acting failed on model %s: %s", m, e)
    return {"error": "The AI could not write this scene's acting. Try again."}


# ---------------------------------------------------------------- checking the AI's acting before it is used
# Now and then a model "thinks out loud" inside a field (a whole run-on sentence where a name belongs). Such an entry
# is mended when it can be (the name it starts with) and dropped when it cannot, so no garbage reaches the script.
_ACT_WORD = re.compile(r"^[a-z][a-z_]{1,29}$")
_NO_ACTION = {"none", "null", "nil", "na", "nothing", "no_action", "no_movement", "idle"}   # (as acting.NO_ACTION)


def _who(v, names: list) -> str:
    """A character's name as the show spells it, else ""."""
    t = str(v or "").strip()
    if not t:
        return ""
    for n in names:
        if t.lower() == n.lower():
            return n
    for n in sorted(names, key=len, reverse=True):   # "KaranidlyNameIs…": the name it starts with
        if len(n) >= 2 and t.lower().startswith(n.lower()):
            return n
    return ""


def _short(v, n: int) -> str:
    t = re.sub(r"\s+", " ", str(v or "")).strip()
    return t if len(t) <= n else ""   # too long to be what the field means: left out


def _clean_acting_line(item: dict, names: list) -> dict:
    out = {}
    dos = []
    for d in item.get("do") or []:
        if not isinstance(d, dict):
            continue
        who = _who(d.get("who"), names)
        act = re.sub(r"[\s-]+", "_", str(d.get("act") or "").strip().lower())
        if not who or not _ACT_WORD.match(act) or act in _NO_ACTION:   # ("none": the AI saying nothing happens)
            continue
        rec = {"who": who, "act": act}
        for f, n in (("target", 40), ("at", 30), ("place", 40)):
            v = _short(d.get(f), n)
            if v:
                rec[f] = v
        dos.append(rec)
    if dos:
        out["do"] = dos[:6]
    cam = item.get("camera")
    if isinstance(cam, dict) and _short(cam.get("shot"), 20):
        c = {"shot": _short(cam.get("shot"), 20).lower()}
        for f in ("on", "with"):
            v = _short(cam.get(f), 40)
            if v:
                c[f] = v
        out["camera"] = c
    reacts = []
    for r in item.get("react") or []:
        if not isinstance(r, dict):
            continue
        who = _who(r.get("who"), names)
        if not who:
            continue
        rec = {"who": who}
        for f, n in (("face", 20), ("to", 40), ("at", 30)):
            v = _short(r.get(f), n)
            if v:
                rec[f] = v
        reacts.append(rec)
    if reacts:
        out["react"] = reacts[:6]
    return out


def _clean_setup(st: dict, names: list) -> dict:
    things = []
    for t in st.get("things") or []:
        if not isinstance(t, dict) or not _short(t.get("thing"), 40):
            continue
        rec = {"thing": _short(t.get("thing"), 40)}
        for f, n in (("color", 20), ("size", 20), ("where", 40)):
            v = _short(t.get(f), n)
            if v:
                rec[f] = v
        try:
            c = int(t.get("count") or 1)
            if 1 < c <= 9:
                rec["count"] = c
        except (TypeError, ValueError):
            pass
        things.append(rec)
    start = []
    for t in st.get("start") or []:
        who = _who((t or {}).get("who"), names) if isinstance(t, dict) else ""
        if who:
            start.append({"who": who, **({"where": _short(t.get("where"), 40)} if _short(t.get("where"), 40) else {})})
    return {"things": things[:12], "start": start[:8]}


def _things_list() -> str:
    """The things the 3D studio can show (studio/anim3d/story.py LEXICON), for a scene's setup."""
    from studio.anim3d import story as _story
    return ", ".join(sorted({n for n, _p, kind, _h in _story.LEXICON if kind == "prop" and _story._usable(n)}))


def _acting_list() -> str:
    """What the 3D studio can act out (studio/anim3d/acting.py), for the script writer."""
    from studio.anim3d import acting
    return acting.prompt_text().replace("\n", "\n    ")


def _kit_list() -> str:
    """Every set the 3D studio can build (studio/anim3d/sets.py), for the script writer's 'kit'."""
    from studio.anim3d import sets as _sets
    return "|".join(_sets.KITS)
