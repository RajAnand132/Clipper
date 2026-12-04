# Engineering Plan 15 — Ideas of Every Kind (not only jungle stories)

> **Plan ID**: `PLAN-15`
> **Status**: **Built (30 November 2026, roadmap Step 5)**, together with plan 16. See section 7 for what was built
> and what was decided differently.
> **Roadmap**: Step 5 (with plan 16) (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Builds on**: series ideas (`studio/concepts.py`), episode pitches (`studio/storyteller.py`), the formats
> (`studio/formats.py`), the 57 places the 3D studio can build (plans 12 and 14)
> **Modules**: `studio/concepts.py`, `studio/storyteller.py`, `studio/formats.py`, `web/index.html`
> **Estimated effort**: about 3–4 days

---

## 1. What you see

When the AI suggests a new series, or the next episode, the ideas keep coming back to the same kind of thing:
jungle and village animal stories. You want ideas of every kind: futuristic, AI and robots, today's world (cities,
schools, technology), current affairs, space, sports, mystery, comedy and more. Each idea should also move through
several different places.

## 2. Why it happens (checked in the code)

| Where | What it does today | Why the ideas stay "jungle" |
|---|---|---|
| **Series ideas** (New 3D Series → Ideas, More ideas, Suggest whole series) — `concepts.suggest` | Asks the AI for 4 ideas "for the format", with the format's example topics | For 3D Kids Cartoon the only examples are "farm animals, rescue trucks, space critters, dinosaurs", with a kids' tone. Nothing asks for different worlds or kinds of story, so the AI plays safe with animals and forests. **More ideas** asks the same question again, so it gets more of the same. |
| **Built-in ideas** (shown when no AI answers) — `storyteller.get_market_trends` | 5 fixed ideas for India | Panchatantra forest, sky kingdom, toy inventors, palace mysteries, bedtime: mostly the same fairy-tale and nature world. |
| **Next episode pitches** — `storyteller.pitch_next_episodes` | 3 pitches, one per angle: "adventure", "mystery", "new character" | Every pitch follows the series' genre, so a jungle series gets three jungle pitches. Nothing asks one of them to go somewhere new. |
| **Formats** — `formats.py` | 22 formats | Many have no example topics. There's no 3D format for **AI and technology**, **current affairs / news for kids** or a **future-city cartoon**. "Sci-Fi Cinematic" exists, but it's a photo-style format, not one the 3D studio makes. |
| **Places** | The 3D studio now builds 57 places (city, future city, airport, ship, mall, sky world…) | The idea writers aren't told about these places, so their ideas don't use them. |

## 3. The plan

### A. Ideas from many different worlds (series ideas)
- **A list of worlds** the idea writer must spread its ideas across:
  - jungle and village;
  - modern city and everyday life (home, school, market, mall);
  - **futuristic and high-tech** (future city, flying cars, smart homes);
  - **AI and robots**;
  - space;
  - ocean, pirates and travel;
  - sky and fantasy kingdoms;
  - history and mythology;
  - sports;
  - mystery and detective;
  - comedy;
  - learning and facts;
  - **current affairs** (kid-safe, see F).
- **The variety rule:** in one batch of ideas, no two ideas come from the same world, and at most one is set in a
  jungle or forest.
- **"More ideas" brings new worlds:** the page remembers which worlds you've already been shown, and the next batch
  comes from the others.
- **A check before showing ideas:** if the AI still sends two ideas from the same world, it's asked once more for
  a replacement, or the repeat is dropped.

### B. Every idea comes with its places
- Each idea lists the 3–5 main places its stories move through, chosen from the places the 3D studio can actually
  build (future city, airport, lab, school, market, ship…).
- The idea card shows them: "📍 Places: Future city · Airport · Robot lab".
- When you press **Use This Blueprint**, those places are saved in the series' Location Vault, so episodes use
  them from the start.

### C. A "World / Theme" choice in New 3D Series
A picker next to Video Format:
- **Any — surprise me** (the default: a mix of worlds);
- Futuristic & AI;
- Today's world (city, school, family, technology);
- Current affairs (kid-safe);
- Jungle & village;
- Fantasy & mythology;
- Space;
- Sports;
- Mystery & detective;
- Comedy.

Ideas, More ideas and Suggest whole series all follow the choice. With **Any**, every batch is a mix.

### D. Next episode pitches that travel
- The 3 pitches each happen somewhere different, and **at least one takes the cast somewhere new**: the city, the
  future, space, the sea. A jungle family can visit a high-tech city and still be the same characters.
- The angles become broader and rotate between episodes. Today they are always adventure, mystery and new
  character. They become adventure, mystery, comedy, "learn something", "journey to a new place", "a sci-fi or
  future twist", "a festival or event", "a new character".
- Each pitch also lists its places, as in B.

### E. More built-in ideas (when no AI answers)
- About 30 built-in ideas instead of 5, spread over all the worlds in A, shown in a random mix.
- Some examples: "Robo-Raju: the AI helper who wants to be human", "Metro City 2050", "The Smart Village", "Chhotu
  in Space Camp", "The Cricket Robot", "Mystery at the Mall", "The Ocean Cleaners", "Time-Travel Tiffin Box".

### F. Current affairs (kid-safe)
- Stories inspired by what's happening in the world, told for children: AI tools, space missions, climate and
  clean-up drives, big sports events, new inventions, festivals.
- **No politics, wars, crime or tragedies**, and no real politicians or celebrities by name.
- The AI's own knowledge stops at its last update. **Optionally**, Gemini can first look up this week's topics
  with Google Search, so ideas are about real recent events (see decision 2).

### G. New formats the 3D studio can make
- **AI & Tech Stories (3D)**: robots, AI helpers, gadgets; lessons about technology.
- **Kids News Recap (3D)**: a cast explaining a current event simply, like a mini news show.
- **Future City Cartoon (3D)**: everyday adventures in a high-tech city.
- Every existing format gets example topics, so none has empty examples.

### I. Unbounded Idea Generation, Cross-Series Memory & Era Mashups (`concepts.py`)
- **Cross-Series Anti-Repetition:** Pass the user's **existing series titles & genres** into `concepts._from_ai()` so a new series never repeats worlds already in the library.
- **Era × World Mashup Matrix:** Explicitly allow and encourage bold combinations — **Past + Future (Time Travel)**, **Robots in Ancient Temples**, **Cyberpunk CID Detective**, **Cricket Tournament in 2050**, **Hospital / Medical Drama**, **Heist / Survival**, **Historical Empires** — not just standard kids' fables.
- **Full Series Context Everywhere:**
  - `suggest_locations()` receives `series.brief`, `logline`, and recent `episodes` summaries (and its built-in fallback includes `future_city`, `space_station`, `stadium`, `lab`, `airport`, `pirate_cove`, `city_street` instead of only villages/jungles).
  - `suggest_scene_prompts()` receives `episode.synopsis`, `prev_scene.setting`, and `next_scene.setting` so every scene prompt bridges the episode arc.

### J. Deep Genre Scripting, Continuity & Authentic Dialogue (`storyteller.py` + `memory.py`)
To eliminate generic "let's find out!" filler dialogue and make specialized series (like **Cricket Tournaments**, **CID / Crime Investigation**, **Thrillers**, **Sci-Fi**, **Historical Drama**) feel authentic and gripping:
1. **Episode-to-Episode Continuity Ledger (`series.json`):**
   - Track structured continuity state across episodes: `open_threads` (unsolved clues, injured player, traitor suspect), `rivalries`, `tournament_standings` / `case_files`, and `last_ending_beat`.
   - `pitch_next_episodes()` and `generate_episode_script()` must **directly pick up and pay off** the exact cliffhanger/ending from the previous episode (not just mention it in passing).
2. **Domain-Specific Dialogue & Tension Rules (`storyteller.py`):**
   - **Cricket / Sports Tournament:** Tactical dressing-room debates, yorker/spin strategy, scoreboard pressure, rivalry banter, commentary tension, knockout stakes, and post-match twists.
   - **CID / Detective / Crime:** Forensic evidence analysis, suspect alibis & contradictions, interrogation pressure, red herrings, sharp deductive dialogue (no generic "let's look around" filler), and dramatic twist reveals.
   - **Sci-Fi / Thriller / Drama:** High-stakes moral dilemmas, technical/logical problem-solving, subtext, and sharp character-specific voices (e.g. a cynical inspector vs. an impulsive rookie vs. a calm strategist).
3. **Anti-Generic Dialogue Gate:**
   - Instruct Gemini to write **subtext, conflict, stakes, and domain vocabulary** matching the format and audience (e.g., adult/teen thrillers & sports dramas get mature, sharp dialogue — never kids-cartoon phrasing).

### H. Tests
- **Variety:** a batch of ideas spans different worlds, at most one jungle idea, and "More ideas" brings new
  worlds.
- **Places:** every idea lists places the 3D studio can build.
- **The World choice:** "Futuristic & AI" gives future and technology ideas; "Any" gives a mix.
- **Pitches:** the 3 pitches are in different places and one goes somewhere new.
- **Current affairs:** the safety rules are in the prompt (no politics or tragedies).

## 4. What changes for you

- **New 3D Series → Ideas:** a mix like "Robo-Raju (AI & robots)", "Metro City 2050 (futuristic)", "Gully Cricket
  Stars (sports)" and "Mystery at the Mall (mystery)", each with its places, instead of four forest stories.
- **With a World chosen** (for example "Futuristic & AI"), all ideas stay in that world.
- **Next-episode pitches** take your cast to new places, while keeping the story continuing.

## 5. Order and effort

| Step | Effort |
|---|---|
| A + B: variety rule, worlds and places in series ideas | 1 day |
| C: the World / Theme picker | ½ day |
| D: pitches that travel, broader angles | ½ day |
| E: 30 built-in ideas | ½ day |
| F: current affairs (with or without the live search) | ½–1 day |
| G: three new formats, examples for all formats | ½ day |
| H: tests | with each step |

## 6. Decisions for the owner

1. **Default World:** "Any — surprise me" (a mix every time), as recommended? Or a different default?
2. **Current affairs:** use Gemini with Google Search to find this week's real topics (more up to date, but each
   search counts against your Gemini quota), or only the AI's own knowledge (free, but a few months old)?
3. **New formats:** add the three in G (AI & Tech Stories, Kids News Recap, Future City Cartoon)?
4. **Topics to keep out:** politics, wars, crime and tragedies are always kept out. Anything else to keep out
   (religion-sensitive topics, specific brands)?

---

## 7. Audit vs. Codebase Reality

- **Status**: **Built** (30 November 2026). Owner's decisions taken as recommended: default World "Any" (the recipe's
  **Mixed**), current affairs from the AI's own knowledge (no live search), the three new formats added, topics kept
  out: politics, wars, crime, tragedies, disasters with victims, religion-sensitive topics, brands and real people by name.

| Part | Built as |
| :--- | :--- |
| A. Worlds and the variety rule | `concepts.suggest`: 13 worlds (`recipes.WORLDS`), no two ideas from one world, at most one jungle/village; a batch that breaks it is asked once more; repeats and repeated titles dropped |
| B. Places per idea | every idea has `world` and `places` (set kits only); **Use This Blueprint** puts them in the Location Vault |
| C. World / Theme choice | the recipe's **World** row in New 3D Series (plan 16); ideas follow it |
| D. Pitches that travel | `storyteller.pitch_angles`: the format's/genre's angle, a rotating broad one, and always `journey_to_a_new_place` (outside the show's world and places it has been); `places` per pitch; the first pitch pays off the last hook |
| E. Built-in ideas | 30 (`concepts.BUILTIN`), every world, each with places and a cast of four, chosen by the recipe; "More ideas" brings unseen worlds |
| F. Current affairs | `recipes.CURRENT_AFFAIRS_RULE` in every idea prompt and in Kids News shows; no live search (decision 2) |
| G. New formats | AI & Tech Stories, Kids News Recap, Future City Cartoon; example topics for all 25 formats |
| I. No repeats, full context | the owner's other shows are given to the idea writer; place suggestions get the recipe, the show's idea and recent episodes; character suggestions get the recipe |
| J. Deep genre writing, continuity | genre rules (detective, sports, sci-fi, drama) and grown-up dialogue rules in `recipes.brief`; scripts return `story_threads` (open threads, rivalries, standings), kept per episode and given to the next pitches and scripts (no extra AI call) |
| Pitches kept and richer (1 December, after review) | each pitch is a story plan (`story`, `roles`, 3-5 `places`, an `outline` of 6-8 moments) that the script writer follows in order; pitches are kept as numbered sets of the show in `pitches.json` (`studio/pitch_store.py`): ✨ Get 3 more ideas (Set N) adds a set, sets can be switched, edited and deleted, the set an episode was made from turns green and every set stays |
| Ideas carry their recipe | each idea (AI or built-in) has its whole recipe; Use This Blueprint and AI Suggest Whole Series set the recipe rows from it; ideas are fetched only on Get ideas or More ideas; a batch is always full (several ideas per chosen world when needed) |
| Length per set | each set keeps the episode length it was made for (scenes × pacing); the outline is planned for it; choosing the set brings the length back |
| New Show places and 📋 Copy AI prompt (3 December) | the Initial Places box (Name (kind of place)), filled by Use This Blueprint and Build series from this, saved and designed on Create; 📋 Copy AI prompt gives a free AI a ready-made prompt (`prompt_templates/series_brief.{hi,en}.txt`, a copy in the data folder's `prompts/` overrides it) |
| 📚 Story plan (3 December) | `series.planned_episodes` `[{num, title, premise, full, used}]` shown as Story 1, 2, 3…; `studio/episode_plan.py`: `episode_prompt` (the whole show for a free AI), `read_pasted` (a pasted answer read with no AI call), `write_episode` (else one AI call via `usage.studio_call`), `merge`, `marks` (what became of each story: `scripts`, `making_ep`, `made_ep`, worked out from Script Review and the episodes' `script.json` `_source.plan`, never stored); 🎧 Listen through `/api/series/{id}/plan-voice` (free voice, streamed, kept). 4 December: stories wait in their order (the one up next is the first not made into an episode), the episode number is the real next one (`next_ep`), locks for scripted / made stories, 📄 Open script |
| H. Tests | `tests/test_recipes.py` (212 checks; Story plan checks added 3 December, next-episode and story-order checks 4 December) |

Not built: scene-prompt suggestions given the neighbouring scenes (part of I); a live news search (decision 2).

## Local Enhancement Scope (Full Animated Series)

1. **Automated Continuity Ledger Extraction**: After each episode finishes, extract `open_threads`, `rivalries`, `standings`/`clues`, and character state into `series.json` so `pitch_next_episodes()` and `generate_episode_script()` remain deeply contextual across long seasons.
2. **Local 3D-Asset Capability Validation**: Cross-check generated pitch settings and creatures against `sets.KITS` and `characters.ANIMALS` before presenting idea cards so every suggested series is 100% renderable offline on the 3D engine.
