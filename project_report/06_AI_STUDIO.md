# Clipper — AI Studio: 3D Animated Series

The AI Studio turns a story idea into a whole 3D animated episode (Hindi or English), made entirely on this laptop
for free: script, characters, places, acting, camera, voices, music, sound effects and captions. This chapter explains
how it works, what it can show today, and where each part lives in the code.

---

## 1. What You Get

| Input | Output |
| :--- | :--- |
| A series (idea, format, 3D look) and an episode idea | A finished episode video (16:9), scene by scene, with captions |
| Characters designed once | The same characters, looks and voices in every episode |
| Places and things named in the story | Built from 1,900 free 3D models, kept and reused across episodes |

Runs on modest hardware (developed on a laptop with a 2 GB MX110 graphics card and 16 GB memory). The AI (Gemini,
OpenAI, etc.) only writes text: the script, the acting and designs. Everything visual and every sound is made locally.

### How Generation Works in Plain Language (Start to Finish)
1. **You define the world once**: Create a show with a **Show Recipe** (genre, visual look, story tone, language) and a **Character Vault** (looks + assigned voices). Any new location or prop is saved to the show's **Locations** and **Things** vaults so Episode 5 looks consistent with Episode 1.
2. **You pick what happens next**: Choose an idea from **AI Pitches** (`pitches.json`, organized in sets) or write a **Custom Seed Idea**, pick the **Cast**, **Places**, **Scene Count (3–25)**, and **Pacing (10s–120s)**.
3. **The AI writes the script & acting**: `storyteller.py` writes the scenes into `drafts.json`, and `acting_jobs.py` fills in per-scene acting chips (where characters stand, what they hold, how they move, where the camera looks).
4. **You review & approve**: Edit any line, scene, or acting chip. Once every scene has acting (`Ready to make`), click **Approve & Start Full Production** (or **🌙 Start in Queue**).
5. **The local render pipeline builds the `.mp4`**:
   - **Voices & Lip-Sync**: `tts.py` / `piper.py` / `kokoro.py` synthesize speech (skipping `[stage cues]` via `directions.py`), and `lipsync.py` generates mouth visemes.
   - **3D Staging & Frame Render**: `director.py` builds the 3D scene plan, and `worker.py` drives headless Chrome/Edge (`web/studio3d/*.js`) to render frames directly into FFmpeg in 150-frame chunks (so a stopped job can resume without losing work).
   - **Sound, Captions & Final Cut**: `music.py`, `soundtrack.py`, and `sfx.py` layer music, ambience, and sound effects; `production.py` burns face-avoiding captions and joins all scenes into `ep_NNN/final.mp4` inside `data/series/<show>/episodes/`.

---

## 2. From Idea to Episode

```mermaid
flowchart TD
    A["1. Show Setup and Recipe\n(formats.py · concepts.py · Character Vault)"] --> B["2. AI Pitch Sets or Custom Seed\n(pitch_store.py -> pitches.json)"]
    B --> C["3. Multi-Draft Script Writer\n(storyteller.py -> drafts.py)"]
    C --> D["4. Background Acting Queue and Stage Directions\n(acting_jobs.py · directions.py · anim3d/acting.py)"]
    D --> E{"5. Dynamic Health Gate\n(All scenes have acting?)"}
    E -- "Missing or cleared" --> F["Edit lines, delete scene, or click + Add acting"]
    F --> D
    E -- "Ready to make" --> G["6. Approve -> Parallel Production Queue\n(series.py · episode_queue.py)"]
    G --> H["7. Voices, Word Timings and Lip-Sync\n(tts.py · piper.py · lipsync.py)"]
    H --> I["8. Director and 3D Frame Render\n(director.py · blocking.py · worker.py -> studio3d)"]
    I --> J["9. Audio Mix, Captions and Continuity\n(music.py · sfx.py · smoothness.py · originality.py)"]
    J --> K["Finished Episode"]
```

1. **Recipe, ideas and cast** (`studio/recipes.py`, `studio/concepts.py`, `studio/formats.py`): the show's recipe
   (section 2b), then series ideas, a cast and blueprints that fit it, the market and the language. Each batch of
   ideas comes from different worlds, and each idea lists the places it moves through. Up to 6 characters in a scene.
2. **Script** (`studio/storyteller.py`): written scene by scene by the AI; scenes that come out too short are
   lengthened one by one, in parallel. If the AI fails, the error is shown: no silent template script.
3. **Acting** (`storyteller.write_acting`, `studio/anim3d/acting.py`): a second AI step per scene writes, for each
   line, what the characters *do* (who, which action, to what, at which word), what the camera shows, who reacts,
   and the scene's *setup* (the things in the place and where the characters start). Shown in the app as acting
   chips under each line.
4. **Things** (`studio/anim3d/props.py`): every thing named is found or made before the scenes are rendered (see 4.2).
5. **Voices** (`studio/tts.py`, `studio/kokoro.py`): each character's chosen voice, with exact word timings, so
   actions and camera cuts land on the right word.
6. **Director** (`studio/anim3d/director.py`): turns one scene into the 3D scene spec the engine plays (section 3).
7. **Render** (`studio/anim3d/worker.py`): the spec plays in a headless Chrome/Edge (WebGL, three.js) and every frame is
   piped into ffmpeg. Nothing leaves the computer.
8. **Sound** (`studio/music.py`, `studio/soundtrack.py`, `studio/sfx.py`): music made locally (several versions per
   mood), ambience, and sound effects chosen from the words and actions; then mixed.
9. **Finish** (`studio/production.py`): captions, colour grade, joining scenes. A stopped production **resumes** from
   where it stopped; progress and time left are shown (`studio/progress.py`).

### Show Recipes and ideas of every kind (roadmap Step 5)

A show is described by **6 choices** (`studio/recipes.py`); the 25 formats are presets that fill them in.

| Choice | Options | Drives |
| :--- | :--- | :--- |
| Genre | 21: Adventure, Comedy, Mystery & Detective, Spooky, Horror (grown-ups), Fantasy, Mythology, Fable, Sci-Fi & Future, Robots & AI, Space, Sports, School Life, Festival, Travel, Bedtime, Facts & Explainer, Kids News, History, Drama, Motivation | story beats, pitch angles, music theme, genre writing rules (detective clues, sports tactics, drama subtext, sci-fi rules) |
| World (up to 4) | Village & Jungle, Today's City, Futuristic City, Space, Sea & Pirates, Sky & Fantasy, Ancient India, Castle Kingdom, School, Home & Family, Spooky Places, Sports Grounds, Wild Places, or Mixed | the pool of places (set kits) for ideas, pitches and scripts |
| Flavour | Funny, Heartwarming, Exciting, Spooky, Calm, Inspiring | humour and feeling in the script, music |
| Audience | Toddlers, Kids, Big Kids, Family, Teens, Grown-ups | words and sentence length, scene length, voice speed |
| Look | Real Film, Bright Toon, Warm Storybook, Dreamy, Spooky Dark, Noir B&W, Vintage, Sci-Fi Glow, Pop | the 3D finish (real or toon), colour grade, caption style |
| Telling | Dialogue, Narrated, Narrator + Dialogue | the voice mode |

- `formats.resolve(series)` lays the recipe over the format, so every step follows it. A series without a saved
  recipe is made exactly as before. Pairs that don't fit (a spooky show for toddlers) are greyed out and never kept.
- **Ideas** (`concepts.suggest`): no two ideas from one world, at most one jungle or village idea per batch; "More
  ideas" brings worlds not shown yet; the owner's other shows are not repeated; an AI batch that breaks the rule is
  asked once more. About 30 built-in ideas (no AI) cover every world, each with its places and a cast of four.
- **Pitches** (`storyteller.pitch_next_episodes`): the angles rotate per episode, each pitch lists its places, one
  takes the cast somewhere new, and the first picks up the last ending.
- **Pitches kept** (`studio/pitch_store.py`, `data/series/<id>/pitches.json`): every "New set of pitches" is one AI
  call kept as a numbered set of the show, with the recipe it was made with; sets can be switched, edited and deleted
  by hand, and stay for later episodes. The chosen pitch is kept with the finished episode (`episode["pitch"]`) and
  marked `made_ep` in its set (shown green). Each pitch is a story plan: `story` (5–8 sentences), `roles` (who does
  what), 3–5 `places` and an `outline` of 6–8 moments (place, who, what), which the script writer follows in order.
  Routes: `GET/POST /api/series/{id}/pitch-sets`, `PUT .../pitch-sets/{set}/{n}`, `DELETE .../pitch-sets/{set}`.
- **📚 Story plan** (`studio/episode_plan.py`, 3 December): the owner's own stories (`series.planned_episodes`: num, title, premise, full, used), Story 1, 2, 3…, beside the pitch sets. A free AI's answer is read by `read_pasted` with no AI call; only a few words or an empty box use one AI call (`usage.studio_call`). A script written from a story keeps it (`plan` in the draft's source, `_source.plan` in the episode's `script.json`), and `marks()` works out each story's `scripts` / `making_ep` / `made_ep` every time (never stored), like the sets. 🎧 Listen: `POST /api/series/{id}/plan-voice` → a link the player streams while the free voice is made (two pieces at a time, an empty piece asked again, kept in the show's temp folder). Routes: `POST .../planned-episodes` (one), `.../write`, `.../many`, `.../from-brief`, `GET .../prompt`. 4 December: story numbers are the stories' order; the page's `serNextStory` is the first story without `made_ep` / `making_ep` (older shows: an episode with that number and title), and `serNextEp` the real next episode (`GET /api/series/{id}` sends `next_ep` from `episode_queue.next_episode_number`, which counts episodes being made and queued; the pitch sets, `memory.get_continuity_context` and the draft all use it). A `📝 Script written` tag names `for_ep` (the episode it becomes) and `script_id` (📄 Open script).
- **Before the first scene** (`series._run_episode_pipeline` `prep()`, `production.build_episode(prep=)`, `props/motions/places.prepare(say=)`): each step of getting ready is a row of the production panel's **Getting ready** list (`status.prep`), with what it is doing now and how long it took. `production.is_narrator()` keeps every spelling of the narrator out of the cast.
- **One scene written again** (`storyteller.generate_single_scene`): the full set words; `anim3d.sets.tidy_set` puts them in the pickers' values (and a courtyard/आँगन is outdoors; `scene_set` has the same guard); a newcomer's "Name:" lines are theirs (`lines_from_dialogue(known=)`). Scenes are not added after a script is written (the `add` draft path was removed 4 December).
- **No gaps in the Story plan, and takes that differ** (4 December): `episode_plan.renumber()` runs after each plan change on the server (not on the first half of a 📥 Use this swap, `keep_numbers`): the stories not made are numbered 1, 2, 3 around the made ones, the scripts that remember a story by number move with it, and a moved story loses its old `used` mark. `drafts.earlier_takes()` gives the takes already written from the same pitch option or plan story (and the script a ✨ Re-write Script rewrites); `storyteller.takes_rule()` puts them in the script prompt with the rule to tell the idea a clearly different way. A plan story counts its own takes (`plan:<title>`), and each new take remembers `differs_from`.
- **Getting ready on a resume** (4 December): `production.prep_memo()` / `prep_memo_save()` keep `prep.json` in the episode folder: the finished "Getting ready" rows (shown as `cached`, ♻️ Reused, until a step runs again and takes its row back) and `no_thing` / `no_move` / `no_place`, the names the AI gave no look for; `props/motions/places.prepare(tried=)` skips them and adds new failures.
- **Show settings**: title, genre words, language, aspect, continuity (`series["continuity"]`: arc or standalone),
  format and recipe, all editable after the show is made.
- **The story so far**: each script also returns `story_threads` (open threads, rivalries, standings); the next
  pitches and scripts are given them.
- **Kids News** and current affairs: no politics, wars, crime, tragedies, religion-sensitive topics, brands or real
  people by name.
- **Formats**: three new ones (AI & Tech Stories, Kids News Recap, Future City Cartoon); names that promised a 2D,
  pixel, clay or photo look were renamed (everything is made in 3D); every format has example topics.

### Faster making and control (roadmap Step 4)
- **One video encoder** (`studio/media.py`): found once (Intel Quick Sync, NVIDIA, AMD, else the processor) and used
  by every encode; a hardware encode that fails is done again on the processor. `PEAKCUT_FFMPEG_ENCODER` chooses.
- **Voices ahead** (`production.voices_ahead`): while a scene is drawn, the next scene's voices are made.
- **Frame pipe** (`anim3d/worker.py`): each frame goes to ffmpeg while the next is drawn. `PEAKCUT_3D_BROWSERS`
  (default 1) draws one scene with several browsers on a stronger computer; on this laptop one is fastest.
- **⏹ Stop**: the scene ends within seconds, keeping its drawn 150-frame pieces, the finished scenes and voices;
  "Stopped by you", with Resume.
- **Time left** (`studio/progress.py`, `render_speed.json`): speeds kept per format, look and drawing height.
- **🌙 Overnight queue** (`studio/episode_queue.py`, `production_queue.json`): approved episodes made one after the
  other; failures noted, Stop pauses it, a disk-space check before each, survives a restart.

### Prompting, Pitch Sets, Script Editing & Production Queue Mechanism

#### How prompts and ideas are generated and listed
1. **Show Hub & New Show**: The main hub (`Your Animated Shows`) displays 4 summary cards, search/filter pills, and a floating **New Show** dialog. Each show stores its **Show Recipe** (visual look, story tone, audience age, voice language/Hinglish toggle), **Format** (25 presets), **Character Vault** (looks + assigned voices), **Locations**, and **Things**.
2. **What to select before writing a script**:
   - **Pitch Set vs. Custom Seed**: Pick an AI-generated pitch card or type a custom **Seed Idea**.
   - **Cast & Places**: Toggle which Vault characters and locations appear in the episode.
   - **Scene Count & Pacing**: Choose **3–25 scenes** and **10s–120s per scene** (controls total runtime and word-count budget in `storyteller.py`).
3. **Pitch Sets (`studio/pitch_store.py` -> `pitches.json`)**:
   - Generating new pitches creates numbered sets (`Set 1`, `Set 2`, ...) without deleting earlier ideas. The **AI Pitches** tab header sums ideas across all sets (e.g., `6 ideas for Ep 3`).
   - Each pitch card automatically tracks episode status by scanning `ep_*/script.json` (`_source` pitch ID + title fallback): **✅ Made as Episode X**, **⏳ In production as Episode X**, or **📝 Script written**.

#### How to edit a script on a series & the Dynamic Health Gate
```mermaid
flowchart LR
    P["Select Pitch or Custom Seed\n+ Cast + Scenes (3-25) + Pacing"] --> W["Write Script\nSaved to drafts.json"]
    W --> Q["acting_jobs.py\n2 scenes in parallel, up to 3 retries"]
    Q --> R["Poll /draft/state\nLive acting chips appear"]
    R --> E["User Edits:\n- Switch drafts\n- Edit lines or visual prompt\n- Delete acting chip or scene\n- Click + Add acting / Retry"]
    E --> H{"drafts.health()\nEvery scene has acting?"}
    H -- "No (warning badge)" --> E
    H -- "Yes (Ready to make)" --> A["Approve and Start Full Production"]
```

- **Multi-Draft History (`studio/drafts.py` -> `drafts.json`)**: Every generated script is saved as a selectable draft card at the top of **Script Review & Approval** (`Ready to make` vs. `Not ready`) so earlier drafts are never overwritten.
- **Inline Stage Directions (`studio/directions.py`)**: Bracketed cues in dialogue are stripped before TTS speech synthesis so characters do not read stage notes aloud, while `acting.py` converts them into physical actions.
- **Editing Dialogue, Scenes & Acting Chips**:
  - Edit any scene's title, dialogue lines, speaker assignment, or visual prompt directly in the editor; changes save via `PUT /draft` (`serDraftSaveNow`) and return refreshed draft health.
  - Delete individual acting chips (`ser-act-del`, recorded as `"cleared"` so server polling does not silently restore stale chips) or delete whole scenes (`ser-del-scene`).
  - Click **`+ Add acting`** (or **`↻ Retry`** on failed scenes) to re-queue missing scenes in `acting_jobs.py` (runs 2 scenes concurrently, up to 3 attempts, synced to the UI via `/draft/state`).
  - **Dynamic Health Gate (`health()`)**: If any scene lacks acting, it is flagged (`⚠️ Not written`) and **Approve & Start Full Production** stays disabled until acting is generated or the incomplete scene is removed.

#### Unified Parallel Production Queue
- **Concurrent & Resumable Episodes**: Approving an episode creates `ep_N/` (`_source` links back to the chosen pitch) and can run immediately alongside other episodes or wait in the queue.
- **🌙 Production Queue -> 🎬 Being made now** (`/api/studio/productions`): Lists both actively running (`●`, `Open`, `⏹ Stop`) and stopped/interrupted (`⏸`, `▶ Resume production`, `📝 Open the saved script`) episodes across all shows, with bulk **`⏹ Stop all`** and **`▶ Resume all`** controls (`studio/episode_queue.py`).

---

## 3. The Director: How a Scene Is Staged

The AI only says **what** happens. The Director decides **how it looks**.

```mermaid
flowchart LR
    S["Scene: lines, emotions,<br/>word timings, acting"] --> P["acting.plan<br/>moves, gestures, looks,<br/>faces, camera, things"]
    P --> T["Things placed<br/>(setup, setting, carried over)"]
    T --> W["Walks planned<br/>(blocking.py)"]
    W --> X["Poses, rides, what<br/>happens to things"]
    X --> C["Camera shots<br/>(asked, named, reactions)"]
    C --> L["Light over time<br/>(night, evening, morning)"]
    L --> O["3D scene spec (JSON)"]
```

| Step | What it decides | Where |
| :--- | :--- | :--- |
| Cast | Who is in the scene: speakers, characters named, anyone the acting names | `director._cast_for` |
| Start places | Where each character stands at the start (the script's setup wins) | `acting.place_start` |
| Things in the place | From the setup, the setting's words ("in front of the old wooden door"), and what the scene before left there | `director._place_things` |
| Walks | Who walks in (and from where: a path, a door), walks to a thing or a person, walks out | `blocking.py` |
| Actions with things | Poses (reach up, give, eat, push, sit, row...), the thing's moves (to a hand, put down, thrown, eaten), rides in boats | `director._with_things_after` |
| Faces & gestures | The script's own first, then ones that fit the feeling of the line | `director.build_spec` |
| Camera | Shots the script asked for, cuts to what is named, reaction shots, no talking shot over 6.5 s | `director._camera_rules` |
| Time changes | "Night fell", "evening came", "morning", "a few days later", "suddenly", from the narration | `director._time_events` |
| Place | The set kit, time of day, weather, era, culture | `anim3d/sets.py` |

---

## 4. What Is Kept and Reused (the Vaults)

Each series remembers what was made, so it is never made twice and stays the same across episodes.

| Vault | What it keeps | Where |
| :--- | :--- | :--- |
| **Characters** | Name, kind (species), look, 3D design, voice | `studio/memory.py`, `anim3d/characters.py` |
| **Places** | Each named place: its set kit, layout and a picture; places you edit always win | `studio/memory.py`, `anim3d/sets.py` |
| **Things (Prop Vault)** | Every thing the stories show: colour, size, Hindi words, and its design | `anim3d/props.py` |
| **Movements (Motion Vault)** | Every action learned: 135 recorded movements (Quaternius 53, CMU 82), then designed by the AI; shared by all series | `anim3d/motions.py`, `web/studio3d/motion.js` |

### 4.1 Places
57 set kits (`web/studio3d/sets.js`, `anim3d/sets.py`): outdoors (jungle, forest, river, lake, ghat, beach,
waterfall, garden, playground, field, farm, mountain, desert, snow, village), towns and cities (market, bazaar, mela,
mall, downtown, city street, highway, bus stop, station, airport, rooftop, stadium, future city, castle town),
buildings and rooms (temple, ruins, castle, palace, haveli, haunted house, school, library, hospital, office, lab,
cafe, kitchen, bedroom, stage), on the move (bus, train, ship deck), and other worlds (pirate cove, sky world,
underwater, cave, graveyard, space, space station, planet). They are dressed with real models from the library
(`anim3d/models.py`): trees, rocks, houses, stalls, cars, boats.

**New kinds of places** (Stage 5b, Part 5): when a story goes somewhere none of the 57 kits fits (a volcano lab,
an ice palace, a candy land), the script writer marks it `"new"` and, before the episode is made, the AI designs it
once (`studio/anim3d/places.py`): the closest kit as its base (its ground, sky and light) and 4 to 10 kinds of things
that dress it, each a library model when its name is plain ("barrel", "desk"), otherwise drawn from simple shapes
("lava rock": a dark boulder with a glowing top; "volcano": a cone far away with a glowing crater). They are laid out
around the stage, inside the walls for a room, the same way every time, and kept in the Location Vault.

### 4.2 Things
A thing named in a script is found in this order:
1. the built-in things (65 kinds: banana, mango, lantern, key, door, gate, boat, kite, basket, ball, book...);
2. the series' Prop Vault (made before);
3. the 3D model library (matched by its name);
4. designed by the AI from simple shapes (a "recipe"), then kept in the Prop Vault.

Things can hang on a tree, sit on the ground, be in a hand, float on water, drop, pop, fly, drive in, or stand far
away; they can sway, fall, fly off, glow, break, open. Colour, number and size words are understood ("three pink
bananas"), in Hindi and English.

**In or on another thing** (Step 5): "सेब टोकरी में", "the key is on the table", "a ball in my bag": the thing sits
in the basket, box, pot or bag, or rests on the table, plate, bench, chair, stool, sofa, charpai or log; the
container comes with it if the scene has none (`story.container_in`, `director._into_containers`).

**Someone named who is not in the scene** ("I wish Raju was here"): a small figure of them in a thought bubble over
the speaker; the others look up at it (`director._absent_named`).

**The Things page** (📦 Things on the show page): the show's own things with a 3D preview each; change any of a
thing's colours, redesign it with a wish ("make it bigger, with a red lid"), add or delete one
(`/api/series/{id}/things`). A thing with a two-word name ("magic lamp") is now found by its whole name.

---

## 5. What the Characters Can Act Out Today

| Group | Actions |
| :--- | :--- |
| Moving | walk in, walk out, walk to someone or something, come closer, step back, pace, run, enter through a door, exit through a door |
| With things | pick (from a tree or the ground), hold, put down, give, eat, peel, throw, open (doors, gates, chests), push, sit on, climb |
| Boats | get into a boat (each rider gets a seat), row it (the boat sails off with them) |
| Body | sit, sleep, clap, fall and get up, hide (crouch), jump, bounce, dance, hug, touch, point, wave, nod, shrug, think, look at, look around |
| Faces | happy, excited, calm, sad, angry, scared, surprised, with lip-sync and blinking |

**Any other action is learned** (Stage 5b): when the script's acting asks for an action that is not
hand-made ("pour", "salute", "stretch", "cry", "bow"), it is designed once by the AI as key poses over time for the
characters' joints, made safe (clamped to what a body can do), and kept in the Motion Vault
(`studio/anim3d/motions.py`, `<data>/assets/motions/vault.json`) for every series. It is learned before the episode's
scenes are made; the next time it costs nothing. "pours", "pour" and its Hindi words ("डालती") find the same
movement. Until it is learned, it is listed in the acting chips, never faked.

**Recorded movements come first** (Part 2 built): 43 real motion-capture movements from the Quaternius libraries
(drink, talk on the phone, fold arms, chop, water plants, plant, harvest, swim, sneak, punch, sword, cast a spell,
faint, get up, shake head, explain...) are turned into the same key poses (`studio/anim3d/motion_library.py`): for
each frame, where the real hands, feet, spine and head point is measured and becomes our characters' joint angles.
They are found by English and Hindi words ("पीती", "तैरना") and used before asking the AI.

**82 more from the CMU collection** (Part 2b built), chosen from its 2,548 recordings of real people: acting like
animals (bear, chicken, elephant, monkey, mouse, dog, snake, dinosaur, bird, cat, cow, tiger, penguin, horse, gorilla),
feelings (cry, laugh, sad, scared, upset, overjoyed, shiver, stretch and yawn, mope, argue), music (drums, violin,
piano), everyday life (brush teeth, comb hair, sweep, dig, sew, stir, knead, slice, cut vegetables, wash hands, wash a
window, paint, write on the board, teach, fish, sip tea, hold a baby, put on clothes, a jacket or a hat, lift
something heavy, lift weights, flex), and play (shake hands, high five, peek-a-boo, bow, hopscotch, chicken dance,
macarena, airplane, cartwheel, jumping jacks, kick, kick a ball, dribble, frisbee, crawl, limp, backflip, shoot an
arrow, swat a fly, salsa, charleston, the "I'm a little teapot" rhyme). For each, the liveliest 6 seconds are kept,
the actor's starting "T" pose is cut off, and looking down is limited so the face stays in view. **135 movements in
all** (10 added 30 November: carry_load, sprint, throw_far, climb_up, squat, pick_from_table, push_hard,
sword_ready, disco, zombie_idle), with the real elbow and knee bends (roadmap Step 2). A driver steers with the
recorded steering movement (arms only) while a vehicle drives.

**The 🎬 Movements page** (a button at the top of the AI Series Studio, one page for the whole studio): the movements
the AI designed (newest first, with when and how often they were used; rename, redo, delete), the 135 recorded ones
(turn off/on), the 52 hand-made actions (what each does, its other words), a box to generate a new one, and a
▶ Preview per movement, made only when pressed and then kept. A hand-made action's preview is a one-line scene played
through the Director (`anim3d.handmade_preview`), with a partner or the thing it needs, made again when the 3D engine
or the Director changes.

---

## 5b. Living Scenes (roadmap Step 1)

Scenes do not look frozen: grass ripples in the wind in every grassy outdoor place; in the low morning and evening sun,
rays slant through the trees; lanterns at the edges light up at night, and as night falls in the story; people stroll
across behind the actors in towns and markets, hens peck in villages, birds cross the sky, fish swim in the underwater
world. The characters have eyelids (a happy squint, a sad or angry droop, wide open when scared, shut when sleeping)
and blink; their eyes follow whoever is talking; tails wag, ears twitch, capes and ponytails swing, more when walking.
A dropped ball or coconut bounces, then rolls a little. Rivers flow, lakes shimmer and waterfalls pour. Towns have
traffic on a street behind the actors (cars, taxis, vans, a police car now and then; trucks on the highway; a tractor
and a cart in the village; flying cars in the future city), with headlights and red tail-lights at night and a
traffic signal changing colour. All of it is worked out from the time alone, so a scene made in pieces and resumed
matches exactly (`web/studio3d/life.js`).

**Riding vehicles:** characters get into a car, an auto-rickshaw, a bus, a tractor, a bullock cart, a scooter or a
bicycle ("board"), and drive off ("drive"). The vehicle (`story.js`: drawn with clear glass or open sides, so the
riders show) stands behind them, as big as its biggest rider needs; each takes a seat (the first one drives); once all
are in it drives off, down the road where the place has one, else to its own side, and the camera goes wide.

**Render checks (30 November):** every place, thing and kind of character was measured inside the 3D scene
(characters overlapping solid things, feet on the ground, things on the ground and upright). Rocks, bushes and big
mushrooms keep out of where the characters act; characters sit ON benches, chairs, sofas, stools, logs and charpais;
sitting, sleeping and hiding on the ground rest the body on it for every shape; rolling things stay on the ground.

**Everyday actions (hand-made):** close a door or gate, kick a ball (it flies off), catch what is thrown to you, read
(a book in both hands), cook (stirring a pot), bat (a cricket swing), a high five and shaking hands (both step towards
each other and face; the hands meet), fly, namaste, salute, pray (eyes shut) and sing. Where none is named, the thing
is chosen for them (a book, a pot, a bat, a ball). Every action a script asks for is acted: hand-made first, then a
recorded movement, then one the AI designs once and keeps.

---

## 5c. Bodies and Journeys (roadmap Step 2)

Every character's arms and legs are in two parts with an elbow or a knee between: walking bends the knees, sitting
puts the shins down, eating brings the hand to the mouth, thinking puts it to the chin, a held thing sits in the hand
at the end of the forearm. The 125 recorded movements keep the real elbow and knee bends of the people recorded (a
phone call's forearm bent up to the ear, sneaking on bent knees), and the AI may bend them in the movements it designs.
Jumps and hops stretch tall going up and squash landing.

**Journeys:** when a line sets the cast off somewhere ("दोनों दोस्त पहाड़ की ओर चल पड़े", "they set off towards the
temple") or the acting says "travel", in an open place (forest, jungle, field, farm, mountain, desert, snow, village),
a road leads from the stage to the place far away at its end (a mountain, a temple, a castle, a village, a city, a
river, a forest), the cast walks it together, and the camera travels with them: beside them, ahead of them, and behind
them looking down the road at where they are going.

---

## 5d. What's on Screen (roadmap Step 3)

Every made episode keeps a check of each scene, worked out from the 3D scene it was really made from: what is shown
(the place, who is there, the things with how they appear, the acting, the movements, night falling, a journey,
effects) and what is not, each with why (acting that could not be done, a thing with no design yet, a character named
in a line but not in the scene). Press **🔎 What's on screen** on a finished episode to see it, scene by scene
(`studio/anim3d/onscreen.py`, kept in the episode as `onscreen.json`).

It also checks **everything the lines mention**: the acting step lists each thing, action, place, character, weather
and time a scene's lines talk about, and the report says how many are really shown ("12 of 14"). Before the episode is
made, what is missing is filled in where it can be: a mentioned thing with no design is designed and kept, a
mentioned action is learned, and an action nobody was given is acted by the character who does it.

---

## 6. The 3D Engine (`web/studio3d/`)

| File | What it does |
| :--- | :--- |
| `runtime.js` | Builds the world and characters, plays walks, poses, faces, lip-sync, rides, the camera and light over time |
| `parts.js` | Character parts: hair, clothes, ears, tails, accessories |
| `sets.js` | The set kits (places), sky, time of day, weather |
| `story.js` | The story things: building them, hanging, holding, their moves and events |
| `motion.js` | Learned movements from the Motion Vault: key poses played smoothly, looped when they repeat |
| `life.js` | Living scenes: grass in the wind, sun rays, lanterns, passers-by, birds, hens, fish, moving water, town traffic with headlights, a traffic signal; eyelids, eyes that follow, swaying tails, ears and capes |
| `models.js` | Loading the library models (glTF), fitting and painting them |
| `post.js` | Look: soft light, contact shadows, depth of field, toon or cinematic style |
| `vendor/` | three.js r160 and its glTF loader (included in the code) |

The engine is a plain web page driven by `anim3d/worker.py` through Chrome/Edge's DevTools protocol, frame by frame,
so a slow computer only renders slower; it never drops frames.

### Key Backend Studio Modules (`studio/`)

| Module | What it does |
| :--- | :--- |
| `pitch_store.py` | Stores numbered Pitch Sets (`pitches.json`) and tracks `Made` / `In production` / `Script written` status across `ep_*/script.json` |
| `drafts.py` | Multi-draft script storage (`drafts.json`), scene edits, `"cleared"` acting handling, and `health()` approval gating |
| `acting_jobs.py` | Background acting queue (2 scenes concurrently, up to 3 retries) synced to the UI via `/draft/state` |
| `directions.py` | Separates inline bracketed stage directions from spoken TTS lines so acting runs without narrating cues |
| `lipsync.py` & `piper.py` | Rhubarb viseme lip-sync timings and offline Piper TTS fallback alongside Edge neural voices |
| `smoothness.py` & `originality.py` | Eased motion/camera continuity across scenes and originality checks before final render |
| `episode_queue.py` | Parallel & overnight production queue (`production_queue.json`), `interrupted_episodes()`, `stop_all()`, and `resume_all()` |

---

## 7. Tests

| Test | What it checks |
| :--- | :--- |
| `tests/test_story.py` | Things, places, acting, the Director's decisions, Stage 5 actions (pick, give, eat, doors, boats, night), with renders |
| `tests/test_anim3d.py` | The 3D engine: characters, sets, shots, renders |
| `tests/test_sets.py` | Place choice, set kits, location vault |
| `tests/test_sound.py` | Music, ambience, sound effects, mixing |
| `tests/test_characters.py` | Character designs from descriptions |
| `tests/test_production.py`, `tests/test_progress.py` | Making an episode, resuming, progress, time left, Stop |
| `tests/test_queue.py` | The overnight queue: numbers, one at a time, failures, Stop, disk space, restart |
| `tests/test_speed.py` | The video encoder choice and fallback, voices made ahead |
| `tests/test_recipes.py` | Show Recipes, ideas from many worlds with their recipe, pitches as story plans kept in sets, show settings, the story so far, containers, thought bubbles, the Things page |
| `tests/test_realism.py` | Step 6 realistic episodes: smooth motion, camera moves, lip-sync, sound, continuity, YouTube safety, and UI checks |

Run one with `.\.venv\Scripts\python tests\test_story.py` (each prints `ALL PASS`).

---

## 8. Plans and Status

| Plan | What | Status |
| :--- | :--- | :--- |
| [14 — Show what is said](../planning/14_SHOW_WHAT_IS_SAID.md) | Stage 1 fixes · 2 model library · 3 script writes the acting · 4 things kept and placed, camera rules · 5 actions with things, doors, boats, time changes | **Stages 1–5 built** |
| 14, Stage 5b — [17 Motion Vault](../planning/17_MOTION_VAULT.md) | Any action learned once and kept (AI-designed movements, 125 recorded movements, new kinds of places); automatic, no page | **Built** |
| 14, Stage 6 (roadmap Step 1) | Living scenes: wind, background people and animals, light, eyes, tails and ears | **Built** |
| 14, Stage 7 (roadmap Step 3) | "What's on screen" check per scene | **Built** (the full test episode made and checked) |
| Roadmap Step 4 ([18](../planning/18_LOCAL_PERFORMANCE_UX_AND_PIPELINE_OPTIMIZATION.md) Phases 1, 2, 5; [10](../planning/10_PRODUCTION_PROGRESS.md)) | One encoder, voices ahead, frame pipe, Stop, time left per kind, overnight queue | **Built** |
| [15 — Ideas of every kind](../planning/15_IDEAS_OF_EVERY_KIND.md) (roadmap Step 5) | Ideas from many worlds with places, pitches that travel, the story so far, three new formats | **Built** |
| [16 — Show Recipes](../planning/16_SHOW_RECIPES.md) (roadmap Step 5) | One clear way to make a show: a recipe of 6 choices, in New Show and a Recipe dialog | **Built** (the 5 tabs kept, by choice) |
| [20 — Realistic episodes](../planning/20_REALISTIC_EPISODES.md) (roadmap Step 6) | Camera, acting, openings, narration acted, sound (`39` SFX, `247` music, `349` ambient), Rhubarb lip-sync, motion blur, smoothness, originality, continuity, Hinglish, UK dressing, YouTube safety, Production Queue hub, `studio_plain` movement previews | **Built** (open items in its section 6) |
