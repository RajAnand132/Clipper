# Engineering Plan 14 — Show What Is Said, and Make Scenes Feel Real

> **Plan ID**: `PLAN-14`
> **Status**: **In Development (Stages 1–7 and 5b built; Stage 7's full test episode made and checked by the owner; vehicle rides and 13 everyday hand-made actions added 30 November; the Stage 4 leftovers built in roadmap Step 5, 30 November)**
> **Roadmap**: Stage 6 was Step 1 and Stage 7 was Step 3 (built; its test episode made and checked, 30 November); the Stage 4 leftovers were built in Step 5 (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Builds on**: story visuals (plan 11), sets (plan 12), the 3D engine (plan 09), the blocking planner
> (`studio/anim3d/blocking.py`)
> **Modules**: `studio/anim3d/story.py`, `studio/anim3d/director.py`, `studio/anim3d/blocking.py`,
> `studio/storyteller.py`, `studio/memory.py`, `web/studio3d/story.js`, `web/studio3d/runtime.js`,
> `web/studio3d/sets.js`, `web/studio3d/parts.js`, `web/index.html`
> **Estimated effort**: about 4 weeks in six parts. Each part can be used as soon as it is finished.

---

## 1. The problem, in one real scene

Jungle Jadoo, episode 1, scene 1:

| Line | What should be on screen | What is on screen today |
|---|---|---|
| Balu: "इस पर पीले नहीं, बिल्कुल **गुलाबी केले लटक रहे हैं**!" ("not yellow, the bananas hanging on it are completely pink!") | Pink bananas hanging on the tree, the camera cuts to them | Nothing. Bananas aren't in the list of things the app can show. |
| Chiki: "गुलाबी केले? वाह बालू भाई…" ("Pink bananas? Wow, Balu bhai…") | Chiki looks up at them, amazed | Chiki talks to the camera |
| Narrator: "तीनों दोस्त हैरान होकर उन **चमकीले गुलाबी केलों** को देखने लगे…" ("The three friends stared in surprise at the shiny pink bananas…") | All three look up at the shining bananas, surprised; a slow push in on the bananas | A normal shot of whoever spoke last |
| Balu: "…किसी शरारती **बंदर** की करतूत?" ("…the work of some naughty monkey?") | A quick cut to Chiki (the monkey), who shrugs | The camera stays on Balu |
| Narrator: "हवा के एक झोंके से वे **केले धीरे-धीरे हिलने लगे**…" ("A gust of wind made the bananas sway slowly…") | Wind, leaves and the bananas swaying | Nothing |
| Chiki, scene 2: "**जमीन पर गुलाबी रंग के छोटे-छोटे निशान**!" ("little pink marks on the ground!") | Pink marks on the ground, the camera tilts down to them | Nothing |
| Narrator: "चिकी **पेड़ के पास गया**, एक **केला तोड़ा**, उसे **टोकरी में रखा**, फिर एक केला **छीलकर खाने लगा**।" ("Chiki went to the tree, picked a banana, put it in the basket, then peeled one and started eating.") | Chiki walks to the tree, reaches up and picks a banana, walks to the basket and puts it in, then peels one, the skin opening in strips, and eats it bite by bite, each step at its word | Chiki stands still |
| Chiki, peeling while talking: "(केला छीलते हुए) वाह, कितना मीठा है!" ("(peeling a banana) Wow, how sweet it is!") | Chiki keeps peeling while the lips move, then takes a bite after the line | Only the lips move |

## 2. What the app does today (checked in the code)

- **43 things and 17 places can appear** when a line names them (`studio/anim3d/story.py`, `LEXICON`, `PLACES`):
  car, ball, mango, lantern, ghost, rain, moon, temple, river and so on. Anything else is ignored. That includes
  the script writer's own `"show"` requests: "pink bananas" can't be matched to anything in the list, so it is
  dropped.
- **Colour, size and number are ignored.** A "red car" is the standard car, and there is no "pink" or "three".
- **A thing pops in for about 2 seconds** with a quick cut-in, then the scene carries on without it. It doesn't
  stay in the place, hang on a tree, or come back in the next scene.
- **The camera follows whoever speaks.** Naming someone (Chiki, बंदर) doesn't turn the camera to them.
- **The narrator's lines get ordinary shots.** What the narrator describes (people looking, wind, someone
  climbing) isn't acted out. The characters have 9 actions: wave, point, jump, dance, nod, shrug, think,
  look around, bounce.
- **Sets are still.** Trees, grass and water don't move, there's no one in the background, and the surfaces are
  plain colours.

## 2b. Part 0 — The script writer also writes the acting (about 2 days, done first)

The AI already writes every scene, line and narration. Today it only writes **who speaks and what they say**
(plus an emotion, sound effects and a bare "show: thing"). Everything else is guessed later from the words,
which is why the videos are mostly talking. Instead, the script writer will write the **acting**, like a real
animation script, and the engine will carry it out. Reading the words stays as a safety net for older scripts.

**What the script will hold (new fields, filled in by the AI):**

- **For each scene, the setup:** the things in the place at the start, each with its colour, number, size
  and where it is (for example "bunch of pink bananas ×6, hanging on the big tree"; "wooden basket, empty, on
  the ground by the tree"), where each character starts, and what they are doing ("Balu sitting on a rock").
- **For each line, the actions, `"do"`:** who does what, with which thing or person, starting at which word.
  - Example: `{"who": "Chiki", "act": "walk_to", "target": "big tree", "at": "पेड़"}`, then
    `{"who": "Chiki", "act": "pick", "thing": "banana", "from": "pink bananas", "at": "तोड़ा"}`, then
    `{"act": "put_in", "thing": "banana", "target": "basket"}`, then `{"act": "peel"}`, then `{"act": "eat"}`.
  - Actions can run while the character talks (`"while_talking": true`).
  - Listeners get actions too (Tinku keeps eating while Balu talks).
- **For each line, the camera, `"camera"`:** what to look at ("Chiki's hands", "the pink bananas", "everyone's
  faces") and the kind of shot (wide, close, over the shoulder, low, from above). The automatic camera follows
  it where it can.
- **For each line, reactions:** who looks at whom or what, and with what face.
- **Changes of time and mood:** "night falls", "a gust of wind", "a few days later".

**The AI may only use what the engine can do.**
- The prompt lists the exact actions, camera shots and ways things move, taken from the engine's own catalogue
  at the moment the prompt is built. As the engine learns new actions (Parts A, B and D), the script writer can
  use them straight away.
- Anything outside that list is turned into the closest action that exists, or dropped and shown in "What's on
  screen" (Part E).

**The engine checks every action before rendering:**
- a target that doesn't exist (no basket in the scene) is added to the scene, or the step is dropped;
- the steps of one character never overlap;
- each walk has enough time to finish before the next step;
- a character can't do something while off set.

**You can edit it.** The script approval screen shows the actions under each line in plain words ("Chiki: walks
to the big tree → picks a banana → puts it in the basket"), and you can change or remove them before
production.

**This needs Parts A to D.** Writing "Chiki peels the banana" only helps once the engine can peel a banana, so
Part 0 and the engine work go together: Part 0 decides what happens, and Parts A to D make it possible to show.
On its own, Part 0 already improves things the engine can do today: walking to a place, pointing, waving,
jumping, looking at someone, emotions, camera choices, and the 43 things it can already show.

## 3. Part A — Any thing that is named, shown properly (about 5 days)

**A1. A designer for things.** The same idea that already designs characters from words is used for things:
- **The AI designs it.** For a thing the app doesn't know, the AI writes a small "recipe" of simple 3D shapes:
  a banana is a curved, tapered tube with a stalk; a bunch is 5 of them joined at the top. Colours, sizes and how
  it moves are part of the recipe.
- **It's kept in a Prop Vault for each series** (like the Location Vault), so "Pinky's pink bananas" look the
  same in every scene and episode. You can see and change them on the series page, and redesign one.
- **Built-in recipes need no AI.** About 150 common story things are built in, so they work even with no AI
  key: fruits, foods, toys, tools, furniture, instruments, plants, simple animals.

**A2. Colour, size and number from the words.**
- Colour: "गुलाबी/pink", "लाल/red", "सुनहरा/golden".
- Size: "छोटे-छोटे/tiny", "बड़ा/big".
- Number: "एक/one", "तीन/three", "ढेर सारे/lots of".
- How it looks: "चमकीले/shiny" glows, "पुराना/old" is worn.

**A3. Where it goes, from the words:**
- "पेड़ पर लटक रहे" (hanging on the tree) hangs it from the nearest tree.
- "जमीन पर" (on the ground) puts it on the ground. Marks and footprints are drawn flat on the ground.
- "हाथ में" (in the hand) puts it in the speaker's hand, using the existing "hold" for characters.
- "टोकरी में / मेज़ पर" (in the basket / on the table) puts it inside or on top of something that is already
  there.

**A4. It stays.** Once something is in the place, it stays for the rest of the scene, and again in later
scenes in the same place. It only comes in with its entrance (drop, roll, drive, grow) the first time.

**A5. What happens to it, from the words:**
- "हिलने लगे" (began to sway) sways it.
- "गिर गया" (fell) drops it.
- "उड़ गया" (flew away) flies it off.
- "चमक रहे" (shining) makes it glow.
- "खा लिया" (ate it) has it bitten, getting smaller until it's gone.
- "टूट गया" (broke) breaks it into pieces.

## 4. Part B — The narrator's words, acted out (about 7 days)

**B1. Narration shots.** While the narrator speaks, the camera shows what is being described: a slow push in on
the thing, a wide shot of the place, or the characters doing what is told. A narrator line never cuts to a
talking head.

**B2. Characters do what the narrator says.** New actions, picked from the narrator's words (Hindi, Hinglish and
English):
- look at (everyone, or the person named) and be surprised;
- walk to, run, climb, sit, sleep, hide, fall, pick up, give, carry, eat;
- clap, hug, laugh, cry.

"तीनों दोस्त हैरान होकर देखने लगे" ("the three friends looked on in surprise") gives everyone a look at the
bananas and a surprised face. "चिकी पेड़ पर चढ़ गया" ("Chiki climbed the tree") has Chiki climb the nearest
tree.

**B2b. Chains of actions with things, step by step.** When the narrator (or a stage direction) tells what a
character does, one step after another, each step happens on screen at its word, in order. The character
really goes to the thing, and their hands really use it:

| Step in the words | What you see |
|---|---|
| "पेड़ के पास गया / गई" (went to the tree), "टोकरी की ओर" (towards the basket) | Walks to **that** tree or basket in the set, the nearest one if there are several, and turns to face it. The walk is timed so the next step starts at its word. |
| "केला तोड़ा" (picked a banana) | Reaches up, the banana comes off the bunch on the tree, and it is now in the hand (there is one fewer on the tree). |
| "उठाया" (picked up), "पकड़ा" (held) | Bends or reaches down and the thing is in the hand. |
| "टोकरी / ट्रे में रखा" (put it in the basket / tray) | Carries it there, puts it in, and it stays in the basket or tray. |
| "दिया" (gave it to someone) | Walks to the other character and hands it over; the other character now holds it. |
| "छीला" (peeled) | Both hands on the banana; the skin opens in strips over about 1.5 s. |
| "खाया / खाने लगा" (ate / started eating) | Bites: the thing gets shorter with each bite, with chewing, and a crunch or munch sound. |
| "फेंका" (threw) | Throws it in an arc; it lands and stays where it fell. |
| "खोला / बंद किया" (opened / closed) | A box lid, door or book opens or closes. |
| "पानी डाला" (poured water), "हिलाया" (shook), "धकेला" (pushed) | Those motions, and the thing reacts. |

- **Order and timing.** Steps follow the order of the words. If a step's word comes before the walk can
  finish, the walk is quicker. If the narration is fast, the steps are spread over the next line too, so
  nothing is skipped.
- **What the camera does.** It follows the walk wide, cuts close for the hands (picking, peeling, eating), and
  comes back for the faces.
- **Things know what can be done with them.** The Prop Vault notes, for each thing, whether it can be picked
  from somewhere (a banana from its bunch), peeled, eaten, opened, poured, or put in or on something.
- **Hands.** Characters get proper hand poses for holding, pinching, carrying with two hands and giving. Today
  they can only hold a thing with a fixed grip.

**B2c. Doing something while talking.** A stage direction such as "(केला छीलते हुए)" ("peeling a banana") or
"(टोकरी उठाकर)" ("picking up the basket"), or a `"do"` on the line, makes the character keep doing it while
they speak. The body and hands do the action and the face does the lip-sync and the expression, at the same
time. Unfinished steps carry on after the line ("…then takes a bite"). Listeners can do things too: someone
can keep eating while someone else talks.

**B3. Time and mood from the narration.**
- "रात हो गई" (night fell) fades the light to night.
- "सुबह हुई" (morning came) brings a sunrise.
- "कुछ दिन बाद" (a few days later) adds a short time-skip transition.
- "अचानक" (suddenly) adds a quick zoom and a sting in the music.

**B4. The script writer is told about this.** Narration has to describe things that can be seen. Each line's
`"show"` gets thing, colour, number, where and what happens, and a new `"do"` field gives actions
("Chiki: climb tree").

## 5. Part C — The camera goes to whoever or whatever is talked about (about 2 days)

**C1. Mentions.** When a line names a character, by name ("चिकी", "Chiki") or by what they are ("बंदर",
"monkey", "भालू"), the camera cuts or pans to them on that word, and they react: they look up, shrug or wave.
"सब / तीनों दोस्त" (everyone / the three friends) gives a group shot.

**C2. Someone who isn't there.** If the line says they're coming, they walk in. Otherwise they appear in a
thought bubble over the speaker.

**C3. Reaction shots.** After a surprising line ("!" or "वाह", wow), the camera cuts to a listener's face for a
moment.

**C4. Shot rules.**
- Each scene opens with a wide shot that shows the place.
- Conversations use over-the-shoulder shots.
- Things get close-ups.
- No shot stays more than about 6 seconds while someone is talking.

## 6. Part D — Scenes that feel real (about 6 days)

**D1. A living set.**
- Grass, leaves and branches move in the wind, harder when the words say there's wind.
- Water ripples.
- Clouds drift.
- Dust in the sunlight, smoke from chimneys, flags moving.

**D2. Life in the background.**
- Villagers, children, animals and birds go about their day in the distance.
- Traffic passes in towns, and people walk through a bazaar.
- Nobody from the background walks in front of the main characters.

**D3. Better surfaces and more detail.**
- Textures made by the app (no downloads) for ground, bark, stone, brick, wood and cloth.
- More small things placed by rules: stones, flowers, fallen leaves, pots and baskets.

**D4. Light.**
- Golden hour and rays of light through trees.
- Shadows that move with the leaves.
- Lanterns and fires that light their surroundings at night.

**D5. More life in the characters.**
- Tails, ears and loose clothes swing.
- Eyes move to whoever is talking, they blink, and they breathe.
- Feet stay planted while walking.

**D6. Optional: real 3D models.** Free CC0 model packs (Quaternius, Kenney, Poly Pizza CC0) for plants, props,
furniture, vehicles and animals, kept inside the app so they work offline.
- **Pro:** this is the biggest single step towards a real look.
- **Con:** it needs a one-time download of a few hundred MB, and the models have to suit the style.
- **Limit:** even with all of this, the result is a polished animated film, not live-action footage.

## 7. Part E — Checking that what was said was shown (about 1 day)

- **A "What's on screen" list for each scene** in the production panel. Every thing, character, action and
  place the lines mention, marked as **shown** or **not shown**, with the reason ("this thing has no design
  yet"). From there you can design a missing thing and make the scene again.
- **Tests based on the Jungle Jadoo scene above:**
  - the bananas are pink and hang on the tree;
  - the narrator's line has everyone looking at them;
  - "बंदर" cuts to Chiki;
  - the marks are on the ground;
  - Chiki walks to the tree, picks a banana (one fewer on the tree), puts it in the basket (it stays there),
    and peels and eats one, each step at its word and in order;
  - "(केला छीलते हुए)" keeps the peeling going while Chiki talks.
- **Still frames are rendered and checked** for each of these.

## 7b. Problems found in the check of 29 November (fixed in Stage 1)

| # | What you see | Why (checked in the code and in your episodes) |
|---|---|---|
| 1 | Every character "dances" | When a scene's last line is happy or excited, **everyone jumps with arms up, over and over, until the scene ends**: 39 of 84 scenes. Happy lines with "!" or "वाह" also make the speaker bounce. |
| 2 | Narration looks wrong | 101 of 390 lines are narration. They get a wide shot of everyone standing, with half the cast looking around and the other half in a "thinking" pose. |
| 3 | "नीली चमक" (blue sparkle) shows white | Colour words only work on things, not on effects (sparkles, light, glow, smoke). Glowing things aren't recoloured at all. "नीली रोशनी" (blue light) appears 25 times and is always white. Recolouring also paints a thing's stalk or eyes. |
| 4 | The pink bananas aren't pink | The script's own request said "banana" without the colour. It is handled first, so the spoken "गुलाबी केले" (pink bananas) is skipped as a repeat, and its colour with it. |
| 5 | Naming a character doesn't move the camera (Hindi) | Names are stored as "Chiki" but the lines say "चिकी": 0 matches. |
| 6 | "बंदर" (monkey) adds a second monkey | A cast member's animal kind isn't matched, so a new animal appears next to Chiki (the same for dog, cat, elephant, parrot). |
| 7 | The music is the same in every episode | 4 versions per mood. The version is picked from the **series name**, so every episode gets the same track. Kids scenes are mostly "upbeat". The script can't say what the music should be like. |
| 8 | The same place for every scene | The **script writer puts the whole episode in one place** ("jungle" ×4, "clouds" ×4, "train_interior" ×4). Some places don't exist at all: a futuristic city, a sky or cloud world, an airport, an aeroplane, a ship, a mall, an office tower. |
| 9 | Kids shows lost the real-video finish | A newer change switches kids formats to a "toon" look: no background blur, no grain, no cloth texture. |

## 8. Final stages (agreed 29 November)

**Agreed:**
- The free CC0 3D model packs are downloaded.
- **Old episodes are not made again.** Everything here applies to **new series and new episodes**; old episodes
  stay exactly as they are until you choose to remake them later.

Each stage ends with:
- the tests;
- a short preview render of a test scene, so you can see and hear the result;
- your review before the next stage.

### Stage 1 — Fix what is wrong today (about 2 days) — **built**

How it was done:
- `director.py`: one short celebration at the end, a happy hop at most once per character and twice per scene,
  and no posing during narration.
- Narration gets two new shots, `scenic` (far back, sweeping across the place) and `high` (rising over it), and
  outdoors the place's main view (`landmark`), handled in `runtime.js`. They're marked `narr`, so they get no
  whoosh or bass hit.
- Names are matched across spellings (`_skeleton`: "चिकी" = Chiki) and by kind (`KIND_WORDS`: "बंदर" is the
  langur). The named character gets a close-up and looks towards the camera, and no duplicate animal appears.
- `story.py`: colour words in all their forms, also for effects, and a colour said after the thing. A spoken
  colour is merged into the script's own request. Plural forms like "केलों" are matched.
- `story.js`: effects take the colour in shades, and `tintProp` paints only a thing's main surface, its glow and
  its light.
- Music: 8 versions per mood (another key, tempo and chord order), chosen per episode
  (`stable_seed(series, episode)`). A mood that comes back later in an episode is another track. The script
  writer sets the music of every scene.
- The script writer has to move each episode through 3–5 places.
- A series' `look`: Real (`cinematic`, the default) or Toon, chosen when the series is made.
1. **No more dancing.** At most one short celebration, by one or two characters, once, and fewer bounces.
   Listeners stay calm and natural.
2. **Narration shows what it describes:** the place, the thing being talked about and slow camera moves, never
   a wide shot of people posing.
3. **Colour everywhere:** colour words also apply to sparkles, light, glow, smoke, fire and magic. Glowing
   things take the colour, and stalks, eyes and other details keep theirs.
4. **Script requests keep the colour and size** said in the line.
5. **Names in Hindi and by kind:** "चिकी" and "बंदर" both mean Chiki. The camera goes to Chiki, and no duplicate
   animal appears.
6. **Music that fits each episode:**
   - more versions per mood, chosen per episode and per scene;
   - the script writer picks each scene's music (chase, mystery, sad, celebration, festival, travel);
   - no track repeats within an episode.
7. **Places that change with the story:** the script writer moves each episode through **3–5 different places**
   that fit the story.
8. **The look:** a per-series choice, **Real** (the film finish) or **Toon**, with Real as the default for new
   series.

### Stage 2 — The model library (about 3 days) — **built**

How it was done:
- **The library:** `studio/anim3d/models.py` unpacks the 16 Kenney CC0 packs (1,889 models, 52 MB) into
  `data/assets/models/lib`. It writes `models.json`, with each model's pack, file, size and words. Run it with
  `python -m studio.anim3d.models`. The render helper serves the files at `/models/…`, and only from the library.
- **Loading:** `web/studio3d/models.js` uses Three.js's GLTFLoader (r160, vendored in `vendor/addons`). It loads
  the models a scene needs before the place is built (the director lists them in `spec.models`). Models marked
  "unlit" get normal lighting, with their colours read correctly.
- **Nature:** outdoor places get real trees (green, autumn, dark, pine, palm), grey stones, grass, flowers, bushes
  and mushrooms. These are painted in the place's own colours (`paint`), and snowy pines keep their snow.
- **Story things:** 16 things are real models when named: banana, apple, coconut, cake, egg, honey, ice cream,
  box, gift, treasure chest, coin, key, jewel, car, boat and ghost. A colour said for one replaces its texture.
- **New places (in `sets.js`, `LIB_KITS`):** downtown, future_city, sky_world, airport (with a built aeroplane),
  ship_deck, market, mall, castle_town and pirate_cove. Each has its words in English and Hindi, a camera focus,
  its sounds, and shapes to fall back on.
- **Without the library**, every place is built from shapes exactly as before.

The plan as written before the build:
1. **Unpack the downloaded packs** (Kenney, CC0) into a library in the data folder, with a list of every model:
   name, kind (tree, building, vehicle, furniture, food...), size and tags in English and Hindi.
2. **The 3D engine loads real models** (the GLTF loader for the vendored Three.js r160). Anything without a model
   is still built from shapes, as today, so nothing breaks offline or when a model is missing.
3. **Existing places get real models** for trees, rocks, houses, shops, street lights, vehicles and furniture.
4. **New places:**
   - a futuristic, high-tech city;
   - a sky or cloud world;
   - an airport and the inside of an aeroplane;
   - a ship's deck;
   - a mall and a modern market;
   - an office tower;
   - a castle town and a pirate cove, from the packs.

### Stage 3 — The script writes the acting (Part 0, about 2 days) — **built**

How it was done:
- **`studio/anim3d/acting.py`** is the one list of what can be acted out: 18 actions (8 moves, 9 gestures, look
  at), 7 faces and 6 camera shots. The script writer is shown exactly this list. Other words are turned into the
  nearest action ("enters" → walk_in, "points" → point, "leave" → walk_out). Things coming in a later stage (eat,
  sit, pick, climb...) are noted, not faked.
- **The script comes first, the acting right after, scene by scene.** The main script is words only, as fast as
  before. Then Script Review asks `POST /api/series/{sid}/script/acting` (`storyteller.write_acting`) for each
  scene, three at a time, about 4 seconds each. Each scene's 🎭 Acting row shows "adding…" and then fills in, with
  **Retry** / **Add acting** per scene. One slow scene never holds up the script or the other scenes.
- **New fields in the script:**
  - each scene: `setup` (`things` with colour, count, size and where; `start` positions);
  - each line: `do` (who, act, target, at which word, while talking), `camera` (shot, on, with) and `react` (who,
    face, to, at).
- **The director carries it out:**
  - start positions, keeping how each character faces;
  - moves through the blocking planner, for any character, not only the speaker (`lines[i]["moves"]`);
  - gestures, faces and looks at their words, taking priority over the automatic ones;
  - the shot asked for, which no automatic arrival shot replaces;
  - setup things standing in the place from the start (`how: "set"`), with a later mention cutting to them
    instead of adding a copy;
  - camera on a thing.
  - What was done and what was left out (and why) is kept in `spec["acting"]`, for the "What's on screen" check in
    Stage 7.
- **Script Review shows the acting** in plain words under each scene ("🎬 Chiki walks over to Balu at
  'दौड़कर'", "🎥 close-up on Balu", "📦 3 pink banana · right"), and × removes any item.
- **Also fixed:** no flash cuts shorter than 0.3 s; a name said in the first moments cuts to that character after
  the opening view instead of replacing it.

The plan as written before the build:
- **For each scene:** the setup (things with colour, number and place; where characters start), and the place
  and music.
- **For each line:** actions (`"do"`), camera and reactions.
- **Limits:** only actions the engine can do. Every action is checked before rendering, and you can see and edit
  them on the script approval screen.

### Stage 4 — Any thing, kept in place; the camera goes to who is named (Parts A + C, about 5 days) — **built**

How it was done:
- **Prop Vault** (`studio/anim3d/props.py`, `series["props"]`):
  - a thing named in a script (setup, "show", what is pointed or looked at) is a built-in thing, a vault thing, a
    library model found by name ("barrel"), or a new design the AI makes from 3–14 simple shapes, with the words
    viewers say for it ("टोकरी", basket);
  - `production.build_episode` prepares them before the scenes, at most 12 new per episode;
  - the director listens for the vault's words, so "टोकरी" shows the series' basket;
  - the engine builds designs with `fromRecipe`.
- **From the words** (`story.py`):
  - numbers ("तीन केले" → three bananas);
  - placement: on a tree (`hang`: it was there all along, among the leaves of the nearest tree, or a small tree when
    the place has none), in a hand (`hand`: the holder's arm comes forward, with a medium shot from the chest up),
    on the ground;
  - events at their word: sway, fall, fly off, glow, break.
- **Things stay:** what a scene left standing in its place is there at the start of the next scene in the same place
  (`_carry`). A thing already in the place is cut to when named, never added twice.
- **Camera** (`director._camera_rules`):
  - a group shot at "सब / तीनों / दोस्तों / everyone";
  - a listener's reaction at the end of a surprising or exciting line;
  - no talking shot longer than 6.5 s: it changes angle every ~4.5 s.

**Not done in Stage 4** (moved to later):
- a page to see, recolour and redesign the series' things;
- a character who is named but not in the scene appearing in a thought bubble;
- containers ("in the basket", "on the table").

The plan as written before the build:
- **Prop Vault:** a library model first, then a built-in recipe, then an AI design from shapes. Each thing keeps
  its colour, number and size.
- **Things are placed:** hanging on a tree, on the ground, in a hand or in a basket, and they stay there.
- **Mentions:** naming a character cuts to them, "everyone" gives a group shot, and reaction shots follow
  surprising lines.

### Stage 5 — Actions with things and hands (Part B, about 7 days)
- **Actions:** walk to, pick, pick up, carry, put in, give, peel, eat, throw, open, pour, push, climb, sit,
  sleep, hide, fall, clap, hug.
- **Doing while talking.**
- **The narrator's actions are acted out, step by step at their words.**
- **Time and mood changes:** night falls, morning, "a few days later", "suddenly".

### Stage 5b — Any action, learned once and kept: the Motion Vault (about 6–7 days) — **built**
Merged in from plan 17 (29 November); the details are in [17_MOTION_VAULT.md](17_MOTION_VAULT.md).
- **Look first, make only what is new, keep it.** An action the script asks for is looked for in this order: the
  ~40 hand-made actions (52 since 30 November: close, kick, catch, read, cook, bat, high five, shake hands, fly,
  namaste, salute, pray, sing), the Motion Vault (learned before), the motion library (recorded movements), and only then
  designed by the AI. Whatever is made is saved and reused in every later episode, with no second AI call.
- **AI-designed movements:** key poses over time for the joints the characters already have, played smoothly.
- **The motion library:** downloaded (29 November, all free for any use): Quaternius libraries 1 and 2, 89 named
  movements (dance, sit, swim, pick up, push, eat, open a chest, water plants, throw, climb, nod, no, lie down, fold
  arms...), and the CMU motion-capture collection, about 2,500 more. No new characters are needed: only the angles
  of the shoulders, hips, spine and head are kept.
- **A Movements page** to see, redo, rename or delete what was learned.
- `python -m studio.fetch_assets` fetches the libraries on any new computer.
- **New kinds of places learn too** (added 29 November): a place that none of the 57 set kits fits (a volcano lab,
  an ice palace) is designed by the AI from library models and shapes, then kept, the way new things already are.
  Characters (character vault) and things (Prop Vault) already learn this way; the check is that every path looks in
  its vault first.

| Part | What | Status |
| :--- | :--- | :--- |
| 1 | AI-designed movements: `studio/anim3d/motions.py` (the Motion Vault: look up, design with the AI, make safe, keep), `web/studio3d/motion.js` (plays the key poses smoothly, loops), the acting step uses a learned movement instead of leaving it out, production learns new ones before the scenes, the script writer may use any clear action verb | **Built** |
| 2 | The motion library: the Quaternius recordings turned into the same key poses (`studio/anim3d/motion_library.py` → `<data>/assets/motions/library.json`, 43 movements: drink, talk on the phone, fold arms, chop, water plants, plant, harvest, swim, sneak, punch, sword, cast a spell, faint, get up, shake head, explain...), found by English and Hindi words, used before the AI; `fetch_assets` builds it | **Built** |
| 2b | The CMU collection (2,548 recordings): 82 acted single actions chosen from its index (`CMU_CLIPS`: animal impressions, crying, laughing, shivering, drums, violin, piano, brushing teeth, combing hair, sweeping, digging, sewing, fishing, peek-a-boo, high five, bow, chicken dance, airplane, cartwheel...), read from BVH files; the liveliest 6 s of each, without the actor's starting "T" pose; the face never looks down more than 25°. 125 movements in all | **Built** |
| 3 | The vault, complete: how often each movement is used (counted when a scene is made), recorded ones can be turned off, learned ones renamed (the old name still finds them) or designed again; the library is always looked in before the AI (`motions.recipe`, `prepare`); things, characters and places are looked up in their vaults first as before | **Built** |
| 4 | The **🎬 Movements** page (30 November, owner's choice of place): a button in the AI Series Studio's top bar, next to New 3D Series, opening one page for the whole studio (not per series or episode): the movements the AI designed first (newest first, when made, uses; rename, redo, delete), the recorded ones folded below (turn off/on), "Generate a new movement", search in English or Hindi. A preview is made **only when ▶ Preview is pressed**, one at a time, then kept (no rendering otherwise). Routes `/api/studio/motions…`, `anim3d.motion_preview` | **Built** |
| 5 | New kinds of places (`studio/anim3d/places.py`): the script writer may say `"kit": "new"` for a place none of the 57 kits fits (a volcano lab, an ice palace, a candy land); before the episode is made the AI designs it once ("Studio: design a place"): the closest kit as its base, plus 4–10 kinds of things that dress it (a library model when the name is plain, otherwise drawn from shapes: a "lava rock" keeps its glowing top), laid out around the stage (inside the walls for a room; far away for volcanoes and mountains), the same way every time; kept in the series' Location Vault as the place's design | **Built** |

What Part 1 does, checked by `tests/test_story.py` (Stage 5b part) with renders of "pour" and "salute":
- an action that is not hand-made ("pours", "डालती") is listed as "learned when the episode is made" until it is;
- before an episode is made, each new action is designed once by the AI ("Studio: design a movement") and kept in
  `<data>/assets/motions/vault.json` for the whole studio; the next time it costs nothing;
- "pours", "pour" and its Hindi words find the same movement;
- angles are clamped to what a body can do, so a movement can never bend a character wrongly;
- the scene plays it at its word, for its length (a repeating one, like crying, for as long as the line lasts).
- (Elbows and knees came in roadmap Step 2: a salute can bend the elbow up to the forehead.)

### Stage 6 — Living, real-looking scenes (Part D) — **built**
**Built (30 November, roadmap Step 1)** in `web/studio3d/life.js`, with hooks in `runtime.js`, `parts.js`, `story.js`:
- **Wind:** 2,200 grass blades in one instanced mesh, bent by the wind on the graphics card in slow travelling waves,
  in every grassy outdoor place (jungle, forest, garden, field, farm, playground, mountain, village, river and lake
  banks, temple, ruins, castle, palace...); they stop at the water's edge. Trees already swayed; water already moved.
- **Light:** sun rays slanting through the trees in the low morning and evening sun (dawn, morning, golden hour, dusk);
  four lanterns at the edges of outdoor places that are lit at night, and light up as night falls in the story
  ("रात हो गई").
- **Background life:** people in bright everyday clothes strolling across behind the actors in towns, markets, streets,
  stations and villages; hens pecking in villages and farms; birds crossing the sky by day; fish in the underwater world.
- **Character life:** eyelids on every eye (a happy squint, a sad or angry droop, wide open when scared; blinks close
  the lids; shut when sleeping); pupils that follow whoever is talking; tails that wag, ears that twitch, capes and
  ponytails that swing, a little when standing and more when walking. Breathing was already there.
- **Dropped round things** (a ball, a coconut, an apple, coins...) bounce, then roll on a little and stop.
- Everything is worked out from the time alone, so the same frame drawn twice is identical (scenes made in pieces and
  resumed match).
- Checked by `tests/test_story.py` ("Step 1" part): grass on the stage, lanterns dark by day and lit after night falls,
  birds by day, people and hens in a village, eyelids, blinking, pupils following the speaker, a swaying tail, a ball
  that rolls, and the same frame twice being identical.

### Stage 7 — The check, and a full new episode — **check built (30 November)**
- **"What's on screen"** (`studio/anim3d/onscreen.py`, roadmap Step 3): for each scene of a made episode, worked out from
  the 3D scene it was really made from, kept in the episode as `onscreen.json`, shown by the **🔎 What's on screen**
  button on the episode: shown (the place, who is there, the things grouped with how they appear, the acting, the
  movements, time changes, a journey, effects) and not shown, each with why (acting that could not be done, things
  with no design, characters named in a line but not in the scene). Checked by `tests/test_story.py` ("Step 3").
- **Everything the lines mention** (added 30 November): the acting step also asks the AI for the scene's
  "mentions" (each thing, action, place, character, weather and time the lines say). Before the episode is made,
  mentioned things with no design are designed and kept (Prop Vault, with their words, so the line shows them), and
  mentioned actions are learned (Motion Vault); an action a line mentions that nobody was given is acted by the
  character who does it, at its word, when the studio can do it. "What's on screen" checks every mention against the
  picture ("12 of 14 things the lines mention are shown") and lists the rest with why: no design yet, nothing shows
  it, nobody acts it, set somewhere else, named but not in the scene.
- **A brand-new test series and episode**: **done** (30 November): made and checked by the owner, working fine.

**Total: about 4 weeks.** Each stage works on its own as soon as it is finished.

## 8b. Cost and order (the parts, for reference)

| Part | What it fixes | Effort | Effect on render time |
|---|---|---|---|
| **0** The script writer writes the acting (setup, actions, camera, reactions), checked by the engine and editable before production | "We have every scene written, but only talking is shown" | ~2 days | None |
| **A** Any thing, with colour, place and behaviour | "Pink bananas aren't shown" | ~5 days | Small |
| **C** The camera goes to who or what is named | "The monkey is mentioned but not shown" | ~2 days | None |
| **B** The narrator's words acted out, chains of actions with things (go to the tree, pick, put in the tray, peel, eat), actions while talking | "The narration only shows talking; what a character does isn't visible" | ~7 days | Small |
| **D** A living, detailed set | "It doesn't look real" | ~6 days | About +10–20% |
| **E** The "What's on screen" check | Being able to see what's missing | ~1 day | None |

Recommended order: **Part 0 first** (the script carries the acting), then **A and C** (things and the camera),
then **B** (action chains and hands), then **D** (a living set). **E** is built alongside each of them.
Reading the words (sections 3–5) stays as the safety net for older scripts and for anything the script writer
leaves out.

## 9. Decisions for the owner

1. **Order:** the stages in section 8. (Proposed. Say if you want another order.)
2. **Free CC0 3D models (D6):** **decided: downloaded.** No old episodes are remade.
3. **The look for kids shows:** Real (the film finish) as the default for new series, with Toon as a per-series
   choice? (Proposed.)
4. **Narration cards:** for lines that can't be shown, such as a feeling or the moral at the end, add a short
   illustrated card with text on screen? Or never put text on screen?
5. **Background people and animals (D2):** on for every scene, or only for busy places (bazaar, village,
   station)?

---

## 10. Audit vs. Codebase Reality

- **Implemented Ahead of Doc**: Stages 1–5 core engine (`studio/anim3d/story.py`, `acting.py`, `director.py` action/camera/reaction passes, `web/studio3d/story.js`, `sets.js` living details) are built.
- **Built since**: Stage 6 (living scenes, roadmap Step 1) and Stage 7 (the "What's on screen" check, roadmap Step 3), 30 November.
- **Done**: Stage 7's full test episode (made and checked by the owner, 30 November).
- **Built in roadmap Step 5 (30 November)**: the Stage 4 leftovers: the 📦 Things page per series (preview, recolour, redesign, add, delete), a character named but absent shown in a thought bubble (`director._absent_named`), things in or on containers (`story.container_in`, `director._into_containers`; basket, table, plate and bag added). Also fixed: a vault thing with a two-word name ("magic lamp") is found by its whole name.

## Local Enhancement Scope (Full Animated Series)

1. **Prop Vault UI Tab & One-Click AI Design**: Add a Prop Vault tab in Series Studio and a one-click AI design button for any dropped/missing item flagged in `"What's on screen"`.
2. **GPU Shader Wind & Water Ripples**: Animate foliage sway and water ripples via lightweight vertex/UV shaders in `web/studio3d/sets.js` (zero extra CPU cost on 2 GB VRAM).
3. **Compound Acting Macros**: Add multi-step acting macros (`investigate`, `celebrate`, `chase`, `cook`) in `studio/anim3d/acting.py` so characters chain walking, reaching, and reacting fluidly.
