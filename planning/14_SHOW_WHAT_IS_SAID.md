# Engineering Plan 14 — Show What Is Said, and Make Scenes Feel Real

> **Plan ID**: `PLAN-14`
> **Status**: **Proposed**, waiting for "go" (see section 9 for the owner's decisions)
> **Builds on**: story visuals (plan 11), sets (plan 12), the 3D engine (plan 09), the blocking planner
> (`studio/anim3d/blocking.py`)
> **Modules**: `studio/anim3d/story.py`, `studio/anim3d/director.py`, `studio/anim3d/blocking.py`,
> `studio/storyteller.py`, `studio/memory.py`, `web/studio3d/story.js`, `web/studio3d/runtime.js`,
> `web/studio3d/sets.js`, `web/studio3d/parts.js`, `web/index.html`
> **Estimated effort**: about 3 weeks in five parts. Each part can be used as soon as it is finished.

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

## 4. Part B — The narrator's words, acted out (about 4 days)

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
  - the marks are on the ground.
- **Still frames are rendered and checked** for each of these.

## 8. Cost and order

| Part | What it fixes | Effort | Effect on render time |
|---|---|---|---|
| **A** Any thing, with colour, place and behaviour | "Pink bananas aren't shown" | ~5 days | Small |
| **C** The camera goes to who or what is named | "The monkey is mentioned but not shown" | ~2 days | None |
| **B** The narrator's words acted out | "The narration only shows talking" | ~4 days | Small |
| **D** A living, detailed set | "It doesn't look real" | ~6 days | About +10–20% |
| **E** The "What's on screen" check | Being able to see what's missing | ~1 day | None |

Recommended order: **A and C first** (they fix exactly what was reported), then **B**, then **D**. **E** is
built alongside each of them.

## 9. Decisions for the owner

1. **Order:** A + C first, then B, then D (recommended)? Or another order?
2. **Free CC0 3D models (D6):** download them (a few hundred MB, one time), or keep everything made by the app?
3. **Narration cards:** for lines that can't be shown, such as a feeling or the moral at the end, add a short
   illustrated card with text on screen? Or never put text on screen?
4. **Background people and animals (D2):** on for every scene, or only for busy places (bazaar, village,
   station)?
