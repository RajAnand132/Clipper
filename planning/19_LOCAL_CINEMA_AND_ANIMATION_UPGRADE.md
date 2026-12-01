# Engineering Plan 19 — 100% Local Cinema, Real Animation & Offline Assets

> **Plan ID**: `PLAN-19` (first numbered 17; renumbered on 30 November, 17 is the Motion Vault)
> **Status**: **In Development** (Step 1 parts built 30 November: instanced grass with wind (1.5), light rays and lanterns, bounce and roll (1.6), eyelids, eyes that follow and swaying tails, ears, capes (second half of 1.1), background crowds and animals (extension 2); see plan 14 Stage 6. Step 2 parts built 30 November: two-part arms and legs with elbows and knees (1.1, first half; waist twist was already there as body turn), squash and stretch, continuous roads to the destination with the far landmark (1.2: mountain, temple, castle, village, city, river, forest), journey mode and the `track_side` / `track_lead` / `track_dest` cameras (1.3)) Also 30 November: moving water and waterfalls, town traffic with headlights and a traffic signal, and vehicles the characters ride (extension 2); rigged characters (Phase 2): later, when asked.
> **Roadmap**: Phases 1.5, 1.6, the eyes/tails of 1.1 and extension 2 were Step 1 (built); elbows and knees (1.1), roads and journey cameras (1.2, 1.3) were Step 2 (built); Phases 3 and 4 in Step 6; extensions in Steps 1 and 8; Phase 1.4 and the motion clips of Phase 2 are already built (plan 14 Stages 5 and 5b); rigged .glb characters (Phase 2): **decided 30 November to do later, when the owner asks** (independent; see [00_ROADMAP.md](00_ROADMAP.md)).
> **Builds on**: 3D Animation Engine (`PLAN-09`), Sets & Environments (`PLAN-12`), Show What Is Said (`PLAN-14`)
> **Hardware Target**: Runs 100% locally & fast on modest GPUs (tested target: **2 GB VRAM / NVIDIA MX110** + Chrome WebGL2) — **no cloud AI APIs and no heavy 12–24 GB local AI models** (`Hunyuan3D`, `TRELLIS`, `Wan 2.1`).
> **Modules**: `web/studio3d/runtime.js`, `web/studio3d/sets.js`, `web/studio3d/story.js`, `web/studio3d/post.js`, `web/studio3d/models.js`, `studio/anim3d/director.py`, `studio/anim3d/blocking.py`, `studio/sfx.py`, `studio/tts.py`

---

## 1. Executive Summary & Goals

Today, PeakCut's 3D episodes render fast locally, but characters still look stiff ("talking heads") because:
1. Limbs are single-piece capsules without knees, elbows, or torso twist.
2. Props appear on the ground rather than being picked up and held in character hands.
3. Ground planes are flat painted circles without 3D grass, PBR surface textures, or HDRI reflections.
4. Characters use procedural primitive rigs instead of rigged `.glb` skeletons (`AnimationMixer` + Mixamo/Quaternius), and SFX are mostly synthesized.

**Goal:** Maximize visual quality, fluid animation, and cinematic atmosphere using **100% local code + one-time free CC0 asset packs** stored in `data/assets/`.

---

## 2. Architecture & Dataflow

```mermaid
flowchart LR
  A["Script + Stage Directions (storyteller.py)"] --> B["Director & Blocking (director.py / blocking.py)"]
  B --> C["Scene Spec JSON (actions, hand_props, camera)"]
  C --> D["Three.js Runtime (runtime.js)"]
  E["Local CC0 Assets (data/assets/)\n- Quaternius/Mixamo .glb rigs & clips\n- Poly Haven 1K HDRIs & PBR maps\n- Freesound CC0 Foley SFX"] --> D
  E --> F["Audio Mix (sfx.py / tts.py / soundtrack.py)"]
  D --> G["150-Frame Chunked Render (worker.py)"]
  F --> H["Final Master + Short + Auto-Cleanup (production.py / series.py)"]
  G --> H
```

---

## 3. Module Touchpoints

| Layer | Files | Upgrade |
|---|---|---|
| **Character Rig & Motion** | `web/studio3d/runtime.js`, `web/studio3d/parts.js` | Articulated 2-joint limbs (elbows/knees), hip/chest twist, eyelids & pupil tracking, tail/ear/cape sway, `handAnchor`, `THREE.AnimationMixer` for `.glb` rigs |
| **Roads & Journey Camera** | `studio/anim3d/blocking.py`, `studio/anim3d/director.py`, `web/studio3d/sets.js`, `web/studio3d/runtime.js` | Continuous `CatmullRomCurve3` roads & `city_roads/*.glb` lanes toward landmarks (mountain/temple/castle), group traversal, and `track_side` / `track_lead` / `track_dest` moving cameras |
| **Prop Interaction & Physics** | `web/studio3d/story.js`, `studio/anim3d/director.py`, `studio/anim3d/blocking.py` | Hand-attached props (pick up, carry, hand over) + deterministic bounce/roll physics as a pure function of `t` |
| **3D Environments & Lighting** | `web/studio3d/sets.js`, `web/studio3d/post.js`, `web/studio3d/models.js` | `THREE.InstancedMesh` grass/wildflowers, Poly Haven `1K` `.hdr` sky lighting (`RGBELoader`), PBR ground/wood/stone maps, volumetric light cones |
| **Foley & Expressive Audio** | `studio/sfx.py`, `studio/tts.py` | CC0 Foley `.wav`/`.ogg` playback (`data/assets/sfx/`) before synth fallback + FFmpeg voice FX filters (cave echo, radio/robot, monster pitch) |

---

## 4. Phased Implementation Plan

### Phase 1 — Pure Engine Upgrades *(Zero Downloads Required)*
1. **Articulated Two-Joint Limbs, Eyelids & Secondary Motion (`runtime.js` + `parts.js`):**
   - Split `limb()` into `upper` + `lower` (elbow/knee joint) + `hand`/`foot` and add `waist`/`chest` rotation on `body`.
   - Add poses & acting: `run` (bent knees + forward lean), `sit`, `crouch_pickup`, `hug`, `cheer`, squash-and-stretch on `jump`/`bounce`, plus purposeful listener/background acting (carrying a lantern/staff, pointing ahead, inspecting clues).
   - Add **upper/lower eyelids** (happy squint, angry furrow, scared wide), **pupil tracking** toward speakers/props, and **tail/ear/cape/scarf sway** driven by walking speed.
2. **Continuous Roads & Destination Paths (`sets.js` + existing `city_roads/*.glb`):**
   - Build a `road(K, curvePts, style)` helper using `THREE.CatmullRomCurve3` that lays a continuous dirt, cobble, or stone road from the foreground (`z = +12`) **all the way toward the destination landmark** (e.g., `mountain` at `z = -60`, `temple` at `z = -28`, `castle` at `z = -30`), lined with stones, fences, trees, or lanterns.
   - Use the already-installed **95 `city_roads/*.glb` models** for asphalt lanes, sidewalks, crosswalks, and streetlights on urban sets.
3. **Journey / Walking-Along-Road Mode & Moving Tracking Cameras (`blocking.py` + `director.py` + `runtime.js`):**
   - When a scene/line describes travel (*"walking toward the mountain"*, *"पहाड़ की ओर चल पड़े"*, *"रास्ते पर चलते हुए"*), lift the static `[-6.5, 6.5] × [-3, 2.5]` box clamp and move the cast **together in staggered formation along the road curve** (`z = +8` → `z = -22`), turning slightly to converse while walking.
   - Add 3 moving tracking cameras in `placeShot()`:
     - `track_side` — Side dolly gliding parallel to the road as foreground grass/trees/lamps pass in parallax.
     - `track_lead` — Front Steadicam moving backward ahead of the cast, framing their faces as they walk and talk.
     - `track_dest` — Over-the-shoulder shot following behind/beside them looking **down the road straight toward the mountain/temple/castle ahead**.
4. **Hand-Attached Props (`runtime.js` + `story.js` + `director.py`):**
   - Expose `c.rightHand` / `c.leftHand` world anchors.
   - Support `attach: { who, hand: "right", t0, t1 }` on story props so characters walk to a prop, pick it up, hold it while talking, or pass it to another character.
5. **Instanced 3D Grass & Wildflowers (`sets.js`):**
   - Add `grassField(K, count=2000)` using `THREE.InstancedMesh` (1 draw call) with subtle wind sway in `updateWorld(t)` for outdoor nature sets (`village`, `forest_green`, `forest_autumn`, `farm`, `jungle`, `field`, `garden`).
6. **Volumetric Light Cones & Deterministic Bounce Physics (`sets.js` + `story.js`):**
   - Additive soft cone beams for sunlight shafts, lanterns, and streetlamps at night.
   - Deterministic bounce formula for `drop` props (`ball`, `apple`, `banana`, `coconut`, `coin`): damped parabolic bounces + slight roll, computed directly from `dt = t - p.t0`.

### Phase 2 — Local Rigged `.glb` Characters & Motion Clips *(One-Time Free CC0 Pack)* · **later, when asked**
> Decided 30 November: kept for later. Checked against the code then: the browser serves only `/models/` (add `/chars/`,
> `/anims/`); `models.js` copies models with `clone(true)`, which breaks skinned meshes (needs `SkeletonUtils.clone`);
> `buildCharacter` / `animateCharacter` in `runtime.js` are where the rig plugs in. The rigged Quaternius mannequins
> (`Mannequin_F.glb`, `UAL2_Standard.glb`) are already in `data/assets/motions/source/quaternius/`. Costs to weigh:
> the mannequins have no face (lip-sync, eyelids and eyes that follow would be lost on them), they are human-shaped
> only (animals stay procedural), and the 39 hand-made actions, 125 movements, held things and head tracking must be
> joined to the new bones. Suggested start: a 1–2 day trial, one rigged human as an opt-in in the Character Vault.
1. **Asset Folder (`data/assets/anims/` & `data/assets/chars/`):**
   - Store free CC0 rigged `.glb` characters (**Quaternius** stylized humans & animated animals) and **Adobe Mixamo** motion clips converted once to `.glb` via local **Blender**.
2. **`AnimationMixer` Integration (`runtime.js` + `models.js`):**
   - When `design.model_3d` points to a `.glb` rig, load it via `GLTFLoader` and bind `THREE.AnimationMixer(root)`.
   - Cross-fade clips (`idle`, `walk`, `run`, `talk`, `wave`, `jump`, `sit`, `scared`, `dance`) deterministically using `mixer.setTime(t)` so `renderAt(t)` remains frame-exact for chunked rendering.
   - Fall back seamlessly to the procedural 2-joint rig when `model_3d` is not set.

### Phase 3 — Poly Haven HDRIs & PBR Textures *(One-Time Free CC0 Pack via `studio/fetch_assets.py` — Roadmap Step 6)*
1. **Asset Folder (`data/assets/env/` & `data/assets/textures/`)**:
   - Download via `fetch_assets.py`: 6–8 lightweight `1K` `.hdr` files (`dawn`, `day`, `sunset`, `night`, `indoor`) from Poly Haven and tileable `1K` PBR maps (`grass`, `wood`, `stone`, `sand`, `cobble`) from Poly Haven / ambientCG.
2. **Runtime Integration (`worker.py` + `post.js` + `sets.js`)**:
   - Serve `/env/` and `/textures/` in `worker.py`, bundle `RGBELoader.js` in `web/studio3d/vendor/`, and load `.hdr` via `RGBELoader` + `PMREMGenerator` (falling back to procedural `skyLight()` if missing) for crisp eye, water, and metal reflections.

### Phase 4 — Real CC0 Foley SFX, Music Packs & Offline Voice Effects *(Roadmap Step 6)*
1. **CC0 Foley & Music Library (`data/music/sfx/`, `data/music/<mood>/`, `studio/sfx.py`)**:
   - Wire `fetch_assets.py` to download Kenney Audio + Freesound CC0 foley (`footstep_grass`, `footstep_wood`, `door_creak`, `thunder`, `birds`, `splash`, `crowd`, `bat_hit`) and FreePD CC0 / Incompetech music tracks into `data/music/`, keeping numpy synthesis as automatic fallback.
2. **Offline Voice Character Effects (`studio/tts.py`):**
   - Support optional `voice_fx` tags (`cave_echo`, `robot`, `phone`, `monster`) via lightweight FFmpeg audio filters on Kokoro / Edge-TTS output.

---

## 5. Verification & Testing Protocol
- **Determinism:** Calling `renderAt(t)` twice for the same `t` must produce identical frames (critical for 150-frame chunked resume in `worker.py`).
- **Performance:** Keep frame render time smooth on 2 GB VRAM / integrated GPU (`InstancedMesh` single draw call, `1K` HDRIs, compressed `.glb`).
- **Regression Suite:**
  - `.venv\Scripts\python.exe tests/test_anim3d.py` (all 46 checks)
  - `.venv\Scripts\python.exe tests/test_story.py` (all 29 checks)
  - `.venv\Scripts\python.exe tests/test_characters.py` (all 44 checks)
  - `.venv\Scripts\python.exe tests/test_sound.py` (all 64 checks)

---

## Local Enhancement Scope (Full Animated Series — Next Extensions)

1. **Blender Headless `Eevee` Hero-Episode Preset**: Add an optional local `tools/blender/render_scene.py` preset for flagship season premieres/finales using Blender's fast Eevee rasterizer while keeping WebGL Three.js as the everyday default.
2. **Procedural `InstancedMesh` Crowds & Ambient Wildlife** (**built**: Step 1; traffic, moving water, headlights, a traffic signal and vehicle rides added 30 November): Spawn background pedestrians, spectators, birds, or fish via a single GPU `InstancedMesh` draw call so busy cities, stadiums, and forests feel alive within the 2 GB VRAM budget.
3. **Extra Local CC0 Asset Packs & Offline Voices (Independent — does not impact Step 6)** — **built 1 December 2026**, with these
   differences from the plan below, each found when the source was checked:
   - 3A: Kenney's "mini-market" is now called "mini-shop"; all six packs are CC0 and come as .glb.
   - 3B: public-domain recordings were found only for forest birds, rain and a river stream (Wikimedia Commons;
     OpenGameArt refuses scripted downloads). Crickets, city traffic and market crowds stay made here; the
     beds are mixed at the levels already used (each bed at its own steady loudness under the dialogue and music).
     Wikimedia then refused scripted downloads too, so the group was replaced (1 December, owner's decision) by 349
     BigSoundBank.com recordings (CC0-like, no credit) in 18 kinds (`studio/ambient_sounds.json`), made small on the
     way; new kinds sea, farm, station, children, room, cave, hospital (plus factory, fire, church for later) with
     a close kind or silence when empty; the owner's own files in a kind's folder are used first.
   - 3C: KayKit packs only (city builder, furniture, restaurant, Halloween, space base, dungeon): Quaternius packs
     are not downloadable by a script (Google Drive, itch.io, Patreon) and most have no glTF. KayKit's .gltf files are
     packed into single .glb files and scaled by `models.FOREIGN_SCALE` (measured against Kenney's).
   - 3D: only two Piper voices may be used commercially (es_ES davefx, es_MX ald). The Hindi Piper voices and the US
     English ones checked are non-commercial (CC BY-NC-SA), and the small French and German ones are trained from a
     non-commercial voice. Offline Hindi and English come from Kokoro, which `tts.offline_voice` uses with Piper when
     the online voices cannot be reached (`PEAKCUT_OFFLINE_VOICE=0` turns this off). The Piper voices also need
     the `piper-phonemize-fix` package (sherpa-onnx 2.0 no longer turns text into speech sounds for Piper itself);
     `fetch_assets piper` installs it with pip (pinned 1.2.2); until it is installed the voices are neither listed
     nor used.
   - **3A. Extra Kenney `.glb` Kits (`CC0`, zero loader changes)**:
     - **Update `studio/fetch_assets.py`**: Append `mini-market`, `mini-dungeon`, `mini-arena`, `retro-urban-kit`, `modular-buildings`, and `toy-car-kit` to `KENNEY_PACKS` (stored in `data/assets/models/_zips/`).
     - **Verify**: Run `.venv\Scripts\python.exe -m studio.fetch_assets 3d` and `.venv\Scripts\python.exe -m studio.anim3d.models` to confirm `models.json` indexes the new props/buildings cleanly.
   - **3B. `CC0` Ambient Soundscapes (`data/music/ambient/`)**:
     - **Update `studio/fetch_assets.py`**: Add an `ambient` download group (loopable CC0 `.ogg`/`.mp3` beds: `forest_birds`, `rain`, `city_traffic`, `night_crickets`, `market_crowd`, `river_stream`) into `data/music/ambient/`.
     - **Update `studio/sfx.py` & `studio/production.py`**: Map each scene's set/weather to a quiet ambient bed (`-22 dB` to `-26 dB` under dialogue/music) so scenes never go dead between lines; fall back cleanly if files are missing.
   - **3C. Quaternius & KayKit `CC0` `.glb` Prop/Set Packs**:
     - **Update `studio/fetch_assets.py` & `studio/anim3d/models.py`**: Download stylized prop packs into `data/assets/models/_zips/` and add a small scale/folder normalizer in `models.unpack()` so non-Kenney folder layouts and unit scales match Kenney props in `models.json` and the Prop Vault. *(Props/buildings only; rigged characters remain in Phase 2.)*
   - **3D. Piper TTS Offline Neural Voices (`MIT` — `rhasspy/piper-voices`)**:
     - **Update `studio/fetch_assets.py`**: Add an optional `piper` voice group downloading lightweight `.onnx` + `.onnx.json` models (English, Hindi, Spanish, French, German) into `data/assets/voices/piper/`.
     - **Update `studio/tts.py`**: Register Piper voices in `list_voices(..., extras=True)` alongside `kokoro.py` and use them as an automatic offline fallback when `edge-tts` is unreachable or rate-limited.
   - **Verification**:
     - Run `.venv\Scripts\python.exe -m studio.fetch_assets status`
     - Run `.venv\Scripts\python.exe tests/test_anim3d.py`, `tests/test_sound.py`, `tests/test_sets.py`, and `tests/test_story.py` (all must pass with no regressions).
3. **Local WebGL Live Preview Player in Script Review**: Embed `render.html` in the Script Review tab so creators can scrub blocking, path-walking, and camera cuts locally at 30–60 fps before starting headless frame capture.
