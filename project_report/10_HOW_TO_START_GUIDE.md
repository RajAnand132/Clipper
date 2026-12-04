# 10 — How to Start: From a New Show to an Approved Episode

This guide walks through every step **before production**: making a show, getting episode ideas, writing the script, checking it, and approving it. It describes how PeakCut works **today**. When the process changes, this guide is updated to match. See [Changes to the process](#changes-to-the-process) at the end.

---

## The whole path at a glance

```mermaid
flowchart TD
    A["🏠 Dashboard"] --> B["➕ New Show"]
    B --> C{"How do you want to start?"}
    C -->|"Your own idea"| D["✍️ Paste your idea<br/>→ Build series from this"]
    C -->|"AI ideas"| E["🔥 Get ideas<br/>→ Use This Blueprint"]
    C -->|"Fill it in yourself"| F["📋 Franchise Blueprint form"]
    D --> G["🧪 Check the Show Recipe<br/>(6 choices)"]
    E --> G
    F --> G
    G --> H["🚀 Create Show & Open Studio"]
    H --> I["🎭 Check Character Vault<br/>looks · voices · names"]
    I --> J["📏 Set episode length & cast"]
    J --> K["💡 Generate AI Episode Pitches"]
    K --> L{"Pick a pitch<br/>or type your own idea"}
    L --> M["✍️ Write N-Scene Script"]
    M --> N["🎬 Acting is written<br/>scene by scene"]
    N --> O["📝 Script Review<br/>edit · preview · fix"]
    O --> P{"✓ Ready to make?"}
    P -->|"Not yet"| O
    P -->|"Yes"| Q["🚀 Approve & Start Full Production"]
```

**The shortest path:**
1. New Show.
2. Pick a market, then use your own idea or an AI blueprint.
3. Adjust the recipe.
4. Create.
5. Check the voices and looks in the Character Vault.
6. Set the episode length and cast.
7. Generate Pitches and pick one, or use your own episode plan (Step 3b: grow each idea with a free AI or PeakCut's AI).
8. Write Script.
9. Wait for **"✓ Ready to make"**, then review and edit.
10. Approve.

---

## Step 1 — The "New Show" window

Everything chosen here is **saved with the show**, and every episode after follows it.

```mermaid
flowchart LR
    M["🌍 Market"] --> F["📋 Blueprint form"]
    O["✍️ Own idea"] -->|"AI fills the form"| F
    I["🔥 Ideas"] -->|"Use This Blueprint"| F
    F --> R["🧪 Show Recipe"]
    R --> C["🚀 Create"]
```

### 1.1 Market: India · US & Global · Japan · UK

| Market | Starting language | What the AI aims for |
|---|---|---|
| **India** | Hindi | Indian names, villages, cities, festivals, mythology |
| **US & Global** | English | American names and places |
| **Japan** | English | Anime-friendly ideas |
| **UK** | English | British towns and countryside |

**What you get:** ideas, titles and casts that fit that country.

### 1.2 ✍️ Start from your own idea

- Paste anything in any language: a story, a list of characters, or a rough concept.
- Press **Build series from this**.
- The AI fills in the **whole form**: format, title, genre, language, look, every character and the **locations** (Initial Places box), plus the story of Episode 1.
- **Needs** a working AI key. There's no built-in fallback for this one.
- **What you get:** a filled form. Check it, change anything, then create.

#### What happens when you press "Build series from this"

```mermaid
flowchart TD
    T["📋 Your pasted text<br/>(first 9,000 characters are read)"] --> AI["🤖 One AI request<br/>reads it like a producer"]
    AI --> F1["Video format<br/>(fills aspect ratio + look)"]
    AI --> F2["🧪 Show Recipe<br/>genre · worlds · flavour · audience · look · telling"]
    AI --> F3["Title · genre words · language · Visual Style DNA"]
    AI --> F4["Cast box: Name (what they are)<br/>+ hidden: 3D look words and personality, up to 12"]
    AI --> F5["Episode 1: title + story<br/>(held until the show is created)"]
    AI --> F6["📍 Initial Places box: Name (what kind of place)<br/>every location your text names (or 3-4 that fit)<br/>each on a 3D set of the show's World"]
    F1 & F2 & F3 & F4 & F6 --> C["🚀 You check, then Create"]
    C --> S1["Your whole text is saved with the show<br/>first 4,000 characters go into EVERY pitch and script"]
    C --> S2["Pitches tab opens:<br/>Episode 1 is already in the 'your own idea' box<br/>and its cast is ticked"]
    F5 --> S2
    S2 --> W["Set episode length → Write N-Scene Script"]
```

**What is NOT filled from your text (set these yourself):**
- **Story continuity** (episodes follow each other, or standalone).
- **Locations:** the places your text names fill the **Initial Places** box (stage 3). When you press **Create**, they're saved into the show's **Locations** tab (stage 4), each on a 3D set and with what it's like. Within a minute each is designed (what stands there) and gets its picture, so the first script already uses them as you described.

**Keep in mind:**
- The AI **reads and rewrites** your text into the form; it doesn't copy it word for word. Check every field before Create.
- In the cast box, keep each `(what they are)` exactly as it was filled. If you change it, that character loses the detailed 3D look the AI read from your text and gets a plain one.
- Write each character's **look in English with colours tied to clothes**. The 3D character is built from these words.

#### A ready-made prompt for ChatGPT, Gemini or any other AI

Press **📋 Copy AI prompt** at the bottom-left of **Start from your own idea** (next to **Build series from this**). For **India** there are two buttons, **हिंदी** and **English** (the English one still asks for a show for India); **US, Japan and UK** get the English one. Paste it into ChatGPT, Gemini or any other AI. Your own idea is optional (a few words, or leave it empty). The AI first suggests **5 different series ideas** with titles; answer with the number you like, and it writes the full plan for that one. Paste that plan into the box and press **Build series from this**. It asks for the parts in the order PeakCut reads them, using PeakCut's own choice names.

**The prompt is a file you can change:** PeakCut's own are `studio/prompt_templates/series_brief.hi.txt` and `series_brief.en.txt`. To use your own wording, put a file with the same name in the data folder's `prompts` folder; it is used instead. Words like `{{FORMATS}}` or `{{GENRES}}` are filled with PeakCut's current choices when you copy, so keep them in. (The English version is shown below, with the choice lists filled in.)

```text
You are a showrunner planning an animated YouTube series for India.
My idea (optional): <A FEW WORDS ABOUT WHAT YOU WANT, OR LEAVE THIS EMPTY AND LET THE AI CHOOSE>

STEP 1 - IDEAS: Suggest 5 different series ideas that fit India (and my idea, if I wrote one). For each:
  a catchy SERIES TITLE; the story idea in one line; the main characters in a few words; the kind of places it
  happens in. Make the 5 clearly different from each other (different worlds, feelings and kinds of heroes).
  Then stop and ask me which number I want.

STEP 2 - THE PLAN: When I answer with a number, write the full series plan for that idea. Write ONLY the plan in that
answer (no other ideas, no comments before or after it), because I will paste it as it is into my animation studio.
Use EXACTLY these headings, in plain text, no tables. Keep the whole plan under 3,800 characters.

SERIES TITLE:
LANGUAGE: (hi for Hindi or en for English. Write the episode story and personalities in this language.)
VIDEO FORMAT: (pick one: village_heroes, kids_3d, pixar_family, cartoon_2d, bedtime, ai_tech, kids_news, future_city,
  anime, pixel, claymation, horror, scary_narration, thriller, noir, history_doc, true_crime, explainer, mythology,
  scifi, fantasy, sports_drama, photoreal_drama, comedy, motivational)
SHOW RECIPE:
  Genre: (one of adventure, comedy, mystery, spooky, horror, fantasy, mythology, fable, scifi, robots, space, sports,
    school, festival, travel, bedtime, facts, news, history, drama, motivation)
  Worlds: (1-4 of village_jungle, city, future, space, sea, sky_fantasy, ancient_india, castle, school, home, spooky,
    sports, travel, or just "mixed")
  Flavour: (one of funny, heartwarming, exciting, spooky, calm, inspiring)
  Audience: (one of toddlers, kids, big_kids, family, teens, adults)
  Look: (one of real_film, bright_toon, storybook, dreamy, spooky_dark, noir, vintage, scifi_glow, pop)
  Telling: (one of dialogue, narrated, mixed)
LOGLINE: (one sentence)
VISUAL STYLE: (one line of comma-separated look words)

CHARACTERS: (3-8, never more than 12; every name different, and no two characters alike)
For each:
  Name: (in the show's language)
  What they are: (2-3 plain English words, e.g. "Young Girl", "Old Farmer", "Clever Monkey")
  Look: (8-16 English words, colours tied to clothes or fur, plus one thing they always carry,
    e.g. "young girl, yellow kurta, red dupatta, two braids, carries a green school bag")
  Personality: (one line)
  Voice: (e.g. "bright and fast", "slow deep elder")

PLACES: (3-5 places the show keeps coming back to)
For each:
  Name: (a short proper name, e.g. "Meera's House", "The Old Oak Tree", "Sunday Market")
  What kind of place: (2-4 plain words, e.g. "village home", "forest clearing")
  What stands there: (one line: the things you see there, and the time of day it is usually seen)

EPISODE 1:
  Title:
  Story: (beginning, middle, end in 8-12 short sentences; say WHERE each part happens and WHY they go from one
    place to the next; who is in each part; the problem, the funny or exciting moment, how it is solved,
    and a small hook for Episode 2)

LATER EPISODES: (5 one-line ideas for Episodes 2-6)

SERIES RULES: (3-5 lines: what always happens, what never happens, running jokes, the lesson style)
```

**Why it is built like this:**
- **The headings match what PeakCut reads**, so nothing lands in the wrong field.
- **Under 3,800 characters**, because only the first 4,000 go into every later pitch and script. Everything in this answer then reaches every episode.
- **Choice names are PeakCut's own**, so the recipe is picked exactly instead of guessed.
- **PLACES** now also fill the **Initial Places** box (stage 3). **LATER EPISODES and SERIES RULES** don't fill fields, but every pitch and script follows them.

### 1.3 Franchise Blueprint (left side)

| Option | What it controls |
|---|---|
| **Video format** (horror, anime, kids 3D…) | A preset. Picking one fills in the recipe, the look, the aspect ratio and the genre words. |
| **Title**, with **Suggest** | The AI suggests titles that fit the format and the cast. |
| **🧪 Show Recipe** | **The most important part.** See 1.4. |
| **Genre words** | Only the label on the show's card. The engine follows the recipe instead. |
| **Primary language** | The language every line is written and spoken in. |
| **Initial cast seed**, with **Suggest cast** | Written as `Name (what they are)`, e.g. *Meera (Young Girl)*. Each one becomes a 3D character with a portrait and a voice. |
| **Aspect ratio** | 16:9 for YouTube episodes, 9:16 for Shorts and Reels. |
| **Story continuity** | **Episodes follow each other:** each episode picks up the last one's ending. **Standalone:** each one is a fresh, complete adventure. |
| **Fine-tune: Visual Style DNA** | Only for AI-drawn pictures. The 3D studio uses the recipe's Look instead. |
| **AI Suggest Whole Series** | Fills in the title, genre, look and cast in one click. |

### 1.4 🧪 The Show Recipe: 6 choices

```mermaid
mindmap
  root(("🧪 Show Recipe"))
    Genre
      story beats
      pitch kinds
      music theme
      special rules
    World
      places ideas and scripts use
      mixed = travels everywhere
    Flavour
      jokes
      music
      reactions
    Audience
      words and pace
      voice speed
      body proportions
    Look
      picture finish
      colour
      caption style
    Telling
      dialogue
      narrated
      mixed
```

| Choice | Options | What it changes |
|---|---|---|
| **Genre** | 21 (adventure, comedy, mystery, spooky, sports…) | How each story is built, the kinds of pitches, the tone and the music theme. Some genres add rules; mystery, for example, needs real clues, suspects and a red herring. |
| **World** | 14 (village & jungle, city, space, sea…, or **mixed**) | The places the ideas, pitches and scripts can use. |
| **Flavour** | 6 (funny, heartwarming, exciting, spooky, calm, inspiring) | The style of the jokes, the music and how characters react. |
| **Audience** | 6 (toddlers to adults) | Word choice, sentence length, pace, voice speed and the characters' body proportions. |
| **Look** | 9 (real film, bright toon, storybook, noir…) | The picture finish, colour and caption style. |
| **Telling** | 3 (dialogue, narrated, mixed) | Whether a narrator tells the story, the characters talk, or both. |

- **🎲 Surprise me** gives a random set of choices that fit together.
- Pairs that don't fit, like *spooky* for *toddlers*, are greyed out.

### 1.5 🔥 Ideas (right side)

- **Get ideas** and **More ideas** each make **one AI request**.
- You get **4 whole-series ideas** spread over different worlds, so you won't get 4 jungle ideas. "More ideas" brings worlds you haven't seen yet.
- With no AI key, the ideas come from built-in lists that still match your format.
- **⚡ Use This Blueprint** fills the form from that idea, including its places.

### 1.6 🚀 Create Show & Open Studio

```mermaid
sequenceDiagram
    participant You
    participant PeakCut
    You->>PeakCut: Create Show & Open Studio
    PeakCut->>PeakCut: Give every character a clearly different voice<br/>(the narrator's voice counts as taken)
    PeakCut->>PeakCut: AI designer gives each character a 3D look
    PeakCut->>PeakCut: Save the idea's places as Locations
    PeakCut->>PeakCut: Draw a portrait for each character
    PeakCut->>PeakCut: Save recipe, continuity and look
    PeakCut-->>You: The show's studio opens
```

---

## Step 2 — The show's lasting parts (studio tabs)

Every episode builds from these. You can change them at any time.

| Tab | What you can do |
|---|---|
| **🎭 Character Vault** | Change a look ("3D Visual DNA" text → **New look**), the picture, the voice (speed, pitch, **Listen**, **Save voice**), the **English and Hindi name** (🏷️ Name → **Save name**), or **delete** the character (trash button). |
| **📍 Locations** | The show's places, kept so a place looks the same in every episode. You can add or delete them, or let the AI suggest them. |
| **🧸 Things** | Objects the stories use, kept so a "magic lamp" always looks the same. |
| **🎵 Music** | The show's tune instrument, plus mood tracks you can turn off, move or add. |

> **Tip:** before your first episode, press **Listen** on every character. No two voices may sound the same.

---

## Step 3 — 💡 AI Pitches (the episode idea)

```mermaid
flowchart TD
    L["📏 Episode length<br/>quick pick · scenes 3–25 · pacing"] --> G
    C["👥 Cast for this episode<br/>tick who must appear"] --> G
    N["☑ Let the AI introduce<br/>a new character"] --> G
    G["💡 Generate AI Episode Pitches"] --> P["3 pitches"]
    P --> P1["Pitch 1<br/>pays off the last cliffhanger*"]
    P --> P2["Pitch 2<br/>a different story shape"]
    P --> P3["Pitch 3<br/>takes the cast somewhere new"]
    P1 & P2 & P3 --> K["Pitch Set is kept<br/>Refresh adds a new set beside it"]
```

\* Only when **Episodes follow each other** is set.

**Before you generate:**
- **Episode length:** pick Short (45 s) to Feature (20 min), or set the number of scenes (3–25) and the scene pacing (~10 s to ~2 min). For example, 12 scenes × 60 s ≈ 12 minutes.
- **Cast:** tick who must appear. If you tick nobody, the AI picks from the Vault. **New character** makes one now.
- **"Let the AI introduce a new character":** the script may add one. It's saved to the Vault with a look and its own voice.

**What you get:** 3 pitches, each listing 2–4 places.
- They use story shapes not used in the latest episodes.
- They respect the show's past episodes and open endings.

**Managing pitches:**
- **✨ Get 3 more ideas (Set N)** never replaces a set; it adds a new one beside the old ones. It appears at the top once a set exists; before that, the only button is the one in the middle.
- You can edit a pitch's title, story or hook.
- Deleting a set also removes any character it brought in for an episode that was never made.
- You can type **your own idea** instead and press **Write N-Scene Script**.
- Your own stories for coming episodes live in **📚 Story plan**, just above the idea box. See Step 3b.

---

## Step 3b — 📚 Story plan (your own stories, with a free AI or PeakCut's AI)

The plan holds **stories**, numbered **Story 1, 2, 3…** (like Set 1, Set 2 for the AI's pitches). A story becomes **Episode N** only once its script is written and the episode is made; then its row shows **✅ Episode N**.

**Story numbers are the stories' order, not episode numbers.** The story **up next** is the first one not made into an episode yet. If an episode is made from an AI pitch instead, your stories don't move or get skipped: the same story stays up next, now for the following episode. The header says it plainly, e.g. **Story 1 is up next, for Episode 2**.

**The episode number is always the real next one:** it counts the episodes already made **and** the ones being made or waiting in the 🌙 Queue. So while Episode 1 renders, everything (the AI Pitches heading, the cast, the idea box, the script cards, the Story plan) already says **Episode 2**.

The AI pitches are one way to get the next episode's story. The other way is **your own plan**: a list of episode ideas kept with the show, which you grow into whole stories one by one. You can write them with a **free AI** (ChatGPT, Gemini…) by copying a ready-made prompt, or with **PeakCut's own AI** in one click. Either way, the story fits your show, because the prompt carries the whole show with it.

### Why use a free AI?

| | 📋 Free AI (Copy AI prompt) | ✨ PeakCut's AI (Build) |
|---|---|---|
| **Cost** | Free: nothing is spent on your AI account | One AI request per story (about 3–8k tokens) |
| **Control** | You can talk with it, ask for changes, try again, until you like it | One answer; change it by hand, or press Build again |
| **Knows the show?** | Yes: the prompt includes everything (see below) | Yes: the same show details |
| **Steps** | Copy → paste into the AI → copy its answer → paste back → Build | Type a few words (or nothing) → Build |

PeakCut's own AI is still used for the **script** (Step 4) and production. Only the *story* can come from outside.

### The whole flow, from the first episode to production

```mermaid
flowchart TD
    A["➕ New Show<br/>📋 Copy AI prompt → free AI writes the plan<br/>✨ Build series from this"] --> B["🚀 Create<br/>Episode 1 = 📖 full story<br/>Episodes 2–6 = 💭 short ideas"]
    B --> C["📚 Story plan<br/>(AI Pitches tab)"]
    C --> D{"Is the next episode<br/>a full story?"}
    D -->|"💭 short idea"| E["✍️ Write the full story<br/>(pop-up: the short idea is in the idea box)"]
    E --> F{"Which AI?"}
    F -->|"Free"| G["📋 Copy AI prompt → ChatGPT / Gemini<br/>→ paste its answer → 📥 Read the pasted answer<br/>(no AI call)"]
    F -->|"PeakCut's"| H["✨ Write it with PeakCut's AI<br/>(one AI call)"]
    G & H --> I["Title + full story filled in<br/>edit → 💾 Save"]
    I --> J["📖 full story"]
    D -->|"📖 full story"| J
    J --> K["📥 Use this → the idea box<br/>✍️ Write this script"]
    K --> L["📝 Script Review → 🚀 Production"]
    L --> M["🎞️ Episode made: ✅ in the plan<br/>its summary feeds the next prompt"]
    M --> C
    C -->|"Ideas run out"| N["➕ Add a story<br/>(the next free number)"]
    N --> F
```

**Step by step:**

1. **Make the show** (Step 1.2). The free AI's plan has Episode 1 as a whole story and Episodes 2–6 as one-line ideas. At **Create** they're all saved in the plan: Episode 1 as **📖 full story**, the others as **💭 short idea**.
2. **Episode 1.** The idea box (**Or Enter Your Custom Seed Idea**) is labelled **📝 From your plan · Story 1 → Episode 1** and already holds its story; it has the one **✍️ Write this script** button. Press **✍️ Write this script**, then review and produce it as usual (Steps 4–6).
3. **Episode 2: grow the short idea.** In the plan, press **✍️ Write the full story** on Episode 2. The pop-up opens with the short idea in the **✍️ Your own idea** box (add or change words if you like). Then either:
   - **📋 Copy AI prompt.** Paste it into ChatGPT, Gemini or another AI. Copy its whole answer, paste it into the idea box, and press **📥 Read the pasted answer (no AI call)**. PeakCut reads the title and story itself, with **no AI call**, and keeps what happens. If you asked the free AI for several episodes, each goes into the plan under its own number.
   - Or type a few words (or nothing) and press **✨ Write it with PeakCut's AI** (one AI call). The button changes its name by itself as you type or paste, so you always see which one will happen.
   
   The **Title** and **The story** fill in. Change what you like, then **💾 Save**. The short idea is replaced by the full story (📖).
4. **📥 Use this** puts the story in the idea box (**Or Enter Your Custom Seed Idea**) and scrolls to it. Press **✍️ Write this script**. When the next episode's story is full, the box already holds it, even after the browser was closed.
   - **Use this on a later story** (e.g. Story 3 while Story 2 is up next) asks first, then **swaps** them: Story 3 moves up to Story 2, and Story 2 moves to Story 3. The ▶️ next row and the idea box all show the chosen story, and nothing is lost. A script already written from a story keeps following that story after the swap.
   - **While the story in the box already has its script** (waiting in Script Review, or being made), the box is read-only and ✍️ Write is greyed out, with a 🔒 note and a **📝 Open Script Review** (or **🎬 Production**) button. **📥 Use this** on another story opens them again.
5. **Keep going**: Episode 3, 4… the same way.
6. **When the ideas run out**, press **➕ Add a story**. The story number is already set to the next free one (after the last story in the list). Leave the idea box empty and the free AI first suggests 5 ideas to pick from, or type a few words and it writes from them.

**Tip:** grow an episode's story **after** the one before it is made. The prompt then has what *really* happened (the made episode's summary and what it left open), not only the plan, so each episode follows on better. The pop-up reminds you when you're writing ahead.

### What the prompt carries (so the free AI knows your show)

- The show's name, language, and whether episodes follow each other or stand alone
- **The show's own plan and rules**: the text you pasted at New Show
- **Every character** with their exact name, what they are, their look (colours, clothes, what they carry) and personality
- **The places** the show goes back to, what each is like and what stands there
- **The episodes already made**: title, summary and what each left open
- **The plan around this episode**: the ideas before it (to follow on from) and after it (to lead towards, without using them up)
- **Your idea** for this episode, or "(empty)": then it suggests 5 ideas first
- A fixed answer shape (**EPISODE N / Title / Story** in 8–12 sentences: the places, who is in each part, the problem, the fun moment, the ending and a small hook), so PeakCut can read the answer back reliably

A Hindi show gets the prompt in Hindi; other shows get it in English. The prompt text is in `studio/prompt_templates/episode_story.en.txt` and `.hi.txt`. To use your own wording, put a copy in your data folder at `prompts/episode_story.en.txt` (or `.hi.txt`); your copy wins. `{{NUM}}`, `{{IDEA}}`, `{{SHOW}}`, `{{LANGUAGE}}` and `{{NEXT}}` are filled in.

**Several episodes at once:** if you ask the free AI for Episodes 7, 8 and 9 and paste all three, **📥 Read the pasted answer** opens a review step, **📥 N stories found in your paste**. Nothing is saved until you press **💾 Save**. Each episode shows its number (which you can change) and what saving it would do:

| Mark | Meaning |
|---|---|
| 🆕 New | No idea is planned for this number yet |
| ⚠️ Replaces your Story N "…" | Saving replaces the story already planned for that number |
| ⛔ Story N is already made | An episode was made (or is being made) from that story: pick another number (Save is locked until you do) |
| ⛔ Two episodes have number N | The paste has the same number twice: change one (Save is locked) |

**➡️ Move clashes to free numbers** gives every ⚠️ and ⛔ episode the next free number, so nothing already planned is replaced.

**One episode written for another number** (the answer says EPISODE 9 but the pop-up is for 8): when the pop-up's number can be changed and 9 is free, it switches to 9. Otherwise it stays, and a ⚠️ note under **Story number** says so. Nothing happens silently.

### The plan list

Every row has the same four buttons in the same places, so the rows stay lined up.

| Mark | Meaning | Buttons |
|---|---|---|
| ✅ Episode N · made | The episode is made from this story | 🎧 Listen · **✅ Made** · ✏️ Edit · 🗑️ Remove, the last three greyed out (hover says why) |
| ⏳ Story N · in production | Its episode is being made | 🎧 Listen · **⏳ In production** · ✏️ Edit · 🗑️ Remove, the last three greyed out |
| ▶️ Story N · up next | The first story not made into an episode yet | as below |
| 🗓️ Story N · waiting | A story for later | as below |
| 💭 short idea | A one-line idea | **✍️ Write the full story** · ✏️ Edit · 🗑️ Remove |

Beside a story's 💭/📖 mark, a tag shows **what became of it** (like the Set 1, Set 2 chips of the AI pitches; worked out each time from the scripts and episodes, so it is always right):

| Tag | Meaning |
|---|---|
| 📝 Script written · Episode N | You pressed ✍️ Write this script: the script waits in Script Review (×2 when two were written). N is the episode it becomes when approved: the next free one. The **📄 Open script** pill beside it opens that script (the newest one) in Script Review |
| ⏳ Episode N · in production | Its script is approved and the episode is being made |
| ✅ Episode N | The episode was made from this story (the row is then called Episode N) |
| 📖 full story | A whole story, ready to script | **📥 Use this** · ✏️ Edit · 🗑️ Remove |

**🎧 Listen** (on every row, and **🎧 Listen to this story** in the pop-up): the narrator reads the story out in the show's language, with where it sits in the show. For example: "Story 3: Rain at the fair. It comes after Story 2, 'The crow's secret'. … Next comes Story 4, 'The banyan tree house'." (When the story before it was made into an episode, it says that episode: "It comes after Episode 2."; in Hindi "कहानी 3 … यह कहानी 2 के बाद आती है।") In the pop-up it reads what's in the boxes now, so you can hear a story before you save it. It uses only the show's free voice (text to speech, needs the internet): **no AI call**. A bar under the list has ⏸️ Pause and ⏹️ Stop, and a timeline: the time played, the story's length (marked ~ while the voice is still coming in, exact once it has all come) and a bar you can click to jump to a part (the pop-up has the same timeline under its Listen button); pressing a story's Listen again stops it. The voice starts after the first sentence (a second or two) and the rest is made while it plays (two pieces at a time: the free voice service sends nothing back when asked for many at once, and a piece that comes back empty is asked for again), so a long story doesn't make you wait. A story you've already heard is kept and plays again at once, even after a reload.

- **📥 Fill from my New Show plan** shows when the list is (nearly) empty, e.g. for shows made before the list existed. One AI request reads Episode 1 and the later ideas from the plan you pasted at New Show. It never invents episodes, and it leaves ideas already in the list as they are.
- A story an episode was made (or is being made) from stays as it is; a removed story asks first.
- **Paste the free AI's answer into the idea box and press ✨ Build** (best). If you paste it straight into **The story** and save, PeakCut still tidies it: the headings are taken out, and the answer's own title becomes the title.
- Everything is saved with the show (`series.json` → `planned_episodes`). Nothing is lost on a reload or a closed browser.

### What PeakCut does by itself

| Step | Built in |
|---|---|
| Create | Saves Episode 1 (full) and the later ideas (short) with the show |
| AI Pitches tab | Shows the next episode's planned story first, and puts it in the idea box |
| ✍️ Write this script | Marks the idea as used; the script gets the show's places, cast and the story so far |
| Episode made | The plan shows it ✅; its summary and open threads go into the next prompt |
| ✨ Build (PeakCut's AI) | Every AI request has an answer limit, one automatic retry, and waits at least 90 seconds before giving up |

---

## Step 4 — ✍️ The script is written

```mermaid
flowchart TD
    W["✍️ Write N-Scene Script<br/>(one AI request)"] --> CL["🧹 Clean-ups<br/>language · Hindi names · actions into brackets"]
    CL --> D["💾 Kept as a draft<br/>never overwrites an older one"]
    D --> A["🎬 Acting written in the background<br/>one scene at a time"]
    A --> OK{"Scene acting OK?"}
    OK -->|"Failed"| R["Up to 3 more tries"]
    R --> A
    OK -->|"Done"| RV["📝 Script Review"]
```

**Each scene gets:**
- **Lines:** who speaks, the emotion, sound effects, and stage directions in brackets `( … )`. The brackets are acted, not spoken.
- **Set:** place, type of place, time of day, weather and mood.
- A **music** mood, a **scene kind** (talk, action, comedy…) and a **visual prompt**.

**The whole episode gets:**
- A **showrunner's note**: why viewers will care, how it follows the last episode, and what it sets up next.
- **Story threads** for the next episodes.
- The **teaser scene** for the Short.
- A **length check** and a **variety check**.

**Rules the script must follow:**
- A character's lines are only the words they say aloud.
- The story travels through 3–5 places.
- Every change of place is set up and told. On screen it shows as a place or time card.
- An event, like a match, stays in one place.
- No line is repeated.

**Automatic clean-ups:**
- Every line is put into the show's language.
- In a Hindi show, names and stray English words are written in Hindi letters.
- Actions written into spoken words are moved into brackets.

**The acting**, written per scene, covers:
- what stands in the place;
- where everyone starts;
- who does what, from which word;
- the camera shot;
- who reacts.

---

## Step 5 — 📝 Script Review (your control)

| Action | What it does |
|---|---|
| **Edit** a line, visual prompt, or the place, time and weather chips | Your changes are saved to the draft straight away. |
| **✨ AI write this scene** | Rewrites one scene in its place, from the scenes before and after it (to improve a weak scene, or to bring in a cast member who has no lines). |
| **🗑️ Delete** a scene | Takes it out; the scenes after it are numbered again. |
| **👁 Preview** | A still picture of a scene's set and cast, ready in a few seconds. |
| **Suggest Prompt** | Visual prompt ideas from the AI. |
| **＋ Add acting / ↻ Retry** | Writes the acting for one scene, or retries all the missing ones. |
| **Re-write Script** | Writes the whole episode again and keeps it beside the current one. |
| **Episode title ideas** / **Listen** | Title suggestions, and a listen to the narration. |

Scenes are not added after a script is written (removed on 4 December: they always landed after the ending and broke
the story). For a longer or shorter episode, choose the number of scenes before writing, or press Re-write Script.


### The "✓ Ready to make" check

```mermaid
flowchart LR
    S1["Every scene has spoken lines"] --> G{"All true?"}
    S2["Every scene has finished acting"] --> G
    S3["Every scene has a visual prompt"] --> G
    S4["Every chosen cast member speaks<br/>(Hindi and English names count as one)"] --> G
    G -->|"Yes"| A["🔓 Approve unlocks"]
    G -->|"No"| B["🔒 Approve stays locked<br/>(the review says what's missing)"]
```

> ⚠️ If the script is very like an episode already made, you'll see a warning, because YouTube may treat it as reused content. The warning doesn't block you.

---

## Step 6 — 🚀 Approve & Start Full Production

```mermaid
sequenceDiagram
    participant You
    participant PeakCut
    You->>PeakCut: Approve & Start Full Production
    PeakCut->>PeakCut: Give the episode its number<br/>(after made + queued episodes)
    PeakCut->>PeakCut: Save the script into the episode's own folder<br/>(so a stopped episode can resume)
    PeakCut->>PeakCut: Take it out of the overnight queue if it was there
    PeakCut->>PeakCut: Check again that no two voices match
    PeakCut->>PeakCut: Start production
    PeakCut->>PeakCut: Clear the draft (the episode has its own copy now)
    PeakCut-->>You: Production progress and timer
```

- If you approve an episode again, only the scenes you changed are made again.

**Before the first scene: "Getting ready".** The first minutes of a new episode can go into preparation. The production panel lists each step as it happens, with a spinner and a timer, then ✅ and how long it took:

| Step | When it shows |
|---|---|
| Designing the new characters | A new character in the script (its 3D look, then its picture) |
| Adding new people to the Character Vault | Someone speaks who isn't in the Vault yet |
| Writing the missing acting | A scene still has no acting (which scene) |
| Drawing missing character pictures | A character has no picture yet |
| Checking the scenes and their places | Every episode |
| Designing the things in the scenes | New things the script names (x of y, with each name) |
| Learning new movements | Actions the studio can't do yet (x of y) |
| Designing new places | Places no set fits |

The header says **Getting ready before Scene 1**, and **Now:** names the step and the item. Once the scenes start, the list stays at the top, all ✅, so you can see where the time went.

**The narrator is never a character.** However a script spells it (Narrator, नैरेटर, नाररेटर, कथावाचक, सूत्रधार…), those lines are the narrator's voice; the name is never added to the Character Vault or put in a scene as a person.

---

## Common questions

| Question | Answer |
|---|---|
| Can I change the recipe after creating the show? | Yes: on the show's page press **✏️ Edit**, change the choices, then **Save recipe**. The next episodes follow the new choices; episodes already made stay as they are. |
| I lost a script I liked. | Every script not yet made is kept. The bar at the top of Script Review lists them; open the one you want. |
| Approve is greyed out. | Read the "Ready to make" check. Usually a scene's acting is still being written or has failed; press **↻ Retry**. |
| Two characters sound alike. | Character Vault → that character → change speed or pitch → **Listen** → **Save voice**. |
| A character has a duplicate (e.g. the same name in Hindi and English). | Rename one or delete it in the Character Vault. |

---

## Changes to the process

This section tracks changes to the steps above. When a change is made, the step it touches is updated and a row is added here.

| Date | Step | Change | Status |
|---|---|---|---|
| 2026-12-03 | Step 2 | Characters can be renamed (English and Hindi) and deleted | ✅ Done |
| 2026-12-03 | Step 4 | Place changes are set up and shown with a place or time card; no repeated lines | ✅ Done |
| 2026-12-03 | Step 1.3 | **Initial Places** box in the New Show form, written like the cast (Name (what kind of place)), with **Suggest places** (fits the World, cast and market; no AI: picks from the World) | 🧪 Stage 1 built, testing |
| 2026-12-03 | Step 1.1 | Stage 2: **Use This Blueprint** fills the Initial Places box with the idea's named home places (the idea card shows them) | 🧪 Stage 2 built, testing |
| 2026-12-03 | Step 1.2 | Stage 3: **Build series from this** reads every location your text names (or 3-4 that fit) into the Initial Places box, each on a 3D set of the show's World | 🧪 Stage 3 built, testing |
| 2026-12-03 | Step 1 → Step 2 | Stage 4: **Create** saves the Initial Places into the show's **Locations** tab: each on a 3D set (a place typed by hand gets the set its name points to) with what it's like. They count as your choice, so a script never moves them to another set. Right after Create, each place is **designed** in the background from what it's like (what stands there), then gets its 3D **picture** in Locations; the Create message says how many places were saved | 🧪 Stage 4 built, testing |
| 2026-12-03 | Steps 3–4 | Stage 5: every pitch and script gets each saved place with what it's like and what stands there, and is asked to set most scenes (3 in 4) there, with at most 2 new places. Every scene must name its place; a name written a little differently (Gullu's House = गुल्लू का घर) finds the same place. Script Review shows 📍 the saved place or 🆕 New place on each scene. Tried on a copy of a real show: all 6 scenes used its 4 places | 🧪 Stage 5 built, testing |
| 2026-12-03 | Step 1.2 | Stage 7: **📋 Copy AI prompt** button at the bottom-left of Start from your own idea: Hindi and English prompts for India, English for the other markets, kept in an editable file (your own copy in the data folder wins); its choice lists always match PeakCut's | 🧪 Stage 7 built, testing |
| 2026-12-03 | Steps 2–3 | **Your planned episodes are kept with the show:** Episode 1 and the plan's later episodes (Build reads them, never invents them) are saved at Create. The AI Pitches tab shows **📝 From your plan · Episode N** first with **✍️ Write this script**; the AI pitches stay as a second choice (**✨ Get AI pitches instead**). An idea you type in the idea box is kept too (when you leave the box or write), so a reload or a later visit never loses it | 🧪 Built, testing |
| 2026-12-03 | Step 3b | **📝 Your custom episode plan grows episode by episode:** each idea is 💭 short or 📖 full. **✍️ Write the full story** opens the pop-up with the short idea; **📋 Copy AI prompt** gives a free AI the whole show (characters, places, episodes made, the plan around it), and **✨ Build episode from this** reads its pasted answer (several episodes at once too) or writes it with PeakCut's AI. **📥 Use this** fills the idea box. **➕ Add an episode idea** starts at the next free number. Older shows: **📥 Fill from my New Show plan**. A made episode's unused idea can be moved to a later one | 🧪 Built, testing |
| 2026-12-03 | Step 3b | A free AI's pasted answer is **read by PeakCut itself, no AI call** (📥 Read the pasted answer); PeakCut's AI is used only for a few words or an empty box (✨ Write it with PeakCut's AI). **One** Write this script button: the idea box shows 📝 From your plan, no second card. **Use this** on a later episode swaps it up. A raw paste saved into The story is tidied | 🧪 Built, testing |
| 2026-12-03 | Step 3b | **Stories, not episodes:** the plan is now 📚 Story plan with Story 1, 2, 3…; only a made one shows ✅ Episode N. 🎧 Listen starts after the first sentence (two pieces at a time, an empty piece asked again), keeps a heard story, and has a timeline (time played, length, click to jump). The story pop-up is side by side (your idea on the left, title and story on the right). |
| 2026-12-03 | Step 3b | **A story shows what became of it**: 📝 Script written · Episode N → ⏳ Episode N · in production → ✅ Episode N, beside its 📖 mark, like the AI pitch sets. The script remembers its story (Story N) from ✍️ Write this script to the made episode. Copy buttons turn green ✅ Copied for a moment. |
| 2026-12-04 | Step 3b | **Story plan locks:** the idea box is read-only while its story already has a script; a story made or being made keeps its row with ✅ Made / ⏳ In production and Edit / Remove greyed out; **📄 Open script** beside the Script written tag | ✅ Done |
| 2026-12-04 | Step 3 | **One ideas button at a time:** the centre one before any ideas, then **✨ Get 3 more ideas (Set N)** at the top (was Refresh AI Ideas) | ✅ Done |
| 2026-12-04 | Steps 3–6 | **One next-episode number everywhere** (counts the episodes being made and queued); **stories wait in their order**: the one up next is the first not made into an episode, so an episode made from an AI pitch no longer leaves a story "not used" (➡️ Keep for later removed) | ✅ Done |
| 2026-12-04 | Step 5 | Adding scenes after a script is written was removed (it landed after the ending); ✨ AI Write Scene fixed: keeps its scene name, lines and prompt, a courtyard is outdoors, the place pickers get proper values, a new character's lines are theirs | ✅ Done |
| 2026-12-04 | Step 6 | **Getting ready** list before the first scene; the narrator is never taken for a character | ✅ Done |
| 2026-12-04 | Steps 3b, 5 | **Story plan numbered with no gaps** (a story removed: the ones after it move up; added under a far number: it takes the next one; made stories and their scripts keep theirs). **Take 2, 3… go a different way**: the AI is told the takes before it (and ✨ Re-write Script the one it rewrites); the card says "told differently from Take 1", and a plan story's script shows 📚 Story N · Take 2 | ✅ Done |
| 2026-12-04 | Step 6 | **Resume reuses Getting ready**: the steps finished before come back from the episode's `prep.json` as ♻️ Reused from before; a thing, movement or place the AI could not make is asked for once, not on every resume; the panel words start with a capital (Done, Last: 2 of 2, Reused) | ✅ Done |
| 2026-12-04 | Step 6 | **Sky effects are not things**: birds, wind (हवा), rain, the sun, moon, rainbow, butterflies, sparkles, lightning and fireworks are the scene's own effects, so they are never designed as things again (they were designed on every run, about 8 s and an AI call each, and never shown); a thing's preview keeps asking for up to an hour while an episode is rendering | ✅ Done |
| 2026-12-04 | Step 6 | **A show's own thing wins over a sky effect of the same word**: a kept "bird" or "hawa" is the thing seen on the Things page and in the scenes (it was never drawn, and its preview stayed on "Making the preview…"); never over a built-in thing (`story._match_word`) | ✅ Done |
| 2026-12-04 | Step 6 | **Nobody walks through anybody** (plan 21 part 0, from Episode 1 "Gullu and the magic kite"): every walk is checked along its whole way against the people and the set's things, and goes round or waits; a group arriving together comes in one after another, the one going furthest first; wings and round bodies count in a character's width; road walks go side by side by real width (two rows when more than three) at a walking pace, the legs stepping as far as the body moves (no sliding); things in the road's way are moved aside; close shots keep the whole head; a tree or slab between the camera and the people is left out of that shot; road walks filmed mostly from the side and ahead; long very wide shots cut to the people; things in the hand held at the side, not through the chest | ✅ Done |
| 2026-12-04 | Step 6 | **Depth staging** (plan 21 part 1, plan 20 B6): each scene stands its people in one of six layouts (row, two planes, triangle, diagonal, near and far, semicircle), never the previous scene's; whoever speaks most is in front, nobody is hidden behind anybody, and someone at the back steps forward for a long line | ✅ Done |
| 2026-12-04 | Step 6 | **Character variety** (plan 21 part 2): builds (slim, round, tall, short, broad), faces, more hair styles, kurta, salwar kameez, dhoti, uniform, dress, overalls, jacket, shorts, satchel, watch, bangles; a talking kite, lamp or pot is that thing with a face; no two characters in a show look alike. Looks changed, so scenes are made again at the next render | ✅ Done |
| 2026-12-04 | Step 6 | **Lines said together** (found checking Story plan 1 of "Gullu and the magic kite"): a speaker like "गुल्लू और चिंकी" is those two characters, not a third child on screen, and is said in the first one's voice (it was the narrator's); a हलवाई, cook or chef is a grown-up | ✅ Done |
| — | Steps 5–7 | Stage 6: production check (code checked on a copy of a real show; the final render test is left) | 🔶 In progress |

---

*Related: [06_AI_STUDIO.md](06_AI_STUDIO.md) (how the studio works inside) · [02_USER_GUIDE.md](02_USER_GUIDE.md) (setup and full user guide) · [08_STARTING_FROM_SCRATCH.md](08_STARTING_FROM_SCRATCH.md) (installing on a new computer).*
