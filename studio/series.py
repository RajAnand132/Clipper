"""Series Production Orchestrator for PeakCut/Clipper.
Coordinates background rendering of approved episodic scripts:
synthesizes character audio, renders 3D parallax visuals, applies subtitles,
and stitches complete 16:9 Long Videos and 9:16 Shorts.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from studio import config, formats, memory, production, visuals
from studio import progress as prog

log = logging.getLogger("peakcut.series")

_active_tasks: dict[str, dict] = {}  # f"{sid}:{ep_num}" -> {"status", "progress", "error"}


def _ep_dir(series_id: str, ep_num: int) -> Path:
    return config.DATA_DIR / "series" / series_id / "episodes" / f"ep_{ep_num:03d}"


def get_production_status(series_id: str, ep_num: int) -> dict:
    key = f"{series_id}:{ep_num}"
    if key in _active_tasks:
        return {**_active_tasks[key], "now": time.time()}
    ep = memory.get_episode(series_id, ep_num)
    if ep:
        failed = ep.get("status") == "failed"
        return {"status": ep.get("status", "draft"), "progress": 100 if ep.get("status") == "completed" else 0,
                "render_seconds": ep.get("render_seconds"),
                "can_resume": failed and (_ep_dir(series_id, ep_num) / "script.json").is_file()}
    # not running here and not finished: a production that was stopped when PeakCut closed
    saved = prog.read_file(_ep_dir(series_id, ep_num))
    if saved and saved.get("status") in ("rendering", "stopped"):
        return {**saved, "status": "interrupted", "now": time.time(),
                "can_resume": (_ep_dir(series_id, ep_num) / "script.json").is_file(),
                "message": "Stopped by you. Resume to carry on: everything finished is kept." if saved.get("status") == "stopped"
                           else "Stopped when PeakCut was closed. Resume to carry on: finished scenes are kept."}
    if (_ep_dir(series_id, ep_num) / "script.json").is_file():
        # its script was saved but it stopped before it really began (an error, or PeakCut closed at once): it is
        # not lost; it can be resumed, or its script opened again
        return {"status": "interrupted", "progress": 0, "percent": 0, "ep_num": ep_num, "now": time.time(), "can_resume": True,
                "message": "Stopped before it got going. Its script is saved: resume it, or open the script to change it."}
    return {"status": "not_found", "progress": 0}


def list_productions(series_id: str) -> list[dict]:
    """Episodes of this series being made right now, or stopped part-way (so the page can show them after a
    reload or a restart)."""
    out = []
    for key, st in list(_active_tasks.items()):
        sid, _, n = key.rpartition(":")
        if sid == series_id and st.get("status") == "rendering":
            out.append({**st, "ep_num": int(n), "now": time.time()})
    running = {o["ep_num"] for o in out}
    root = config.DATA_DIR / "series" / series_id / "episodes"
    if root.is_dir():
        for d in sorted(root.glob("ep_*")):
            try:
                n = int(d.name[3:])
            except ValueError:
                continue
            if n in running:
                continue
            st = get_production_status(series_id, n)
            if st.get("status") == "interrupted":
                out.append({**st, "ep_num": n})
    return out


def _kept_pitch(series_id: str, ep_num: int):
    """The pitch an episode was written from (studio/pitch_store.py), marked as made in its set; every set stays."""
    try:
        from studio import pitch_store
        return pitch_store.finish(series_id, ep_num)
    except Exception as e:  # noqa: BLE001
        log.warning("the pitch of episode %s was not kept: %s", ep_num, e)
        return None


def drop_characters_of_set(series_id: str, set_id: str) -> list[str]:
    """When a set of pitches is deleted: the characters brought into the vault while making an episode from it are
    taken out again, as long as that episode was never finished, is not being made or waiting in the overnight
    queue, and the character is in no finished episode. Returns their names."""
    if not set_id:
        return []
    s = memory.get_series(series_id) or {}
    eps = s.get("episodes") or []
    done = {int(e.get("episode_num") or 0) for e in eps if e.get("status") == "completed"}
    used = set()   # everyone in a finished episode
    for e in eps:
        if e.get("status") != "completed":
            continue
        used |= {str(n).strip().lower() for n in e.get("featured_characters") or []}
        for sc in e.get("script") or []:
            used |= {str(n).strip().lower() for n in sc.get("characters") or []}
            used |= {str(ln.get("speaker") or "").strip().lower() for ln in sc.get("lines") or [] if isinstance(ln, dict)}
    busy = {int(k.rpartition(":")[2]) for k, t in _active_tasks.items()
            if k.startswith(series_id + ":") and (t or {}).get("status") == "rendering" and k.rpartition(":")[2].isdigit()}
    try:
        from studio import episode_queue
        busy |= {int(it.get("ep_num") or 0) for it in episode_queue.get().get("items") or []
                 if it.get("sid") == series_id and it.get("state") in ("waiting", "making")}
    except Exception as e:  # noqa: BLE001
        log.warning("the overnight queue could not be read: %s", e)
    gone = []
    for c in list(s.get("characters") or []):
        af = c.get("added_for") if isinstance(c.get("added_for"), dict) else {}
        ep = int(af.get("ep") or 0)
        if af.get("set") != set_id or ep in done or ep in busy or str(c.get("name") or "").strip().lower() in used:
            continue
        if memory.remove_character(series_id, c.get("id")):
            gone.append(c.get("name") or c.get("id"))
    return gone


def _design(character: dict, series: dict) -> None:
    """The AI designer gives a new character its 3D look; without an AI the word rules do it at render time."""
    try:
        from studio import concepts
        concepts.attach_designs([character], formats.resolve(series))
    except Exception as e:  # noqa: BLE001
        log.warning("character design failed: %s", e)


def _run_episode_pipeline(series_id: str, ep_num: int, script: dict, keep_finished: bool = False):
    key = f"{series_id}:{ep_num}"
    started = time.time()
    _active_tasks[key] = {"status": "rendering", "progress": 0, "percent": 0, "message": "Getting the cast ready",
                          "started_at": started, "elapsed": 0, "ep_num": ep_num, "title": script.get("title", ""),
                          "scene_count": len(script.get("scenes", []) or []), "scenes_done": 0,
                          "step": {"label": "Getting the cast ready", "frac": 0, "since": started}, "prep": []}

    # Getting ready, before the first scene (4 December: five quiet minutes said only "Getting the cast ready"):
    # each step is a row of the panel's "Getting ready" list, with what it is doing now and how long it took
    # A resume (or a second go) shows the steps a run before finished as ♻️ Reused, from the episode's prep.json
    # (production.prep_memo); a step that has to run again takes its row back
    ep_dir0 = config.DATA_DIR / "series" / series_id / "episodes" / f"ep_{ep_num:03d}"
    prep_rows: list[dict] = [{"label": str(r.get("label") or ""), "stage": "cached", "detail": str(r.get("detail") or ""),
                              "took": r.get("took")}
                             for r in production.prep_memo(ep_dir0).get("rows") or [] if isinstance(r, dict) and r.get("label")]
    running: list[dict] = []   # (the step working now)
    _active_tasks[key]["prep"] = [dict(r) for r in prep_rows]   # (shown from the first moment)

    def prep_save():
        production.prep_memo_save(ep_dir0, rows=[{"label": r["label"], "detail": r.get("detail") or "", "took": r.get("took")}
                                                 for r in prep_rows if r["stage"] in ("done", "cached")])

    def prep(label, detail="", frac=0.0):
        now = time.time()
        cur = running[0] if running else None
        if cur and (label is None or cur["label"] != label):   # the step before is finished
            cur.update(stage="done", took=round(now - cur["since"], 1), detail=cur.get("last") or cur.get("detail", ""))
            running.clear()
            prep_save()
            cur = None
        if label is None:   # all ready: the list shows its last step finished at once
            t = _active_tasks.get(key) or {}
            if t.get("status") == "rendering":
                _active_tasks[key] = {**t, "prep": [dict(r) for r in prep_rows]}
            return
        if cur is None:
            old = next((r for r in prep_rows if r["stage"] == "cached" and r["label"] == label), None)
            cur = old if old is not None else {}
            cur.clear()
            cur.update({"label": label, "stage": "running", "since": now, "detail": ""})
            if old is None:
                prep_rows.append(cur)
            running.append(cur)
        if detail:
            cur["detail"] = detail
            cur["last"] = detail.split(" (")[0] if " of " in detail else detail
        t = _active_tasks.get(key) or {}
        if t.get("status") == "rendering" and not t.get("scenes"):   # (the scenes' panel has not taken over yet)
            _active_tasks[key] = {**t, "message": label,
                                  "step": {"label": label + (f": {detail}" if detail else ""), "frac": frac, "since": cur["since"]},
                                  "prep": [dict(r) for r in prep_rows]}

    series = memory.get_series(series_id)
    if not series:
        _active_tasks[key] = {"status": "failed", "error": "Series not found"}
        return

    ep_dir = config.DATA_DIR / "series" / series_id / "episodes" / f"ep_{ep_num:03d}"
    ep_dir.mkdir(parents=True, exist_ok=True)
    scenes = script.get("scenes", [])
    if not scenes:
        _active_tasks[key] = {"status": "failed", "error": "No scenes in script"}
        return

    # Auto-discover and register any new characters introduced in this episode
    existing_char_names = {c.get("name", "").strip().lower() for c in series.get("characters", [])}
    series_style = series.get("visual_style", "high-gloss 3D Pixar toy CGI")
    # each one is marked with this episode and the set of pitches it came from: deleting that set before the
    # episode is finished takes them away again (drop_characters_of_set)
    try:
        from studio import pitch_store
        origin = {"ep": int(ep_num), "set": pitch_store.chosen_set(series_id, ep_num)}
    except Exception:  # noqa: BLE001
        origin = {"ep": int(ep_num), "set": ""}

    from studio.anim3d.director import split_names as _split_names
    # 1. Check pitch new_character
    pitch_or_idea = script.get("pitch") or {}
    if isinstance(pitch_or_idea, dict) and pitch_or_idea.get("new_character"):
        nc = dict(pitch_or_idea["new_character"], added_for=origin)
        nc_name = nc.get("name", "").strip().lower()
        if nc_name and nc_name not in existing_char_names and len(_split_names(nc_name)) == 1:   # never "A और B"
            prep("Designing the new characters", f"{nc.get('name')}: their 3D look")
            _design(nc, series)
            memory.add_character(series_id, nc)
            prep("Designing the new characters", f"{nc.get('name')}: drawing their picture")
            try:
                visuals.generate_character_avatar(series_id, nc, series_style)
            except Exception as ce:
                log.warning("Could not generate avatar for pitch character %s: %s", nc_name, ce)
            existing_char_names.add(nc_name)

    # 2. Check script new_characters
    for nc in script.get("new_characters", []):
        nc = dict(nc, added_for=origin)
        nc_name = nc.get("name", "").strip().lower()
        if nc_name and nc_name not in existing_char_names and len(_split_names(nc_name)) == 1:   # never "A और B"
            prep("Designing the new characters", f"{nc.get('name')}: their 3D look")
            _design(nc, series)
            memory.add_character(series_id, nc)
            prep("Designing the new characters", f"{nc.get('name')}: drawing their picture")
            try:
                visuals.generate_character_avatar(series_id, nc, series_style)
            except Exception as ce:
                log.warning("Could not generate avatar for script character %s: %s", nc_name, ce)
            existing_char_names.add(nc_name)

    # 3. Anyone who speaks or appears in a scene but is not in the vault yet gets a profile (look in the
    #    series' style, a voice in its language that differs from the voices already taken)
    fmt = formats.resolve(series)
    lang = (series.get("default_language") or "en").lower()
    from studio import anim3d, storyteller, tts
    from studio.anim3d import director as _dir
    def _known_char(n: str) -> bool:
        nl = n.strip().lower()
        if production.is_narrator(nl) or nl in existing_char_names:
            return True
        return any(_dir._same_name(n, ex) for ex in existing_char_names)

    # the narrator is never one of the people on screen, however the script spells it
    for sc in scenes:
        if production.is_narrator(sc.get("speaker")):
            sc["speaker"] = "Narrator"
        if isinstance(sc.get("characters"), list):
            sc["characters"] = [c for c in sc["characters"] if not production.is_narrator(c)]

    # Ensure manually added or AI-appended scenes have structured lines[] and acting before rendering
    if anim3d.enabled_for(fmt):
        for sc in scenes:
            if not sc.get("lines") and sc.get("dialogue"):   # plain dialogue text: one line per speaker
                sc["lines"] = [{"speaker": who, "text": text} for who, text in production._split_dialogue(
                    sc["dialogue"], sc.get("speaker", "Narrator"), production._char_index(series))]
            for ln in sc.get("lines") or []:
                sp = (ln.get("speaker") or "").strip()
                if production.is_narrator(sp):
                    ln["speaker"] = "Narrator"
                else:
                    match = next((c["name"] for c in series.get("characters", []) if _dir._same_name(sp, c.get("name", ""))), None)
                    if match:
                        ln["speaker"] = match
            # only a scene with no acting at all gets it written now: acting already there (maybe edited by you,
            # with items removed) is kept as it is, and no AI call is spent on it again
            st = sc.get("setup") if isinstance(sc.get("setup"), dict) else {}
            has_acting = bool(st.get("things") or st.get("start")) or any(
                ln.get("do") or ln.get("camera") or ln.get("react") for ln in sc.get("lines") or [] if isinstance(ln, dict))
            if sc.get("_acting") != "done" and not has_acting and sc.get("lines"):
                prep("Writing the missing acting", f"Scene {sc.get('scene_num') or scenes.index(sc) + 1}")
                try:
                    res = storyteller.write_acting(series_id, sc)
                    if isinstance(res, dict) and not res.get("error"):   # (a failed try leaves the scene as it was)
                        sc.update(res)
                        sc["_acting"] = "done"
                        try:   # kept in the episode's script.json at once: a resume never pays for it again
                            (ep_dir / "script.json").write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
                        except OSError as we:
                            log.warning("the acting was not saved in script.json: %s", we)
                except Exception as ae:  # noqa: BLE001
                    log.warning("Acting prep skipped for scene %s: %s", sc.get("scene_num"), ae)

    taken = {c.get("voice_id") for c in series.get("characters", [])}
    for sc in scenes:
        names = ([sc.get("speaker", "")] + [ln.get("speaker", "") for ln in sc.get("lines", []) or []]
                 + list(sc.get("characters", []) or []))
        voice_hint = {ln.get("speaker", "").strip().lower(): ln.get("voice_id") for ln in sc.get("lines", []) or []}
        # a line said together ("गुल्लू और चिंकी: …") names several people: each is checked on their own, and the
        # joined name is never saved as a character (4 December)
        names = [p for n in names for p in ([n] if _known_char(n or "") else _dir.split_names(n))]
        for name in names:
            name = (name or "").strip()
            if not name or _known_char(name):
                continue
            used = [{"voice_id": c.get("voice_id"), "voice_rate": c.get("voice_rate", "+0%"),
                     "voice_pitch": c.get("voice_pitch", "+0Hz")} for c in (memory.get_series(series_id) or series).get("characters", [])]
            used.append({"voice_id": formats.narrator_voice(fmt, lang), "voice_rate": "+0%", "voice_pitch": "+0Hz"})
            cast = tts.cast_voice(lang, name, used)
            hint = voice_hint.get(name.lower())
            if hint and tts.usable_voice(hint) == hint:   # only a voice that exists (an AI may invent one), and only
                tried = dict(cast, voice_id=hint)          # when it still sounds clearly different from everyone
                if not any(tts.voices_close(tried, u) for u in used):
                    cast = tried
            new_c = {
                "id": memory._slugify(name),
                "name": name,
                "species": "Character",
                "visual_anchor": f"{name}, distinctive consistent look, {fmt['visual']['style'][:80]}",
                **cast,
                "personality": "Introduced in this episode",
                "added_for": origin,
            }
            prep("Adding new people to the Character Vault", f"{name}: their look and voice")
            _design(new_c, series)
            memory.add_character(series_id, new_c)
            prep("Adding new people to the Character Vault", f"{name}: drawing their picture")
            try:
                visuals.generate_character_avatar(series_id, new_c, series_style)
            except Exception as ce:
                log.warning("Could not generate avatar for %s: %s", name, ce)
            existing_char_names.add(name.lower())

    # Ensure all existing series characters have an avatar on disk
    series = memory.get_series(series_id) or series
    for c in series.get("characters", []):
        cid = c.get("id") or memory._slugify(c.get("name", "character"))
        c_avatar = config.DATA_DIR / "series" / series_id / "characters" / f"{cid}.jpg"
        if not c_avatar.is_file():
            prep("Drawing missing character pictures", str(c.get("name") or cid))
            try:
                visuals.generate_character_avatar(series_id, c, series_style)
            except Exception as ce:
                log.warning("Could not generate missing avatar for %s: %s", cid, ce)

    # every character sounds clearly different from the others and from the narrator (tts.spread_voices; 2 December:
    # three children on one voice a few Hz apart sounded the same). Only before an episode's first voice is recorded:
    # a resumed episode keeps the voices it began with, so nobody changes voice halfway through
    if not any(ep_dir.glob("scene_*.mp3")):
        try:
            chars = (memory.get_series(series_id) or series).get("characters", [])
            changed = tts.spread_voices(chars, lang, formats.narrator_voice(fmt, lang))
            for c in chars:
                if c.get("name") in changed:
                    memory.add_character(series_id, {"id": c.get("id") or memory._slugify(c["name"]), "voice_id": c["voice_id"],
                                                     "voice_rate": c["voice_rate"], "voice_pitch": c["voice_pitch"]})
            if changed:
                log.info("episode %s: voices made clearly different for %s", ep_num, ", ".join(changed))
        except Exception as e:  # noqa: BLE001
            log.warning("could not keep the voices apart: %s", e)

    # Produce: voices, shots, motion, grade, captions, stitching, music, short (studio/production.py)
    series = memory.get_series(series_id) or series

    def on_status(st):
        st = {**st, "prep": [dict(r) for r in prep_rows]}   # (the "Getting ready" list stays, finished, above the scenes)
        if st.get("status") == "rendering":
            if production.stop_asked(ep_dir):   # Stop pressed: say so until it has stopped
                st = {**st, "stopping": True, "step": {**(st.get("step") or {}), "label": "Stopping… (keeping everything finished)"}}
            _active_tasks[key] = st

    try:
        res = production.build_episode(series, ep_num, script, ep_dir, on_status=on_status, started_at=started,
                                       keep_finished=keep_finished, prep=prep)
    except Exception as e:  # noqa: BLE001
        log.exception("Episode %s:%s production failed", series_id, ep_num)
        res = {"ok": False, "error": str(e)}
    if res.get("stopped"):   # stopped by the person: no episode record; shown as stopped, ready to resume
        pr = res.get("progress") or {}
        _active_tasks[key] = {**pr, "status": "interrupted", "ep_num": ep_num, "title": script.get("title", ""),
                              "message": "Stopped by you. Resume to carry on: everything finished is kept.",
                              "eta_sec": 0, "can_resume": (_ep_dir(series_id, ep_num) / "script.json").is_file()}
        return
    ok = bool(res.get("ok"))
    master_video = res.get("master") or (ep_dir / f"episode_{ep_num:03d}_master.mp4")
    teaser_short = res.get("short") or (ep_dir / f"episode_{ep_num:03d}_short.mp4")
    if ok:
        production.cleanup_episode_intermediates(ep_dir, ep_num)
    saved_scenes = [{k: v for k, v in sc.items() if k != "cast"} for sc in (res.get("scenes") or scenes)]

    # Finalize Episode Record
    total_dur = float(res.get("duration") or 0.0)
    took = round(time.time() - started, 1)
    pr = res.get("progress") or {}
    ep_data = {
        "episode_num": ep_num,
        "title": script.get("title", f"Episode {ep_num}"),
        "summary": script.get("synopsis", ""),
        "unresolved_hook": script.get("unresolved_hook", ""),
        "story_threads": script.get("story_threads") if isinstance(script.get("story_threads"), dict) else None,
        "pitch": _kept_pitch(series_id, ep_num) if ok else None,   # the pitch it was made from (marked in its set)
        "narrative_walkthrough": script.get("narrative_walkthrough"),
        "shape": script.get("shape") or "",   # the story's shape: the next episodes take different ones
        "featured_characters": sorted({ln.get("speaker") for sc in saved_scenes for ln in sc.get("lines", [])
                                       if ln.get("speaker") and ln.get("speaker").lower() != "narrator"}),
        "status": "completed" if ok else "failed",
        "script": saved_scenes,
        "format": res.get("format", series.get("format", "")),
        "duration": round(total_dur, 2),
        "video_file": str(master_video.relative_to(config.DATA_DIR)) if ok and master_video.is_file() else "",
        "short_file": str(teaser_short.relative_to(config.DATA_DIR)) if teaser_short.is_file() else "",
        # how long it took to make, in total and per step (shown on the episode and used to plan the next one)
        "render_seconds": took,
        "render_steps": {"scenes": [{"idx": x.get("idx"), "took": x.get("took"), "stage": x.get("stage")}
                                    for x in pr.get("scenes", [])],
                         "finish": [{"key": x.get("key"), "took": x.get("took")} for x in pr.get("finish", [])]},
    }
    memory.add_episode(series_id, ep_data)
    _active_tasks[key] = {
        "status": "completed" if ok else "failed",
        "progress": 100,
        "message": "Production complete!" if ok else (res.get("error") or "Production failed"),
        "error": "" if ok else (res.get("error") or "Production failed"),
        "ep_num": ep_num,
        "video_file": ep_data["video_file"],
        "short_file": ep_data["short_file"],
        "duration": ep_data["duration"],
        "render_seconds": took,
        **{k: pr[k] for k in ("scenes", "finish", "scene_count", "scenes_done", "started_at") if k in pr},
        "elapsed": took,
        "eta_sec": 0,
        "percent": 100 if ok else pr.get("percent", 0),
        "can_resume": (not ok) and (_ep_dir(series_id, ep_num) / "script.json").is_file(),
    }


def start_episode_production(series_id: str, ep_num: int, script: dict, keep_finished: bool = False,
                             from_queue: bool = False):
    """Launches episode rendering in an asynchronous worker thread. Started by hand (Approve, Resume) while it waits
    in the overnight queue, it is taken out of the queue: it is then shown in "Being made now", never made twice."""
    key = f"{series_id}:{ep_num}"
    if _active_tasks.get(key, {}).get("status") == "rendering":
        return {"ok": True, "message": f"Episode {ep_num} is already being made"}
    if not from_queue:
        try:
            from studio import episode_queue
            episode_queue.take_out(series_id, ep_num)
        except Exception as e:  # noqa: BLE001
            log.warning("could not take episode %s out of the queue: %s", ep_num, e)
    # an episode approved again (its saved script opened, maybe changed): every scene whose content is the same as
    # before keeps what was made for it (video, voices, animation); only the changed scenes are made again
    ep_done = (memory.get_episode(series_id, ep_num) or {}).get("status") == "completed"
    if not keep_finished and not ep_done and (_ep_dir(series_id, ep_num) / "script.json").is_file():
        keep_finished = "unchanged"
    # kept so a production stopped by a restart can be resumed without the script editor
    try:
        d = _ep_dir(series_id, ep_num)
        d.mkdir(parents=True, exist_ok=True)
        (d / "script.json").write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    from studio import ctx
    uid = ctx.uid_or_none()

    def run():   # the AI calls it makes (designs for new characters) are counted for this user
        with ctx.as_user(uid):
            try:
                # every line in the show's language (studio/lang_guard.py): a line the AI wrote in English in a Hindi
                # show is rewritten before any voice or caption is made, and the saved script follows
                try:
                    from studio import lang_guard
                    lg = lang_guard.fix(script, (memory.get_series(series_id) or {}).get("default_language", "en"),
                                        str(script.get("title") or ""))
                    from studio import directions   # actions in the spoken words: acted, not read aloud
                    moved = directions.fix(script)
                    if moved:
                        log.info("episode %s: %d action(s) taken out of the spoken words", ep_num, moved)
                    from studio import hindi_names   # a Hindi show: names and stray English words in Hindi letters
                    names = hindi_names.ensure(series_id)
                    spelt = hindi_names.fix_script(script, names) if names else 0
                    if spelt:
                        log.info("episode %s: %d name(s)/word(s) written in Hindi letters", ep_num, spelt)
                    moved = moved or spelt
                    if lg["fixed"] or moved:
                        (_ep_dir(series_id, ep_num) / "script.json").write_text(json.dumps(script, ensure_ascii=False),
                                                                                 encoding="utf-8")
                        log.info("episode %s: %d line(s) rewritten in the show's language", ep_num, lg["fixed"])
                except Exception as e:  # noqa: BLE001
                    log.warning("language check of episode %s failed: %s", ep_num, e)
                _run_episode_pipeline(series_id, ep_num, script, keep_finished)
            except Exception as e:  # noqa: BLE001  never left "being made" forever: it says so, and can be resumed
                log.exception("episode %s of %s stopped by an error", ep_num, series_id)
                was = _active_tasks.get(key) or {}
                _active_tasks[key] = {**{k: was[k] for k in ("scenes", "finish", "scene_count", "scenes_done", "started_at", "percent") if k in was},
                                      "status": "failed", "ep_num": ep_num, "title": script.get("title", ""),
                                      "message": f"Stopped by an error: {e}",
                                      "error": f"Stopped by an error ({type(e).__name__}: {e}). The script is saved: press Resume to "
                                               "carry on (finished scenes are kept), or open the script to change it.",
                                      "can_resume": (_ep_dir(series_id, ep_num) / "script.json").is_file()}
            finally:   # made, or failed: into the Production Queue's Completed / Failed list (a stop is neither)
                try:
                    from studio import episode_queue
                    episode_queue.note_finished(series_id, ep_num, _active_tasks.get(key) or {}, script)
                except Exception as e:  # noqa: BLE001
                    log.warning("could not list episode %s as finished: %s", ep_num, e)
    # shown as being made from this moment (the checks above run first, in the thread; until now the episode would
    # have looked "stopped before it got going" for those seconds)
    _active_tasks[key] = {"status": "rendering", "progress": 0, "percent": 0, "ep_num": ep_num,
                          "title": script.get("title", ""), "message": "Getting the script ready", "started_at": time.time()}
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return {"ok": True, "message": f"Episode {ep_num} production started"}


def stop_episode_production(series_id: str, ep_num: int) -> dict:
    """Stop an episode being made (roadmap Step 4): it ends within a few seconds, keeping everything finished
    (scenes, voices, the drawn pieces of the scene being drawn); Resume carries on from there."""
    key = f"{series_id}:{ep_num}"
    st = _active_tasks.get(key) or {}
    if st.get("status") != "rendering":
        return {"ok": False, "message": f"Episode {ep_num} is not being made"}
    production.ask_stop(_ep_dir(series_id, ep_num))
    _active_tasks[key] = {**st, "message": "Stopping… (keeping everything finished)", "stopping": True}
    return {"ok": True, "message": f"Episode {ep_num} is stopping"}


def resume_episode_production(series_id: str, ep_num: int) -> dict:
    """Starts a stopped production again from its saved script; scenes already finished are kept as they are."""
    f = _ep_dir(series_id, ep_num) / "script.json"
    if not f.is_file():
        return {"ok": False, "message": "The script of this episode was not saved; approve it again"}
    script = json.loads(f.read_text(encoding="utf-8"))
    # its script changed in Script Review since it stopped (save_episode_script): the scenes changed there are made
    # again, every other finished scene is kept; else every finished scene is kept as it is
    return start_episode_production(series_id, ep_num, script, keep_finished="unchanged" if script.get("_edited") else True)


def save_episode_script(series_id: str, ep_num: int, script: dict) -> dict:
    """The script of a stopped episode, changed in Script Review: saved into its episode folder (marked edited), so
    Resume uses it. Not while the episode is being made."""
    if (_active_tasks.get(f"{series_id}:{ep_num}") or {}).get("status") == "rendering":
        return {"ok": False, "message": "Episode %d is being made right now: stop it first to change its script" % ep_num}
    f = _ep_dir(series_id, ep_num) / "script.json"
    if not f.is_file():
        return {"ok": False, "message": "This episode has no saved script"}
    script = {k: v for k, v in script.items() if k not in ("_draft_id", "_resume")}
    script["_edited"] = True
    part = f.with_suffix(".json.part")
    part.write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
    part.replace(f)
    return {"ok": True}
