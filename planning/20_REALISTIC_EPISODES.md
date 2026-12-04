# Engineering Plan 20 — Realistic Episodes (roadmap Step 6)

> **Plan ID**: `PLAN-20`
> **Status**: **Built, 1 December 2026** — all ten parts of section 4 have their code and checks
> (`tests/test_realism.py`, 37 checks); what is still open is listed in section 6. Gathers everything the owner asked for
> on 1 December after watching the first episodes, plus the earlier Step 6 items (plans 18 Phase 4, 19 Phases 3–4,
> 11 P2, 07, 12).
> **Goal**: a finished episode looks and sounds like a real animated film — not generated, not repetitive — and is
> safe to publish and monetise on YouTube.
> **Modules**: `studio/anim3d/director.py`, `blocking.py`, `acting.py`, `story.py`, `web/studio3d/runtime.js`,
> `story.js`, `life.js`, `post.js`, `sets.js`, `studio/soundtrack.py`, `music.py`, `sfx.py`, `animals.py`,
> `studio/storyteller.py`, `studio/lang_guard.py`, `studio/anim3d/onscreen.py`, `studio/fetch_assets.py`,
> `web/index.html`
> **Estimated effort**: about 19–21 days, in the order of section 4.

---

## 1. What the owner saw, and what was measured

Measured on 1 December over 12 scenes (about 6 minutes) of *Metro City 2050* and *Chalta Rasta*, Episode 1 each,
rebuilt with the same Director; read in `director.py` and `runtime.js`.

| What you see | What was found | Where it comes from |
|---|---|---|
| Characters jump big ↔ small, the picture "jumps" | a hard cut about every 3 s (half the shots under 2.2 s), mostly close-up ↔ wide | `_no_long_shots` cuts any talking shot over 6.5 s into 4.5 s pieces; a reaction close-up on surprising lines |
| People swap left and right | the camera changes side between shots | no "one side" (180°) rule |
| Too much jumping and nodding, robotic | 13 movements a minute, 38% nods (one character 12 nods in 6 scenes), 2–4 jumps in a kids scene, "surprised" 49 times | fixed rules: every other happy line → listener nods; every 4th line → point; happy last line → jump; surprise spreads to every listener |
| Every movement the same | each nod, jump, wave is one formula, switched on and off at once | `runtime.js` (`active(...)` → set pose) |
| Talking looks fake | hands wave in one loop for the whole line; the head bobs at a constant rate; the mouth only opens and closes | `runtime.js` talking block, `faceFor` |
| Everyone moves alike | one walk, one gesture style for a kid, a grandpa and a robot | one rig formula |
| Entrances the same in every episode | someone walks in from the left or right, or along a road, nearly every scene | `blocking.plan` |
| Things the script names are hard to see | a 1.8 s close-up; can be behind someone, small, dark, cut off | `director._story` |
| The sun rises even when it sets; everyone looks up | any "सूरज"/"sun" → a rising sun and everyone looking at the sky; "सूरज ढल रहा है" too | `story.py` SKY_FX, `story.js` sun, `director` looks |
| Actions read aloud | "भौं-भौं! अपनी पूँछ हिलाते हुए…", "ऊ-ऊ! पेड़ की डाली पर लटकते हुए…" spoken | directions without brackets in the script |
| Animals behave like people | animals stand and gesture like humans; sounds made by PeakCut's small synthesiser | rig, `sfx.py` |
| All music sounds alike | no music library installed: every track from the synthesiser (13 moods × 8 versions, same few sounds) | `soundtrack.py`, `music.py` |

Already fixed on 1 December (before this plan): English lines in Hindi shows (`studio/lang_guard.py`), an empty
stage while the narrator opens a scene (`blocking.py`), garbled acting from the AI (`storyteller._clean_acting_line`).

## 2. What will be built

### A. Film-like camera
- Shots of about **5–8 seconds**; the camera **moves slowly inside a shot** (push in, drift, follow, arc) instead of
  cutting; a close-up only for a strong line or reaction; never close ↔ wide back and forth.
- **One side kept** (the 180° rule): the camera stays on one side of the people talking, so nobody swaps sides.
- **Steady framing:** the speaker's size steady inside a shot; everyone fully in frame; headroom and look-room.
- **A camera for every moment, never static:** each scene and each moment in it gets its own camera from its mood and
  action — real positions and moves (eye level, low angle for a brave moment, high angle for a small or lost one,
  over the shoulder, a slow push-in on a feeling, a follow when someone moves, an arc around a discovery, a gentle
  handheld sway for tension) — varied and partly random, so no two scenes are filmed alike (decision 4).

### B. Natural acting
- **Every movement eased in and out**, and blended into the next (no snapping).
- **Never the same twice:** several versions of each gesture — nod, wave, point, shrug, laugh, think, clap — from the
  135 recorded movements and new free recordings (downloads below), with small random changes in speed, size and
  timing per character and per use.
- **A movement style per character** from species, age and personality: a lively kid quicker and bigger, a
  grandparent slower and smaller, a robot stiff and precise.
- **Fewer, chosen gestures:** a budget per line and per scene; no automatic jump at the end of happy scenes;
  listeners mostly still and attentive (small head tilts, blinks, glances); "surprised" only for real surprises.
- **Talking that looks like talking:** gestures that start and stop with the meaning of the line; the head moving on
  stressed words; **mouth shapes that follow the sounds** (open vowels, closed m/b/p) from the voice audio.
- **Walking:** fewer, purposeful walks; a walk per body type and speed; turning before walking, settling after.
- **Weight and contact:** feet planted (no sliding), soft knees on landing, the body following the head.

### C. Entrances and staging that change
- Scenes that start with characters **already there and busy** (sitting, cooking, playing, using a thing of the scene).
- Arriving **from the back towards the camera**, through a door, from behind something, revealed as the camera turns;
  groups arriving together; the camera following someone in.
- Never the same kind of opening twice in a row in an episode; journeys filmed from the side, ahead, or above.

### D. Things the script names, clearly seen
- Placed where the camera sees them (not behind a character, not cut off), a sensible size, lit.
- On screen long enough to read (2–3 s), from a good angle; the characters look at, point at or pick up the thing.
- "What's on screen" reports any named thing that was not clearly visible.

### E. The sky and time follow the words
- **Sunrise** rises with the light warming; **sunset** sinks to the horizon, orange and red, the light dimming;
  "धूप" (sunshine) does not move the sun; the moon likewise.
- Reactions that fit and differ (looking towards the horizon, shading the eyes, a smile, one person pointing) — not
  everyone looking up every time.

- "कुछ दिन बाद" / "a few days later" inside a scene (today the picture darkens and brightens again, a fade) becomes
  the sky moving too: the sun and moon travelling and the light changing in one continuous shot.

### F. Words spoken, actions acted
- Every line checked when the script is written (with the language check, one AI request only when needed): a
  description of the body or an action inside the spoken words ("अपनी पूँछ हिलाते हुए") is moved into the acting.
- **The real quote stays spoken** by people and animals; the action is done while they speak; a line that is only an
  action becomes acting with no voice. Characters describing their own actions ("मैं इसे उठा रहा हूँ") do them instead.
- The script writer told more firmly: actions in brackets, words outside.

### G. Animals that sound and move like animals
- **Real recorded animal sounds** (downloads below): several versions each, natural timing (a bark before or after
  the line, a happy yip, a scared whimper), mixed under or around the voice.
- **Animal movement:** tail wag, sniffing, scratching, hopping, a monkey swinging and climbing, a dog running on four
  legs, a bird flapping, ears reacting; no human gestures that look wrong on an animal.

### H. Music of every kind
- **Real music** from packs downloaded by `fetch_assets.py` (licences safe for YouTube only) plus the owner's own
  files in `data/music/<mood>/` (13 mood folders, made 1 December).
- **A Music page:** listen, tag mood and energy (soft … energetic), add files, turn tracks off.
- **Variety rules:** a theme tune per show (opening and ending); music per scene from the recipe and the scene's
  feeling, soft under talking and fuller between lines; never the same track twice in an episode, rotated across
  episodes; crossfades between scenes.
- **Richer made-here music** as the fallback: real instrument samples instead of plain synth tones; more styles
  (tabla and sitar flavours, orchestral, lo-fi, chiptune).
- Music credits written into the upload description automatically (with Step 7).

### I. Look and sound
- **Real skies and surfaces:** HDRI skies and PBR textures (grass, wood, stone, cobble, sand) *(19 Phase 3)*.
- **Film finish:** soft shadows, gentle depth of field, light motion blur, colour grade per look, brighter indoor
  light so faces read.
- **Real sound effects:** footsteps per surface, doors, weather, crowds, splashes *(19 Phase 4.1, plan 11 P2)*.
- **Character voice effects:** robot, cave echo, phone, monster, child, megaphone *(19 Phase 4.2)*.
- **Hindi caption and thumbnail fonts, emojis;** a Devanagari / Hinglish / both caption choice *(18 Phase 4.2,
  plan 07)*.
- **UK-style dressing** for Western places *(plan 12)*.

### J. Safe for YouTube
Checked 1 December on YouTube's own pages (sources at the end): clearly non-realistic animation needs no
"altered or synthetic" label; made-for-kids videos are judged by the kids quality principles (age-appropriate,
enriching, not sensational or deceptively educational); template-like, repetitive, mass-produced videos lose
monetisation ("inauthentic content").
- **Every episode clearly its own:** sections A–I already vary camera, staging, music and look per episode; plus a
  check against near-copies of earlier episodes (story, title, thumbnail).
- **A YouTube check per episode** before upload: nothing scary or sensational for a kids audience; no brands or
  other shows' characters; titles and thumbnails that match the story. The format name "Village Heroes Cartoon
  (Dholakpur style)" — Dholakpur is from an existing show — is renamed.
- **Upload settings (with Step 7):** "made for kids" from the recipe's audience; the altered-content label only for
  the Real Film look when it could pass for real footage; music credits in the description.

### K. The check
"What's on screen" gets, per scene: shot lengths and cuts, size jumps, side changes, characters out of frame or in
the dark, movements per minute and repeats, named things not clearly seen, spoken directions, wrong-language lines.
A before/after test render of a set of reference scenes.

### L. Scene preparation
- **Continuity between scenes:** where people and things were, the time of day, the weather and the light carry on
  into the next scene in the same place (today things carry on; light, weather and positions do not always).
- **Joining scenes like a film** (found 1 December: `concat.stitch_scenes` joins an episode of 5 or more scenes —
  every episode — by plain copying, so every scene change is a hard cut; the one xfade it has is the same fade for
  every change, and only for shorter videos):
  - **No fades, dissolves or wipes (owner's decision, 1 December):** every scene change is real, continuous movement,
    so the episode flows as one story, not a row of clips. The Director plans the end of each scene and the start of
    the next together, from where and when the next scene happens:
    - **A new place → the journey between them:** the characters leave towards the next place at the end of the
      scene, a short travel shot (walking a path or road, riding a vehicle, flying, sailing; the Step 2 journeys)
      carries them there, and the next scene starts with them arriving.
    - **A room next door → the camera goes with them:** it follows a character through the door, round the corner or
      up the stairs into the next place, in one movement.
    - **Time passing → the sky moves:** the camera tilts up to the sky, the sun or moon travels and the light changes
      (a real time-lapse), and it tilts down onto the same or the next place, later.
    - **Something leads the way:** a ball, a kite, a bird, a paper plane or a sound goes out of one scene and the camera
      follows it into the next.
    - **A movement carries across:** a door opened in one place is stepped through in the next; a jump that starts
      here lands there; a look off-screen is answered by what is looked at.
    - **The same place carrying on → no break at all:** the next scene continues the same moment and camera.
    - **"Meanwhile" with other characters → a camera move between them:** rising over the place and coming down where
      the others are (or following a bird or a vehicle from one group to the other).
    - **The narrator over the move:** a narrator line plays over the travel or the sky, so the words carry the story
      across too.
    - **The end of the episode:** a natural ending in the picture itself (the camera rising and pulling away, the
      characters walking off into the distance), not a fade.
  - **Each scene ends and begins:** the last moment settles instead of stopping mid-move; the next scene opens on its
    place as part of the move that brought us there; continuity of positions, things, light and weather across the
    join.
  - **Sound carries across:** music and ambience flow on through the move (no cut in the sound), the next place's
    ambience rising as we arrive, footsteps or vehicle sounds under the travel shot.
  - **Made as part of the scenes:** the move is drawn at the end of one scene or the start of the next (or as a short
    bridge clip of its own), so the joins are simple and long episodes stay fast.
- **Pace and pauses:** breathing room between lines (a beat after a joke or a surprise, a silence before a reveal),
  no lines crowding each other; a scene that is too fast for its length is spotted before rendering.
- **Places that live and look familiar but never identical:** a place used again keeps its layout but changes with
  the time, the weather and small things moved, so no two episodes show the same frame (also for YouTube's
  repetitiveness rule); background life to fit the place and time (a busy market by day, an empty street at night).
- **Depth:** something in the foreground now and then (leaves, a railing, a doorway) so the picture is not a flat
  stage; light shafts, dust, mist where they fit.
- **Dawn and dusk colour:** a sunrise starts with a dawn sky (pink and gold) warming into day (today the sky is
  already full daylight while the sun rises; the sunset already turns the sky to evening).
- **A lighting plan per scene from its mood:** a key light on the faces, softer fill, a rim light to lift people from
  the background, warm or cool colour, practical lights (lamps, screens, fire) that really light their
  surroundings; night scenes lit by the moon and lamps, never just dark.

### M. Narration and voices
- **The narrator shows, not tells:** the script writer avoids narration that repeats what is seen; while the
  narrator speaks, the camera explores the place and the characters live (no still picture under a narrator line —
  checked).
- **Delivery that feels acted:** pauses at commas and before important words, a little more slowly for a calm
  line, faster for excitement, emphasis on the key word; the line's feeling sets the voice (where the voice
  supports styles); small natural pitch and speed changes from line to line.
- **Voices that sit in the place:** a little room sound indoors, echo in a cave or a temple, open air outside,
  quieter whispering; a voice from far away sounds far.
- **Sounds for what happens (foley):** a thing picked up or put down, a door, footsteps on each surface, cloth,
  a splash, a bite; timed to the action.
- **Captions that never cover faces** and break lines at natural points.

### M2. Narration brought to life (asked for by the owner, 1 December)
Today, under a narrator line the camera takes a slow scenic, landmark or high view, the things it names appear, and
the cast only breathes and shifts its weight (`director.py`), so the screen often feels still and what the narrator
describes is not acted. Under every narrator line, what is said is shown, moving:
- **Narrated actions are acted by the named characters, at the words:** "राजू दौड़कर नदी की ओर गया" → Raju runs to
  the river; "मीरा ने आम तोड़ा" → Meera picks the mango; from the script's acting, and from a reading of the line when
  the acting missed it.
- **Narrated things appear alive:** a kite that flies, a river that flows, birds that cross, a lamp that flickers,
  a door that creaks open — with an entrance that fits (falling, rolling in, growing, flying in), not a thing that
  pops up and stands still.
- **Narrated places are shown:** a place the narrator names is seen (a far view, a short cutaway, or a camera move
  that carries there).
- **Narrated feelings are shown:** "राजू उदास था" → Raju's head and shoulders drop, his face sad; "सब खुश हो गए" →
  smiles and a small happy move, not a jump.
- **Summary narration becomes a short montage:** "उन्होंने दिन भर हर जगह ढूँढा" (they searched everywhere all day) →
  two to four short moving shots of searching in different spots, the light changing.
- **Weather, time and sound under the words:** wind, rain, night falling, a bell ringing — seen and heard as said.
- **Never still:** under narration the camera always moves (a slow push, a drift, a follow, parallax past things in
  front), the place lives (wind, birds, people passing), and the check (Q) flags any stretch of more than about two
  seconds with nothing moving.
- **The script writer helps:** narrator lines name what can be shown (people, things, places, actions) rather than
  abstract summaries, and the acting step writes the action for each narrator line too.

### N. Faces and expression
- Faces with more range: brows, eyelids and mouth corners together for each feeling; small changes while
  listening (a smile growing, a frown); blinks at natural, uneven times; eyes that glance and come back.
- Clothes, hair, tails and ears that follow the body (some already sway), more for fast moves.

### O. Movement in space
- Characters face each other when talking (a natural group shape, not a line facing the camera); a comfortable
  distance between people; nobody walks through things or through each other; hands meet the things they hold
  (no floating), people sit exactly on seats.

### P. The episode as a whole
- **An opening and an ending of its own per show:** a short title card with the show's theme tune (different art
  each episode), "last time" in one or two lines when the story continues, and an ending with a teaser of the next
  episode — so episodes feel made, not mass-produced.
- **Chapter points** for the upload (with Step 7).

### Q. Checks after rendering
- **Frozen or still stretches** (a picture that does not change for more than a few seconds), black or empty
  frames, flicker, a character missing from a shot where they speak, sound too loud or clipped, long silences,
  captions over a face — found automatically and shown in "What's on screen", with the scene to make again.

## 3. Downloads (all free; added to `studio/fetch_assets.py`, `project_report/02_USER_GUIDE.md` 2.1 and
`project_report/07_SETUP_AND_ASSETS.md` 3.2 as they are built)

| For | What | Licence | How |
|---|---|---|---|
| Skies | Poly Haven HDRIs, 1K | CC0 | automatic |
| Surfaces | Poly Haven / ambientCG PBR textures, 1K | CC0 | automatic |
| Animal & extra movements | Quaternius animated animals and characters | CC0 | automatic |
| Walking styles, gestures | 100STYLE motion dataset (style walks), CMU motion capture (more clips) | CC BY 4.0 / free use | automatic (credit in the about page) |
| Mouth shapes | Rhubarb Lip Sync (works from the audio, offline) | MIT | automatic (Windows build) |
| Sound effects, animals | Kenney audio packs; a chosen set of Sonniss GDC game-audio packs (royalty-free) | CC0 / royalty-free | automatic, about 1–2 GB in all (decision 3) |
| Music | FreePD | CC0 | automatic |
| Music (credit needed) | Kevin MacLeod / incompetech | CC BY | automatic; the credit goes in the upload description (Step 7) |
| Music (by hand) | YouTube Audio Library, "attribution not required" | YouTube's own | the owner downloads into `data/music/<mood>/` |
| Instrument sounds for made-here music | VCSL (Versilian Community Sample Library) | CC0 | automatic |
| Fonts | Modak, Yatra One, Rozha One, Kalam | OFL | automatic |
| Emojis | OpenMoji | CC BY-SA | automatic |

Each licence is checked again on its own page when the download is added. Not used: anything without a clear licence, non-commercial licences (they block monetisation), popular songs or
film music, Mixamo (needs an Adobe account and cannot be redistributed).

## 4. Order and effort

| Part | What | Effort |
|---|---|---|
| 1 | F (spoken directions) and E (sky follows words): quick wins that fix wrong episodes — **built 1 December** (`studio/directions.py`, `story.sky_motion`, `director._sky_reaction`, `story.js` sun; `tests/test_realism.py`) | 1 day |
| 2 | A (camera) and B (acting): the biggest change in how episodes feel — **built 1 December** (shots held 5–8 s, one size step at a time, a move and a height per shot from the mood, no cut at every name or "सब"; a budget of small gestures, every movement eased and varied in the character's own style, talking moves on the stressed words). Measured on 12 scenes: shots 136 → 91, median shot 2.2 s → 3.8 s, size jumps 14 → 2, nods 32 → 12 | 4 days |
| 3 | C (entrances) and D (named things clearly seen) — **built 1 December** (five openings — busy, from the back, from the side, together, a reveal — never two alike in a row and shifted per episode; the script's own moves win; a named thing held on screen 2.5 s and pointed out) | 1.5 days |
| 4 | G (animals): sounds and movement — **built 1 December** (stage directions acted: wag, sniff, laugh, scratch, tremble, bow …; your own recordings in several takes, `dog_bark`, `dog_bark_2` …; a list of 21 animal sounds to download in `data/music/sfx/README.txt`) | 1.5 days |
| 5 | H (music): packs, Music page, variety rules, richer made-here music — **built 1 December** except the Music page, the theme tune and instrument samples (section 6): 136 credit-free FreePD tracks (CC0, from the archive's GitHub mirror) in 16 mood folders, downloaded by `fetch_assets.py music` and sorted by the owner; each scene's music comes from its place (temple → devotional, village or bazaar → world, space → synth, city → electronic, festival → upbeat, arcade → chiptune, night → lullaby, cave → tension) and its feeling, each feeling varying between a few moods; a track (even one in two folders) is never used twice in an episode; the music dips under speech | 2 days |
| 6 | I (skies, textures, finish, effects, voices, fonts) — **built 1 December** except the downloads (section 6): rooms lit all round by day, dawn colours before morning, foley (claps, cloth, a bite, a thing set down, quick steps for a run), voices with room sound (a little indoors, a long echo in caves, temples, halls), a robot voice; Hindi fonts already in `studio/fonts` | 2 days |
| 7 | L (scene preparation: continuity, transitions, pace, depth, lighting) — **built 1 December**: every scene change is movement (rising away to another place and coming down into it, up into the sky when time passes, carrying straight on in the same place); 3D episodes are joined with no crossfade; "a few days later" goes up into the sky and back instead of fading to black | 2 days |
| 8 | M and M2 (narration shown and alive, voice delivery, room sound, foley, captions) and N (faces) — **built 1 December** (what the narrator says someone does or feels is acted at the words, the camera following them; a summary becomes two to four short moving views; the script writer is told to write narration that can be shown). N (richer faces): section 6 | 3 days |
| 9 | O (movement in space) and P (opening, ending, title card) — **built 1 December** (people in a talk face each other and stay turned to whoever spoke last; a narrated run avoids the others; a title card on the first scene with "last time", "see you next time" and the next episode's title on the last, popping in and out) | 1.5 days |
| 10 | J (YouTube check), K and Q (the checks), before/after test renders, docs — **built 1 December** (the "Dholakpur style" format renamed "Village Heroes Cartoon" with its own look; every story is told the YouTube and child-safety rules; after making, the episode is searched for still pictures over 3 s, black pictures and silences over 4 s, shown in "What's on screen") | 2 days |
| 11 | No two episodes alike (owner's request, 1 December) — **built 1 December**: each episode is built on a story shape (`storyteller.EPISODE_SHAPES`: race against time, chase, mystery trail, the plan, journey, competition, mix-up, rescue, build or invent, new arrival, big day, secret, role swap, two groups, flashback tale, night adventure) that suits the show (no comedy shapes in horror; explainers and news keep their format) and was not used in its latest episodes; the 3 ideas get 3 different shapes; each scene has a kind (action, chase, travel, discovery, reveal, comedy, montage, celebration, quiet, talk, flashback) and an activity (what they physically do): at most a third talk scenes, never two in a row, never opening on talk; the acting is told the scene's kind and activity, a travel scene puts the cast on the road, a montage scene's narration becomes moving views; the shape is kept with the episode | 0.5 day |

Every part keeps old episodes as they are; tests for each part in `tests/` (one file per part where it helps).

## 5. Decisions (taken by the owner, 1 December 2026)

1. **Order:** as in section 4 — first the scenes' words and spoken directions (F) and the sky (E), then camera and
   acting, then the rest.
2. **Music credits:** CC BY music is allowed. Credits belong to the upload (the video description), not to the
   episode itself: they are written there with Step 7 (publishing). Inside the episode nothing changes.
3. **Large downloads:** up to about 1–2 GB is fine — downloaded once and kept in the resources folder (by
   `fetch_assets.py`). The full Sonniss bundles are much bigger (tens of GB), so only a chosen set of their packs
   that fits this size is taken, together with Kenney and the animal sounds.
4. **Camera:** not one style per show or episode. Every scene, and every moment in it, gets its own camera from its
   mood and action, with real camera positions and moves (eye level, low angle for a hero moment, high angle, over
   the shoulder, a slow push-in, a follow, an arc, handheld for tension), varied and partly random, never static,
   always within the steadiness rules of section A (no size jumps, one side kept, shots of 5–8 s).

5. **Scene changes:** no fades, dissolves or wipes. Every change is real movement — the journey between places, the
   camera going with the characters, the sky moving for time passing, something leading the way — so the episode
   feels continuous (section L).

Sources (YouTube rules, checked 1 December 2026):
[Partner Program monetisation policies](https://support.google.com/youtube/answer/1311392?hl=en) ·
[Disclosing altered or synthetic content](https://support.google.com/youtube/answer/14328491) ·
[Best practices for kids & family content](https://support.google.com/youtube/answer/10774223?hl=en) ·
[TechCrunch on mass-produced videos (2025)](https://techcrunch.com/2025/07/09/youtube-prepares-crackdown-on-mass-produced-and-repetitive-videos-as-concern-over-ai-slop-grows)

## 6. Still open (updated 2 December)

### Built on 2 December
- **Smoothness:** the camera eases after a walking character (their walk averaged ±0.3 s); feelings (face and body)
  come on and go off over half a second; walks pick up speed, curve round corners and turn into the walk; tails, ears
  and hair never switch speed in one frame; "scared" gives one short shiver instead of shaking the whole picture;
  **light motion blur** (I): three moments of a moving frame blended, never across a cut, only when something moves.
- **N (faces):** brows, eyelids and mouth go into a feeling together and smoothly; uneven blinks (now and then two);
  glances aside. **Mouth shapes from the voice** (Rhubarb, `fetch_assets lipsync`, studio/lipsync.py; checked on a
  Hindi line on the owner's computer: 16 shapes for one short sentence).
- **K (checks):** each scene's numbers in "What's on screen" (shots, their lengths, wide-to-close jumps, moves a
  minute, with warnings); every finished episode checked for a shaking or stop-go picture (studio/smoothness.py).
- **J:** each kept script shows whether it is too like an episode already made (title and story,
  studio/originality.py); a warning above Approve, never blocking.
- **L:** the next scene in the same place goes on from the last one's end: time of day, weather, who stands where,
  nobody walking in again.
- **M:** captions move to the top while a face would be under them; acted pauses between lines (a beat after a
  question, a long one after "…", quick when scared).
- **I:** phone, megaphone and monster voices; a show's captions in Roman letters (Hinglish) as a Show setting;
  Britain's own look (phone and post boxes, lamps, brick terraces, stone walls and hedges).
- **H:** the show's tune is now the same in every episode (it changed with each one) and closes the episode too.
- **J (owner's decision, 2 December):** the look-alike drawings of another show's characters (Bheem, Chutki, Raju,
  Kalia) and village (Dholakpur) are removed from the older drawing code; the format is renamed `village_heroes`
  (shows saved as `chhota_bheem` open it); every format is marked 3D (they all render in 3D).
- Fixed on the way: "mall" and "flight" never matched in the place finder (a hidden character), the motion blur
  washing day scenes white (found while checking).
- **3D Polish, Audio & Series Studio UX (2 December)**:
  - **3D & Motion**: Smooth eased head turns between speakers & independent left/right talking arm envelopes (`runtime.js`); skirt/leg walk-clipping fix & cap height fix (`runtime.js`); kitchen cabinet/window overlap fix (`sets.js`); `"on table"` / container placement in `setup.things` & portable prop vanish cues on `"disappear"` / `"गायब"` (`director.py`); clean `studio_plain` background for **Movements** previews (`anim3d/__init__.py`, cache-busted in `server.py`).
  - **Expanded Local Audio (`fetch_assets.py`)**: 37 numbered Kenney `CC0` foley variations (`step_*_1..3`, `thud_1..3`, `knock_1..3`, `bell_1..2`, `door_creak_1..3`, `rustle_1..3`, `set_down_1..3`, `pop_1..3`, `sparkle_1..2`, `tada`, `clock_tick_1..2`) + `247` FreePD `CC0` music tracks across 16 moods + `349` BigSoundBank ambient recordings + Piper offline voices.
  - **Series Studio & Queue UX (`web/index.html`, `server.py`, `episode_queue.py`, `pitch_store.py`, `drafts.py`)**: Responsive hub layout (no horizontal scroll below `1120px`), floating New Show modal, unified **Production Queue** showing all running & stopped episodes in `Being made now` with `Stop all` / `Resume all` and concurrent episode starts, multi-set `making_ep` tracking across sets, total pitch count across all sets, and dynamic draft health / `+ Add acting` re-queuing when acting chips or scenes are removed.

### The scheme for finishing Step 6 (agreed 2 December)
Rules for every part: it only adds to what is there (no set, character, camera or timing rule changes); without its
download a scene looks exactly as before; the toon look keeps its own style; each download goes into
`fetch_assets` (part of the full download) and the setup tables; each part is checked with before/after stills of
the same scenes, then the 3D tests.

| # | Part | Download (licence) | What uses it | Status |
|---|---|---|---|---|
| A1 | Real skies and ground | Poly Haven: 31 sky photos, 32 surfaces (CC0) | `studio/anim3d/photoreal.py` picks by place, time, weather (same place: same sky); `web/studio3d/photo.js`: a sky dome in the scene's own colours with real clouds, melting into the fog; real ground and room floors in the set's own colour | **built 2 December** |
| A2 | Animals that really move | Quaternius Farm Animals + Animal Pack Vol.2 (CC0) | `studio/anim3d/animals.py`, `web/studio3d/animals.js`: a dog, cat, horse, cow, pig, sheep or zebra the story names is a real, life-size animal that breathes and runs when it comes in or runs off (idle/walk/run from the time); cow, pig, sheep, zebra named only with the download; two things named one after the other get their own spots. Vol.1 and Vol.2's dog, wolf and eagle lost their colours in their files: not used. Talking animal characters keep their cartoon bodies | **built 2 December** |
| A3 | Emojis and caption fonts | Noto Emoji (OFL; not OpenMoji: CC BY-SA would bind the videos), Modak, Yatra One, Rozha One, Kalam (OFL) | `render.HINDI_FONTS`: Show settings → Hindi caption font (Noto, Yatra One, Modak, Rozha One, Kalam), in the episode and its short; Noto Color Emoji downloaded so headings' emoji are drawn on any computer (emoji in headings were already drawn from the system's font; Windows has one, a Linux server may not) | **built 2 December** |
| A4 | Real instrument sounds, Music page | VCSL (CC0): piano, glockenspiel, marimba, harp, kalimba, vibraphone, xylophone (6 MB kept) | `studio/instruments.py`: each show's tune played on a real instrument (Show's choice `tune_instrument`, else one fitting its music, the same in every episode; the old synth without the download or when chosen); the made-here music's melodies (keys, bells, music box, pizzicato) on real instruments (`music.real_lead`, cache `music3_`). Series Studio → 🎵 Music (`studio/music_library.py`): hear and change each show's tune; every mood's tracks: play, turn off (`data/music/off.json`, never picked), move to another mood, add files; nothing deleted | **built 2 December** |
| A5 | Walking styles | 100STYLE (CC BY 4.0; owner: keep it, the credit line goes into the description with the posting step): 18 forward walks read out of the zip (50 KB kept) | `studio/anim3d/walks.py`: each style's median step measured in our joints (24 poses), swings as big as the cartoon walk's, its own pace; `director._walk_styles` gives each walk a style from who the character is (king proud, guard march, monk, thief tiptoe, robot, zombie, old, heavy, penguin, chicken) then how they feel while walking (sad, happy, a happy child skips, angry, scared) or a hurry; `motion.js styledWalk`. Animals and narrated runs keep theirs; without the download the cartoon walk | **built 2 December** |
| B6 | Depth staging | — | people at different distances from the camera, not all side by side | built 4 December in [plan 21](21_DEPTH_VARIETY_AND_GPU.md) part 1 |

### Still open
- **Downloads of section 3:** Kenney / Sonniss sounds beyond the ones
  in (VCSL instruments, fonts, 100STYLE walks, Quaternius animals and Poly Haven are in since 2 December; OpenMoji
  left out: CC BY-SA would bind the videos).
- **H:** music credits written into the upload description automatically (with Step 7), with the 100STYLE walks'
  credit line (`data/assets/motions/WALKS_CREDIT.txt`).
- **J:** a check of thumbnails against earlier ones (with Step 7's thumbnails).
- ~~**L:** depth rules (people at different distances from the camera)~~: built 4 December, plan 21 part 1.
