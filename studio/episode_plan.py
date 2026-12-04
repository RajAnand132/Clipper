"""Your custom episode plan (the AI Pitches tab of a show).

The plan is a list of episode ideas kept with the show (series.json, planned_episodes). The New Show plan gives
Episode 1 as a whole story and the later episodes as one-line ideas; here each one-line idea is grown into a whole
episode story, one at a time, either:
  - with a free AI (ChatGPT, Gemini...): episode_prompt() is the ready-made prompt to copy, with everything about the
    show in it; its answer is pasted back and read by write_episode(), or
  - with PeakCut's own AI: write_episode() writes it from a few words (or from nothing).
read_from_brief() fills the plan of an older show from the plan pasted when the show was made.
Every AI call goes through usage.studio_call: an answer cap, one retry, and a wait of at least 90 seconds."""
from __future__ import annotations

import logging
import re
from pathlib import Path

from studio import ai, config, memory, usage

log = logging.getLogger(__name__)

# one or more whole episodes: its number, a short title and the whole story
EPISODES_SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "num": {"type": "INTEGER"}, "title": {"type": "STRING"}, "premise": {"type": "STRING"}},
    "required": ["num", "title", "premise"]}}

LANG_NAMES = {"hi": "Hindi (Devanagari letters)", "en": "English", "ja": "Japanese", "es": "Spanish", "fr": "French",
              "de": "German", "ar": "Arabic", "pt": "Portuguese", "ta": "Tamil", "te": "Telugu", "bn": "Bengali",
              "mr": "Marathi", "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu"}


def _lang(s: dict) -> str:
    return str(s.get("default_language") or "en").lower()[:2]


def show_text(series_id: str, num: int) -> str:
    """Everything about the show an AI needs to write Episode <num> so it fits: the show's own plan and rules, the
    characters with their looks, the places and what stands there, the episodes already made (and the threads they
    left open), and the other ideas of the plan (so it follows the earlier ones and does not use up the later ones)."""
    s = memory.get_series(series_id) or {}
    ctx = memory.get_continuity_context(series_id) or {}
    out = [f"SHOW: {s.get('title') or ''}" + (f" ({s.get('genre')})" if s.get("genre") else ""),
           f"LANGUAGE: {LANG_NAMES.get(_lang(s), _lang(s))}"]
    if ctx.get("continuity") == "standalone":
        out.append("EPISODES: each one is a complete new adventure with the same characters (no cliffhangers).")
    else:
        out.append("EPISODES: each one follows on from the one before.")
    brief = str(s.get("brief") or "").strip()
    if brief:
        out += ["", "THE SHOW'S OWN PLAN AND RULES (as written when the show was made):", brief[:3500]]
    chars = s.get("characters") or []
    if chars:
        out += ["", "CHARACTERS (use these exact names):"]
        for c in chars[:14]:
            bits = [str(c.get(k) or "").strip() for k in ("visual_anchor", "personality")]
            out.append(f"- {c.get('name')} ({c.get('species') or 'character'}): " + "; ".join(b for b in bits if b)[:260])
    places = ctx.get("places") or []
    if places:
        out += ["", "PLACES (the show keeps going back to these):"]
        for p in places[:12]:
            things = ", ".join(t for t in (p.get("things") or []) if t)[:160]
            out.append(f"- {p.get('name')}" + (f": {p.get('about')}" if p.get("about") else "") + (f" (there: {things})" if things else ""))
    past = ctx.get("past_episodes") or []
    if past:
        out += ["", "EPISODES ALREADY MADE:"]
        for p in past[-8:]:
            hook = str(p.get("unresolved_hook") or "").strip()
            out.append(f"- Episode {p.get('episode_num')}: {p.get('title') or ''}. {str(p.get('summary') or '')[:400]}"
                       + (f" (left open: {hook[:160]})" if hook and hook.lower() != "none" else ""))
    plan = [p for p in memory.clean_plan(s.get("planned_episodes")) if p["num"] != num and p["num"] > len(past)]
    before = [p for p in plan if p["num"] < num]
    after = [p for p in plan if p["num"] > num]
    if before:
        out += ["", f"PLANNED BEFORE EPISODE {num} (it follows on from these):"]
        out += [f"- Episode {p['num']}: {p['title']}. {p['premise'][:500]}" for p in before[-4:]]
    if after:
        out += ["", f"PLANNED AFTER EPISODE {num} (lead towards these, but do not use them up):"]
        out += [f"- Episode {p['num']}: {p['title']}. {p['premise'][:200]}" for p in after[:5]]
    return "\n".join(out).strip()


def episode_prompt(series_id: str, num: int, idea: str = "") -> dict:
    """The ready-made prompt the creator copies into another AI to get Episode <num> written, with the whole show in
    it: Hindi for a Hindi show, English otherwise. Kept in a file anyone can edit: data/prompts/episode_story.<lang>.txt
    when it exists, else the one that comes with PeakCut (studio/prompt_templates/). Returns {"lang", "text", "file"}."""
    s = memory.get_series(series_id) or {}
    lang = "hi" if _lang(s) == "hi" else "en"
    own = config.DATA_DIR / "prompts" / f"episode_story.{lang}.txt"
    shipped = Path(__file__).parent / "prompt_templates" / f"episode_story.{lang}.txt"
    src = own if own.is_file() else shipped
    try:
        text = src.read_text(encoding="utf-8")
    except OSError:
        text = (Path(__file__).parent / "prompt_templates" / "episode_story.en.txt").read_text(encoding="utf-8")
    idea = " ".join(str(idea or "").split())[:1500]
    fill = {"NUM": str(num), "NEXT": str(num + 1), "LANGUAGE": LANG_NAMES.get(_lang(s), _lang(s)),
            "IDEA": idea or ("(खाली)" if lang == "hi" else "(empty)"), "SHOW": show_text(series_id, num)}
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    return {"lang": lang, "text": text.strip() + "\n", "file": "your own (data folder)" if src == own else "PeakCut's"}


def _ask(series_id: str, prompt: str, purpose: str) -> tuple[list, str]:
    """One AI request for episodes (tried on each model in turn). Returns (episodes, why it failed)."""
    s = memory.get_series(series_id) or {}
    if not ai.ready():
        return [], "No AI is set up yet: add one in Settings, or use 📋 Copy AI prompt with a free AI."
    why = ""
    for m in ai.models() or ["gemini-2.5-flash"]:
        try:
            raw = usage.studio_call(m, prompt, EPISODES_SCHEMA, purpose, s.get("title", ""), timeout=120,
                                    temperature=0.7, max_out=12000)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, list) and res:
                return res, ""
            why = "no usable answer"
        except Exception as e:   # (the next model is tried)
            log.warning("Episode plan call failed on model %s: %s", m, e)
            why = "it took too long" if "timed out" in str(e).lower() or "timeout" in str(e).lower() else str(e)[:120]
    return [], f"The AI did not send the episode back ({why or 'no usable answer'}). Press again: it usually works on the next try."


# "EPISODE 7" (or एपिसोड 7) at the start of a line: where one pasted episode begins
_EP_HEAD = re.compile(r"(?:^|\n)[ \t*#]*(?:EPISODE|Episode|एपिसोड)\s*(\d{1,3})\s*[:.\-–]?")


def read_pasted(text: str, num: int) -> list[dict]:
    """A free AI's answer in the prompt's own shape (EPISODE N / Title: / Story:), read by PeakCut itself: no AI call.
    Several episodes each keep their own number; a single one is the episode the pop-up is for. [] when the text is
    not in that shape (a few words of an idea: then the AI writes it)."""
    text = str(text or "").strip()
    heads = list(_EP_HEAD.finditer(text))
    blocks = [(int(h.group(1)), text[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)])
              for i, h in enumerate(heads)] or [(num, text)]
    out = []
    for n, b in blocks:
        title, premise, ok = memory.split_pasted("", b.strip())
        if ok:
            out.append({"num": n, "title": title, "premise": premise, "full": True, "said": n})
    if len(out) == 1:
        out[0]["num"] = num
    # each one made safe on its own: two with the same number are both kept, so the review step can show the clash;
    # "said" is the number written in the answer (shown when the pop-up puts one episode at its own number)
    return [dict(memory.clean_plan([x])[0], said=x["said"]) for x in out if memory.clean_plan([x])]


def write_episode(series_id: str, num: int, text: str = "") -> dict:
    """Episode <num> as a whole story, from what the creator put in the idea box: nothing or a few words (the AI writes
    it to fit the show), or an answer pasted from another AI (read as it is: its events are kept), which may hold
    several episodes (each is returned with its own number). Nothing is saved here: the pop-up shows it first.
    Returns {"episodes": [{num, title, premise, full}]} or {"episodes": [], "error"}."""
    s = memory.get_series(series_id) or {}
    text = str(text or "").strip()[:12000]
    pasted = read_pasted(text, num)
    if pasted:   # the free AI already wrote it in the prompt's shape: read here, no AI call spent
        return {"episodes": pasted, "read": True}
    lang = LANG_NAMES.get(_lang(s), _lang(s))
    prompt = f"""You are the head writer of an animated YouTube series. Everything about the show is below.

{show_text(series_id, num)}

THE CREATOR'S TEXT FOR EPISODE {num} (between the lines):
------
{text or "(empty)"}
------

What to do with it:
- Empty, or a few words of an idea: write Episode {num} as one whole story from it (when empty, pick a fresh idea that
  fits the show and follows on from what came before). Return exactly one episode, number {num}.
- An episode story already written (maybe by another AI, maybe with headings like "Title:" and "Story:"): read it.
  Keep its title and everything that happens; only tidy it into the shape below. Return it as number {num}.
- Several episodes written out: return each one, with the episode number written in the text (or {num}, {num + 1}...
  in order when none is written). Never invent an episode the text does not have.

Each episode: "title" (short, catchy) and "premise": the whole story in 8-12 short sentences: the beginning, the
middle and the end; where each part happens (the show's PLACES; at most one new place); who is in each part (the
show's CHARACTERS, exact names); the problem, the funny or exciting moment, how it is solved; and a small hook for
the next episode. Write the title and premise in {lang}. An original story only: no famous characters, brands or
copyrighted stories; nothing scary or unsafe for children."""
    got, why = _ask(series_id, prompt, "Studio: episode plan story")
    eps = []
    for i, e in enumerate(got if isinstance(got, list) else []):
        if not isinstance(e, dict):
            continue
        try:
            n = int(e.get("num") or 0)
        except (TypeError, ValueError):
            n = 0
        eps.append({"num": n if n >= 1 else num + i, "title": e.get("title"), "premise": e.get("premise"), "full": True})
    if len(eps) == 1:
        eps[0]["num"] = num   # one episode is always the one the pop-up is for
    eps = memory.clean_plan(eps)
    return {"episodes": eps} if eps else {"episodes": [], "error": why or "The AI sent no episode back. Press again."}


def merge(series_id: str, episodes: list, keep_existing: bool = False, skip_made_numbers: bool = False) -> dict:
    """Put stories into the show's plan: never over a story an episode was made (or is being made) from; a story
    already planned under the same number is replaced, or kept when keep_existing. Story numbers are the order of
    the stories, not episode numbers (4 December); skip_made_numbers (a show's pasted plan, numbered by episode):
    episodes already made are left out too. Returns {"planned_episodes", "added": [numbers]}."""
    s = memory.get_series(series_id)
    if not s:
        return {"planned_episodes": [], "added": []}
    made = len(s.get("episodes") or [])
    have = {p["num"]: p for p in memory.clean_plan(s.get("planned_episodes"))}
    try:
        done = {p["num"] for p in marks(series_id) if p.get("made_ep") or p.get("making_ep")}
    except Exception:  # noqa: BLE001
        done = set()
    added = []
    for e in memory.clean_plan(episodes):
        if e["num"] in done or (skip_made_numbers and e["num"] <= made) or (keep_existing and e["num"] in have):
            continue
        have[e["num"]] = e
        added.append(e["num"])
    s = memory.update_series(series_id, {"planned_episodes": memory.clean_plan(list(have.values()))}) or s
    return {"planned_episodes": s.get("planned_episodes") or [], "added": added}


def read_from_brief(series_id: str) -> dict:
    """An older show (made before the plan was kept): the episodes its saved plan (the text pasted at New Show) has,
    read into the plan: Episode 1's whole story and the later one-line ideas, as written. Never invented; episodes
    already made and ideas already planned are left as they are. Returns merge()'s answer, or {"error"}."""
    s = memory.get_series(series_id) or {}
    brief = str(s.get("brief") or "").strip()
    if not brief:
        return {"error": "This show has no saved plan to read episodes from. Add your ideas with ➕ Add an episode idea."}
    prompt = f"""Below is the plan of an animated series, written by its creator. Read out the episodes it has.

------
{brief[:12000]}
------

Return every episode the plan has, with its number: "title" and "premise" (the story exactly as the plan tells it:
the whole story when it is written out, or the one-line idea when that is all there is). Keep the plan's own words
and language. Never invent an episode or add to a story. If the plan has no episodes, return an empty list."""
    got, why = _ask(series_id, prompt, "Studio: episode plan from the show's plan")
    eps = []
    for i, e in enumerate(got if isinstance(got, list) else []):
        if isinstance(e, dict):
            try:
                n = int(e.get("num") or 0)
            except (TypeError, ValueError):
                n = 0
            eps.append({"num": n if n >= 1 else i + 1, "title": e.get("title"), "premise": e.get("premise")})
    if not eps:
        return {"error": why or "No episodes were found in the show's plan."}
    return merge(series_id, eps, keep_existing=True, skip_made_numbers=True)


def marks(series_id: str, plan: list | None = None) -> list[dict]:
    """The Story plan with what became of each story, like the sets of AI pitches (studio/pitch_store.py): worked out
    each time from the scripts and episodes, never stored, so it is always right.
      "scripts":   how many scripts were written from it and are kept in Script Review   -> 📝 Script written
      "for_ep":    with "scripts": the episode it becomes when approved (the next free one)  -> · Episode N
      "script_id": with "scripts": its newest kept script                                    -> 📄 Open script
      "making_ep": the episode being made from it (approved, not finished)                -> ⏳ Episode N in production
      "made_ep":   the episode made from it                                                -> ✅ Episode N
    A script written from a story remembers it ("plan": N, in the draft and in the episode's script.json). Older
    episodes, made before that was remembered, are found by the story marked used for that episode's number,
    when that episode was not made from an AI pitch."""
    import json
    s = memory.get_series(series_id) or {}
    plan = memory.clean_plan(s.get("planned_episodes") if plan is None else plan)
    status = {int(e.get("episode_num") or 0): str(e.get("status") or "") for e in s.get("episodes") or []}
    ep_title = {int(e.get("episode_num") or 0): str(e.get("title") or "").strip().lower() for e in s.get("episodes") or []}
    root = memory.SERIES_DIR / series_id / "episodes"
    by_title = {str(p.get("title") or "").strip(): p["num"] for p in plan if str(p.get("title") or "").strip()}

    def story_of(src: dict) -> int:
        """The story a script came from: by its title first (it follows the story when 📥 Use this swapped two
        stories' numbers), else by the number it had."""
        t = str(src.get("plan_title") or "").strip()
        return by_title.get(t) or int(src["plan"])
    from_story, from_pitch = {}, set()   # episode number -> story number; episodes made from an AI pitch
    for n in status:
        try:
            src = json.loads((root / f"ep_{n:03d}" / "script.json").read_text(encoding="utf-8")).get("_source") or {}
        except (OSError, ValueError, AttributeError):
            src = {}
        if isinstance(src, dict) and str(src.get("plan") or "").isdigit():
            from_story[n] = story_of(src)
        elif isinstance(src, dict) and src.get("set_id"):
            from_pitch.add(n)
    for p in plan:   # (older episodes: the story used for that number, or with that episode's title, when no pitch made it)
        n = p["num"]
        same = bool(str(p.get("title") or "").strip()) and str(p.get("title")).strip().lower() == ep_title.get(n)
        if (p.get("used") or same) and n in status and n not in from_story and n not in from_pitch:
            from_story[n] = n
    scripts: dict = {}
    newest: dict = {}   # story number -> its newest kept script (📄 Open script on its row)
    try:
        from studio import drafts
        with drafts._lock:
            items = drafts._read(series_id).get("items") or []
        made_eps = set(from_story)
        for it in items:
            src = it.get("source") or {}
            if str(src.get("plan") or "").isdigit():
                k = story_of(src)
            elif src.get("own") and str(it.get("ep") or "").isdigit() and int(it["ep"]) not in made_eps:
                k = int(it["ep"])   # (written before the story was remembered: the story for that episode)
                if not any(p["num"] == k and p.get("used") for p in plan):
                    continue
            else:
                continue
            scripts[k] = scripts.get(k, 0) + 1
            newest[k] = it.get("id")   # (kept in the order written: the last one is the newest)
    except Exception as e:  # noqa: BLE001
        log.warning("scripts of the story plan: %s", e)
    # a kept script becomes the next free episode when it is approved, whatever its story's number (📥 Use this may
    # have moved the story): its tag names that episode, never the story number
    try:
        from studio import episode_queue
        next_ep = episode_queue.next_episode_number(series_id)
    except Exception as e:  # noqa: BLE001
        log.warning("next episode number: %s", e)
        next_ep = len(status) + 1
    out = []
    for p in plan:
        q = dict(p)
        eps = sorted(n for n, k in from_story.items() if k == p["num"])
        done = [n for n in eps if status.get(n) == "completed"]
        if done:
            q["made_ep"] = done[-1]
        elif eps:
            q["making_ep"] = eps[-1]
        elif scripts.get(p["num"]):
            q["scripts"] = scripts[p["num"]]
            q["for_ep"] = next_ep
            if newest.get(p["num"]):
                q["script_id"] = newest[p["num"]]
        out.append(q)
    return out


def renumber(series_id: str) -> dict:
    """The Story plan numbered 1, 2, 3... with no gaps (a story removed, or one added under a far number), in the
    same order. Stories an episode was made (or is being made) from keep their numbers: those numbers stay theirs.
    Scripts written from a story keep following it (its title is pinned first, and the number they remember moves
    with it). Returns {old number: new number} for the stories that moved."""
    s = memory.get_series(series_id) or {}
    plan = memory.clean_plan(s.get("planned_episodes"))
    if not plan:
        return {}
    try:
        done = {p["num"] for p in marks(series_id, plan) if p.get("made_ep") or p.get("making_ep")}
    except Exception as e:  # noqa: BLE001
        log.warning("story plan renumbering skipped: %s", e)
        return {}
    move, n = {}, 1
    for p in sorted((p for p in plan if p["num"] not in done), key=lambda p: p["num"]):
        while n in done:
            n += 1
        if p["num"] != n:
            move[p["num"]] = n
        n += 1
    if not move:
        return {}
    pin_titles(series_id)
    used = {p["num"] for p in plan if p.get("used")}
    try:   # the scripts that remember a story by its number follow it
        from studio import drafts
        with drafts._lock:
            d = drafts._read(series_id)
            for it in d.get("items") or []:
                src = it.get("source") or {}
                if str(src.get("plan") or "").isdigit() and int(src["plan"]) in move:
                    src["plan"] = move[int(src["plan"])]
                elif (src.get("own") and not src.get("plan") and str(it.get("ep") or "").isdigit()
                      and int(it["ep"]) in move and int(it["ep"]) in used):
                    src["plan"] = move[int(it["ep"])]   # (an older script, known only by its episode number)
            drafts._write(series_id, d)
    except Exception as e:  # noqa: BLE001
        log.warning("scripts of the renumbered stories: %s", e)
    memory.update_series(series_id, {"planned_episodes": memory.clean_plan(
        # (a moved story is not "used" for its new number: that mark means the episode WITH this number came from it)
        [{**p, "num": move[p["num"]], "used": False} if p["num"] in move else p for p in plan])})
    return move


def pin_titles(series_id: str) -> None:
    """Before a story's number may change (📥 Use this swaps two stories, or a story is saved under a number), every
    script written from a story that remembers only its number also gets the story's title (taken now, while the
    numbers are still the old ones), so its tag keeps following the right story."""
    import json
    s = memory.get_series(series_id) or {}
    title_of = {p["num"]: str(p.get("title") or "").strip() for p in memory.clean_plan(s.get("planned_episodes"))}
    try:
        from studio import drafts
        with drafts._lock:
            d = drafts._read(series_id)
            changed = False
            for it in d.get("items") or []:
                src = it.get("source") or {}
                if str(src.get("plan") or "").isdigit() and not src.get("plan_title") and title_of.get(int(src["plan"])):
                    src["plan_title"] = title_of[int(src["plan"])][:120]
                    changed = True
            if changed:
                drafts._write(series_id, d)
    except Exception as e:  # noqa: BLE001
        log.warning("story titles of kept scripts: %s", e)
    root = memory.SERIES_DIR / series_id / "episodes"
    for f in root.glob("ep_*/script.json") if root.is_dir() else []:
        try:
            sc = json.loads(f.read_text(encoding="utf-8"))
            src = sc.get("_source") if isinstance(sc.get("_source"), dict) else {}
            if str(src.get("plan") or "").isdigit() and not src.get("plan_title") and title_of.get(int(src["plan"])):
                src["plan_title"] = title_of[int(src["plan"])][:120]
                f.write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")
        except (OSError, ValueError) as e:
            log.warning("story title of %s: %s", f.parent.name, e)
