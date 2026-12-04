# Roadmap — the order we build in

> **Status**: the single order of work, agreed on 30 November 2026. Every plan below keeps its details; this page
> says **what is done, what is left, and in which step each left-over piece is built.**
> When a step is finished, mark it here and in its plan.
>
> **Where we are (2 December 2026): Steps 1–6 are built and verified; Step 7 (Publishing) is next.** Plan 20 (Step 6)
> and its 2 December extensions are implemented (`tests/test_realism.py` + `tests/test_sound.py` + `tests/test_anim3d.py`
> + `tests/test_story.py`), including: Rhubarb lip-sync (`lipsync.py`), light motion blur, smooth head turns &
> independent talking arms, skirt/leg clipping fix, kitchen window/cabinet fix, `"on table"` container placement,
> vanish-prop cues, clean `studio_plain` movement previews, expanded audio (`39` SFX wavs with Kenney `CC0` variations,
> `247` FreePD `CC0` music tracks, `349` BigSoundBank ambient beds, Piper offline voices), and Series Studio UX upgrades
> (responsive hub, unified parallel Production Queue with `Stop all` / `Resume all` and interrupted episodes in
> `Being made now`, multi-set pitch `making_ep` tracking, total idea counts across sets, and dynamic draft health /
> `+ Add acting` sync). Remaining Step 6 polish items (Poly Haven HDRIs/PBR, VCSL instruments & Music page, extra
> fonts/OpenMoji, depth rules) are tracked in [20_REALISTIC_EPISODES.md](20_REALISTIC_EPISODES.md#still-open).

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
| **14 Stage 5b** (= plan 17 Motion Vault) | Any action learned once and kept: 135 recorded movements (10 added 30 November) + AI-designed ones, the 🎬 Movements page, new kinds of places designed and kept |
| **Step 3: What's on screen** (= 14 Stage 7, the check) | For every scene of a made episode: what the script mentioned, shown or not, and why (`onscreen.py`, 🔎 button on each episode). The full test episode was made and checked by the owner (30 November): working fine. |
| **Step 2: Better bodies and journeys** (parts of 19) | Elbows and knees on every character (the 125 recorded movements rebuilt with them), squash and stretch on jumps and hops, journeys: a road to a far place (mountain, temple, castle, village, city, river, forest), the cast walking it together, and the camera travelling beside, ahead and behind them |
| **Step 4: Faster making and better control** (= 18 Phases 1, 2, 5; the pending parts of 02, 08, 10) | One video encoder for every step (Quick Sync on this laptop), voices made while the scene before is drawn, frames handed to ffmpeg while the next is drawn, ⏹ Stop that keeps everything finished, time left from speeds remembered per format, look and drawing height, and the 🌙 overnight queue |
| **Step 1: Living scenes** (= 14 Stage 6, parts of 19) | Grass in the wind, sun rays, lanterns that light as night falls, people strolling, hens, birds, fish, eyelids, eyes that follow the speaker, swaying tails, ears, capes and ponytails, dropped balls that roll (`web/studio3d/life.js`); flowing water and waterfalls, town traffic with headlights and a traffic signal, and characters riding a car, auto, bus, tractor, cart, scooter or bicycle |
| **Step 5: Ideas and show recipes** (= plans 15, 16; 14 Stage 4 leftovers; 18 Phase 3.1; 08 format switcher) | The Show Recipe (6 choices) that the whole show follows, ideas from 13 worlds with their places, pitches that travel, the story so far between episodes, 3 new formats, all 57 places in the picker, things in or on containers, absent characters in thought bubbles, the 📦 Things page |
| **Step 6: Realistic episodes** (plan 20 + 2 Dec polish) | Film-like camera, smooth head/arm/walk motion & light motion blur, Rhubarb lip-sync, `smoothness.py` & `originality.py`, scene-to-scene continuity, face-avoiding captions & acted pauses, phone/megaphone/monster voice FX, Hinglish toggle, UK dressing, consistent show tune, `39` SFX wavs (`CC0` Kenney variations), `247` FreePD tracks, `349` ambient beds, Piper offline voices, `studio_plain` movement previews, Production Queue parallel hub (`Stop all` / `Resume all`), multi-set `making_ep` badges, and dynamic draft health |
| Setup | `setup.bat` / `start.bat`, `fetch_assets` (every download in one command) |

Partly built (the rest is placed in the steps below): 02 long videos, 03 speaker tracking, 04 publishing, 08
universal video engine, 09 3D engine, 11 sound and story visuals.

---

## 2. The steps, in order

Each step works on its own when it is finished. Downloads, if any, are added to `studio/fetch_assets.py`.

### Step 1 — Living scenes (plan 14 Stage 6) · **complete 30 November** (extras: water, traffic, rides, everyday actions)
Scenes stop looking frozen.
- **Wind:** instanced 3D grass and flowers that sway, leaves and water that move *(from plan 19 Phase 1.5)*.
- **Light:** golden hour, rays through trees, lanterns and street lamps glowing at night *(19 Phase 1.6)*.
- **Character life:** eyelids (happy squint, angry frown, wide scared eyes), eyes that follow the speaker and the
  things named, tails, ears, capes and scarves that sway with walking *(19 Phase 1.1, second half)*.
- **Background life:** people and animals going about their day: villagers, shopkeepers, traffic, birds, fish
  *(19 extension 2: instanced crowds)*.
- **Things that drop bounce and roll** (a ball, a coconut, coins) *(19 Phase 1.6)*.
- **Completed 30 November (the last pieces, and more real-world movement):**
  - **Moving water:** rivers flow (glints drift downstream), lakes shimmer, every water surface rises and falls a
    little, waterfalls pour (streaks falling) with breathing spray.
  - **Traffic** on a street behind the actors (never through them): cars, taxis, vans, delivery vans and a police car
    now and then downtown, on the city street (turning in from a side street and driving away down the left lane,
    coming up the right lane and turning off), at the bus stop and on the highway (with trucks); a tractor and a
    cart on the village track; flying cars in the future city. Library models (`models.py` `TRAFFIC`), one speed per
    lane so they never bump.
  - **Lights:** headlights and red tail-lights at night, a traffic signal (green, amber, red) on town streets.
  - **Riding vehicles:** "board" and the new "drive" action: a car, an auto-rickshaw, a bus, a tractor, a bullock
    cart (with its bullock), a scooter or a bicycle. The vehicle stands behind them, big enough for its riders, drawn
    with clear glass or open sides so whoever sits inside shows; each gets in at their seat (the first one drives),
    and it drives off once all are in: down the road where the place has one (city street, highway, bus stop,
    village, a journey), else to its own side. The camera goes wide to show it. A car named in a line now drives in
    front-first. The driver steers (the recorded steering movement, arms only).
  - **10 more recorded movements** from the Quaternius files already downloaded (no new download): carrying a load,
    sprinting, an overarm throw or bowling, climbing onto a wall, squatting, picking from a table, pushing hard, on
    guard with a sword, a disco dance, a zombie sway (135 in all). The pack's pistols and extra punches are left out
    for children.
  - **13 everyday actions made by hand** (those that change the scene or need two characters): close a door or gate,
    kick a ball (it flies off), catch a thing thrown to you, read (a book in both hands), cook (stirring a pot),
    bat (a cricket bat swing), high five and shake hands (both step towards each other, face, and the hands meet),
    fly (up, arms out, and land), namaste, salute, pray (eyes shut), sing. A thing named for them by default (a book,
    a pot, a bat, a ball). An action with a thing the script asked for is never dropped for a gesture at the same
    time. Every action asked for is now acted: hand-made, recorded, or designed once by the AI.
  - **A full render check (30 November)**, measured inside the 3D scene: all 57 places with four characters walking,
    standing and sitting; all 68 things; all 49 kinds of character standing, sitting, hiding and sleeping. Fixed what
    it found: rocks, bushes and mushroom clusters stand beside and behind where the characters act (never under them);
    the framing trees and a fallen log moved out of the way; nobody walks past the station platform's edge; sitting
    ON a bench, chair, sofa, stool, log or charpai (new things), getting up again for a real walk; sitting, sleeping
    and hiding on the ground rest the body on the ground (measured, so no shape sinks in); a dropped ball rolls round
    its middle and stays on the ground; the elephant and the dog no longer tip over.

### Step 2 — Better bodies and journeys · **complete 30 November**
- **Elbows and knees** (two-part arms and legs, waist twist) *(19 Phase 1.1)*. The Motion Vault's 125 recorded
  movements are rebuilt to use them, so a salute reaches the forehead and a crouch bends the knees.
- **Squash and stretch** on jumps and hops.
- **Journeys:** a road or path that leads to where the story is going (a mountain, a temple, a castle), the cast
  walking along it together, and moving cameras (beside them, ahead of them, behind them looking at the
  destination) *(19 Phases 1.2, 1.3)*.

### Step 3 — The check and a full new episode (plan 14 Stage 7) · **complete 30 November** (test episode made and checked)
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
- **A brand-new test series and episode** made from start to finish: **done (30 November)**. The owner made and
  checked a full new episode with Steps 1–4 in place; it works as it should.

### Step 4 — Faster making and better control · **complete 30 November** · no downloads
- **One video encoder** for every step: **built** (`studio/media.py`: `video_encoder`, `venc`, `encode`). Looked for
  once: Intel Quick Sync, then NVIDIA, then AMD, else the processor (`PEAKCUT_FFMPEG_ENCODER` chooses one). Every
  encode uses it (scene finishing, Ken Burns shots, joining, the short, the 3D pieces); one that fails on a real video
  is done again on the processor, which is then used until PeakCut restarts. On this laptop Quick Sync works
  (NVIDIA's needs a newer driver, AMD's is not there). Measured: steps that are mostly encoding are **1.9× faster**
  (7.5 s → 4.0 s); drawing a 3D scene only about **5%** (41.7 s → 39.7 s), because the drawing itself takes the time
  *(18 Phase 1.1; the pending parts of 02 and 08)*.
- **Overlap:** **built** for the voices: while a scene is drawn, the next scene's voices are made in the background
  (`production.voices_ahead`; made once even when both ask). Finishing the last scene while the next is drawn is left
  out on purpose: one browser already fills the processor and the graphics chip (two browsers drew a 14-second scene
  in 104 s, one in 90 s), so it would only take turns *(18 Phase 1.2)*.
- **Faster frame pipe:** **built**: each drawn frame is handed to ffmpeg while the browser draws the next. Measured per
  frame: about 85 ms drawing, 33 ms finishing effects, 42 ms picture compression in the browser, 50–70 ms transfer.
  Sending frames in batches and lighter compression were tried and gave nothing, so they were not kept. More
  browsers per scene can be set (`PEAKCUT_3D_BROWSERS`, default 1) for a stronger computer *(18 Phase 2)*.
- **Stop cleanly:** **built**: **⏹ Stop** in the production panel (and on the queue page). The scene being drawn ends
  within a few seconds; its finished 150-frame pieces, the finished scenes and the voices are kept; the episode shows
  as "Stopped by you" with Resume, Open the saved script and Queue it, also after a restart.
- **Accurate time left:** **built** (`studio/progress.py`): two speeds remembered for each kind of episode (format,
  look, drawing height) in `render_speed.json`: seconds per second of scene, and of the last steps per second of
  episode. Once a scene of the episode is finished its own speed is used; the scene being made counts its own pace;
  a height never made here is guessed from the nearest one.
- **Overnight queue:** **built** (`studio/episode_queue.py`, **🌙 Queue** next to 🎬 Movements). Approve with
  **🌙 Add to the overnight queue**, as many episodes from any series as you like, then Start. One at a time; a
  failed one is noted and the next is made; Stop pauses the queue; a queue running when PeakCut closed comes back
  paused, and its episode carries on keeping what it made. Queued episodes keep their numbers (a new episode is
  numbered after them) *(18 Phase 5)*.

### Step 5 — Ideas and show recipes (plans 15 + 16) · **complete 30 November**
Built: the **Show Recipe** (`studio/recipes.py`: genre, world, flavour, audience, look, telling) laid over every
format and followed by ideas, pitches, scripts, characters, places, music, look and captions, in New 3D Series and a
🧪 Recipe dialog per show (which also switches a show's format); **ideas from 13 worlds** with their places (never
two from one world, "More ideas" brings new ones, 30 built-in ideas); **pitches that travel**; **the story so far**
(open threads, rivalries, standings) kept between episodes; kid-safe current affairs; 3 new formats and honest format
names; all 57 places in the picker; things **in or on containers**; **absent characters in a thought bubble**; the
📦 **Things page** (preview, recolour, redesign). Added after review with the owner (1 December): the New 3D Series
form asks before opening and calls the AI only on Get ideas / Suggest / Build series; each idea carries its whole
recipe, applied by Use This Blueprint; "Build series from this" reads the recipe from the pasted idea; Story
continuity works (follow on, or standalone); **pitches as full story plans**, **kept in sets** in
`data/series/<id>/pitches.json` (✨ Get 3 more ideas adds a set; switch, edit, delete; the set an episode was made from
turns green and every set stays); **✏️ Show settings** edits the title, genre words, language, aspect, continuity,
format and recipe after the show is made. Decided differently: the 5 tabs stay (owner), New Show stays one form with
the recipe in it, editing uses its own dialog (so no characters are made again). Details in plans 15 and 16.

Added 3 December (owner's request, before scripting new episodes): **New Show places** (the Initial Places box, filled by Use This Blueprint and Build series from this, saved and designed on Create, used by the scripts) and **📋 Copy AI prompt** in New Show (Hindi and English, a free AI writes the plan); and the **📚 Story plan** (AI Pitches tab): your own stories, Story 1, 2, 3…, beside the AI's pitch sets. Episode 1 comes from the New Show plan as a 📖 full story, later ones as 💭 short ideas; ✍️ Write the full story grows one with a free AI (📋 Copy AI prompt carries the whole show; its pasted answer is read with **no AI call**, several stories at once through a review step) or with PeakCut's AI (one call); 📥 Use this puts a story in the one idea box and ✍️ Write this script writes it. Each story shows what became of it beside its mark (📝 Script written → ⏳ Episode N in production → ✅ Episode N, like the sets); 🎧 Listen reads it out in the show's voice (free, no AI call; starts after the first sentence, with a timeline). Code: `studio/episode_plan.py`, `studio/prompt_templates/episode_story.{en,hi}.txt`; how to use it: project_report/10_HOW_TO_START_GUIDE.md Step 3b. Added 4 December: the idea box locks while its story has a script; made and in-production stories keep their row with greyed-out buttons; 📄 Open script; one AI ideas button at a time (✨ Get 3 more ideas (Set N)); **one next-episode number everywhere** (episodes being made and queued count) and **stories wait in their order** (an episode made from an AI pitch never skips a story; ➡️ Keep for later removed); adding scenes after a script removed and ✨ AI Write Scene fixed; a **Getting ready** list before the first scene; the narrator never becomes a character. Left: the final render test of an episode written from a story; a "see / edit the prompt" view (later).

The plan as it was agreed:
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

### Step 6 — Realistic episodes: look, acting, sound, YouTube-safe (plan 20) · about 19–21 days · **built, 1 December; most of the rest built 2 December** (smoothness, motion blur, faces, mouth shapes, checks, near-copies, continuity, captions off faces, voices, Hinglish captions, Britain's look; still open: the Poly Haven / VCSL / fonts / OpenMoji / 100STYLE / animal downloads, the Music page, photo skies — plan 20 section 6)
Everything the owner asked for on 1 December after watching the first episodes, with the earlier look-and-sound items,
in one plan: **[20_REALISTIC_EPISODES.md](20_REALISTIC_EPISODES.md)** (what was measured, what is built, the free
downloads and their licences, the order).
- **Film-like camera:** a camera for every scene and moment from its mood (real positions and moves, varied, never
  static), shots of 5–8 s with slow moves instead of cuts, the camera kept on one side, steady sizes.
- **Natural acting:** eased and blended movements, several versions of each gesture, a style per character, fewer
  gestures, talking with real gestures and mouth shapes from the sounds, better walking, weight and contact.
- **Entrances that change** from scene to scene; **things the script names clearly seen.**
- **The sky follows the words** (sunrise rises, sunset sets) with fitting, varied reactions.
- **Built 4 December, after watching Episode 1** ([21_DEPTH_VARIETY_AND_GPU.md](21_DEPTH_VARIETY_AND_GPU.md) part 0): nobody walks
  through anybody or any thing, road walks side by side at a walking pace with the legs stepping as far as the body moves,
  close shots keep the whole head, scenery in the way is left out of the shot, road walks mostly from the side and ahead,
  things held at the side. Also built 4 December (parts 1 and 2): **depth staging** (six layouts, the speaker in front,
  stepping forward for a line) and **character variety** (builds, faces, hair, kurta, saree, uniform and more, living
  objects like a talking kite, no two alike in a show). Waiting for the owner's decision: the GPU while rendering.
- **Words spoken, actions acted:** directions inside the spoken words become acting; the real quote stays spoken.
- **Animals** that sound (real recordings) and move like animals.
- **Music of every kind:** music packs, the owner's own files (`data/music/<mood>/`), a Music page, a theme tune per
  show, no repeats, richer made-here music.
- **Look and sound:** real skies and surfaces, a film finish, real sound effects, character voice effects, Hindi
  fonts and emojis, UK-style dressing *(19 Phases 3–4, 18 Phase 4, 11 P2, 07, 12)*.
- **Safe for YouTube:** every episode clearly its own, a YouTube check per episode, the right upload settings.
- **Scene preparation:** every scene change is real, continuous movement, never a fade (the journey to the next
  place, the camera going with the characters, the sky moving for time passing, something leading the way); today
  every change is a hard cut. Scenes that end and begin properly, sound carried across, continuity, pace and pauses, places that look familiar
  but never identical, depth, a lighting plan per scene.
- **Narration brought to life:** under every narrator line, what is said is shown and moving: narrated actions
  acted by the characters, narrated things alive, places shown, feelings shown, summaries as short montages, the
  camera never still.
- **Narration and voices:** the narrator shows rather than tells (never a still picture under narration), acted
  delivery, voices that sit in the place (room, echo, outdoors), sounds for every action, captions off the faces.
- **Faces, movement in space, the whole episode:** richer expressions; people facing each other, not walking through
  things; an opening and ending per show (title card, theme, "last time", teaser).
- **Checks** per scene in "What's on screen" (cuts, repeats, named things, spoken directions, wrong language, frozen
  or black stretches, loudness, captions over faces), and before/after test renders.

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
- **Series Studio look-only UI polish & local UI assets:** cleaner header, visual scene render grid, sleeker vault/episode cards (keeping all existing functionality and tests intact), plus local Lucide icons and Plus Jakarta Sans / Inter font in `web/vendor/` via `fetch_assets.py` *(18 Phase 3.4)*.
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
| 19 Phase 2 | Fully rigged `.glb` characters with their own skeletons (Quaternius / Mixamo, `AnimationMixer`) | **Decided 30 November: later, when the owner asks.** Big change; Step 2's elbows and knees and the Motion Vault cover most of it. The rigged Quaternius mannequins are already downloaded (motions pack), so a first trial needs no download; the plan is in 19 Phase 2 |
| 19 Ext 3 (Local CC0 Packs) | Extra Kenney `.glb` kits, Quaternius/KayKit props, `CC0` ambient soundscapes, and offline Piper TTS voices | **Built 1 December** (`fetch_assets 3d`, `ambient`, `piper`): 6 Kenney kits (mini-market is now "mini-shop"), 6 KayKit packs packed to .glb and scaled; 349 BigSoundBank background recordings in 18 kinds (`fetch_assets ambient`; Wikimedia refuses scripts, so it was replaced; your own recordings in `data/music/ambient/<kind>/` win); two Spanish Piper voices (the only commercially clear ones), Kokoro for offline Hindi and English, both used when the online voices are unreachable. Quaternius: no download a script can reach (Google Drive, itch.io). Detailed file-by-file instructions in [19_LOCAL_CINEMA_AND_ANIMATION_UPGRADE.md](19_LOCAL_CINEMA_AND_ANIMATION_UPGRADE.md#local-enhancement-scope-full-animated-series--next-extensions) |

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
| 02 Long video & performance | chunked speech recognition, GPU encoder (Step 4) | two-stage AI reading: independent |
| 03 Speaker tracking | shot-based framing | voice + mouth speaker choice, smooth panning, on/off switch: independent |
| 04 Multi-platform publishing | YouTube, Instagram, TikTok | full episodes + playlist: **Step 7**; X, LinkedIn, Discord: independent |
| 05 Text to video | ✓ | — |
| 06 Episodic series | ✓ (JSON) | 3–5 shorts: **Step 7**; database, long-video-to-series, look lock: independent |
| 07 Hindi | ✓ | Modak font + caption script choice: **Step 6**; Hindi speech recognition: independent |
| 08 Universal video engine | formats, Phase A, GPU encoder (Step 4), format switcher (Step 5) | Script Editor v2, Settings tab: **Step 8**; shorts: **Step 7**; AI providers, one-off videos: independent |
| 09 Real 3D engine | P0, P1 | live preview, Blender: **Step 8**; image-to-3D, starter characters: independent |
| 10 Production progress | ✓ (cancel, time-left memory and queue: Step 4) | — |
| 11 Sound & story visuals | P1, P3, P4 | sound packs: **Step 6**; cue chips, info cards: **Step 8** |
| 12 Sets | ✓ (57 kits, all in the picker: Step 5) | UK dressing: **Step 6** |
| 13 Multiple AI keys | — | independent, waiting for "go" |
| 14 Show what is said | Stages 1–7, 5b (Stage 7's test episode made and checked); vehicle rides and 13 everyday actions (30 November); Stage 4 leftovers (Step 5) | — |
| 15 Ideas of every kind | ✓ (Step 5); New Show places, 📋 Copy AI prompt and the 📚 Story plan (3 December) | final render test of a story-made episode: next; "see / edit the prompt" view: later; live news search (not wanted for now) |
| 16 Show recipes | ✓ (Step 5; the 5 tabs kept) | — |
| 17 Motion Vault | ✓ (as 14 Stage 5b); 135 recorded movements, drivers steer (30 November) | — |
| 18 Performance, UX & publishing | Phases 1, 2, 5 (Step 4), 3.1 (Step 5) | 4: **Step 6**; 6: **Step 7**; 3.2, 3.3: **Step 8** |
| 19 Local cinema | hand-held things, motion clips (via 14); wind, light, eyes, tails, crowds, bounce, moving water, traffic, headlights, a traffic signal (Step 1); elbows/knees, squash and stretch, roads, journey cameras (Step 2) | skies, textures, sounds, voice effects: **Step 6**; preview, Blender: **Step 8**; rigged characters: later, when asked (independent) |

