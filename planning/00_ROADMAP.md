# Roadmap — the order we build in

> **Status**: the single order of work, agreed on 30 November 2026. Every plan below keeps its details; this page
> says **what is done, what is left, and in which step each left-over piece is built.**
> When a step is finished, mark it here and in its plan.

The plans grew one by one, so the same work appeared in several of them (the GPU encoder in 02, 08 and 18; voice
effects in 18 and 19; the live preview in 09, 18 and 19; the shorts flywheel in 06, 08 and 18; wind, eyes and tails
in 14 and 19). Here each piece has exactly one place.

---

## 1. Done

| Plan | What is built |
| :--- | :--- |
| 01 Design & visuals | Viral captions, progress bar, emojis, hook cards |
| 05 Text to video | The first episodic series engine (extended by 08–14) |
| 06 Episodic series | Series, characters and episode memory (JSON), one teaser short per episode |
| 07 Hindi | Hindi scripts and voices, Hinglish, cartoon pitch |
| 10 Production progress | Progress per scene, timers, resume after a restart |
| 12 Sets | 57 set kits, Location Vault, AI place tools |
| **14 Stages 1–5** | Fixes, the 3D model library, the script writes the acting, things kept and placed, camera goes to who is named, actions with things, doors, boats, time changes |
| **14 Stage 5b** (= plan 17 Motion Vault) | Any action learned once and kept: 125 recorded movements + AI-designed ones, the 🎬 Movements page, new kinds of places designed and kept |
| **Step 3: What's on screen** (= 14 Stage 7, the check) | For every scene of a made episode: what the script mentioned, shown or not, and why (`onscreen.py`, 🔎 button on each episode). The full test episode is postponed by the owner. |
| **Step 2: Better bodies and journeys** (parts of 19) | Elbows and knees on every character (the 125 recorded movements rebuilt with them), squash and stretch on jumps and hops, journeys: a road to a far place (mountain, temple, castle, village, city, river, forest), the cast walking it together, and the camera travelling beside, ahead and behind them |
| **Step 1: Living scenes** (= 14 Stage 6, parts of 19) | Grass in the wind, sun rays, lanterns that light as night falls, people strolling, hens, birds, fish, eyelids, eyes that follow the speaker, swaying tails, ears, capes and ponytails, dropped balls that roll (`web/studio3d/life.js`) |
| Setup | `setup.bat` / `start.bat`, `fetch_assets` (every download in one command) |

Partly built (the rest is placed in the steps below): 02 long videos, 03 speaker tracking, 04 publishing, 08
universal video engine, 09 3D engine, 11 sound and story visuals.

---

## 2. The steps, in order

Each step works on its own when it is finished. Downloads, if any, are added to `studio/fetch_assets.py`.

### Step 1 — Living scenes (plan 14 Stage 6) · **built 30 November**
Scenes stop looking frozen.
- **Wind:** instanced 3D grass and flowers that sway, leaves and water that move *(from plan 19 Phase 1.5)*.
- **Light:** golden hour, rays through trees, lanterns and street lamps glowing at night *(19 Phase 1.6)*.
- **Character life:** eyelids (happy squint, angry frown, wide scared eyes), eyes that follow the speaker and the
  things named, tails, ears, capes and scarves that sway with walking *(19 Phase 1.1, second half)*.
- **Background life:** people and animals going about their day: villagers, shopkeepers, traffic, birds, fish
  *(19 extension 2: instanced crowds)*.
- **Things that drop bounce and roll** (a ball, a coconut, coins) *(19 Phase 1.6)*.

### Step 2 — Better bodies and journeys · **built 30 November**
- **Elbows and knees** (two-part arms and legs, waist twist) *(19 Phase 1.1)*. The Motion Vault's 125 recorded
  movements are rebuilt to use them, so a salute reaches the forehead and a crouch bends the knees.
- **Squash and stretch** on jumps and hops.
- **Journeys:** a road or path that leads to where the story is going (a mountain, a temple, a castle), the cast
  walking along it together, and moving cameras (beside them, ahead of them, behind them looking at the
  destination) *(19 Phases 1.2, 1.3)*.

### Step 3 — The check and a full new episode (plan 14 Stage 7) · **check built 30 November**
- **"What's on screen"** for every scene: **built** (`studio/anim3d/onscreen.py`). While an episode is made, each
  scene's report is worked out from the 3D scene it was really made from and kept in the episode
  (`onscreen.json`, not removed by the clean-up); the **🔎 What's on screen** button on a finished episode shows it
  scene by scene: shown (the place, who is there, the things grouped with how they appear, the acting, the movements,
  time changes, a journey, effects) and not shown, each with why (acting that could not be done, things with no
  design, a character named in a line but not in the scene).
- **Everything the lines mention** (added 30 November): the acting step also asks the AI for the scene's
  "mentions" (each thing, action, place, character, weather and time the lines say). Before the episode is made,
  mentioned things with no design are designed and kept (Prop Vault, with their words, so the line shows them), and
  mentioned actions are learned (Motion Vault); an action a line mentions that nobody was given is acted by the
  character who does it, at its word, when the studio can do it. "What's on screen" checks every mention against the
  picture ("12 of 14 things the lines mention are shown") and lists the rest with why: no design yet, nothing shows
  it, nobody acts it, set somewhere else, named but not in the scene.
- **A brand-new test series and episode** made from start to finish: **postponed by the owner (30 November)**. It is
  the first thing to do before Step 5's new show flow is tried, or whenever the owner makes a new episode (the test
  prompt "Chiki and Balu's magical journey" covers everything up to Step 2).

### Step 4 — Faster making and better control · about 4 days · no downloads
- **One GPU video encoder** for every step (Intel Quick Sync first, then NVIDIA, AMD, else the CPU)
  *(18 Phase 1.1; also the pending parts of 02 and 08)*.
- **Overlap:** while one scene is drawn, the next one's voices are made and the last one is finished *(18 Phase 1.2)*.
- **Faster frame pipe** from the browser to ffmpeg *(18 Phase 2)*.
- **Cancel cleanly** (finished scenes kept for resume), **accurate time left** per look and size, and an
  **overnight queue** of several episodes *(18 Phase 5)*.

### Step 5 — Ideas and show recipes (plans 15 + 16) · about 8–10 days
- **First, refresh plans 15 and 16** (agreed 30 November) with what each recipe option can show now: Steps 1–2 and
  plan 14 Stage 5b came after they were written (journeys for Travel, Sports and the Mixed world; the 125 recorded
  movements for comedy and slapstick; night and lanterns for Spooky; animal impressions and peek-a-boo for Toddlers),
  so the recipe offers the strongest combinations.
- **Ideas of every kind** (future, past, sports, detective, space, current affairs...), no repeats across series,
  deeper genre scripts and continuity *(plan 15)*.
- **Show Recipes:** a show made from 6 clear choices, a 3-step New Show flow, the series page in 3 tabs
  *(plan 16)*.
- Fitted in here: all 57 set kits in the series page's set picker *(18 Phase 3.1)*; the plan 14 Stage 4 leftovers:
  a page for each series' things (recolour, redesign), a character who is named but not in the scene shown in a
  thought bubble, things inside containers ("in the basket", "on the table"); switching an existing series to
  another format or recipe *(plan 08)*.

### Step 6 — Richer look and sound (free downloads) · about 4 days
- **Real skies and surfaces:** Poly Haven 1K sky pictures (HDRI) and ground, wood and stone textures
  *(19 Phase 3)*.
- **Real sound effects:** free CC0 footsteps, doors, thunder, birds, splashes, crowds, used before the made-up
  ones; a manager for music and effect packs *(19 Phase 4.1, plan 11 P2)*.
- **Character voice effects:** robot, cave echo, phone, monster, child, megaphone, chosen per character
  *(19 Phase 4.2 = 18 Phase 4.1)*.
- **Hindi caption look:** the Modak bubble font and a Devanagari / Hinglish / both caption choice per series
  *(18 Phase 4.2, plan 07)*.
- **More culture in places:** UK-style dressing for Western places *(plan 12)*.

### Step 7 — Publishing from every episode · about 3 days
- **3 to 5 shorts from each episode**, cut from the episode itself (no speech recognition needed), with a
  "Watch the full episode" ending *(18 Phase 6.1; plans 06 and 08)*.
- **Thumbnails** made from the best frame with the title on it *(18 Phase 6.2)*.
- **Full 16:9 episodes uploaded to YouTube** with the thumbnail, added to the series' playlist
  *(18 Phase 6.3; plan 04)*.

### Step 8 — Workbench tools · about 4 days
- **Live 3D preview** in Script Review: play and scrub a scene before making it *(plan 09 P2, 18 Phase 3.2,
  19 extension 3)*.
- **Script Editor v2:** cue chips for what is shown at each word, info cards and moving captions over scenes
  *(plan 11 P5, plan 08)*; an **AI Studio tab in Settings** *(plan 08)*.
- **Splitting the two biggest files** (`server.py`, `index.html`) into smaller parts, same addresses and tests
  *(18 Phase 3.3)*.
- *Optional:* a Blender "hero episode" preset for a season premiere *(plan 09 P4, 19 extension 1)*.

---

## 3. Independent (any time, when asked)

| Plan | What | Note |
| :--- | :--- | :--- |
| 13 Multiple AI keys | A pool of keys that take turns when one hits its limit | Waiting for "go" |
| 01 Captions (rest) | MrBeast tilt, keywords file, neon facecam glow, progress bar and hook cards on 16:9 | Clipping side |
| 07 Hindi (rest) | Hindi speech recognition for clipping Hindi videos | Clipping side |
| 02 Long videos (rest) | Two-stage AI reading for 2–4 hour videos | Clipping side |
| 03 Speaker tracking (rest) | Following whoever speaks in podcasts | Clipping side |
| 03 Speaker tracking | A separate on/off switch per video | With the rest of 03 |
| 04 Publishing (rest) | X/Twitter, LinkedIn, Discord/Slack posts, a posts table in the database, the Discord/Telegram settings tab | Clipping side |
| 06 (rest) | Moving series storage from JSON into the database; turning a long video into a series; locking a character's look in AI pictures | Only if needed |
| 08 (rest) | Image and video AI providers (ComfyUI etc.), one-off videos | Needs a stronger GPU or online services |
| 09 P3 (rest) | Characters from a picture (image-to-3D on Colab), a set of starter characters | Decide with 19 Phase 2 |
| 19 Phase 2 | Fully rigged `.glb` characters with their own skeletons | Big change; Step 2's elbows and knees and the Motion Vault cover most of it. Decide after Step 3 |

---

## 4. Already covered (no work left)

- **Plan 19 Phase 1.4, hand-held things:** built in plan 14 Stage 5 (picked, held, given, put down, thrown).
- **Plan 19 Phase 2, motion clips on the characters:** built in plan 14 Stage 5b (Quaternius and CMU recordings
  played on our characters).
- **Plan 09 "`.glb` import" for things:** built in plan 14 Stage 2 (the 3D model library) and Stage 4 (Prop Vault).

---

## 5. Every plan, and where its pieces are

| Plan | Done | Left, and where |
| :--- | :--- | :--- |
| 01 Design & visuals | ✓ | small caption extras: independent |
| 02 Long video & performance | chunked speech recognition | GPU encoder: **Step 4**; two-stage AI reading: independent |
| 03 Speaker tracking | shot-based framing | voice + mouth speaker choice, smooth panning, on/off switch: independent |
| 04 Multi-platform publishing | YouTube, Instagram, TikTok | full episodes + playlist: **Step 7**; X, LinkedIn, Discord: independent |
| 05 Text to video | ✓ | — |
| 06 Episodic series | ✓ (JSON) | 3–5 shorts: **Step 7**; database, long-video-to-series, look lock: independent |
| 07 Hindi | ✓ | Modak font + caption script choice: **Step 6**; Hindi speech recognition: independent |
| 08 Universal video engine | formats, Phase A | GPU encoder: **Step 4**; format switcher: **Step 5**; Script Editor v2, Settings tab: **Step 8**; shorts: **Step 7**; AI providers, one-off videos: independent |
| 09 Real 3D engine | P0, P1 | live preview, Blender: **Step 8**; image-to-3D, starter characters: independent |
| 10 Production progress | ✓ | cancel, time-left memory, queue: **Step 4** |
| 11 Sound & story visuals | P1, P3, P4 | sound packs: **Step 6**; cue chips, info cards: **Step 8** |
| 12 Sets | ✓ (57 kits) | all kits in the picker: **Step 5**; UK dressing: **Step 6** |
| 13 Multiple AI keys | — | independent, waiting for "go" |
| 14 Show what is said | Stages 1–7, 5b (Stage 7's test episode postponed by the owner) | Stage 4 leftovers: **Step 5** |
| 15 Ideas of every kind | — | **Step 5** |
| 16 Show recipes | — | **Step 5** |
| 17 Motion Vault | ✓ (as 14 Stage 5b) | — |
| 18 Performance, UX & publishing | — | Phases 1, 2, 5: **Step 4**; 3.1: **Step 5**; 4: **Step 6**; 6: **Step 7**; 3.2, 3.3: **Step 8** |
| 19 Local cinema | hand-held things, motion clips (via 14); wind, light, eyes, tails, crowds, bounce (Step 1); elbows/knees, squash and stretch, roads, journey cameras (Step 2) | skies, textures, sounds, voice effects: **Step 6**; preview, Blender: **Step 8**; rigged characters: decide after Step 3 |

