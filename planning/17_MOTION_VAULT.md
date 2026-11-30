# Engineering Plan 17 — Motion Vault: any action, learned once and kept

> **Plan ID**: `PLAN-17`
> **Status**: **Merged into plan 14 as Stage 5b** (29 November); this page keeps the details. Libraries downloaded. 30 November: 10 more Quaternius movements added (135 in all) and the steering movement used by drivers.
> **Works with**: plan 14 (show what is said), the Prop Vault (`studio/anim3d/props.py`)
> **Modules**: `studio/anim3d/acting.py`, new `studio/anim3d/motions.py`, `studio/anim3d/director.py`,
> `studio/storyteller.py`, `studio/memory.py`, `web/studio3d/runtime.js`, new `web/studio3d/motion.js`,
> `tools/import_motions.py`, `web/index.html`
> **Estimated effort**: about 6–7 days in four parts

---

## 1. Why

Today the 3D studio can act out a fixed list of about 40 actions (walk, pick, give, eat, open, board, row...).
Each one is a small movement written by hand. A script that needs anything else ("pours water", "salutes", "dances
on one leg", "cries") has that action left out and listed in the acting chips.

Things (objects) already work without a fixed list: an unknown thing is found in the model library or designed by the
AI, then kept in the series' Prop Vault and reused. **Movements should work the same way.**

## 2. The idea: look first, make only what is new, keep it

```mermaid
flowchart TD
    A[Script line: 'Meera pours water into the pot'] --> B[Acting step names the action: pour]
    B --> C{Hand-made action?<br/>the ~40 built in}
    C -- yes --> Z[Act it out]
    C -- no --> D{In the Motion Vault?<br/>learned before}
    D -- yes --> Z
    D -- no --> E{In the motion library?<br/>recorded clips}
    E -- yes --> F[Use the clip, save to vault] --> Z
    E -- no --> G[AI designs the movement<br/>from joint angles] --> H[Save to vault] --> Z
```

Every new action is made once. From then on it is picked up from the vault, in every episode of every series (the
library and the hand-made ones are shared; AI-designed ones are shared too, so the whole studio learns). You can see,
replay, rename, redo or delete what was learned.

The same "look first, make if new, keep it" rule already holds for things (Prop Vault), characters (the character
vault) and places (the location vault). This plan adds the last missing one: movements.

## 3. Part 1 — AI-designed movements (about 2 days)

- **A movement recipe** is a short list of key poses over time, for the joints every character already has:
  body lean and turn, head nod/turn/tilt, each arm (forward, sideways), each leg (forward), and the height of the body
  (crouch, hop). Plus what happens to the thing held, if any (tilt it, raise it, shake it).
  ```json
  {"name": "pour", "seconds": 2.0, "loop": false, "hand": "right",
   "keys": [{"at": 0.0, "arm_r": [-1.2, 0.2], "head": [0.2, 0, 0]},
            {"at": 0.5, "arm_r": [-1.4, 0.5], "thing_tilt": 1.6},
            {"at": 1.6, "arm_r": [-1.4, 0.5], "thing_tilt": 1.6},
            {"at": 2.0, "arm_r": [-0.2, 0.1], "thing_tilt": 0}]}
  ```
- **The AI call** ("Studio: design a movement") gets the action, the sentence it comes from, and the joint names
  with safe ranges. It returns the recipe. Angles outside the safe range are clamped, so a body never bends wrongly.
- **The engine plays it** (`motion.js`): blends between the key poses smoothly, eases in and out, and can loop it
  (dancing, crying) for as long as the line lasts.
- The acting step stops limiting the AI to a list: it may write any verb. The known ones go to the hand-made actions
  as today; the rest go to the vault, the library or the AI.

## 4. Part 2 — The motion library (about 2–3 days)

- **Recorded movements** (motion capture) look far more natural than designed ones, especially dancing, jumping,
  waving, cheering, sitting down, sneaking, falling.
- **No new characters are needed.** A recorded clip is the angles of the shoulders, hips, spine, neck and head over
  time. Our characters have those same joints, so `studio/anim3d/motion_library.py` reads the clip once and keeps
  only those angles, in the same recipe form as Part 1, with the elbow and knee bends (our characters have elbows and
  knees since roadmap Step 2).
- **Where the clips come from** (downloaded 29 November into `data/assets/motions/source/`, fetched on any other
  computer by `python -m studio.fetch_assets` and `... cmu`):
  - Quaternius Universal Animation Library 1 and 2 (CC0, glTF): 89 named clips on one humanoid rig.
  - The CMU motion-capture collection in BVH form (no restrictions on use): about 2,500 clips, named by number, with
    an index of what each one is. The importer turns them into small
  recipe files in `data/assets/motions/` with an index of names and words ("wave", "hello", "greet" → one clip).
- **Matching:** the action word (and its Hindi words, which the AI adds when a movement is learned) is matched to the
  library's names, the same way things are matched to the model library today.

## 5. Part 3 — The Motion Vault, the learning part (about 1 day)

- Saved in the studio's data (`memory`): each learned movement with its name, its words in English and Hindi, where
  it came from (library / AI), when it was made, and how many times it was used.
- **Before asking the AI**, the vault and the library are always checked, so the same action is never designed twice
  and costs nothing the second time.
- **A movement you redo or delete** is redone or removed for future episodes only (finished episodes stay as they
  are).
- **Characters and places learn the same way**, as today: the character vault and location vault keep what was made;
  this plan only checks that all three vaults are looked at first, everywhere.

## 6. Part 4 — Seeing what was learned (about 1 day)

- A **Movements** page next to Things and Places: each learned movement as a small looping preview on a plain
  character, with where it came from, how often it is used, and buttons to redo (ask the AI again), rename, or
  delete.
- In the acting chips under each line, a learned action shows a small "new" mark the first time it is made.

## 7. Limits, said plainly

- AI-designed movements are good for clear, simple actions (pour, salute, bow, stretch, knock, wave, cry, laugh,
  dance steps). Very complex ones (cartwheel, sword fight) will look stiff; the library helps most there.
- Elbows and knees were added in roadmap Step 2 (30 November): the recorded movements keep the real elbow and knee
  bends, and AI-designed movements may bend them too.
- Running AI motion generators (text straight to motion) needs a strong graphics card, which this laptop does not
  have, so it is not part of this plan.

## 8. Checklist

1. `motion.js`: play a recipe (blend, ease, loop, the held thing), with tests on a plain character.
2. `motions.py`: recipe format, safe ranges, `find(action)` (built in → vault → library → AI), `design()` (AI call),
   `prepare()` before a scene is made (like `props.prepare`).
3. `acting.py` / `storyteller.py`: any verb allowed; unknown verbs sent to `motions.find`.
4. `director.py`: learned movements become actions with a recipe; the spec carries the recipes it uses.
5. `tools/import_motions.py`: read a downloaded library (glTF / BVH), keep the joint angles, write recipes and the
   index. Run once after your OK for the download.
6. `memory.py`: save, rename, redo and delete movements; usage counts.
7. `web/index.html`: the Movements page and the "new" mark.
8. Tests: a made-up action is designed once and reused (no second AI call); a library action is matched by its
   Hindi word; recipes out of range are clamped; renders of pour, wave, dance, salute.

## 9. Verification

- `tests/test_story.py`, `tests/test_anim3d.py`: the new checks above, all old checks still passing.
- A test episode whose script uses at least five actions that are not in today's list: each one is shown, and the
  second episode using them makes no new AI calls for them.
