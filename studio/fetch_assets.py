"""Everything PeakCut downloads, in one command, for a new computer or a fresh install.

The data folder is never published, so a new computer starts without any of it. After
`pip install -r requirements.txt`, this one command gets the rest and checks the programs PeakCut needs:

    python -m studio.fetch_assets            everything that is missing (about 5 GB downloaded, 6 GB kept, the first time)
    python -m studio.fetch_assets status     what is there, what is missing, and the programs
    python -m studio.fetch_assets 3d         only one group (speech, 3d, voices, motions, sounds, music, ambient, piper,
                                             lipsync, photoreal, animals, fonts, instruments, walks)
    python -m studio.fetch_assets cmu        only the big CMU motion-capture collection (about 1 GB, 3 GB unpacked)

Groups:
- speech: the English speech-to-text model (about 480 MB) for finding clips (studio/fetch_model.py; the server
  would also fetch it on its first start). Other languages: Settings -> Speech models.
- 3d: the Kenney 3D model packs (CC0): trees, rocks, buildings, food, furniture, cars, boats, a shop, a dungeon,
  an arena, retro city streets, modular buildings, toy cars; and six KayKit packs (CC0, github.com/KayKit-Game-Assets:
  city builder, furniture, restaurant, Halloween, space base, dungeon), packed into single .glb files and scaled to
  match Kenney's. Unpacked into the model library (studio/anim3d/models.py; plan 19 Ext 3A and 3C).
- voices: the Kokoro voices (Apache-2.0), the extra voice option for Hindi and English (studio/kokoro.py).
- motions: the Quaternius animation libraries 1 and 2 (CC0): about 90 recorded movements, turned into the Motion
  Vault's library (studio/anim3d/motion_library.py, <data>/assets/motions/library.json; plan 14, Stage 5b).
- sounds: two transition sounds (swish, boom) from the HyperFrames library (Pixabay licence: free, no credit
  needed), made quieter to match the built-in ones (studio/sfx.py; without them the built-in ones are used).
- music: 136 CC0 1.0 Public Domain instrumental tracks (1-3 min each, no credit needed) from the FreePD archive
  (github.com/0lhi/FreePD) across 16 mood folders (playful, calm, wonder, upbeat, emotional, tension, epic,
  horror, jazz_noir, quirky, chiptune, lullaby, synth, devotional, world, electronic).
- ambient: 349 background recordings from BigSoundBank.com (CC0-like: free, commercial use, no credit needed) in 18
  kinds (birds, rain, wind, water, sea, night insects and frogs, farm, crowd, traffic, station, train, children
  playing, room, cave, hospital, factory, fire, church), listed in studio/ambient_sounds.json, made small on the way
  (about 300 MB in all) into data/music/ambient/<kind>/. Your own recordings in those folders are used first
  (studio/soundtrack.py). Plan 19 Ext 3B.
- piper: two offline Spanish voices (Piper, via sherpa-onnx; recordings CC0 and public domain), in the voice picker
  and used when the online voice service cannot be reached (studio/piper.py), and the package that turns their
  text into speech sounds (piper-phonemize-fix, installed with pip). Part of the full download.
  Plan 19 Ext 3D.
- cmu: the CMU motion-capture collection in BVH form (free for any use): 2,548 recordings, of which about 80 acted
  ones (animal impressions, crying, laughing, music, everyday actions) join the Motion Vault's library. Large (1 GB
  download, about 3 GB unpacked). Part of the full download: the episodes use its movements.

- lipsync: Rhubarb Lip Sync 1.14.0 (MIT, github.com/DanielSWolf/rhubarb-lip-sync; about 87 MB, for this computer's
  system): reads each scene's voice and gives the mouth shapes moment by moment, so the 3D mouths move with the real
  sounds, in any language (studio/lipsync.py; plan 20 part N). Part of the full download.

- photoreal: real photo skies (31, by time of day and weather) and real ground and floor surfaces (32: grass, leaves,
  sand, snow, stone, planks, tiles...) from Poly Haven (CC0, no credit needed). The skies are made 4096 wide on the
  way (about 700 MB downloaded, 80 MB kept in all). The film look's skies and ground (studio/anim3d/photoreal.py;
  plan 20 part I). Part of the full download.

- animals: animated animals from Quaternius (CC0, opengameart.org: Farm Animals and Animal Pack Vol.2): cow, horse,
  zebra, pig, sheep, a pug for "dog" and a cat, with their own walk, run and idle. A dog, cow or horse the story names
  is then a real animal that breathes, walks and runs (studio/anim3d/animals.py; plan 20 part G). Part of the full
  download.

- fonts: four Hindi caption fonts (Yatra One, Rozha One, Modak, Kalam; OFL, Google Fonts) for Show settings'
  caption font, and Noto Color Emoji (OFL) so the emoji in headings are drawn on any computer (about 27 MB, into the
  data folder's fonts; studio/render.py HINDI_FONTS, EMOJI_FONTS). Part of the full download.

- instruments: real instrument notes from VCSL, the Versilian Community Sample Library (CC0, no credit needed,
  github.com/sgossner/VCSL): piano, glockenspiel, marimba, harp, kalimba, vibraphone and xylophone, one loudness of
  each recorded note (about 140 MB downloaded, 12 MB kept in data/assets/instruments). Each show's tune and the
  made-here music play on them (studio/instruments.py; Step 6 part A4). Part of the full download.

- walks: 18 walking styles of real people from the 100STYLE dataset (CC BY 4.0: free to use, with a credit line
  in the videos' description or an About page; data/assets/motions/WALKS_CREDIT.txt has the line): plain, old,
  proud, sad, happy, angry, creeping, hurried, heavy, robot, zombie, march, monk, hands in pockets, skipping,
  tiptoe, penguin and chicken. Only the 18 forward walks are read out of the 1.5 GB zip on Zenodo (about 45 MB
  downloaded) and only their measured steps are kept (walks.json, 50 KB). A king then walks proudly, an old man
  slowly, a sad child with the head down (studio/anim3d/walks.py; Step 6 part A5). Part of the full download.

Programs that cannot come from pip are checked and, if missing, how to get them is shown: ffmpeg (video and sound)
and Chrome or Edge (draws the 3D videos).

Each file is downloaded next to where it goes and moved into place only when whole, so a cut-off download never
leaves half a file behind. Anything already there is skipped."""
from __future__ import annotations

import shutil
import sys
import tarfile
import zipfile
from pathlib import Path
from urllib.parse import quote

import httpx

from studio import config

AGENT = {"User-Agent": "Mozilla/5.0 (PeakCut asset fetcher)"}
WAIT = 60   # seconds of silence from the connection before giving up

MODELS_ZIPS = config.DATA_DIR / "assets" / "models" / "_zips"
MOTIONS = config.DATA_DIR / "assets" / "motions" / "source"

KENNEY_PACKS = ["nature-kit", "city-kit-commercial", "city-kit-suburban", "city-kit-roads", "car-kit", "food-kit",
                "furniture-kit", "space-kit", "train-kit", "castle-kit", "pirate-kit", "holiday-kit", "survival-kit",
                "fantasy-town-kit", "graveyard-kit", "platformer-kit",
                # plan 19 Ext 3A (1 December): "mini-market" is now called "mini-shop" on Kenney's site
                "mini-shop", "mini-dungeon", "mini-arena", "retro-urban-kit", "modular-buildings", "toy-car-kit"]
# KayKit packs (CC0, github.com/KayKit-Game-Assets; plan 19 Ext 3C): props and buildings only, no rigged characters.
# Saved as kaykit-<name>.zip next to Kenney's; studio/anim3d/models.py packs and scales them.
KAYKIT_PACKS = {"kaykit-city-builder": "KayKit-City-Builder-Bits-1.0", "kaykit-furniture": "KayKit-Furniture-Bits-1.0",
                "kaykit-restaurant": "KayKit-Restaurant-Bits-1.0", "kaykit-halloween": "KayKit-Halloween-Bits-1.0",
                "kaykit-space-base": "KayKit-Space-Base-Bits-1.0", "kaykit-dungeon": "KayKit-Dungeon-Remastered-1.0"}
KAYKIT_URL = "https://github.com/KayKit-Game-Assets/{}/archive/refs/heads/main.zip"
KOKORO_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2"
QUATERNIUS = ["universal_animation_librarystandard", "universal_animation_library_2standard"]
QUATERNIUS_URL = "https://opengameart.org/sites/default/files/{}.zip"
CMU_URL = "https://github.com/sfd158/cmu-mocap/archive/refs/heads/master.zip"
SOUNDS_URL = "https://raw.githubusercontent.com/heygen-com/hyperframes/main/skills/media-use/audio/assets/sfx/"
SOUNDS = {"swish": ("whoosh-short", 0.46), "boom": ("impact-bass-1", 0.52)}   # ours: (theirs, how much quieter)
# Kenney CC0 audio packs (kenney.nl, CC0: free for commercial use, no credit needed) mapped to sfx.py names
KENNEY_SFX_PACKS = ("impact-sounds", "rpg-audio", "interface-sounds")
KENNEY_SFX = {
    "step_grass_1": ("impact-sounds", "Audio/footstep_grass_000.ogg", 0.45),
    "step_grass_2": ("impact-sounds", "Audio/footstep_grass_001.ogg", 0.45),
    "step_grass_3": ("impact-sounds", "Audio/footstep_grass_002.ogg", 0.45),
    "step_wood_1": ("impact-sounds", "Audio/footstep_wood_000.ogg", 0.45),
    "step_wood_2": ("impact-sounds", "Audio/footstep_wood_001.ogg", 0.45),
    "step_wood_3": ("impact-sounds", "Audio/footstep_wood_002.ogg", 0.45),
    "step_snow_1": ("impact-sounds", "Audio/footstep_snow_000.ogg", 0.45),
    "step_snow_2": ("impact-sounds", "Audio/footstep_snow_001.ogg", 0.45),
    "step_snow_3": ("impact-sounds", "Audio/footstep_snow_002.ogg", 0.45),
    "step_sand_1": ("impact-sounds", "Audio/footstep_carpet_000.ogg", 0.45),
    "step_sand_2": ("impact-sounds", "Audio/footstep_carpet_001.ogg", 0.45),
    "step_sand_3": ("impact-sounds", "Audio/footstep_carpet_002.ogg", 0.45),
    "thud_1": ("impact-sounds", "Audio/impactGeneric_light_000.ogg", 0.55),
    "thud_2": ("impact-sounds", "Audio/impactGeneric_light_001.ogg", 0.55),
    "thud_3": ("impact-sounds", "Audio/impactGeneric_light_002.ogg", 0.55),
    "knock_1": ("impact-sounds", "Audio/impactWood_medium_000.ogg", 0.55),
    "knock_2": ("impact-sounds", "Audio/impactWood_medium_001.ogg", 0.55),
    "knock_3": ("impact-sounds", "Audio/impactWood_medium_002.ogg", 0.55),
    "bell_1": ("impact-sounds", "Audio/impactBell_heavy_000.ogg", 0.45),
    "bell_2": ("impact-sounds", "Audio/impactBell_heavy_001.ogg", 0.45),
    "door_creak_1": ("rpg-audio", "Audio/creak1.ogg", 0.55),
    "door_creak_2": ("rpg-audio", "Audio/creak2.ogg", 0.55),
    "door_creak_3": ("rpg-audio", "Audio/creak3.ogg", 0.55),
    "rustle_1": ("rpg-audio", "Audio/cloth1.ogg", 0.55),
    "rustle_2": ("rpg-audio", "Audio/cloth2.ogg", 0.55),
    "rustle_3": ("rpg-audio", "Audio/cloth3.ogg", 0.55),
    "set_down_1": ("rpg-audio", "Audio/bookPlace1.ogg", 0.55),
    "set_down_2": ("rpg-audio", "Audio/bookPlace2.ogg", 0.55),
    "set_down_3": ("rpg-audio", "Audio/dropLeather.ogg", 0.55),
    "pop_1": ("interface-sounds", "Audio/drop_001.ogg", 0.55),
    "pop_2": ("interface-sounds", "Audio/drop_002.ogg", 0.55),
    "pop_3": ("interface-sounds", "Audio/drop_003.ogg", 0.55),
    "sparkle_1": ("interface-sounds", "Audio/confirmation_001.ogg", 0.48),
    "sparkle_2": ("interface-sounds", "Audio/confirmation_002.ogg", 0.48),
    "tada": ("interface-sounds", "Audio/bong_001.ogg", 0.48),
    "clock_tick_1": ("interface-sounds", "Audio/tick_001.ogg", 0.45),
    "clock_tick_2": ("interface-sounds", "Audio/tick_002.ogg", 0.45),
}
SOUNDS_DIR = config.DATA_DIR / "music" / "sfx"
SOUNDS_CREDITS = ("swish.wav (whoosh-short) and boom.wav (impact-bass-1, both made quieter to match the built-in "
                  "levels) come from the HyperFrames sound library\n(github.com/heygen-com/hyperframes, "
                  "skills/media-use/audio/assets/sfx), which took them from Pixabay.\nPixabay Content License: free for "
                  "commercial use, no attribution needed.\n"
                  "step_*, thud_*, knock_*, bell_*, door_creak_*, rustle_*, set_down_*, pop_*, sparkle_*, tada, and "
                  "clock_tick_* come from Kenney Audio packs\n(kenney.nl: impact-sounds, rpg-audio, interface-sounds).\n"
                  "License: CC0 1.0 Universal (Public Domain Dedication) - free for commercial use, no credit needed.\n"
                  "Delete a file here to go back to the built-in sound of that name.\n")

MUSIC_BASE = "https://raw.githubusercontent.com/0lhi/FreePD/stream/"
MUSIC_DIR = config.DATA_DIR / "music"
MUSIC_TRACKS = {
    "playful": [
        ("Comedy", "Busybody.mp3"),
        ("Upbeat", "Funshine.mp3"),
        ("Comedy", "Going Bananas.mp3"),
        ("Upbeat", "Happy Whistling Ukulele.mp3"),
        ("Comedy", "Holiday Weasel.mp3"),
        ("Comedy", "Llama in Pajama.mp3"),
        ("Comedy", "My Giant Bunny Friend.mp3"),
        ("Comedy", "Spring Chicken.mp3"),
        ("Upbeat", "Ukulele Song.mp3"),
        ("Comedy", "Baltic Levity.mp3"),
        ("Comedy", "Barnville.mp3"),
        ("Comedy", "Barroom Ballet.mp3"),
        ("Comedy", "Circus of Freaks.mp3"),
        ("Comedy", "Comic Game Loop - Mischief.mp3"),
        ("Comedy", "Frogs Legs Rag.mp3"),
        ("Comedy", "Hello! Ma Baby.mp3"),
        ("Comedy", "Joey's Song.mp3"),
        ("Comedy", "Jungle Mission.mp3"),
        ("Comedy", "Maple Leaf Rag.mp3"),
        ("Comedy", "Silly Intro.mp3"),
        ("Comedy", "Take the Ride.mp3"),
        ("Comedy", "The Entertainer.mp3"),
    ],
    "calm": [
        ("World", "Bonfire.mp3"),
        ("Romance", "Champ de tournesol.mp3"),
        ("World", "Connecting Rainbows.mp3"),
        ("Romance", "Lovely Piano Song.mp3"),
        ("Romance", "Parhelion.mp3"),
        ("Romance", "Pond.mp3"),
        ("Scoring", "Slice of Life.mp3"),
        ("Scoring", "Travelers Notebook.mp3"),
        ("Upbeat", "Be Chillin.mp3"),
        ("Upbeat", "Relaxing Ballad.mp3"),
        ("Romance", "Nostalgic Piano.mp3"),
        ("Romance", "Night in Venice.mp3"),
        ("Romance", "Winter.mp3"),
    ],
    "wonder": [
        ("Miscellaneous", "Aquarium.mp3"),
        ("World", "Aquatic City Vanished.mp3"),
        ("Scoring", "Dreams of Vain.mp3"),
        ("Scoring", "Ice and Snow.mp3"),
        ("Scoring", "Magic in the Garden.mp3"),
        ("Scoring", "Novus Initium.mp3"),
        ("Romance", "Piano Magic Motive.mp3"),
        ("Romance", "Shining Stars.mp3"),
        ("Scoring", "The Lagoon.mp3"),
        ("World", "Forest Frolic Loop.mp3"),
        ("World", "Midnight in the Green House.mp3"),
        ("Electronic", "Space Ambience.mp3"),
    ],
    "upbeat": [
        ("Upbeat", "And Just Like That.mp3"),
        ("World", "Bollywood Groove.mp3"),
        ("Miscellaneous", "Celebration.mp3"),
        ("Upbeat", "City Sunshine.mp3"),
        ("Upbeat", "From Page to Practice.mp3"),
        ("Upbeat", "Inspiration.mp3"),
        ("Upbeat", "Inventing Flight.mp3"),
        ("Upbeat", "Motions.mp3"),
        ("Upbeat", "Pickled Pink.mp3"),
        ("World", "Sunny Rasta.mp3"),
        ("Upbeat", "Advertime.mp3"),
        ("Upbeat", "Bar Brawl.mp3"),
        ("Upbeat", "Limit 70.mp3"),
        ("Upbeat", "Screen Saver.mp3"),
        ("Upbeat", "Stereotype News.mp3"),
        ("Upbeat", "Still Pickin.mp3"),
        ("World", "Breaking Bollywood.mp3"),
    ],
    "emotional": [
        ("Romance", "Brothers Unite.mp3"),
        ("Epic", "Emotional Blockbuster 2.mp3"),
        ("Zoned", "Emotional Piano.mp3"),
        ("World", "Eye of Forgiveness.mp3"),
        ("Romance", "Horizon Flare.mp3"),
        ("Miscellaneous", "Nordic Wist.mp3"),
        ("Romance", "Romantic Inspiration.mp3"),
        ("Scoring", "The Drama.mp3"),
        ("World", "The Story.mp3"),
        ("Romance", "Burt's Requiem.mp3"),
        ("Romance", "Isolation Waltz.mp3"),
        ("Romance", "La Citadelle.mp3"),
        ("Romance", "Lucky Break.mp3"),
        ("Romance", "Patience Party.mp3"),
        ("Epic", "Go On Without Me.mp3"),
        ("Epic", "Lonely Mountain.mp3"),
    ],
    "tension": [
        ("Scoring", "After the End.mp3"),
        ("Horror", "Asking Questions.mp3"),
        ("Scoring", "Beginning of Conflict.mp3"),
        ("Scoring", "Find Them.mp3"),
        ("Horror", "Hidden Truth.mp3"),
        ("Horror", "Horror Suspense.mp3"),
        ("Horror", "Mysterious Lights.mp3"),
        ("Horror", "Satin Danger.mp3"),
        ("Scoring", "Action Strike.mp3"),
        ("Scoring", "City Run.mp3"),
        ("Scoring", "Desert Fox.mp3"),
        ("Scoring", "Desert Fox Underscore.mp3"),
        ("Scoring", "Driving Concern.mp3"),
        ("Scoring", "Final Step.mp3"),
        ("Scoring", "Guerilla Tactics.mp3"),
        ("Scoring", "Patron Saint of Heists.mp3"),
        ("Scoring", "Stunted Adventure.mp3"),
    ],
    "epic": [
        ("Epic", "Adventure.mp3"),
        ("Epic", "Adventures of Flying Jack.mp3"),
        ("Epic", "Ancient Rite.mp3"),
        ("Epic", "Battle Ready.mp3"),
        ("Epic", "Behind Enemy Lines.mp3"),
        ("Epic", "Heroic Adventure.mp3"),
        ("Epic", "Honor Bound.mp3"),
        ("Epic", "Kings Trailer.mp3"),
        ("Epic", "Rulers of Our Lands.mp3"),
        ("Epic", "Strength of the Titans.mp3"),
        ("Epic", "Assassin.mp3"),
        ("Epic", "Beyond - part 2.mp3"),
        ("Epic", "Big Eyes.mp3"),
        ("Epic", "Black Knight.mp3"),
        ("Epic", "Cornfield Chase.mp3"),
        ("Epic", "Epic Blockbuster 2.mp3"),
        ("Epic", "Epic Boss Battle.mp3"),
        ("Epic", "Evil Incoming.mp3"),
        ("Epic", "Fanfare X.mp3"),
        ("Epic", "Gothamlicious.mp3"),
        ("Epic", "Hit n Smash.mp3"),
        ("Epic", "Mothership.mp3"),
        ("Epic", "New Hero in Town.mp3"),
        ("Epic", "Night Attack.mp3"),
        ("Epic", "Night Vigil.mp3"),
        ("Epic", "Overture.mp3"),
        ("Epic", "Release the Hybrids.mp3"),
        ("Epic", "The Enemy.mp3"),
        ("Epic", "The Ice Giants.mp3"),
        ("Epic", "The Range.mp3"),
        ("Epic", "Think About It.mp3"),
        ("Epic", "Video Game Blockbuster.mp3"),
    ],
    "horror": [
        ("Horror", "Consecrated Ground.mp3"),
        ("Horror", "Creepy Hallow.mp3"),
        ("Zoned", "Creepy Setting A.mp3"),
        ("Horror", "Cursed Intro.mp3"),
        ("Horror", "Halloween Theme 1.mp3"),
        ("Horror", "Horror Mytery.mp3"),
        ("Horror", "Horroriffic.mp3"),
        ("Horror", "The Abyss.mp3"),
        ("Horror", "The Land of the Dead.mp3"),
        ("Horror", "Alien Invasion.mp3"),
        ("Horror", "Alien Spaceship Atmosphere.mp3"),
        ("Horror", "Cockroaches.mp3"),
        ("Horror", "Dawn of the Apocalypse.mp3"),
        ("Horror", "Footsteps in the Attic.mp3"),
        ("Horror", "Hor Hor.mp3"),
        ("Horror", "Mind Chaos.mp3"),
        ("Horror", "Nightmare.mp3"),
        ("Horror", "Pantscrapper.mp3"),
    ],
    "jazz_noir": [
        ("Miscellaneous", "A Good Bass for Gambling.mp3"),
        ("Comedy", "BeBop for Joey.mp3"),
        ("Zoned", "Chill Cool NIght.mp3"),
        ("Miscellaneous", "Downtown Boogie.mp3"),
        ("Miscellaneous", "Martini Sunset.mp3"),
        ("Miscellaneous", "Murder On The Bayou.mp3"),
        ("Zoned", "No Rocking in the Jazzhands Zone.mp3"),
        ("Comedy", "Drunken Party.mp3"),
        ("Comedy", "Sad Drunken Party.mp3"),
        ("Comedy", "Alls Fair In Love.mp3"),
    ],
    "quirky": [
        ("Comedy", "Fenster's Explanation.mp3"),
        ("Comedy", "Foam Rubber.mp3"),
        ("Comedy", "Holiday Weasel.mp3"),
        ("Comedy", "Hopeful.mp3"),
        ("Comedy", "Managing Mischief.mp3"),
        ("Comedy", "Silly Boy.mp3"),
        ("Comedy", "Spring Chicken.mp3"),
        ("Comedy", "Vintage Party.mp3"),
        ("Comedy", "Wakka Wakka.mp3"),
        ("Comedy", "Attic Secrets.mp3"),
        ("Comedy", "Cha-Cha Ender.mp3"),
        ("Comedy", "Creepy Comedy.mp3"),
        ("Comedy", "Dance of the Tuba Plum Fairy.mp3"),
        ("Comedy", "Fancy Family.mp3"),
        ("Comedy", "Fright Night Twist.mp3"),
        ("Comedy", "Ghost Town.mp3"),
        ("Comedy", "Horns.mp3"),
        ("Comedy", "Krampus's Workshop.mp3"),
        ("Comedy", "Lurking Sloth.mp3"),
        ("Comedy", "Madness of Linda.mp3"),
        ("Comedy", "Monsters in Hotel.mp3"),
        ("Comedy", "Night in the Castle.mp3"),
        ("Comedy", "Organ Filler.mp3"),
        ("Comedy", "Rush.mp3"),
    ],
    "chiptune": [
        ("Electronic", "Bit Bit Loop.mp3"),
        ("Miscellaneous", "Blippy Trance.mp3"),
        ("Zoned", "Electronic F Electrohorse.mp3"),
        ("Zoned", "Electronic I Crazy Fun.mp3"),
        ("Zoned", "Electronic Q 80s Incarnate.mp3"),
        ("Zoned", "Electronic R Blip It.mp3"),
        ("Zoned", "Electronic U Popper.mp3"),
        ("Zoned", "Robot Brain C.mp3"),
        ("Miscellaneous", "Uberpunch.mp3"),
        ("Zoned", "Video Games Trailer.mp3"),
    ],
    "lullaby": [
        ("Zoned", "Calm Sketch for Piano.mp3"),
        ("Zoned", "Dreamy Piano Fantasy.mp3"),
        ("Miscellaneous", "Forest Night.mp3"),
        ("Zoned", "Good Night.mp3"),
        ("Miscellaneous", "Icicles Melting.mp3"),
        ("Miscellaneous", "Infinite Peace.mp3"),
        ("Romance", "Landra's Dream.mp3"),
        ("Zoned", "Native Dream.mp3"),
        ("Miscellaneous", "River Meditation.mp3"),
        ("Miscellaneous", "Wisdom in the Sun.mp3"),
    ],
    "synth": [
        ("Zoned", "Ambient H Spaced Out.mp3"),
        ("Electronic", "Arpent.mp3"),
        ("Electronic", "Chronos.mp3"),
        ("Miscellaneous", "Circuit.mp3"),
        ("Electronic", "Meditating Beat.mp3"),
        ("Zoned", "New Age P Space Kudzu.mp3"),
        ("Zoned", "Space Crystals A.mp3"),
        ("Zoned", "Space Explorers.mp3"),
        ("Zoned", "Space Machine A.mp3"),
        ("Zoned", "Space Machine B.mp3"),
    ],
    "devotional": [
        ("Miscellaneous", "Adding the Sun.mp3"),
        ("Romance", "Amazing Grace.mp3"),
        ("World", "Ambient Bongos.mp3"),
        ("Miscellaneous", "Goldcrest.mp3"),
        ("Miscellaneous", "Neptunian Princess.mp3"),
        ("Zoned", "New Age L Wood Synth.mp3"),
        ("World", "The Desert.mp3"),
    ],
    "world": [
        ("World", "Be Jammin.mp3"),
        ("World", "Blacksmith.mp3"),
        ("World", "Desert Conflict.mp3"),
        ("World", "Hillbilly Swing.mp3"),
        ("World", "Windy Old Weather.mp3"),
        ("World", "Bavarian Seascape.mp3"),
        ("World", "Blood Eagle.mp3"),
        ("World", "Coy Koi.mp3"),
        ("World", "Cumbish.mp3"),
        ("World", "Del Rio Bravo.mp3"),
        ("World", "Le Baguette.mp3"),
        ("World", "Marked.mp3"),
        ("World", "Nomadic Sunset.mp3"),
        ("World", "Northur.mp3"),
        ("World", "Shenzhen Nightlife.mp3"),
        ("World", "Village Tarantella.mp3"),
        ("Romance", "Pina Colada.mp3"),
    ],
    "electronic": [
        ("Electronic", "Beat One.mp3"),
        ("Zoned", "Electronic A Groove Out.mp3"),
        ("Zoned", "Electronic D Turn Around.mp3"),
        ("Electronic", "Favorite.mp3"),
        ("Electronic", "Hear What They Say.mp3"),
        ("Electronic", "Hippety Hop.mp3"),
        ("Electronic", "3 am West End.mp3"),
        ("Electronic", "Backbeat.mp3"),
        ("Electronic", "Beat Thee.mp3"),
        ("Electronic", "Fireworks.mp3"),
        ("Electronic", "Goodnightmare.mp3"),
        ("Scoring", "Funky Energy Loop.mp3"),
    ],
}
# background sounds (plan 19 Ext 3B): BigSoundBank.com recordings by Joseph Sardin, CC0-like (free, commercial use,
# no credit needed, not in Content ID; licence page checked 1 December 2026). The list, by kind, is in
# studio/ambient_sounds.json; each one lands in data/music/ambient/<kind>/bsb_<number>.ogg, made small on the way
# (one channel, at most 3 minutes: a background sound plays very quietly under the voices).
AMBIENT_DIR = MUSIC_DIR / "ambient"
AMBIENT_LIST = Path(__file__).with_name("ambient_sounds.json")
AMBIENT_URL = "https://bigsoundbank.com/UPLOAD/ogg/{}.ogg"
AMBIENT_MAX_SEC = 180
AMBIENT_README = (
    "Background sounds: the quiet sound of a place under each scene (birds, rain, the sea, a market, a train...).\n"
    "\n"
    "One folder per kind of sound. PeakCut picks one recording from the folder of the scene's place, a different one\n"
    "for different episodes.\n"
    "\n"
    "For one particular place (a temple, a ghat, a bazaar...), use places/<place>/ instead: see places/README.txt.\n"
    "\n"
    "Your own recordings: put any .ogg, .mp3, .wav or .flac file into the folder of its kind (for example rain/ or\n"
    "crowd/), with any name that does not start with bsb_. When a folder has your own recordings, PeakCut uses only\n"
    "those for that kind and leaves the downloaded ones aside. A new folder with a new kind name is fine too.\n"
    "\n"
    "Files named bsb_<number>.ogg come from BigSoundBank.com (Joseph Sardin): free, commercial use allowed, no credit\n"
    "needed, not registered in Content ID. Page of each: https://bigsoundbank.com/ + the page in\n"
    "studio/ambient_sounds.json. python -m studio.fetch_assets ambient downloads any that are missing.\n"
)
MUSIC_CREDITS = (
    "All 136 tracks across all 16 mood folders come from the FreePD CC0 archive (https://github.com/0lhi/FreePD).\n"
    "License: CC0 1.0 Universal (Public Domain Dedication) - free for YouTube, no attribution required.\n"
)


def _download(url: str, dest: Path, headers: dict | None = None) -> None:
    """Fetch url into dest, through a temporary file that is renamed only when the download is whole."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with httpx.stream("GET", url, headers={**AGENT, **(headers or {})}, follow_redirects=True,
                      timeout=httpx.Timeout(WAIT, connect=30)) as r:
        r.raise_for_status()
        total, got, shown = int(r.headers.get("content-length") or 0), 0, -1
        with open(part, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                got += len(chunk)
                pct = int(got * 100 / total) if total else -1
                if pct >= 0 and pct // 10 != shown:
                    shown = pct // 10
                    print(f"    {dest.name}: {pct}%", flush=True)
    part.replace(dest)


def _kenney_url(pack: str) -> str:
    """Kenney's site hands out each pack's real file address from its download button."""
    code = ("assets/" + pack).encode().hex()
    r = httpx.get(f"https://kenney.nl/download-link/{code}", headers={**AGENT, "Referer": f"https://kenney.nl/assets/{pack}"},
                  follow_redirects=True, timeout=WAIT)
    r.raise_for_status()
    return r.json()["url"]


# ---------------------------------------------------------------- what is there
def have_3d() -> list[str]:
    return [p for p in KENNEY_PACKS if not (MODELS_ZIPS / f"{p}.zip").is_file()]


def have_voices() -> bool:
    from studio import kokoro
    return kokoro.MODEL_DIR.is_dir() and (kokoro.MODEL_DIR / "voices.bin").is_file()


def have_motions() -> list[str]:
    missing = [q for q in QUATERNIUS if not (MOTIONS / "quaternius" / q).is_dir()]
    from studio.anim3d import motion_library
    if not missing and not motion_library.LIBRARY.is_file():
        missing.append("library.json")   # downloaded, but not yet turned into movements
    return missing


def have_cmu() -> bool:
    return (MOTIONS / "cmu").is_dir() and any((MOTIONS / "cmu").rglob("*.bvh"))


def have_speech() -> bool:
    from studio import fetch_model
    return fetch_model.ready()


def have_sounds() -> list[str]:
    missing = [n for n in SOUNDS if not (SOUNDS_DIR / f"{n}.wav").is_file()]
    missing.extend(n for n in KENNEY_SFX if not (SOUNDS_DIR / f"{n}.wav").is_file())
    return missing


def have_kaykit() -> list[str]:
    return [k for k in KAYKIT_PACKS if not (MODELS_ZIPS / f"{k}.zip").is_file()]


def have_lipsync() -> bool:
    from studio import lipsync
    return lipsync.program() is not None


def have_piper() -> bool:
    from studio import piper   # the voices, and the package that turns their text into speech sounds
    return all(piper.downloaded(n) for n in piper.VOICES) and piper.phonemizer()


def ambient_list() -> list[tuple[str, str, str, int, str]]:
    """Every background recording to download: (kind, sound number, page, seconds, title), from ambient_sounds.json."""
    import json
    d = json.loads(AMBIENT_LIST.read_text(encoding="utf-8"))
    return [(kind, *row) for kind, rows in d.items() if not kind.startswith("_") for row in rows]


def ambient_places() -> list[tuple[str, str]]:
    """(place folder, sound number): the recordings that fit one place well (a beach's waves, a castle's halls), also
    put in data/music/ambient/places/<place>/ (or <place>/night/). From "_places" in ambient_sounds.json."""
    import json
    d = json.loads(AMBIENT_LIST.read_text(encoding="utf-8"))
    return [(place, num) for place, nums in d.get("_places", {}).items() for num in nums]


def have_ambient() -> list[tuple[str, str, str, int, str]]:
    return [a for a in ambient_list() if not (AMBIENT_DIR / a[0] / f"bsb_{a[1]}.ogg").is_file()]


def have_ambient_places() -> list[tuple[str, str]]:
    return [(p, n) for p, n in ambient_places() if not (AMBIENT_DIR / "places" / p / f"bsb_{n}.ogg").is_file()]


def have_music() -> list[tuple[str, str, str]]:
    """Return (mood, category, filename) tuples for music tracks not yet on disk."""
    return [(mood, cat, fname) for mood, tracks in MUSIC_TRACKS.items() for cat, fname in tracks
            if not (MUSIC_DIR / mood / fname).is_file()]


def programs() -> dict:
    """The programs pip cannot install: where each one is, or None."""
    from studio.anim3d import worker
    return {"ffmpeg": shutil.which("ffmpeg"), "ffprobe": shutil.which("ffprobe"), "Chrome or Edge": worker.find_browser()}


HOW_TO_GET = {
    "ffmpeg": "Windows: winget install Gyan.FFmpeg (then open a new terminal); Mac: brew install ffmpeg; "
              "Linux: sudo apt install ffmpeg",
    "ffprobe": "comes with ffmpeg",
    "Chrome or Edge": "Windows has Edge already; otherwise install Google Chrome, or set PEAKCUT_CHROME to a "
                      "Chrome or Chromium program (Linux: sudo apt install chromium)",
}


def status() -> dict:
    """Each group: True when it is all there."""
    return {"speech": have_speech(), "3d": not have_3d() and not have_kaykit(), "voices": have_voices(),
            "motions": not have_motions(), "sounds": not have_sounds(), "music": not have_music(),
            "ambient": not have_ambient() and not have_ambient_places(), "cmu": have_cmu(), "piper": have_piper(),
            "lipsync": have_lipsync(), "photoreal": have_photoreal(), "animals": have_animals(), "fonts": not have_fonts(),
            "instruments": have_instruments(), "walks": have_walks()}


# ---------------------------------------------------------------- getting them
def fetch_3d() -> None:
    missing = have_3d()
    for p in missing:
        print(f"  3D pack {p}", flush=True)
        _download(_kenney_url(p), MODELS_ZIPS / f"{p}.zip", {"Referer": f"https://kenney.nl/assets/{p}"})
    for k in have_kaykit():
        print(f"  3D pack {k}", flush=True)
        _download(KAYKIT_URL.format(KAYKIT_PACKS[k]), MODELS_ZIPS / f"{k}.zip")
        missing.append(k)
    from studio.anim3d import models
    if missing or not (models.LIB / "models.json").is_file():
        print("  unpacking the 3D model library", flush=True)
        models.unpack()


def fetch_voices() -> None:
    if have_voices():
        return
    from studio import kokoro
    tmp = config.MODELS_DIR / "kokoro.tar.bz2"
    print("  Kokoro voices (about 140 MB)", flush=True)
    _download(KOKORO_URL, tmp)
    work = config.MODELS_DIR / "_kokoro_unpack"
    shutil.rmtree(work, ignore_errors=True)
    with tarfile.open(tmp) as tf:
        members = [m for m in tf.getmembers()   # only plain files and folders that stay inside the unpacking folder
                   if (m.isfile() or m.isdir()) and not m.name.startswith(("/", "..")) and ".." not in m.name.split("/")]
        tf.extractall(work, members=members)
    inner = next(work.iterdir())
    if kokoro.MODEL_DIR.exists():
        shutil.rmtree(kokoro.MODEL_DIR)
    inner.replace(kokoro.MODEL_DIR)
    shutil.rmtree(work, ignore_errors=True)
    tmp.unlink(missing_ok=True)


def _unzip(z: Path, out: Path) -> None:
    """Unpack an archive into out (through a temporary folder, so it is whole or not there)."""
    work = out.with_name(out.name + ".part")
    shutil.rmtree(work, ignore_errors=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():   # nothing in an archive may write outside its folder
            target = (work / n).resolve()
            if not str(target).startswith(str(work.resolve())):
                raise ValueError(f"unsafe path in {z.name}: {n}")
        zf.extractall(work)
    if out.exists():
        shutil.rmtree(out)
    work.replace(out)


def fetch_motions() -> None:
    for q in have_motions():
        if q == "library.json":
            continue
        print(f"  motion library {q}", flush=True)
        z = MOTIONS / "quaternius" / f"{q}.zip"
        if not z.is_file():
            _download(QUATERNIUS_URL.format(q), z)
        _unzip(z, MOTIONS / "quaternius" / q)
    from studio.anim3d import motion_library   # the recordings turned into movements our characters can play
    if not motion_library.LIBRARY.is_file():
        print("  turning the recorded movements into the Motion Vault's library", flush=True)
        print(f"  {len(motion_library.build())} movements ready", flush=True)


def fetch_speech() -> None:
    from studio import fetch_model
    fetch_model.ensure()


def fetch_sounds() -> None:
    missing = have_sounds()
    if not missing:
        return
    ff = shutil.which("ffmpeg")
    if not ff:
        print("  the sounds need ffmpeg to be made quieter: install it, then run this again", flush=True)
        return
    import subprocess
    for ours in [n for n in missing if n in SOUNDS]:
        theirs, vol = SOUNDS[ours]
        mp3 = SOUNDS_DIR / f"{ours}.mp3"
        print(f"  sound {ours}", flush=True)
        _download(SOUNDS_URL + theirs + ".mp3", mp3)
        part = SOUNDS_DIR / f"{ours}.part.wav"
        subprocess.run([ff, "-v", "error", "-y", "-i", str(mp3), "-af", f"volume={vol}", str(part)], check=True)
        part.replace(SOUNDS_DIR / f"{ours}.wav")
        mp3.unlink(missing_ok=True)
    need_kenney = [n for n in missing if n in KENNEY_SFX]
    if need_kenney:
        zdir = SOUNDS_DIR / "_zips"
        zdir.mkdir(parents=True, exist_ok=True)
        needed_packs = sorted({KENNEY_SFX[n][0] for n in need_kenney})
        zips = {}
        for pack in needed_packs:
            zp = zdir / f"{pack}.zip"
            if not zp.is_file():
                print(f"  sound pack {pack}", flush=True)
                _download(_kenney_url(pack), zp)
            zips[pack] = zipfile.ZipFile(zp)
        try:
            for ours in need_kenney:
                pack, inner, vol = KENNEY_SFX[ours]
                tmp_ogg = SOUNDS_DIR / f"{ours}.part.ogg"
                part_wav = SOUNDS_DIR / f"{ours}.part.wav"
                tmp_ogg.write_bytes(zips[pack].read(inner))
                subprocess.run([ff, "-v", "error", "-y", "-i", str(tmp_ogg), "-ac", "1", "-ar", "44100",
                                "-af", f"volume={vol}", str(part_wav)], check=True)
                part_wav.replace(SOUNDS_DIR / f"{ours}.wav")
                tmp_ogg.unlink(missing_ok=True)
                print(f"  sound {ours}", flush=True)
        finally:
            for zf in zips.values():
                zf.close()
    (SOUNDS_DIR / "CREDITS.txt").write_text(SOUNDS_CREDITS, encoding="utf-8")


def fetch_music() -> None:
    missing = have_music()
    if not missing:
        return
    for mood, cat, fname in missing:
        print(f"  music {mood}/{fname}", flush=True)
        url = f"{MUSIC_BASE}{quote(cat)}/{quote(fname)}"
        _download(url, MUSIC_DIR / mood / fname)
    credits_file = MUSIC_DIR / "CREDITS.txt"
    if not credits_file.is_file():
        credits_file.write_text(MUSIC_CREDITS, encoding="utf-8")


def ambient_place_folders() -> None:
    """An empty folder for each place PeakCut can set a scene in (data/music/ambient/places/<place>/), for your own
    recordings of it: a temple's bells, a ghat, an Indian bazaar..."""
    from studio.anim3d import sets
    root = AMBIENT_DIR / "places"
    for kit in sets.KITS:
        (root / kit / "night").mkdir(parents=True, exist_ok=True)
    (root / "README.txt").write_text(
        "The background sound of one particular place. Put recordings (.ogg, .mp3, .wav, .flac; any name) into the\n"
        "folder of that place: every scene set there by day then plays one of them (a different one per episode),\n"
        "instead of the general kind (birds, crowd...). The night/ folder inside is for its scenes at night; while it is\n"
        "empty, night scenes there get the usual night sound (crickets). Rain and wind are still added on top when the\n"
        "weather calls for them. Empty folders are simply skipped.\n"
        "\n"
        "Files named bsb_<number>.ogg were put here by python -m studio.fetch_assets ambient (BigSoundBank.com, free,\n"
        "no credit needed). Your own recordings in a folder are used before them.\n", encoding="utf-8")


def fetch_ambient() -> None:
    import subprocess
    import time
    AMBIENT_DIR.mkdir(parents=True, exist_ok=True)
    (AMBIENT_DIR / "README.txt").write_text(AMBIENT_README, encoding="utf-8")
    ambient_place_folders()
    missing = have_ambient()
    ff = shutil.which("ffmpeg")
    if missing:
        print(f"  {len(missing)} background sounds (about 1 MB each once made small; this takes a while)", flush=True)
    failed = []
    for k, (kind, num, _page, sec, title) in enumerate(missing, 1):
        out = AMBIENT_DIR / kind / f"bsb_{num}.ogg"
        raw = AMBIENT_DIR / kind / f"_bsb_{num}.download.ogg"
        print(f"  [{k}/{len(missing)}] {kind}: {title}", flush=True)
        try:
            _download(AMBIENT_URL.format(num), raw)
            if ff:   # one channel, the middle 3 minutes at most, a small file
                skip = max(0, (int(sec) - AMBIENT_MAX_SEC) // 2)
                part = out.with_name(out.stem + ".part.ogg")
                subprocess.run([ff, "-v", "error", "-y", "-ss", str(skip), "-i", str(raw), "-t", str(AMBIENT_MAX_SEC),
                                "-ac", "1", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "1", str(part)], check=True)
                part.replace(out)
                raw.unlink(missing_ok=True)
            else:
                raw.replace(out)
        except Exception as e:  # noqa: BLE001  one sound failing does not stop the rest
            print(f"    could not get it: {e}", flush=True)
            raw.unlink(missing_ok=True)
            failed.append(num)
        time.sleep(0.3)   # gently: one at a time, a short pause between
    for place, num in have_ambient_places():   # the place folders get a copy of the recordings that fit them
        src = next((AMBIENT_DIR / k / f"bsb_{n}.ogg" for k, n, *_r in ambient_list() if n == num), None)
        if src and src.is_file():
            (AMBIENT_DIR / "places" / place).mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, AMBIENT_DIR / "places" / place / f"bsb_{num}.ogg")
    if failed:
        raise RuntimeError(f"{len(failed)} of {len(missing)} background sounds did not download; run it again for the rest")


# what turns text into speech sounds for Piper voices (sherpa-onnx 2.0 no longer does it): Piper's own phonemizer,
# MIT (it includes espeak-ng, GPL-3.0), in a fork with wheels for new Pythons. Pinned to the version checked.
PHONEMIZER = "piper-phonemize-fix==1.2.2"


def fetch_piper() -> None:
    import subprocess
    from studio import piper
    if not piper.phonemizer():
        print(f"  installing {PHONEMIZER} (about 40 MB)", flush=True)
        r = subprocess.run([sys.executable, "-m", "pip", "install", PHONEMIZER], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"pip could not install {PHONEMIZER}: {r.stderr.strip()[-300:]}")
    for name in piper.VOICES:
        if piper.downloaded(name):
            continue
        print(f"  Piper voice {name} (about 70 MB)", flush=True)
        tmp = piper.DIR / f"{name}.tar.bz2"
        _download(piper.URL.format(name), tmp)
        work = piper.DIR / f"_{name}_unpack"
        shutil.rmtree(work, ignore_errors=True)
        with tarfile.open(tmp) as tf:
            members = [m for m in tf.getmembers()   # only plain files and folders that stay inside the unpacking folder
                       if (m.isfile() or m.isdir()) and not m.name.startswith(("/", "..")) and ".." not in m.name.split("/")]
            tf.extractall(work, members=members)
        inner = next(work.iterdir())
        if piper.folder(name).exists():
            shutil.rmtree(piper.folder(name))
        inner.replace(piper.folder(name))
        shutil.rmtree(work, ignore_errors=True)
        tmp.unlink(missing_ok=True)
    (piper.DIR / "CREDITS.txt").write_text(
        "Piper voices (github.com/rhasspy/piper, MIT), converted by sherpa-onnx (Apache-2.0).\n"
        + "".join(f"  {k}: recordings {v[3]} (https://huggingface.co/rhasspy/piper-voices)\n" for k, v in piper.VOICES.items()),
        encoding="utf-8")


def fetch_cmu() -> None:
    if have_cmu():
        return
    print("  CMU motion capture (about 1 GB, this takes a while)", flush=True)
    z = MOTIONS / "cmu.zip"
    if not z.is_file():
        _download(CMU_URL, z)
    _unzip(z, MOTIONS / "cmu")
    z.unlink(missing_ok=True)
    inner = [d for d in (MOTIONS / "cmu").iterdir() if d.is_dir()]
    if len(inner) == 1 and (inner[0] / "data").is_dir():   # GitHub's zip keeps everything in one folder: lift it out
        for item in list(inner[0].iterdir()):
            item.replace(MOTIONS / "cmu" / item.name)
        inner[0].rmdir()
    from studio.anim3d import motion_library   # its acted movements join the Motion Vault's library
    print("  adding the CMU movements to the Motion Vault's library", flush=True)
    print(f"  {len(motion_library.build(force=True))} movements ready", flush=True)


def fetch_lipsync() -> None:
    if have_lipsync():
        return
    from studio import lipsync
    print("  Rhubarb Lip Sync (about 87 MB)", flush=True)
    z = config.MODELS_DIR / "rhubarb.zip"
    _download(lipsync.download_url(), z)
    lipsync.unpack(z)
    z.unlink(missing_ok=True)
    print("  ready" if lipsync.program() else "  unpacked, but the program was not found inside", flush=True)


def have_photoreal() -> bool:
    from studio.anim3d import photoreal
    return not photoreal.missing()


def fetch_photoreal() -> None:
    from studio.anim3d import photoreal
    if have_photoreal():
        return
    print(f"  real skies and surfaces from Poly Haven ({len(photoreal.all_skies())} skies, about 22 MB each to "
          f"download and 2 MB kept; {len(photoreal.all_surfaces())} surfaces, about 2 MB each)", flush=True)
    photoreal.fetch(_download)


GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
# extra caption fonts (OFL, Google Fonts): Hindi display fonts for Show settings' caption font (render.HINDI_FONTS),
# and Noto Color Emoji, so emoji in headings are drawn on any computer (render.EMOJI_FONTS)
FONT_DOWNLOADS = {
    "YatraOne-Regular.ttf": GF + "yatraone/YatraOne-Regular.ttf", "OFL-yatraone.txt": GF + "yatraone/OFL.txt",
    "RozhaOne-Regular.ttf": GF + "rozhaone/RozhaOne-Regular.ttf", "OFL-rozhaone.txt": GF + "rozhaone/OFL.txt",
    "Modak-Regular.ttf": GF + "modak/Modak-Regular.ttf", "OFL-modak.txt": GF + "modak/OFL.txt",
    "Kalam-Bold.ttf": GF + "kalam/Kalam-Bold.ttf", "OFL-kalam.txt": GF + "kalam/OFL.txt",
    "NotoColorEmoji.ttf": GF + "notocoloremoji/NotoColorEmoji-Regular.ttf", "OFL-notocoloremoji.txt": GF + "notocoloremoji/OFL.txt",
}


def have_fonts() -> list[str]:
    return [n for n in FONT_DOWNLOADS if not (config.FONTS_DIR / n).is_file()]


def fetch_fonts() -> None:
    for n in have_fonts():
        print(f"  font {n}", flush=True)
        _download(FONT_DOWNLOADS[n], config.FONTS_DIR / n)


def have_animals() -> bool:
    from studio.anim3d import animals
    return not animals.missing()


def fetch_animals() -> None:
    from studio.anim3d import animals
    if have_animals():
        return
    print("  animals that really move (Quaternius, about 9 MB downloaded, 4 MB kept)", flush=True)
    animals.fetch(_download)


def have_instruments() -> bool:
    from studio import instruments
    return instruments.have()


def fetch_instruments() -> None:
    from studio import instruments
    if instruments.have():
        return
    print("  real instrument notes (VCSL, about 140 MB downloaded, 12 MB kept)", flush=True)
    instruments.fetch(_download)


def have_walks() -> bool:
    from studio.anim3d import walks
    return walks.have()


def fetch_walks() -> None:
    from studio.anim3d import walks
    if walks.have():
        return
    print("  walking styles (100STYLE, CC BY 4.0: 18 walks read out of the zip, about 45 MB)", flush=True)
    walks.fetch()


GROUPS = {"speech": fetch_speech, "3d": fetch_3d, "voices": fetch_voices, "motions": fetch_motions,
          "sounds": fetch_sounds, "music": fetch_music, "ambient": fetch_ambient, "cmu": fetch_cmu,
          "piper": fetch_piper, "lipsync": fetch_lipsync, "photoreal": fetch_photoreal,
          "animals": fetch_animals, "fonts": fetch_fonts, "instruments": fetch_instruments,
          "walks": fetch_walks}
# cmu is part of it too (owner's decision, 1 December): its acted movements are used by the episodes, so a computer
# set up without it would act them more plainly than this one
EVERYTHING = ["speech", "3d", "voices", "motions", "sounds", "music", "ambient", "piper", "cmu", "lipsync", "photoreal", "animals", "fonts", "instruments", "walks"]
OPTIONAL: tuple = ()


def _report() -> bool:
    """Print what is there and what is missing. True when PeakCut has everything it needs."""
    ok = True
    for k, there in status().items():
        print(f"  {k:9} {'ready' if there else 'missing' + (' (optional)' if k in OPTIONAL else '')}")
        ok = ok and (there or k in OPTIONAL)
    for name, where in programs().items():
        print(f"  {name:9} {'found' if where else 'MISSING: ' + HOW_TO_GET[name]}")
        ok = ok and bool(where)
    return ok


def main() -> None:
    args = sys.argv[1:] or ["all"]
    if args == ["status"]:
        sys.exit(0 if _report() else 1)
    names = EVERYTHING if args == ["all"] else args
    failed = []
    for n in names:
        if n not in GROUPS:
            sys.exit(f"Unknown group {n!r}. Use one of: all, status, {', '.join(GROUPS)}")
        print(f"[{n}]", flush=True)
        try:
            GROUPS[n]()
        except Exception as e:  # noqa: BLE001  one group failing does not stop the others
            print(f"  could not get {n}: {e}", flush=True)
            failed.append(n)
    print("\nWhat PeakCut has now:")
    ready = _report()
    if failed:
        sys.exit(f"\nSome downloads did not finish ({', '.join(failed)}). Check the internet connection and run this again: "
                 "what is already there is kept.")
    print("\nAll set." if ready else "\nDownloads done; install the programs marked MISSING above.")


if __name__ == "__main__":
    main()
