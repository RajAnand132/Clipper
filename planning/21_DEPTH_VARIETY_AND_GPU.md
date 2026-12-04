# Plan 21: Depth staging, character variety, and the GPU while rendering

> **Status:** section 0 (the Episode 1 fixes, A to D), section 1 (depth staging) and section 2 (character variety)
> built 4 December 2026. Section 3 (the GPU) waits for the owner's decision.
> **Also fixed 4 December:** a line said together ("गुल्लू और चिंकी") was saved in the Character Vault as one new
> character; joined names are now split into their people (`director.split_names`, used by `series.py`), the script
> prompts say a speaker is always one name, and the wrong card was removed from "गुल्लू और जादुई पतंग". The Character
> Vault, Locations and Things tabs now fill in while an episode is made (the status sends `series_at`; the page
> reloads the show when it changes), not only when it ends.
> **Builds on:** plan 20 (realistic episodes, part B6 and "L: depth rules") and the 3D engine (plan 09).
> **Modules:** `studio/anim3d/blocking.py`, `director.py`, `characters.py`, `web/studio3d/runtime.js`,
> `parts.js`, `web/index.html`.

## 0. Fix what "Gullu and the magic kite", Episode 1, showed (first, 4 December)

The episode was watched (160 frames, plus close-ups) and each scene's plan was rebuilt from its script and
measured for overlapping bodies.

| # | Problem | Seen at | Why |
|---|---|---|---|
| A1 | People walk inside each other on a road walk | 3:56–4:10 (Scenes 4, 6) | `director._journey` spaces walkers a fixed 1.1 m apart; the round पंखु is about 1.4 m wide |
| A2 | People walk through each other | Scene 9 (9:40–10:10): up to 0.77 m deep, 4 s | `blocking` checks only where a walk ends, never the way there |
| A3 | The bird's wings cut through faces | 7:45, 9:30 | a character's width (`blocking._half`) counts only its size, not wings |
| A4 | People in things: on the bench, standing on the table | 3:21, 11:30 | things placed by the 3D set (bench, table) are not known when walks are planned |
| B1 | Feet slide on road walks | Scenes 4, 6 | the legs always step at one pace (`runtime.js walkPose`), whatever the real speed (about 0.5 m/s) |
| B2 | Shuffling half-metre "walks", even skips | Scene 1 | a 0.5 m move is a full walk with its style |
| C1 | Heads cut at the top in close shots | 0:10 and after | close framing |
| C2 | A tree trunk, a grass cone or a slab blocks the view | 1:25, 3:22, 3:35 | nothing checks what stands between the camera and the character |
| C3 | A third of a road walk is backs of heads cut at the bottom | 4:00, 5:45 | `_journey_shots` cycles side, ahead and behind every 3.8 s |
| C4 | Long very wide shots of tiny figures | 6:55, 7:10 | wide and high shots without a time limit |
| D1 | Sitting behind the bench, the bench in front of them | 3:21 | the sit spot and the bench's facing do not match; a round body cannot sit |
| D2 | A thing in the hand goes through the chest | 2:05, 2:40 | held things are at the body's middle |

**The fixes:**
- **A, nobody walks through anyone or anything:**
  - every walk's way is checked against the people standing or walking at that moment and against the set's
    things; something in the way means a step round it (a waypoint to the side) or a short wait;
  - road walks space people by their real width, in two rows when more than three;
  - wings and other wide parts count in a character's width.
- **B, natural walking:**
  - the legs step as far as the body moves (the step's phase from the distance walked), so no sliding;
  - road walks at a walking pace;
  - a half-metre move is one plain step, never a skip or a styled walk.
- **C, the camera:**
  - close shots keep the whole head;
  - a camera that something stands in front of moves (checked along its line of sight);
  - road walks are filmed mostly from the side and ahead, rarely from behind, and never with heads cut;
  - very wide shots kept short.
- **D, sitting and holding:**
  - characters sit on the seat facing out, with the bench behind them; a round body stands beside it;
  - things in the hand are held at the side or in front of the body.

**Checks:** tests that measure overlaps in rebuilt scenes (none allowed), the existing 3D tests, and stills of
Episode 1's scenes before and after.

**Built 4 December** (backups in `data/backups/*_2026-12-04_ep1fix.*`):

| # | What was done | Where |
|---|---|---|
| A1 | Road walks: people side by side by their real width, in two rows when more than three (the shorter ones a step ahead and wider apart, so from ahead the taller ones' faces show between and over them; the shot from ahead is a little higher); first a few steps onto the road, all arriving together, then down it at one pace, so the gaps stay the whole way | `director._journey` |
| A2 | Every walk-in and every step is checked along its whole way against everyone (standing or walking then) and the set's things. A step PeakCut adds itself is not taken; a walk the script asks for goes round (a point beside whoever is in the way) or waits a moment. "Together" arrivals: whoever goes furthest leads, a body's length apart; early walk-ins keep their gaps (each one was moved to 0 s, so all four started at one point) | `blocking._clash`, `_round`, `plan`, `go` |
| A3 | A character's body for these checks is its real shape: a critter is a big ball, wings add about a body's width on each side (`_body`); wings also widen where people stand (`_half`) | `blocking._body`, `_wings` |
| A4 | Things standing on the road, or between the cast and the road (a bench, a kite on the grass), are moved to the side when a journey starts | `director._clear_road` |
| B1 | The legs step as far as the body moves (the step's phase from the distance walked; bigger bodies take longer steps); road walks at 1.5 units a second instead of 0.5 | `runtime.js`, `director.JOURNEY_SPEED` |
| B2 | A step PeakCut adds itself is at least 0.6 units (no half-metre shuffles); a move under 1.5 units is a plain step, never a styled walk | `blocking.go`, `runtime.js` |
| C1 | Close, over-the-shoulder and medium shots aim so the top of the hair, ears or hat stays inside the picture, even after a push in | `runtime.js headRoom` |
| C2 | The set's own scenery (a tree trunk, a grass cone, a slab) between the camera and the people is left out for that shot, in any shot | `runtime.js blockersNow` |
| C3 | Road walks: side, ahead, behind, side, ahead (behind 1 in 5, was 1 in 3); the shot from behind is higher and further back, looking at the road ahead, so they stand whole in the picture; every road shot backs off for a wide or deep group | `director._journey_shots`, `runtime.js` |
| C4 | A wide or high shot held 8 s or more: about 5 s, then views of the people in it (a ride's wide shot stays) | `director._break_long` |
| D1 | The bench "in front of them" was a bench in the way of the road walk, seen from ahead: fixed by A4. (A round body sitting on a bench is left for part 2, living objects) | |
| D2 | A thing carried in the hand is held a little forward and out to the side; a story thing shown is carried at the side after it is shown | `parts.js animateParts`, `runtime.js` |

Episode 1 rebuilt and measured after: in the scenes no two bodies overlap (before: 4 pairs in Scene 9, up to 0.77 m,
for 4 s), and nobody walks through a thing (before: the bench in Scene 4, the kite in Scene 6). Left: on the few
steps onto the road in Scene 6, Gullu and पंखु brush (0.2 m for 0.7 s). Seen from ahead, the bird's wide wings still
partly hide Chinki behind it; the bird's wing size is in part 2 (character variety).
Tests: `tests/test_story.py` (wings and round bodies count; 48 scenes with four arriving together and stepping
about, with no overlap of bodies or things; road walks at a walking pace, never inside each other).

## 1. Depth staging (plan 20 part B6)

**Today:** `blocking.arrange()` puts the cast in one gently curved row. Everyone is within about 0.5 m of the same
depth (`z = -0.25·|i - middle| ± 0.2`). Only inside a bus or a train aisle does every other person stand half a
step back. So every scene looks like people lined up for a photo.

**The plan:**
1. **Staging layouts, chosen per scene** (`blocking.arrange`), the way part C chose openings: never the same one
   twice in a row, and shifted per episode.

   | Layout | What it looks like | Fits |
   |---|---|---|
   | Row | today's curved line | a group facing something together |
   | Two planes | whoever speaks most in front, the listeners 1.5–3 m behind | talk, discovery |
   | Triangle | one in front, two behind on either side | three people, a leader |
   | Diagonal | a line going back into the scene | travel, a queue, a chase |
   | Near and far | one close to the camera at the edge, the others in the middle distance | a secret, a reveal, watching |
   | Semicircle | around a thing or a person | a show and tell, a fight, a game |

2. **Rules that keep it readable:**
   - nobody hides behind anybody: their sideways gap grows with their depth gap, checked as seen by the camera;
   - small ones (children, animals) are never right behind tall ones;
   - in rooms, the depth stays inside the room's floor;
   - narrow sets (bus, train, aisle) keep today's staggered line;
   - the main speaker of the scene is in the front plane.
3. **Moving between planes:** someone at the back who gets a key line steps forward a little before saying it
   (a short `walk_to`, using the moves blocking already has), and steps back after.
4. **The camera follows** (`director.py`):
   - wide and two-shots frame everyone by their depth too, not only side to side;
   - an over-the-shoulder shot uses the person near the camera;
   - the soft focus (depth of field) falls on the speaker.
5. **Unchanged:** a scene whose script places people (`moves`, entrances) keeps its own places. Entrances and
   exits start from each person's new place.

**Checks:**
- tests on the layouts: nobody hidden, everyone in the frame, inside the set, never the same layout twice in a row;
- before/after stills of the same 6 scenes (outdoor, room, bus, 2, 3 and 5 people);
- `tests/test_story.py` and `tests/test_anim3d.py`.

**Downloads:** none. **Effort:** about 1.5 days.

**Built 4 December** (backups in `data/backups/*_2026-12-04_b6variety.*`):

| # | What was done | Where |
|---|---|---|
| 1 | Six layouts (row, two planes, triangle, diagonal, near and far, semicircle), one per scene, in turn through the episode and shifted per show; never the previous scene's layout (it is carried from scene to scene); rooms keep the depth inside the floor; bus, train and aisle keep their staggered line; triangle and semicircle only with 3 or more | `blocking.layout_for`, `arrange`, `_arrange_depth`, `production._carry_from` |
| 2 | Whoever speaks most in the scene stands in the front plane; people in front stand in the gaps of the row behind; someone further back is moved sideways until nobody in front hides them (the gap grows with the depth) | `blocking._arrange_depth` |
| 3 | Someone at the back with a line of 2.5 s or more steps forward just before it and back after (at most once in 10 s; several spots are tried, each checked against everyone's walks) | `blocking.plan` step 3 |
| 4 | The set's things and the story's things are kept clear of the new places (`clear_of`); a thing popped in later is walked round, and a stop spot must stay clear of everyone's later walks | `blocking.clear_of`, `go`, `director._round_pops` |
| 5 | The camera: it already frames from the people's real places and focuses on the speaker, so the depth shows with no change | `runtime.js` |

Episode 1 rebuilt with the layouts: row, near and far, semicircle, row, two planes, triangle, diagonal, near and far,
semicircle, row, two planes, triangle. No two people overlap in any scene.

## 2. Character variety (more 3D body types and looks)

**Today** (`characters.design_for`):
- humans are child, adult or old, with one body build (only the size changes);
- 4 hair colours, 4 hairstyles (short, spiky, long, bun), plain top and bottom, a few hats;
- about 40 animals, plus critter and robot;
- a talking object (a kite) comes out as a round critter.

So the characters of different shows look alike.

**The plan:**
1. **Body builds:** slim, round, tall, short and broad. They change the torso, the limbs and the head size, and
   are read from the description ("chubby", "tall", "thin", "मोटा", "लंबा"); otherwise picked from the name.
2. **Faces:**
   - eye shapes (round, almond, sleepy), brows (thick, thin, arched);
   - noses (button, long, broad), ear sizes;
   - freckles and rosy cheeks; a bindi, a tilak;
   - moustache and beard for men (more often for old men).
3. **Hair:** curly, ponytail, two plaits, pigtails, side parting, bald, bald with a fringe, topknot, mohawk,
   oiled and combed. Hair colour includes grey and white with age, and dyed colours when the description says so.
4. **Clothes that fit the show's world:**
   - India: kurta, saree, salwar, dhoti, school uniform with a tie;
   - everywhere: dress, overalls, jacket, shorts, lab coat, police and doctor uniforms;
   - the era: ancient, modern or future, from the show recipe.
5. **Accessories:** school bag, satchel, watch, necklace, bangles, walking stick, apron.
6. **Living objects:** a talking kite, lamp, pot or ball is made from that thing's own design (the Things vault or
   its library model), with eyes, a mouth and small arms and legs added. No more round critter.
7. **No two alike in one show:** like `tts.spread_voices`, each new character is checked against the show's
   others (build, hair, top colour, height), and its look moves to the next one until it is clearly different.
   Re-render 3D Look keeps working, through `look_seed`.

**Checks:**
- tests: the same character always looks the same; descriptions are read correctly; no two in a show alike;
- a still of each new part on the Character Vault page;
- before/after stills of 3 shows' casts.

**Downloads:** none. Everything is built from shapes, as now, so it keeps the toon look and costs nothing.
(Optional later: free CC0 character models. Asked first; they would go into `fetch_assets` and the setup docs.)
**Effort:** about 2 days.

**Built 4 December** (backups in `data/backups/*_2026-12-04_b6variety.*`):

| # | What was done | Where |
|---|---|---|
| 1 | Builds: slim, round, tall, short, broad (torso, limbs and head), read from the words ("chubby", "मोटा", "लंबा", "पतला") or picked from the name | `characters._human_variety`, `runtime.js buildHuman` |
| 2 | Faces: eye shapes (round, almond, sleepy), brows (thick, thin, arched), noses (button, long, broad), ear sizes, freckles, rosy cheeks, a tilak; a moustache for some men, a bindi for some Indian women | same |
| 3 | Hair: curly, pigtails, plaits, topknot, side parting, oiled, bald, bald with a fringe, besides short, spiky, long and bun; grey or white with age; no ponytail piece on top of pigtails | same |
| 4 | Clothes: kurta, salwar kameez, dhoti, school uniform, dress, overalls, jacket, shorts ("half pants"), the show's world deciding the Indian ones; a satchel, a watch, bangles | same |
| 5 | Living objects: a talking kite, lamp, pot, ball, umbrella, book, clock, teapot, cup, pencil, box, balloons, star, bell or drum is that thing with eyes, a mouth and small arms and legs (a kite, balloons or a star floats); it no longer holds its own thing | `characters.object_being`, `runtime.js buildObjectBeing` |
| 6 | No two alike in a show: each character is compared with the show's others (build, hair, top colour, height) and moved to another look until clearly different; what the description names is never changed | `characters.design_in_show`, used by the director, the portraits and absent characters |
| 7 | The walking rules use an object being's real width; feathered wings are a little smaller | `blocking._body`, `parts.js` |

Left: the era from the show recipe (ancient, future) does not change clothes yet. Episode 1 now: Gullu round, spiky
hair, kurta and shorts; Chinki pigtails and a dress; पंखु a kite with a face; Dadi a bun and a saree with her stick.
Looks changed, so a scene's old video no longer matches: scenes are made again when the episode is next rendered.

## 3. The GPU busy while nothing is made (discuss first)

**What was found on 3 December:**
- PeakCut's own browser tab used about 52% of the GPU for 3D and 15% for video while nothing was being made;
- it dropped to about 2% once the live stream stopped.

**The causes, in `web/index.html`:**
- **Live-stream previews:** Twitch, YouTube and Kick players, muted and playing by themselves (`playerSrc`, the
  streamer box and the "peek" player). The sidebar's popular streamers show as Live.
- **Two drawing loops that never stop** (`presetDrift` and `tplLoop`, the caption-style previews). They run
  60 times a second on every page, even when no preview is on screen.
- **Episode and scene videos** that play by themselves.
- **3D browsers left behind:** on 4 December, 13 headless PeakCut Chrome browsers (`peakcut3d-*`) were still open after their render or server had closed, from 01:59 to 07:25. The plan: the worker closes its browsers when its program ends, and PeakCut closes any orphaned `peakcut3d-*` browser when it starts.

**Options, recommended first:**
1. **Render mode, automatic:** while an episode is rendering, every live preview is paused and shown as a still
   picture with ▶, and the drawing loops stop. A small note says why. Previews come back when the render ends.
2. **Only what you see plays:**
   - a preview plays only while it is on screen and the tab is open;
   - previews stop when you change page;
   - the two loops sleep when none of their previews is visible.
3. **A setting:** Live previews: Always / When I hover / Off (picture with ▶). The default could be "When I hover".

Options 1 and 2 together leave the streams working as now when you're not rendering, and free the GPU while you
are. **The owner decides which options before anything is built.**

**Checks:**
- the GPU reading in Task Manager, before and after, with the Streamers page open, the home page open and a render
  running;
- the browser tests (`tests/run.py`).

**Effort:** half a day.

## Order

1. **GPU (part 3):** the smallest, and it makes the next two faster to check, since they render stills.
2. **Depth staging (part 1).**
3. **Character variety (part 2).**

After each part: plan 20's table, `00_ROADMAP`, the planning README and the project report are updated.
