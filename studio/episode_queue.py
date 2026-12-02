"""The overnight queue (roadmap Step 4): several approved episodes, made one after the other while nobody watches.

Approve an episode "for the queue" instead of making it now, as many as you like, from any series; press Start
before bed. Each one is made exactly as if it had been approved by hand (its script is the saved script.json in its
episode folder, so "Open the saved script" still works on a waiting one), one at a time, since one episode already
fills this laptop. Before each one the free disk space is checked (below 3 GB the queue pauses and says so); each
finished episode's pieces are cleaned up as usual, keeping the master, the short and the script. When one fails, the queue writes down why and carries on with the next; when you press Stop on
the one being made, the queue pauses too (Stop means "I need the computer"). Resume it, or start it again, and an
episode stopped part-way carries on, keeping everything it had finished.

Kept in production_queue.json in the data folder, so a restart loses nothing: a queue that was running when
PeakCut closed comes back paused, and its episode being made is carried on when it is started again.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid

from studio import config, memory

log = logging.getLogger("peakcut.queue")

QUEUE_FILE = "production_queue.json"
_lock = threading.RLock()
_runner = {"thread": None}
POLL = 3.0   # seconds between looks at the episode being made
MIN_FREE_GB = 3.0   # an episode's pieces take up to a few GB while it is made: below this, the queue pauses


def free_gb() -> float:
    import shutil
    try:
        return shutil.disk_usage(config.DATA_DIR).free / 1e9
    except OSError:
        return 1e9


def _file():
    return config.DATA_DIR / QUEUE_FILE


def _read() -> dict:
    try:
        q = json.loads(_file().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        q = {}
    q.setdefault("items", [])
    q.setdefault("state", "idle")   # idle | running | paused
    q.setdefault("note", "")
    return q


def _write(q: dict) -> None:
    try:
        _file().parent.mkdir(parents=True, exist_ok=True)
        tmp = _file().with_suffix(".tmp")
        tmp.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(_file())
    except OSError as e:
        log.warning("could not save the queue: %s", e)


def _running_here() -> bool:
    t = _runner["thread"]
    return bool(t and t.is_alive())


def get() -> dict:
    """The queue as the page shows it. A queue left "running" by a PeakCut that closed comes back paused."""
    with _lock:
        q = _read()
        if q["state"] == "running" and not _running_here():
            q["state"] = "paused"
            q["note"] = "PeakCut was closed while the queue was running. Press Start to carry on: the episode it " \
                        "was making keeps everything it had finished."
            for it in q["items"]:
                if it.get("state") == "making" and not it.get("by_hand"):
                    it["state"], it["by_queue_now"] = "waiting", False
            _write(q)
        if _sync_by_hand(q):
            _write(q)
        waiting = [it for it in q["items"] if it.get("state") == "waiting"]
        return {**q, "waiting": len(waiting), "eta_sec": _guess_left(waiting), "finished": finished()}


def note_finished(sid: str, ep_num: int, st: dict, script: dict | None = None) -> None:
    """An episode that was being made has finished: made (st status "completed") or failed. It goes on the Production
    Queue's Completed or Failed list until that list is cleared. Stopped part-way is neither (it stays in "Being made
    now" as stopped). The same episode made again replaces its earlier line."""
    state = {"completed": "done", "failed": "failed"}.get(str(st.get("status") or ""))
    if not state:
        return
    s = memory.get_series(sid) or {}
    row = {"id": uuid.uuid4().hex[:10], "sid": sid, "ep_num": int(ep_num), "series_title": s.get("title", ""),
           "title": str((script or {}).get("title") or st.get("title") or ""),
           "scenes": len((script or {}).get("scenes") or []) or st.get("scene_count") or 0,
           "took": st.get("render_seconds") or st.get("elapsed"), "state": state,
           "error": "" if state == "done" else str(st.get("error") or st.get("message") or "")[:300],
           "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with _lock:
        q = _read()
        fin = [x for x in q.setdefault("finished", []) if not (x.get("sid") == sid and int(x.get("ep_num") or 0) == int(ep_num))]
        q["finished"] = [row] + fin[:199]
        _write(q)


def finished() -> dict:
    """The episodes that finished since the lists were last cleared, newest first: {"done": [...], "failed": [...]}
    (not every episode ever made: those are in each show's Episodes). One being made again is left out meanwhile."""
    from studio import series as series_engine
    with _lock:
        fin = list(_read().get("finished") or [])
    live = {k for k, st in series_engine._active_tasks.items() if st.get("status") in ("rendering", "interrupted")}
    fin = [x for x in fin if f"{x['sid']}:{x['ep_num']}" not in live]
    return {"done": [x for x in fin if x.get("state") == "done"], "failed": [x for x in fin if x.get("state") == "failed"]}

def take_out(sid: str, ep_num: int) -> bool:
    """An episode started by hand leaves the queue (its waiting entry is removed). True when one was removed."""
    with _lock:
        q = _read()
        keep = [it for it in q["items"] if not (it["sid"] == sid and int(it["ep_num"]) == int(ep_num)
                                                 and it.get("state") == "waiting")]
        if len(keep) == len(q["items"]):
            return False
        q["items"] = keep
        _write(q)
    return True


def _sync_by_hand(q: dict) -> bool:
    """A queued episode that was started by hand (Approve, Resume) is shown as being made, not as waiting; when it
    is made, it is marked made, so the queue never makes it a second time. Returns True when something changed."""
    from studio import series as series_engine
    changed = False
    for it in q["items"]:
        key = f"{it['sid']}:{it['ep_num']}"
        live = (series_engine._active_tasks.get(key) or {}).get("status") == "rendering"
        if it.get("state") == "waiting" and not live and not it.get("remake") \
                and (memory.get_episode(it["sid"], it["ep_num"]) or {}).get("status") == "completed":
            # made by hand meanwhile (also while PeakCut ran older code): made, not waiting
            it.update(state="done", error="Made by hand before the queue reached it")
            changed = True
        elif it.get("state") == "waiting" and live and not (it.get("by_queue_now")):
            it["_out"] = True   # being made outside the queue: it leaves the queue ("Being made now" shows it)
            changed = True
        elif it.get("state") == "making" and it.get("by_hand") and not live:
            st = series_engine.get_production_status(it["sid"], it["ep_num"])
            if st.get("status") == "completed":
                it.update(state="done", by_hand=False, error="Made by hand", took=st.get("render_seconds"))
            else:   # stopped or failed by hand: it waits in the queue again, keeping what it made
                it.update(state="waiting", by_hand=False,
                          error="Started by hand and stopped; it carries on from there when the queue reaches it")
            changed = True
    if any(it.get("_out") for it in q["items"]):
        q["items"] = [it for it in q["items"] if not it.get("_out")]
    return changed


def being_made() -> list:
    """Every episode being made right now, from any series (the queue page's "Being made now" list)."""
    from studio import series as series_engine
    out = []
    for key, st in list(series_engine._active_tasks.items()):
        if st.get("status") != "rendering":
            continue
        sid, _, n = key.rpartition(":")
        s = memory.get_series(sid) or {}
        with _lock:
            queued = any(it["sid"] == sid and it["ep_num"] == int(n) and it.get("state") == "making"
                         and not it.get("by_hand") for it in _read()["items"])
        out.append({"sid": sid, "ep_num": int(n), "series_title": s.get("title", ""), "title": st.get("title", ""),
                    "percent": st.get("percent", 0), "eta_sec": st.get("eta_sec"), "now": time.time(),
                    "label": (st.get("step") or {}).get("label") or st.get("message", ""),
                    "started_at": st.get("started_at"), "stopping": bool(st.get("stopping")),
                    "scene_count": st.get("scene_count"), "scenes_done": st.get("scenes_done"),
                    "from_queue": queued})
    return out


def interrupted_episodes() -> list:
    """Episodes stopped part-way (or when PeakCut closed) across all series, not already waiting in the queue."""
    from studio import series as series_engine
    with _lock:
        waiting_keys = {(it["sid"], int(it["ep_num"])) for it in _read()["items"] if it.get("state") == "waiting"}
    out = []
    for s in memory.list_series():
        sid = s.get("id")
        if not sid:
            continue
        for st in series_engine.list_productions(sid):
            if st.get("status") != "interrupted":
                continue
            ep_num = int(st.get("ep_num") or 0)
            if (sid, ep_num) in waiting_keys:
                continue
            title = st.get("title") or ""
            if not title:
                try:
                    sc = json.loads((series_engine._ep_dir(sid, ep_num) / "script.json").read_text(encoding="utf-8"))
                    title = str(sc.get("title") or "")
                except Exception:  # noqa: BLE001
                    title = ""
            out.append({
                "sid": sid,
                "ep_num": ep_num,
                "series_title": s.get("title", ""),
                "title": title,
                "status": "interrupted",
                "percent": st.get("percent", 0),
                "message": st.get("message", ""),
                "can_resume": bool(st.get("can_resume", True)),
                "scene_count": st.get("scene_count"),
                "scenes_done": st.get("scenes_done"),
                "now": time.time(),
            })
    return out


def stop_all() -> dict:
    """Cleanly stop every episode currently being made, keeping all finished scenes."""
    from studio import series as series_engine
    count = 0
    for p in being_made():
        res = series_engine.stop_episode_production(p["sid"], p["ep_num"])
        if res.get("ok"):
            count += 1
    return {"ok": True, "stopped": count, "message": f"Stopping {count} episode(s)"}


def resume_all() -> dict:
    """Resume every stopped/interrupted episode in parallel."""
    from studio import series as series_engine
    count = 0
    for p in interrupted_episodes():
        if not p.get("can_resume", True):
            continue
        res = series_engine.resume_episode_production(p["sid"], p["ep_num"])
        if res.get("ok"):
            count += 1
    return {"ok": True, "resumed": count, "message": f"Resumed {count} episode(s)"}


def _guess_left(waiting: list) -> float | None:
    """Roughly how long the waiting episodes take, from the speeds this machine has measured (studio/progress.py)."""
    from studio import progress
    total = 0.0
    for it in waiting:
        spd = progress.remembered_speed(it.get("speed_key") or "anim3d", "scene")
        fin = progress.remembered_speed(it.get("speed_key") or "anim3d", "finish") or 0.9
        if not spd or not it.get("length"):
            return None
        total += (spd + fin) * float(it["length"])
    return round(total)


def next_episode_number(sid: str) -> int:
    """The number a new episode of this series gets: after the made ones and after the ones waiting in the queue."""
    made = [int(e.get("episode_num") or 0) for e in (memory.get_series(sid) or {}).get("episodes", [])]
    with _lock:
        queued = [int(it["ep_num"]) for it in _read()["items"] if it["sid"] == sid and it.get("state") != "done"]
    # an episode being made by hand, or stopped part-way, has no record yet but its number is taken: its approved
    # script is in its folder (else a second approval would get the same number and land in that folder)
    started = []
    for d in (memory.SERIES_DIR / sid / "episodes").glob("ep_*"):
        if (d / "script.json").is_file() and d.name[3:].isdigit():
            started.append(int(d.name[3:]))
    from studio import series as series_engine
    started += [int(k.rpartition(":")[2]) for k, t in series_engine._active_tasks.items()
                if k.startswith(sid + ":") and k.rpartition(":")[2].isdigit() and (t or {}).get("status") == "rendering"]
    return max([len(made)] + made + queued + started) + 1


def _item_for(sid: str, ep_num: int, script: dict) -> dict:
    from studio import formats, progress
    series = memory.get_series(sid) or {}
    fmt = formats.resolve(series)
    try:
        from studio import anim3d
        if anim3d.enabled_for(fmt):
            look = "toon" if series.get("look") == "toon" else "cinematic" if series.get("look") == "real" \
                else fmt.get("render_style", "cinematic")
            key = progress.speed_key("anim3d", fmt.get("id", ""), look, min(anim3d.render_size(fmt["aspect_ratio"])))
        else:
            key = progress.speed_key("pictures", fmt.get("id", ""))
    except Exception:  # noqa: BLE001
        key = "anim3d"
    length = sum(progress._guess_scene_len(sc) for sc in script.get("scenes") or [])
    return {"id": uuid.uuid4().hex[:10], "sid": sid, "ep_num": int(ep_num), "title": str(script.get("title") or ""),
            "series_title": series.get("title", ""), "added": time.time(), "state": "waiting", "error": "",
            "took": None, "length": round(length, 1), "speed_key": key, "scenes": len(script.get("scenes") or [])}


def add(sid: str, script: dict | None = None, ep_num: int | None = None) -> dict:
    """Put an episode in the queue. With a script: a newly approved episode (its number is the next free one unless
    given). Without: an episode stopped part-way, carried on from its saved script."""
    from studio import series as series_engine
    if not memory.get_series(sid):
        return {"ok": False, "message": "Series not found"}
    if script is None:
        if not ep_num:
            return {"ok": False, "message": "Which episode?"}
        f = series_engine._ep_dir(sid, ep_num) / "script.json"
        if not f.is_file():
            return {"ok": False, "message": f"Episode {ep_num} has no saved script"}
        script = json.loads(f.read_text(encoding="utf-8"))
    if not (script.get("scenes") or []):
        return {"ok": False, "message": "No scenes in the script"}
    with _lock:
        q = _read()
        n = int(ep_num or next_episode_number(sid))
        was = next((it for it in q["items"] if it["sid"] == sid and it["ep_num"] == n
                    and it.get("state") in ("waiting", "making")), None)
        if was and was.get("state") == "making":
            return {"ok": False, "message": f"Episode {n} is being made by the queue right now"}
        if series_engine._active_tasks.get(f"{sid}:{n}", {}).get("status") == "rendering":
            return {"ok": False, "message": f"Episode {n} is being made right now (see Being made now); it is not queued"}
        if (memory.get_episode(sid, n) or {}).get("status") == "completed" and not ep_num:
            return {"ok": False, "message": f"Episode {n} is already made"}
        d = series_engine._ep_dir(sid, n)
        d.mkdir(parents=True, exist_ok=True)
        (d / "script.json").write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
        if was:   # queued again after its script was opened and changed: the same place in the queue
            was.update({k: v for k, v in _item_for(sid, n, script).items() if k in ("title", "length", "scenes")})
            _write(q)
            return {"ok": True, "item": was, "message": f"Episode {n} is updated in the queue"}
        it = _item_for(sid, n, script)
        it["remake"] = (memory.get_episode(sid, n) or {}).get("status") == "completed"
        from studio import ctx
        it["uid"] = ctx.uid_or_none()   # whose AI calls these are (new characters' designs), as when approved by hand
        q["items"].append(it)
        _write(q)
    return {"ok": True, "item": it, "message": f"Episode {n} is in the queue"}


def remove(item_id: str) -> dict:
    """Take a waiting (or finished) episode out of the queue. Its saved script stays, so it is not lost."""
    with _lock:
        q = _read()
        it = next((x for x in q["items"] if x["id"] == item_id), None)
        if not it:
            return {"ok": False, "message": "Not in the queue"}
        if it.get("state") == "making":
            return {"ok": False, "message": "It is being made: press Stop first"}
        q["items"].remove(it)
        _write(q)
    return {"ok": True}


def move(item_id: str, step: int) -> dict:
    """Earlier (-1) or later (+1) among the episodes."""
    with _lock:
        q = _read()
        items = q["items"]
        i = next((k for k, x in enumerate(items) if x["id"] == item_id), None)
        if i is None:
            return {"ok": False, "message": "Not in the queue"}
        j = max(0, min(len(items) - 1, i + (1 if step > 0 else -1)))
        items[i], items[j] = items[j], items[i]
        _write(q)
    return {"ok": True}


def clear_finished(which: str = "") -> dict:
    """Clear the Completed list ("done"), the Failed list ("failed"), or both (""). The episodes themselves stay."""
    states = {"done": ("done",), "failed": ("failed",)}.get(which, ("done", "failed"))
    with _lock:
        q = _read()
        q["items"] = [x for x in q["items"] if x.get("state") not in states]
        q["finished"] = [x for x in q.get("finished") or [] if x.get("state") not in states]
        _write(q)
    return {"ok": True}


def start() -> dict:
    """Start making the waiting episodes, one after the other."""
    with _lock:
        q = get()
        if not q["waiting"]:
            return {"ok": False, "message": "Nothing is waiting in the queue"}
        q = _read()
        q["state"], q["note"] = "running", ""
        _write(q)
        if not _running_here():
            t = threading.Thread(target=_run, daemon=True, name="episode-queue")
            _runner["thread"] = t
            t.start()
    return {"ok": True, "message": "The queue is running"}


def pause() -> dict:
    """No new episode is started; the one being made is finished first (press Stop on it to stop it now)."""
    with _lock:
        q = _read()
        if q["state"] == "running":
            q["state"], q["note"] = "paused", "Paused: the episode being made is finished first, then nothing new starts."
            _write(q)
    return {"ok": True}


def _set(item_id: str, **kw) -> None:
    with _lock:
        q = _read()
        for it in q["items"]:
            if it["id"] == item_id:
                it.update(kw)
        _write(q)


def _run() -> None:
    """The queue's worker: one episode at a time, until nothing is waiting or the queue is paused."""
    from studio import series as series_engine
    while True:
        with _lock:
            q = _read()
            if q["state"] != "running":
                return
            busy = next((k for k, st in series_engine._active_tasks.items() if st.get("status") == "rendering"), None)
            it = None if busy else next((x for x in q["items"] if x.get("state") == "waiting"), None)
            if not busy and not it:   # all made
                q["state"], q["note"] = "idle", "Finished: every episode in the queue was made."
                _write(q)
                return
        if busy:   # an episode approved by hand is being made: the queue waits for it (one at a time)
            time.sleep(POLL)
            continue
        if free_gb() < MIN_FREE_GB:   # not enough room for another episode's pieces: pause, and say so
            with _lock:
                q = _read()
                q["state"] = "paused"
                q["note"] = (f"Paused: only {free_gb():.1f} GB free on the disk (an episode needs about {MIN_FREE_GB:.0f} GB "
                             "while it is made). Free some space, then press Start.")
                _write(q)
            return
        sid, n = it["sid"], it["ep_num"]
        if not it.get("remake") and (memory.get_episode(sid, n) or {}).get("status") == "completed":
            _set(it["id"], state="done", error="Already made (by hand) before the queue reached it")
            continue
        f = series_engine._ep_dir(sid, n) / "script.json"
        try:
            script = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            _set(it["id"], state="failed", error=f"Its saved script could not be read ({e})")
            continue
        t0 = time.time()
        _set(it["id"], state="making", started=t0, error="", by_queue_now=True, by_hand=False)
        try:
            from studio import ctx
            with ctx.as_user(it.get("uid")):
                series_engine.start_episode_production(sid, n, script, from_queue=True)   # unchanged scenes (and a stopped one's pieces) are kept
        except Exception as e:  # noqa: BLE001
            _set(it["id"], state="failed", error=str(e))
            continue
        key = f"{sid}:{n}"
        st = {}
        for _ in range(int(48 * 3600 / POLL)):   # at most two days for one episode
            time.sleep(POLL)
            st = series_engine._active_tasks.get(key) or series_engine.get_production_status(sid, n)
            if st.get("status") != "rendering":
                break
        took = round(time.time() - t0, 1)
        _set(it["id"], by_queue_now=False)
        if st.get("status") == "completed":
            _set(it["id"], state="done", took=took)
        elif st.get("status") == "interrupted":   # Stop pressed on it: the queue pauses too
            _set(it["id"], state="waiting", took=None, error="Stopped by you; it carries on, keeping what it made")
            with _lock:
                q = _read()
                q["state"], q["note"] = "paused", f"Paused: episode {n} was stopped. Start the queue to carry on."
                _write(q)
            return
        else:
            _set(it["id"], state="failed", took=took, error=st.get("error") or st.get("message") or "Production failed")
