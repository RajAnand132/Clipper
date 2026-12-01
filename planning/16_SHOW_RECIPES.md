# Engineering Plan 16 — Show Recipes: one clear way to make a show

> **Plan ID**: `PLAN-16`
> **Status**: **Built (30 November 2026, roadmap Step 5)**, together with plan 15. See section 10 for what was built
> and what was decided differently.
> **Roadmap**: Step 5 (with plan 15) (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Works with**: plan 15 (ideas of every kind), plan 14 (show what is said)
> **Modules**: `studio/formats.py` (becomes the recipes), `studio/concepts.py`, `studio/storyteller.py`,
> `studio/anim3d/`, `studio/soundtrack.py`, `studio/tts.py`, `studio/memory.py`, `web/index.html`
> **Estimated effort**: about 5–6 days in four parts

---

## 1. Why: today it feels scattered

Making a show today means many separate choices, in many places, that don't know about each other:

| Where | Choices today | Problem |
|---|---|---|
| New 3D Series form | Video Format (22), Title, Genre/Theme (free text), Language, **Visual Style DNA** (text and look chips), Cast seed, Aspect, Continuity, 3D Look | A **format** mixes story type, look and channel type in one list, and many names promise looks the engine can't make (2D, Anime, Pixel, photo-real). **Visual Style DNA** does nothing for 3D videos: it only steers AI pictures. Genre is free text that nothing reads properly. |
| Ideas column | Ideas for "format · market", More ideas, Suggest whole series | Ideas don't follow the other choices, and keep repeating one world (plan 15). |
| Series page | 5 tabs: AI Pitches (episode length, cast, pitches), Script Review & Approval (script and production), Character Vault, Locations, Episodes | Episode length is chosen again for every episode. The steps of making an episode (idea → script → make → watch) are spread over 2 tabs. |
| Characters | Typed by hand as "Name (what they are)", or Suggest cast | They don't follow the kind of show (age, world, look). |

## 2. The idea: a **Show Recipe**

Every show is described by **one recipe of 6 choices**. Everything else (story, places, characters, voices,
music, look, captions, pace) follows from it automatically, and the AI suggests within it.

| # | Choice | Options (only what the engine can really make) |
|---|---|---|
| 1 | **Genre** (what the stories are) | Adventure · Comedy · Mystery · Spooky · Fantasy · Mythology · Fable · Sci-Fi & Future · Robots & AI · Space · Sports · School Life · Festival · Travel · Bedtime · Facts & Explainer · History |
| 2 | **World** (where it happens; several are allowed) | Village & Jungle · Today's City · Futuristic City · Space · Sea & Pirates · Sky & Fantasy · Ancient India · Castle Kingdom · School · Home & Family · **Mixed** (travels everywhere) |
| 3 | **Flavour** (the feeling) | Funny (banter, misunderstanding, prank, animal, riddles, family, spooky-funny; slapstick after plan 14 Stage 5) · Heartwarming · Exciting · Spooky · Calm · Inspiring |
| 4 | **Audience** | Toddlers (2–4) · Kids (4–8) · Big Kids (8–12) · Family · Teens |
| 5 | **Look** | Real Film · Bright Toon · Warm Storybook · Dreamy · Spooky Dark · Noir B&W · Vintage · Sci-Fi Glow · Pop (later: Flat 2D, Pixel, Clay) |
| 6 | **Telling** | Dialogue · Narrated · Narrator + Dialogue; length: Short (9:16) or Episode (number of scenes × scene length) |

**Language** stays a separate setting. It changes nothing in the story.

**What follows from the recipe, automatically:**

| From | Decides |
|---|---|
| Genre | Story structure, pitch angles, script tone, the kind of places |
| World | The pool of places (the 57 sets); the AI picks 3–5 of them per episode |
| Flavour | Comedy style and jokes in the script, music moods, reactions and timing |
| Audience | Words and sentence length, scene length, pace, character proportions (toddler shows rounder and cuter), voice speed |
| Look | The picture finish (Real / Toon), colour grade, caption style |
| Telling | Narrator or dialogue mix, scene count and length, Short or episode |

**Only valid combinations are offered.** For example, Slapstick is greyed out until plan 14 Stage 5. Each option
also shows a "works best with" hint: Noir B&W works best with Mystery or Spooky, Bright Toon with Toddlers and
Kids.

## 3. The new "New Show" flow (3 steps instead of one long form)

**Step 1: What kind of show?**
- Big picture cards for **Genre**, then chips for World, Flavour and Audience.
- Three shortcuts: **Surprise me** (a random valid recipe), **Paste my idea** (the AI reads your text and fills
  in the recipe), **Start from a popular style** (presets such as "Cocomelon-style animal comedy", "Pixar-style
  AI family film", "Kid-friendly ghost mystery", "Panchatantra fable", "Cricket underdog story").

**Step 2: Pick one of 3 complete shows.** The AI makes 3 different shows **inside the recipe** (with plan 15's
variety rule). Each card shows:
- the title, the one-line story and the hook;
- its **places** (📍 Future city · Airport · Robot lab);
- **its cast with real 3D portraits and a voice to play**, designed for the recipe. Robots & AI for Big Kids
  gives, say, a kid inventor, a robot best friend, a rival AI, a parent and a pet drone; Toddlers + Animal comedy
  gives round, cute animals;
- the look, the music mood and the episode length.

You press **Make this show**, or **Change** on any part ("another cast", "another title", "more places").

**Step 3: Fine-tune** (folded away; only if you want it). Language, Look, aspect, continuity (episodes follow
each other, or stand alone), default episode length. Everything is already filled in sensibly.

## 4. The series page: three tabs instead of five

| Tab | Holds |
|---|---|
| **🎬 Episodes** (the main tab) | A step bar for the next episode: **Idea → Script → Make → Watch**. The pitches, your own idea, the script review, the production progress and the finished videos, in that order, on one page. The episode length comes from the recipe, with "change for this episode". |
| **🌍 World** | The cast (Character Vault) and the places (Location Vault) side by side: the show's world. Suggest new characters and places within the recipe. |
| **⚙️ Recipe** | The 6 choices, editable later. Changes apply to the next episodes; old episodes are kept. |

## 5. The AI suggests within the recipe

Every AI step gets the recipe, so its suggestions fit:
- **Show ideas** (step 2), with plan 15's variety across worlds when World is "Mixed";
- **episode pitches**, using the angles for the genre and flavour, places from the world, and one pitch going
  somewhere new;
- **scripts**: tone, comedy style, words for the audience, places, music per scene, and the acting from plan 14
  Stage 3;
- **new characters**: their kind, age, proportions and colours for the recipe and the look;
- **new places**: from the recipe's world.

## 6. What the recipe drives in the engine

| Part | Today | With recipes |
|---|---|---|
| Character design | The same for every show | Proportions by audience (toddler: rounder, bigger eyes; teens: taller). A colour palette that fits the look. |
| Voices | Cast by description | Also by audience: slower and clearer for toddlers, livelier for kids. |
| Music | One theme per format | By genre and flavour (funny gets quirky and playful, spooky gets horror and tension, inspiring gets epic and emotional), changing per scene. |
| Places | From the scene text | From the world's pool first, then the scene text. |
| Look | Format grade plus Real/Toon | The Look choice: finish, grade and captions together. |
| Pace | Format scene length | By audience and telling. |

## 7. Keeping what exists

- **The 22 formats become presets.** Each maps to a recipe. "3D Kids Cartoon" becomes Adventure + Mixed + Funny +
  Kids + Bright Toon + Narrator & Dialogue; "Noir" becomes Mystery + Today's City + Spooky + Family + Noir B&W +
  Narrated.
- **Existing series get their recipe automatically** from their format, and keep working unchanged.
- **Formats whose names promised a look we can't make** (2D Cartoon, Anime, Pixel, photo-real ones) are shown as
  presets with honest names, or hidden until their look exists (decision 3).
- **Visual Style DNA** moves into Fine-tune, labelled "for AI pictures only", because 3D doesn't use it.

## 8. Order and effort

| Part | What | Effort |
|---|---|---|
| 1 | The recipe itself: options, "works best with" rules, mapping formats to recipes, existing series converted, every engine part reading the recipe | ~2 days |
| 2 | New Show in 3 steps, show cards with cast portraits and voices, presets, Surprise me, Paste my idea | ~2 days |
| 3 | Series page in 3 tabs: the Idea → Script → Make → Watch step bar, World tab, Recipe tab | ~1½ days |
| 4 | AI prompts within the recipe (with plan 15), tests | ~1 day |

Plans 15 (ideas of every kind) and 16 fit together and are best built together: the recipe's World and Genre are
what make the ideas varied.

## 9. Decisions for the owner

1. **The 6 choices:** Genre, World, Flavour, Audience, Look, Telling. Add or remove any?
2. **Series page in 3 tabs** (Episodes, World, Recipe) instead of 5?
3. **Formats whose looks we can't make yet** (2D Cartoon, Anime, Pixel, Clay, photo-real): rename them honestly,
   hide them until their look exists, or build those looks (flat 2D, pixel and clay are about 1–2 days each)?
4. **Order:** recipes and ideas (plans 15 and 16) first, or plan 14 Stage 3 (the script writes the acting) first?

---

## 10. Audit vs. Codebase Reality

- **Status**: **Built** (30 November 2026), `studio/recipes.py`.

| Part | Built as |
| :--- | :--- |
| 1. The recipe | 6 choices: 21 genres (Kids News, Horror for grown-ups, Drama and Motivation added so every format maps to one), 13 worlds + Mixed, 6 flavours, 6 audiences (Grown-ups added), 9 looks, 3 tellings. `formats.resolve` lays it over the format: story beats and pitch angles (when the genre differs from the format's own), voice mode, scene length, audience words, finish (real/toon), grade, captions, music theme, narrator speed. Pairs that don't fit are greyed out and never kept (`recipes.clean`). Every format is a preset (`FORMAT_RECIPE`); a series without a saved recipe is made exactly as before. |
| 2. New Show | the 🧪 Show Recipe box in the existing New 3D Series form (chips, greyed pairs, "works best with" looks, 🎲 Surprise me); the format picker fills it; ideas follow it and show their places; Visual Style DNA, aspect and continuity folded into ⚙️ Fine-tune ("for AI pictures only"); the old 3D look picker replaced by the recipe's Look |
| 3. Series page | **5 tabs kept** (owner's decision, 30 November); the recipe shown under the title; a 🧪 Recipe dialog changes it or switches the show to another format preset (also plan 08's format switcher); 📦 Things dialog (plan 14 Stage 4 leftover) |
| 4. AI within the recipe | ideas, pitches, scripts, new characters and new places all get `recipes.brief` |
| Added after review (1 December) | New 3D Series asks before opening (the app's own dialog); Aspect ratio and Story continuity back in the main form, continuity now saved and followed (`series["continuity"]`: arc or standalone); "Build series from this" reads the recipe; the 🧪 Recipe dialog became **✏️ Show settings** (title, genre words, language, aspect, continuity, format, recipe), opened also by ✏️ Edit beside the recipe tags under the title |

Decided differently or not built: New Show stays one form (not 3 steps) and the idea cards show the cast as names,
not 3D portraits with voices; the "Paste my idea" shortcut is the existing "Start from your own idea" box; "popular
style" presets are the format presets. Decision 3 (formats whose look we can't make): renamed honestly
(Toon Comedy, Anime-style Action, Retro Game Adventure, Clay-style Comedy, Sci-Fi Film, Drama Film, Village Heroes
Cartoon); everything is made in 3D. Character proportions by audience are asked of the AI designer, not enforced.

## Local Enhancement Scope (Full Animated Series)

1. **Direct `post.js` Shader Uniform Mapping**: Map the 9 Recipe `Look` choices (`Film`, `Bright`, `Cartoon`, `Dreamy`, `Moody`, etc.) directly onto `post.js` shader uniforms (`uBloom`, `uGrain`, `uVignette`, `uShadowTint`, `uLightTint`, `dofScale`) for zero-cost GPU look switching on 2 GB VRAM.
2. **Audience-Tuned Character, TTS & Shot Pacing**: Automatically derive character head/body proportions, Kokoro/Edge-TTS speaking rate, and minimum shot duration from the Recipe `Audience` & `Telling` choices.
3. **One-Click Local `.json` Show Template Export/Clone**: Allow exporting and cloning a Show Recipe + Character Vault + Location Vault as a local `.json` bundle to spin up spin-off series offline.
