"""Story visuals: what the narration and the dialogue talk about appears on screen, at the word.

"Why are the stars falling from the sky?"   → shooting stars streak down the sky; the camera looks up; everyone
                                              looks up, surprised.
"वो गाड़ी आ रही है!"                          → a car drives into the scene; a quick cut-in shows it.
"याद है, पापा की पतंग…" (a memory or wish)    → a thought bubble with a kite over the speaker's head.

find_cues() reads the scene's words (with their times from the voice) and lines, in English, Hinglish and Hindi.
The script writer can also ask for something directly: a line's "show": [{"thing": "car", "how": "enter"}].
The Director (director.py) turns the cues into props, sky effects, camera shots and reactions; the runtime
(web/studio3d/story.js) builds and animates them.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- what can be shown
# (name, word pattern, kind, how). kind: "fx" (something happening in the world or sky) or "prop" (a thing).
# how for fx: "sky" (the camera looks up) or "around" (seen in the normal shots).
# how for props: "drop" (falls in), "drive" (drives in), "pop" (appears), "float" (hovers), "fly" (rises into the sky).
STAR = r"stars?|taare|tare|sitare|तारा|तारे|तारों|सितारा|सितारे|सितारों"
FALL = r"fall|falling|fell|falls|shooting|gir|girne|girte|गिर|गिरा|गिरी|गिरे|गिरने|गिरते|गिरती|टूट|टूटा|टूटते|टूटता"
SNOW = r"snow|snowing|barf|baraf|बर्फ|बर्फ़|हिमपात"
LEXICON = [
    ("rain", r"rain|raining|rainy|baarish|barish|barsaat|बारिश|बरसात|बूँदें|बूंदें", "fx", "around"),
    ("lightning", r"lightning|thunder|storm|bijli|toofan|tufan|बिजली|तूफ़ान|तूफान|गरज", "fx", "sky"),
    ("fireworks", r"fireworks?|patakhe|pataakhe|aatishbaazi|diwali|पटाखे|पटाखों|आतिशबाज़ी|आतिशबाजी|दिवाली", "fx", "sky"),
    ("rainbow", r"rainbow|indradhanush|इंद्रधनुष", "fx", "sky"),
    ("moon", r"moon|chand|chaand|चाँद|चांद|चंदा|चंद्रमा", "fx", "sky"),
    ("sun", r"sun|sunshine|suraj|sooraj|सूरज|सूर्य|धूप", "fx", "sky"),
    ("birds", r"birds?|chidiya|chidiyan|panchhi|चिड़िया|चिड़ियाँ|चिड़ियों|पंछी|पक्षी|पक्षियों", "fx", "sky"),
    ("butterflies", r"butterfl(?:y|ies)|titli|titliyan|तितली|तितलियाँ|तितलियों", "fx", "around"),
    ("sparkles", r"magic|magical|jaadu|jadu|chamak|glitter|sparkle|जादू|जादुई|चमक|चमत्कार", "fx", "around"),
    ("wind", r"wind|windy|aandhi|hawa|हवा|आंधी|आँधी", "fx", "around"),
    ("ghost", r"ghosts?|bhoot|bhut|aatma|spirit|भूत|भूतों|आत्मा|चुड़ैल|साया", "prop", "float"),
    ("car", r"cars?|gaadi|gadi|truck|jeep|taxi|गाड़ी|गाडी|गाड़ियाँ|ट्रक|जीप|टैक्सी|कार", "prop", "drive"),
    ("bicycle", r"bicycle|cycle|bike|साइकिल|साईकिल", "prop", "drive"),
    # vehicles people ride in (roadmap Step 1 extras): "बस" alone also means "enough", so only its plurals here;
    # the acting names a bus in English ("board", target "bus")
    ("auto", r"autos?|auto-?rickshaws?|rickshaws?|rikshaw|riksha|tuk-?tuks?|ऑटो|आटो|रिक्शा|रिक्शे|रिक्शों", "prop", "drive"),
    ("bus", r"bus|buses|बसें|बसों", "prop", "drive"),
    ("tractor", r"tractors?|ट्रैक्टर|ट्रेक्टर", "prop", "drive"),
    ("cart", r"carts?|bullock-?carts?|bailgadi|bailgaadi|thela|thelas|बैलगाड़ी|बैलगाडी|ठेला|ठेले|तांगा|टांगा", "prop", "drive"),
    ("scooter", r"scooters?|scooty|motorbikes?|motorcycles?|स्कूटर|स्कूटी|मोटरसाइकिल|मोटरसायकल|बाइक", "prop", "drive"),
    ("ball", r"balls?|gend|गेंद|फुटबॉल|football", "prop", "drop"),
    ("cake", r"cake|birthday|केक|जन्मदिन", "prop", "pop"),
    ("gift", r"gifts?|present|tohfa|uphaar|तोहफ़ा|तोहफा|उपहार|गिफ्ट", "prop", "drop"),
    ("box", r"box|boxes|dibba|sandook|baksa|डिब्बा|डिब्बे|डब्बा|संदूक|बक्सा|बक्से|बक्सों", "prop", "drop"),
    ("treasure", r"treasure|khazana|khajana|ख़ज़ाना|खज़ाना|खजाना", "prop", "pop"),
    ("book", r"books?|kitab|kitaab|किताब|किताबें|पुस्तक", "prop", "drop"),
    # things to sit on ("sits on the bench"): the character sits on it, not beside it (director.SEAT_THINGS)
    ("bench", r"benches|bench|बेंच|बेंचें", "prop", "set"),
    ("chair", r"chairs?|kursi|kursiyan|कुर्सी|कुर्सियाँ|कुर्सियां", "prop", "set"),
    ("sofa", r"sofas?|couch|couches|सोफ़ा|सोफा|दीवान", "prop", "set"),
    ("stool", r"stools?|moodha|मोढ़ा|मूढ़ा|स्टूल", "prop", "set"),
    ("log", r"logs?|lattha|लट्ठा|लट्ठे|तना", "prop", "set"),
    ("charpai", r"charpai|charpoy|khaat|khat|खाट|चारपाई", "prop", "set"),
    ("pot", r"pots?|cooking-?pot|pateela|patila|handi|haandi|kadhai|पतीला|पतीले|हांडी|हंडिया|कड़ाही|कढ़ाई|भगोना", "prop", "pop"),
    ("bat", r"bat|bats|cricket-?bat|balla|बल्ला|बल्ले|बैट", "prop", "pop"),
    # things that hold other things ("आम टोकरी में", "the key on the table": CONTAINERS below)
    ("basket", r"baskets?|tokri|tokra|dalia|टोकरी|टोकरियाँ|टोकरा|डलिया", "prop", "pop"),
    ("table", r"tables?|mez|mez|मेज़|मेज|टेबल|टेबिल", "prop", "set"),
    ("plate", r"plates?|thali|thaali|थाली|प्लेट|तश्तरी", "prop", "pop"),
    ("bag", r"bags?|jhola|thaila|थैला|थैले|झोला|झोले|बैग|बस्ता", "prop", "pop"),
    ("letter", r"letter|chitthi|khat|चिट्ठी|चिठ्ठी|पत्र", "prop", "drop"),
    ("map", r"map|naksha|नक्शा|नक़्शा", "prop", "pop"),
    ("key", r"keys?|chabi|chaabi|चाबी|चाभी", "prop", "drop"),
    ("phone", r"phone|mobile|फ़ोन|फोन|मोबाइल", "prop", "pop"),
    ("clock", r"clock|ghadi|घड़ी", "prop", "pop"),
    ("lantern", r"lantern|lamp|diya|lalten|लालटेन|दीया|दिया|दीपक|लैंप", "prop", "pop"),
    ("candle", r"candles?|mombatti|मोमबत्ती", "prop", "pop"),
    ("fire", r"fire|campfire|aag|आग|अलाव", "prop", "pop"),
    ("flower", r"flowers?|phool|फूल|फूलों", "prop", "pop"),
    ("apple", r"apples?|seb|सेब", "prop", "drop"),
    ("mango", r"mangoes|mangos?|आमों", "prop", "drop"),
    ("laddoo", r"laddoos?|ladoos?|laddu|लड्डू", "prop", "pop"),
    ("honey", r"honey|shahad|शहद", "prop", "pop"),
    ("icecream", r"ice-?cream|आइसक्रीम", "prop", "pop"),
    ("egg", r"eggs?|anda|अंडा|अंडे", "prop", "drop"),
    ("umbrella", r"umbrella|chhata|chhatri|छाता|छतरी", "prop", "pop"),
    ("drum", r"drums?|dhol|ढोल|नगाड़ा", "prop", "pop"),
    ("crown", r"crown|mukut|ताज|मुकुट", "prop", "float"),
    ("kite", r"kites?|patang|पतंग", "prop", "fly"),
    ("balloons", r"balloons?|gubbare|gubbara|गुब्बारा|गुब्बारे", "prop", "fly"),
    ("orb", r"orbs?|glowing|shining|chamakti|चमकती|चमकता|रोशनी|roshni|गोला|गोले", "prop", "float"),
    ("door", r"doors?|darwaza|darwaja|darvaza|दरवाज़ा|दरवाजा|दरवाज़े|दरवाजे|दरवाज़ों|दरवाजों|किवाड़|किवाड़", "prop", "set"),
    ("gate", r"gates?|phatak|फाटक|गेट|द्वार", "prop", "set"),
    ("bell", r"bells?|ghanti|घंटी", "prop", "pop"),
    ("boat", r"boat|naav|nav|नाव|कश्ती", "prop", "pop"),
    ("rocket", r"rocket|रॉकेट", "prop", "fly"),
    ("banana", r"bananas?|kela|kele|केला|केले", "prop", "drop"),
    ("coconut", r"coconuts?|nariyal|नारियल", "prop", "drop"),
    ("monkey", r"monkeys?|bandar|बंदर|बंदरों", "prop", "pop"),
    ("dog", r"dogs?|puppy|kutta|kutte|कुत्ता|कुत्ते|पिल्ला", "prop", "pop"),
    ("cat", r"cats?|billi|बिल्ली|बिल्लियाँ", "prop", "pop"),
    ("elephant", r"elephants?|haathi|hathi|हाथी|हाथियों", "prop", "pop"),
    ("parrot", r"parrots?|sparrows?|tota|तोता|तोते|गौरैया", "prop", "fly"),
    ("snake", r"snakes?|saanp|साँप|सांप", "prop", "pop"),
    ("horse", r"horses?|ghoda|ghode|घोड़ा|घोड़े", "prop", "drive"),
    # only with the real animals downloaded (studio/anim3d/animals.py): no shape of their own without it
    ("cow", r"cows?|gaay|gaai|gai|गाय|गायें|गायों|गैया", "prop", "pop"),
    ("pig", r"pigs?|suar|suwar|सुअर|सूअर|सुअरों", "prop", "pop"),
    ("sheep", r"sheep|lamb|bhed|bhedein|भेड़|भेड़ें|भेड़ों|मेमना", "prop", "pop"),
    ("zebra", r"zebras?|ज़ेबरा|जेब्रा|जेबरा", "prop", "pop"),
    ("sword", r"swords?|talwar|तलवार|तलवारें", "prop", "pop"),
    ("wand", r"wands?|chhadi|छड़ी", "prop", "pop"),
    ("broom", r"brooms?|jhadu|झाड़ू", "prop", "pop"),
    ("coin", r"coins?|sikka|sikke|सिक्का|सिक्के", "prop", "pop"),
    ("rope", r"ropes?|rassi|रस्सी", "prop", "drop"),
    ("stick", r"sticks?|danda|lathi|डंडा|लाठी", "prop", "pop"),
    ("jewel", r"jewels?|diamonds?|heera|नगीना|हीरा", "prop", "float"),
    ("net", r"nets?|jaal|जाल", "prop", "pop"),
    ("torch", r"torch|torches|mashal|मशाल", "prop", "pop"),
    ("shield", r"shields?|dhaal|ढाल", "prop", "pop"),
    ("arrow", r"arrows?|teer|तीर|बाण", "prop", "fly"),
]
_RX = [(name, re.compile(rf"^(?:{pat})$", re.I), kind, how) for name, pat, kind, how in LEXICON]

# colour words in every form a Hindi sentence uses (नीला, नीली, नीले), in Hinglish and in English
_COLORS = [
    (r"pink|gulabi|gulaabi|गुलाबी", 0xff69b4),
    (r"red|laal|lal|लाल|सुर्ख़|सुर्ख", 0xe74c3c),
    (r"sky-?blue|aasmani|asmani|आसमानी", 0x6ec6ff),
    (r"blue|neela|nila|neeli|nili|neele|नीला|नीली|नीले", 0x3498db),
    (r"green|hara|hari|hare|हरा|हरी|हरे", 0x2ecc71),
    (r"yellow|peela|pila|peeli|peele|पीला|पीली|पीले", 0xf1c40f),
    (r"gold|golden|sunahra|sunehra|sunahri|sunehri|सुनहरा|सुनहरी|सुनहरे|सोने", 0xf2c14e),
    (r"silver|silvery|chandi|chaandi|चाँदी|चांदी|रुपहला|रुपहली", 0xd0d7de),
    (r"purple|violet|baingani|jamuni|बैंगनी|जामुनी", 0x9b59b6),
    (r"orange|narangi|kesari|नारंगी|केसरिया|भगवा", 0xff8a1f),
    (r"black|kaala|kala|kaali|kaale|काला|काली|काले", 0x222222),
    (r"white|safed|सफ़ेद|सफेद|श्वेत", 0xf8f9fa),
    (r"brown|bhoora|bhura|भूरा|भूरी|भूरे", 0x8a5a2b),
]
_CRX = [(re.compile(rf"^(?:{p})$", re.I), hex_c) for p, hex_c in _COLORS]
_SIZES = [
    (re.compile(r"^(?:tiny|small|little|chhota|chhoti|छोटा|छोटी)$", re.I), 0.65),
    (re.compile(r"^(?:big|huge|giant|large|bada|badi|बड़ा|बड़ी)$", re.I), 1.45),
]

# places and buildings named in a line: (name, words, the sets that already are that place). Said in the place itself,
# the camera turns to it; said elsewhere, it is seen in the distance (or in a thought bubble indoors).
NATURE = {"village", "farm", "field", "river", "lake", "ghat", "mountain", "forest_green", "forest_autumn", "jungle",
          "garden", "playground", "ruins", "temple", "waterfall", "highway", "graveyard", "snow"}
PLACES = [
    ("temple", r"temples?|mandir|mandiron|मंदिर|मन्दिर|मंदिरों|शिवालय|देवालय", {"temple", "ghat"}),
    ("haveli", r"haveli|havelis|mansion|हवेली|हवेलियों|कोठी", {"haveli", "haunted_house"}),
    ("palace", r"palace|fort|mahal|qila|kila|महल|किला|क़िला|किले|राजमहल", {"palace"}),
    ("castle", r"castles?", {"castle"}),
    ("mountain", r"mountains?|hills?|pahad|pahaad|pahadi|parvat|पहाड़|पहाड़ी|पहाड़ों|पहाड़ियों|पर्वत|पर्वतों", {"mountain", "snow"}),
    ("river", r"rivers?|nadi|नदी|नदियों|नदिया", {"river", "ghat"}),
    ("lake", r"lakes?|pond|jheel|talab|झील|तालाब", {"lake"}),
    ("waterfall", r"waterfalls?|jharna|झरना|झरने|जलप्रपात", {"waterfall"}),
    ("school", r"schools?|स्कूल|विद्यालय|पाठशाला", {"school", "playground"}),
    ("hospital", r"hospital|अस्पताल", {"hospital"}),
    ("train", r"trains?|railgadi|ट्रेन|रेल|रेलगाड़ी", {"station", "train_interior"}),
    ("tree", r"trees?|ped|पेड़|पेड़ों|वृक्ष|बरगद|पीपल", NATURE),
    ("well", r"kuan|kuaan|कुआँ|कुआं|कुएँ|कुएं", set()),
    ("hut", r"huts?|jhopdi|झोपड़ी|झोंपड़ी", set()),
    ("tower", r"towers?|minar|मीनार|टावर", set()),
    ("bridge", r"bridge|पुल", {"river"}),
    ("cave", r"caves?|gufa|गुफा|गुफ़ा", {"cave"}),
]
_PRX = [(name, re.compile(rf"^(?:{pat})$", re.I), kits) for name, pat, kits in PLACES]
MAX_PLACES = 2


def place_named(word: str):
    """(place, the sets that are that place) for a word that names a place or building, else None."""
    for name, rx, kits in _PRX:
        if rx.match(word):
            return name, kits
    return None


def place_kits(name: str) -> set:
    return next((kits for n, _rx, kits in _PRX if n == name), set())
_STAR, _FALL, _SNOW = (re.compile(rf"^(?:{p})$", re.I) for p in (STAR, FALL, SNOW))
MEMORY = re.compile(r"remember|dream|wish|imagine|used to|once upon|yaad|sapna|kaash|socho|याद|सपना|सपने|काश|सोचो|"
                    r"कल्पना|बचपन|पुराना|पुरानी", re.I)
_STRIP = re.compile(r"[^\wऀ-ॿ-]+")
FX_DURATION = {"lightning": 1.6, "fireworks": 5.0, "falling_stars": 5.0, "birds": 5.0, "sparkles": 2.0, "wind": 4.0,
               "stars": 6.0}
STAY = {"rain", "snowfall", "rainbow", "moon", "sun", "butterflies"}   # these stay to the end of the scene
SKY_FX = {"falling_stars", "stars", "fireworks", "rainbow", "moon", "sun", "birds", "lightning"}
MAX_PROPS, MAX_FX = 3, 2


def _key(w: str) -> str:
    return _STRIP.sub("", str(w)).lower()


ONLY_WITH_ANIMALS = {"cow", "pig", "sheep", "zebra"}


def _usable(name: str) -> bool:
    """An animal named only for the real animals is a thing in the story only when it is downloaded."""
    if name not in ONLY_WITH_ANIMALS:
        return True
    from studio.anim3d import animals
    return animals.for_story(name) is not None


def _match(word: str):
    for name, rx, kind, how in _RX:
        if rx.match(word) and _usable(name):
            return name, kind, how
    # Hindi plural and "of the" forms: केलों → केला / केले, किताबों → किताब, गेंदें → गेंद
    for end in ("ों", "ें", "ियों", "ियाँ"):
        if word.endswith(end) and len(word) > len(end) + 1:
            base = word[: -len(end)]
            for cand in (base + "ा", base + "े", base, base + "ी"):
                for name, rx, kind, how in _RX:
                    if rx.match(cand) and _usable(name):
                        return name, kind, how
    return None


# how many: "तीन केले" (three bananas), "ढेर सारे" (lots of)
_COUNTS = [(re.compile(r"^(?:two|do|दो|दोनों|pair)$", re.I), 2), (re.compile(r"^(?:three|teen|tin|तीन)$", re.I), 3),
           (re.compile(r"^(?:four|char|chaar|चार)$", re.I), 4), (re.compile(r"^(?:five|paanch|panch|पाँच|पांच)$", re.I), 5),
           (re.compile(r"^(?:many|lots|several|kai|कई|ढेर|ढेरों|सारे|बहुत)$", re.I), 4)]
# where it is, from the words of its line
PLACE_WORDS = [
    ("tree", re.compile(r"पेड़|पेड़ों|पेड|डाल|डाली|डालियों|शाख|tree|branch|लटक|hanging|hangs", re.I)),
    ("hand", re.compile(r"हाथ में|हाथों में|हाथ मे|in (?:his|her|my|their|your) hands?|holding|पकड़े|पकड़ा", re.I)),
    ("ground", re.compile(r"ज़मीन|जमीन|धरती|फ़र्श|फर्श|on the ground|on the floor", re.I)),
]
# what happens to it, at the word that says so
EVENT_WORDS = [
    ("sway", re.compile(r"^(?:हिल|हिलने|हिलते|हिलती|झूल|झूलने|झूलते|लहरा|लहराने|sway|sways|swaying|swing|swings|swinging|dangl)", re.I)),
    ("fall", re.compile(r"^(?:गिर|गिरा|गिरी|गिरे|गिरने|fell|falls|falling|drops?|dropped)", re.I)),
    ("fly_off", re.compile(r"^(?:उड़|उड़ा|उड़ी|उड़ने|उड़कर|flew|flies|flying)", re.I)),
    ("glow", re.compile(r"^(?:चमक|चमकने|चमकते|चमकती|चमकीले|जगमग|glow|glows|glowing|shine|shines|shining|sparkl)", re.I)),
    ("break", re.compile(r"^(?:टूट|टूटा|टूटी|टूटे|फूट|broke|breaks|broken|shatter)", re.I)),
    ("open", re.compile(r"^(?:खुल|खुला|खुली|खुले|खुलने|खोल|खोला|खोली|खोलो|खोलते|opens?|opened|opening)", re.I)),
]


# things that hold other things: "in" (the thing sits down inside, its top showing) or "on" (it rests on top)
CONTAINERS = {"basket": "in", "box": "in", "pot": "in", "bag": "in", "treasure": "in",
              "table": "on", "plate": "on", "bench": "on", "chair": "on", "stool": "on", "sofa": "on",
              "charpai": "on", "log": "on"}
_IN_AFTER = {"में", "मे", "पर", "अंदर", "भीतर", "ऊपर", "मैं"}
_IN_BEFORE = {"in", "inside", "into", "on", "onto", "upon"}
_ARTICLES = {"the", "a", "an", "my", "his", "her", "our", "their", "your", "this", "that", "its", "big", "small", "old"}


def container_in(text: str, name: str) -> str:
    """The container a thing is in or on, from its line ("आम टोकरी में हैं", "the key is on the table"), else ""."""
    toks = [_key(w) for w in str(text or "").split()]
    for i, w in enumerate(toks):
        m = _match(w) if w else None
        if not m or m[0] == name or m[0] not in CONTAINERS:
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if nxt in _IN_AFTER or (nxt in ("के", "की") and i + 2 < len(toks) and toks[i + 2] in _IN_AFTER):
            return m[0]
        j = i - 1
        while j >= 0 and toks[j] in _ARTICLES:
            j -= 1
        if j >= 0 and toks[j] in _IN_BEFORE:
            return m[0]
    return ""


def placement(text: str) -> str:
    """Where a thing is, from its line: "tree" (hanging on a tree), "hand" (held), "ground", or ""."""
    for name, rx in PLACE_WORDS:
        if rx.search(text or ""):
            return name
    return ""


def events_in(line_words: list[dict]) -> list[dict]:
    """What happens to a thing in its line, each at its word: [{"t", "do"}] (sway, fall, fly_off, glow, break)."""
    out = []
    for w in line_words:
        k = _key(w.get("w", ""))
        for name, rx in EVENT_WORDS:
            if rx.match(k) and not any(e["do"] == name for e in out):
                out.append({"t": round(float(w["s"]), 3), "do": name})
    return out


def _modifiers(prev_words: list[str]) -> dict:
    """Color hex and/or size scale from the 1-2 words right before a prop ("pink banana", "गुलाबी केला")."""
    out: dict = {}
    for w in prev_words:
        for rx, n in _COUNTS:
            if rx.match(w):
                out["count"] = n
                break
        for rx, hex_c in _CRX:
            if rx.match(w):
                out["color"] = hex_c
                break
        for rx, sc in _SIZES:
            if rx.match(w):
                out["scale"] = sc
                break
    return out


def _match_extra(word: str, extra: list | None):
    """A thing of the series' own Prop Vault (studio/anim3d/props.py), by one of its words."""
    for name, rx, kind, how in extra or []:
        if rx.match(word):
            return name, kind, how
    return None


def _match_word(word: str, extra: list | None):
    """One word: the built-in lexicon first, then the series' own things. But a thing the show has designed and kept
    wins over a sky effect of the same word (4 December: the owner's "bird" and "hawa" are seen as those things, on
    the Things page and in the scenes, not as birds flying past or blowing leaves). Over a built-in thing it never
    wins: a kept thing's many words (a chest's "box") would take common words away."""
    m = _match(word)
    if m and m[1] == "fx":
        return _match_extra(word, extra) or m
    return m or _match_extra(word, extra)


def thing_named(text: str, extra: list | None = None):
    """The lexicon entry a free-form "show" thing points to ("a red car" → car), or None."""
    toks = [_key(w) for w in str(text).split()]
    # a whole name first ("treasure map", also inside "a shiny magic lamp"), longest first, then word by word
    for n in range(len(toks), 1, -1):
        for i in range(len(toks) - n + 1):
            m = _match_extra(" ".join(toks[i:i + n]), extra)
            if m:
                return m
    for i, w in enumerate(toks):
        m = _match_word(w, extra)
        if m:
            return m
        p = place_named(w)
        if p:
            return p[0], "place", "far"
    return None


# what the sun or moon does in a line (plan 20 part E): it sets, it rises, or it is simply there
_SKY_SET = re.compile(r"ढल|डूब|अस्त|छिप|ओझल|\bset\b|\bsets\b|setting|went down|going down|goes down|sinking|sank|sunset|dusk", re.I)
_SKY_RISE = re.compile(r"निकल|उग|उदय|चढ़|\brise\b|rises|rising|\brose\b|came up|comes up|coming up|sunrise|dawn", re.I)


def sky_motion(text: str) -> str:
    """"set", "rise" or "stay" for the sun or moon a line names ("सूरज ढल रहा है" sets, "सूरज निकल आया" rises,
    "धूप" or a plain mention stays where it is)."""
    t = str(text or "")
    if _SKY_SET.search(t):
        return "set"
    if _SKY_RISE.search(t):
        return "rise"
    return "stay"


def find_cues(lines: list[dict], spans: list, words: list[dict], scene_end: float, extra: list | None = None) -> list[dict]:
    """[{name, kind, how, t0, t1, line, bubble}] in time order, at most MAX_PROPS props and MAX_FX effects."""
    cues: list[dict] = []
    seen: set[str] = set()

    def line_at(t: float) -> int:
        for i, sp in enumerate(spans):
            if sp[0] - 0.05 <= t <= sp[1] + 0.05:
                return i
        return -1

    def add(name, kind, how, t, li, mods=None):
        if name in seen:
            # said again with a colour or size ("गुलाबी केले" after the script asked for "banana"): it keeps them
            have = next((c for c in cues if c["name"] == name), None)
            if have is not None and mods and kind in ("prop", "fx"):
                for k in ("color", "scale", "count"):
                    if k in mods and k not in have:
                        have[k] = mods[k]
            if have is not None and kind == "prop" and 0 <= li < len(spans):   # "the door … opened", said later
                lw = [w for w in words if spans[li][0] - 0.05 <= float(w["s"]) <= spans[li][1] + 0.05]
                for e in events_in(lw):
                    if e["t"] >= t - 0.05 and e not in have.setdefault("events", []):
                        have["events"].append(e)
            return
        if kind == "prop" and sum(c["kind"] == "prop" for c in cues) >= MAX_PROPS:
            return
        if kind == "fx" and sum(c["kind"] == "fx" for c in cues) >= MAX_FX:
            return
        if kind == "place" and sum(c["kind"] == "place" for c in cues) >= MAX_PLACES:
            return
        text = str(lines[li].get("text", "")) if 0 <= li < len(lines) else ""
        bubble = kind in ("prop", "place") and bool(MEMORY.search(text)) and str(lines[li].get("speaker", "")).lower() != "narrator"
        t1 = scene_end if (kind in ("prop", "place") and not bubble) or name in STAY else min(scene_end, t + FX_DURATION.get(name, 4.0))
        if bubble:
            t1 = min(scene_end, t + 3.6)
        seen.add(name)
        cue = {"name": name, "kind": kind, "how": "bubble" if bubble else how, "t0": round(max(0.0, t), 3),
               "t1": round(t1, 3), "line": li}
        if kind == "prop" and 0 <= li < len(lines):   # where it is and what happens to it, from its line
            lw = [w for w in words if spans and li < len(spans) and spans[li][0] - 0.05 <= float(w["s"]) <= spans[li][1] + 0.05]
            pl = placement(text)
            if pl:
                cue["place"] = pl
            box = container_in(text, name) if name not in CONTAINERS or CONTAINERS.get(name) == "in" else ""
            if box and not bubble:   # in a basket, on the table: it sits in or on that thing (director.py)
                cue["in"] = box
            ev = [e for e in events_in(lw) if e["t"] >= t - 0.05 or e["do"] in ("sway", "glow")]
            if ev:
                cue["events"] = ev
        if mods and kind == "prop" and mods.get("count", 1) > 1:
            cue["count"] = mods["count"]
        if name in ("sun", "moon"):   # what the words say it does: sets, rises, or is just there
            cue["motion"] = sky_motion(text)
        if mods and kind in ("prop", "fx"):   # a blue glow, golden sparkles, a pink banana
            if "color" in mods:
                cue["color"] = mods["color"]
            if "scale" in mods:
                cue["scale"] = mods["scale"]
        cues.append(cue)

    # 1. what the script asks for
    for i, ln in enumerate(lines):
        for item in ln.get("show") or []:
            thing = item.get("thing") if isinstance(item, dict) else str(item)
            m = thing_named(thing or "", extra)
            if m and i < len(spans):
                how = (item.get("how") if isinstance(item, dict) else "") or m[2]
                mods = _modifiers([_key(w) for w in str(thing or "").split()])
                add(m[0], m[1], "bubble" if how == "bubble" else m[2], spans[i][0] + 0.3, i, mods)
    # 2. words said, line by line (a line's own words decide "falling stars" vs "stars", "snowfall")
    keyed = [dict(w, k=_key(w.get("w", ""))) for w in words]
    for idx, w in enumerate(keyed):
        k = w["k"]
        if not k:
            continue
        li = line_at(float(w["s"]))
        same_line = [x["k"] for x in keyed if line_at(float(x["s"])) == li]
        if _STAR.match(k):
            add("falling_stars" if any(_FALL.match(x) for x in same_line) else "stars", "fx", "sky", w["s"], li)
            continue
        if _SNOW.match(k) and any(_FALL.match(x) for x in same_line):
            add("snowfall", "fx", "around", w["s"], li)
            continue
        m = _match_word(k, extra)
        if m:
            # the colour or size said just before it ("नीली चमक", "गुलाबी रंग के निशान"), else just after it
            # ("केले बिल्कुल गुलाबी"), in the same line
            prev = [keyed[j]["k"] for j in range(max(0, idx - 3), idx) if line_at(float(keyed[j]["s"])) == li]
            mods = _modifiers(prev)
            if "color" not in mods:
                after = [keyed[j]["k"] for j in range(idx + 1, min(len(keyed), idx + 3)) if line_at(float(keyed[j]["s"])) == li]
                # (only a colour or a size after it: a number after it is about something else, "यह गाड़ी तो बहुत
                # तेजी से" is "this cart, very fast", not "many carts"; 2 December)
                mods = {**{k: v for k, v in _modifiers(after).items() if k != "count"}, **mods}
            n_before = len(seen)
            add(m[0], m[1], m[2], w["s"], li, mods)
            if len(seen) > n_before:
                cues[-1]["word"] = k   # the word it was heard as (the director may find it means another thing)
            continue
        p = place_named(k)
        if p:
            add(p[0], "place", "far", w["s"], li)
    cues.sort(key=lambda c: c["t0"])
    return cues
