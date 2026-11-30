"""The motion library: recorded movements (motion capture) turned into Motion Vault movements (plan 14, Stage 5b).

Two free collections of recordings are used (downloaded by `python -m studio.fetch_assets motions` and `... cmu`):
  - the Quaternius Universal Animation Libraries 1 and 2 (CC0): about 90 game movements on one skeleton (glTF);
  - the CMU motion-capture collection (free for any use): 2,548 recordings of real people (BVH), among them acted
    single actions that suit a children's show: animal impressions, crying, laughing, playing the drums, brushing
    teeth, peek-a-boo, the chicken dance...
Our characters are not built on those skeletons, but they have the same main joints, so each recording is turned into
the key poses the 3D engine already plays (studio/anim3d/motions.py, web/studio3d/motion.js):

  1. the skeleton is posed frame by frame (every bone's turn and place from the recording, parent by parent);
  2. for each frame, where each part points is measured in the body's own directions at that moment (forward, left,
     up; taken from the hips, so a recording where the person turns around still reads right): each upper arm from
     the shoulder to the elbow and each thigh from the hip to the knee, how much the elbows and knees bend, the spine (hips to neck), the head's forward direction, and how high the
     hips are above the floor;
  3. those directions become our joint angles (arm raised forward and out to the side, leg forward, body lean, turn
     and tilt, head nod and turn, a hop or crouch); body lean is softened, since our characters have big heads on
     short bodies;
  4. a long recording keeps its liveliest stretch of at most 6 seconds (the one where the most moves).
Fingers and wrists are left out (our characters have neither); elbows and knees are kept (roadmap Step 2).

build() writes <data>/assets/motions/library.json (fetch_assets runs it after downloading); the Motion Vault looks
there before asking the AI. Which recording means which action, with its English and Hindi words, is in CLIPS
(Quaternius) and CMU_CLIPS. Movements the 3D studio already does by hand (walking, sitting, waving) are left out.
"""
from __future__ import annotations

import json
import logging
import math
import re
import struct
from pathlib import Path

import numpy as np

from studio import config

log = logging.getLogger("peakcut.motion_library")

SOURCE = config.DATA_DIR / "assets" / "motions" / "source" / "quaternius"
CMU_SOURCE = config.DATA_DIR / "assets" / "motions" / "source" / "cmu" / "data"
LIBRARY = config.DATA_DIR / "assets" / "motions" / "library.json"
FILES = [
    "universal_animation_librarystandard/Animation Library[Standard]/Godot/AnimationLibrary_Godot_Standard.glb",
    "universal_animation_library_2standard/Universal Animation Library 2 [Standard]/Unreal-Godot/UAL2_Standard.glb",
]
# the libraries name the same bones differently (Quaternius 1, Quaternius 2, CMU)
BONES = {
    "hips": ("DEF-hips", "pelvis", "Hips"), "neck": ("DEF-neck", "neck_01", "Neck"), "head": ("DEF-head", "Head"),
    "arm_l": ("DEF-upper_arm.L", "upperarm_l", "LeftArm"), "elbow_l": ("DEF-forearm.L", "lowerarm_l", "LeftForeArm"),
    "hand_l": ("DEF-hand.L", "hand_l", "LeftHand"),
    "arm_r": ("DEF-upper_arm.R", "upperarm_r", "RightArm"), "elbow_r": ("DEF-forearm.R", "lowerarm_r", "RightForeArm"),
    "hand_r": ("DEF-hand.R", "hand_r", "RightHand"),
    "leg_l": ("DEF-thigh.L", "thigh_l", "LeftUpLeg"), "knee_l": ("DEF-shin.L", "calf_l", "LeftLeg"),
    "foot_l": ("DEF-foot.L", "foot_l", "LeftFoot"),
    "leg_r": ("DEF-thigh.R", "thigh_r", "RightUpLeg"), "knee_r": ("DEF-shin.R", "calf_r", "RightLeg"),
    "foot_r": ("DEF-foot.R", "foot_r", "RightFoot"),
}
KEYS_PER_SECOND = 8
MAX_SECONDS = 6.0
OUR_HIP = 0.62    # how high our characters' hips are, for turning a recording's hop or crouch into ours
BODY_BEND = 0.55  # our characters have big heads on short bodies: a full-size lean or sideways bend looks like a fall
HEAD_DOWN = 0.5   # and a big head tipped fully down hides the face
FACE_DOWN = 25    # degrees: the most the face may look down (body lean and head nod together)
UP = np.array([0.0, 1.0, 0.0])

# Quaternius recording -> (our action name, loops?, the words for it in English and Hindi); None: not used
CLIPS = {
    "Farm_Watering": ("water_plants", False, ["water", "water_plants", "pour", "pour_water", "sprinkle", "irrigate",
                                               "पानी डालना", "पानी डालती", "पानी डालता", "सींचना", "सींचती", "सींचता"]),
    "Consume": ("drink", False, ["drink", "sip", "gulp", "पीना", "पीता", "पीती", "पी"]),
    "Idle_FoldArms_Loop": ("fold_arms", True, ["fold_arms", "cross_arms", "arms_crossed", "हाथ बाँधना", "हाथ बांधे"]),
    "Idle_TalkingPhone_Loop": ("talk_on_phone", True, ["phone", "call", "talk_on_phone", "on_phone", "फ़ोन", "फोन"]),
    "Idle_No_Loop": ("shake_head", True, ["shake_head", "say_no", "refuse", "disagree", "मना", "मना करना", "ना"]),
    "Yes": ("agree", False, ["agree", "say_yes", "हाँ कहना", "सहमत"]),
    "Idle_Lantern_Loop": ("hold_lantern", True, ["hold_lantern", "lantern", "लालटेन"]),
    "Idle_Torch_Loop": ("hold_torch", True, ["hold_torch", "torch", "मशाल"]),
    "TreeChopping_Loop": ("chop", True, ["chop", "chop_wood", "cut_tree", "axe", "लकड़ी काटना"]),
    "Farm_Harvest": ("harvest", False, ["harvest", "reap", "gather", "फसल काटना", "बटोरना"]),
    "Farm_PlantSeed": ("plant", False, ["plant", "sow", "plant_seed", "बोना", "बोता", "बोती", "बीज"]),
    "LayToIdle": ("get_up", False, ["get_up", "stand_up", "wake_up", "rise", "उठना", "उठता", "उठती", "उठ"]),
    "Hit_Knockback": ("knocked_back", False, ["knocked_back", "pushed_back", "stagger", "लड़खड़ाना"]),
    "Hit_Chest": ("get_hit", False, ["get_hit", "hurt", "ouch", "चोट"]),
    "Hit_Head": ("bump_head", False, ["bump_head", "hit_head", "सिर टकराना"]),
    "Death01": ("faint", False, ["faint", "collapse", "pass_out", "बेहोश", "गिर पड़ना"]),
    "Fixing_Kneeling": ("fix", True, ["fix", "repair", "kneel", "mend", "ठीक करना", "मरम्मत", "घुटने"]),
    "Interact": ("press", False, ["press", "press_button", "ring_bell", "knock", "बटन दबाना", "दबाना", "खटखटाना"]),
    "Punch_Jab": ("punch", False, ["punch", "jab", "box", "मुक्का", "घूँसा"]),
    "Punch_Cross": ("punch_hard", False, ["punch_hard", "strike"]),
    "Melee_Hook": ("hook_punch", False, ["hook_punch", "swing_fist"]),
    "Roll": ("roll", False, ["roll", "somersault", "tumble", "लुढ़कना", "कलाबाज़ी"]),
    "Crouch_Fwd_Loop": ("sneak", True, ["sneak", "tiptoe", "creep", "दबे पाँव", "चुपके से"]),
    "Spell_Simple_Shoot": ("cast_spell", False, ["cast_spell", "magic", "spell", "जादू", "जादू करना", "मंत्र"]),
    "Spell_Simple_Idle_Loop": ("magic_ready", True, ["magic_ready", "conjure"]),
    "Sword_Attack": ("sword_attack", False, ["sword", "slash", "sword_attack", "तलवार", "वार"]),
    "Sword_Regular_Combo": ("sword_fight", False, ["sword_fight", "fence", "duel", "तलवारबाज़ी"]),
    "Sword_Block": ("block", False, ["block", "defend", "guard", "बचाव", "रोकना"]),
    "Idle_Shield_Loop": ("hold_shield", True, ["hold_shield", "shield", "ढाल"]),
    "Swim_Fwd_Loop": ("swim", True, ["swim", "swimming", "तैरना", "तैरता", "तैरती"]),
    "Swim_Idle_Loop": ("tread_water", True, ["tread_water", "float_in_water"]),
    "Driving_Loop": ("drive", True, ["drive", "steer", "driving", "गाड़ी चलाना", "चलाना", "चलाता"]),
    "Zombie_Walk_Fwd_Loop": ("zombie_walk", True, ["zombie_walk", "zombie", "ज़ॉम्बी"]),
    "Zombie_Scratch": ("scratch", False, ["scratch", "claw", "खरोंचना"]),
    "Idle_Rail_Loop": ("lean_on_rail", True, ["lean_on_rail", "lean", "टेक लगाना"]),
    "Idle_Rail_Call": ("call_out", False, ["call_out", "shout_to", "पुकारना", "आवाज़ देना"]),
    "NinjaJump_Start": ("leap", False, ["leap", "ninja_jump", "छलाँग"]),
    "Slide_Loop": ("slide", True, ["slide", "फिसलना", "फिसलता", "फिसलती"]),
    "Jog_Fwd_Loop": ("jog", True, ["jog", "jogging"]),
    "Walk_Formal_Loop": ("march", True, ["march", "strut", "parade", "मार्च"]),
    "Idle_Talking_Loop": ("explain", True, ["explain", "gesture", "talk_with_hands", "समझाना", "समझाता", "समझाती"]),
    "Sitting_Talking_Loop": ("sit_and_talk", True, ["sit_and_talk"]),
    "Chest_Open": ("lift_lid", False, ["lift_lid", "open_chest", "open_box", "संदूक खोलना"]),
    # added 30 November (the rest of the pack's new movements; the pistols and the punches are left out for children)
    "Walk_Carry_Loop": ("carry_load", True, ["carry_load", "carry_box", "carry_basket", "lug", "ढोना", "ढोता", "ढोती",
                                              "उठाकर ले जाना"]),   # ("carry" alone means hold: acting.py)
    "Sprint_Loop": ("sprint", True, ["sprint", "race", "dash", "run_fast", "सरपट", "तेज़ दौड़ना"]),
    "OverhandThrow": ("throw_far", False, ["throw_far", "overarm_throw", "bowl", "bowling", "fling", "दूर फेंकना",
                                           "गेंदबाज़ी"]),
    "ClimbUp_1m_RM": ("climb_up", False, ["climb_up", "climb_wall", "climb_onto", "scramble_up", "दीवार पर चढ़ना"]),
    "Crouch_Idle_Loop": ("squat", True, ["squat", "squat_down", "wait_crouched", "उकड़ूँ", "उकड़ूँ बैठना"]),
    "PickUp_Table": ("pick_from_table", False, ["pick_from_table", "pick_up_from_table", "take_from_table",
                                                "मेज़ से उठाना"]),
    "Push_Loop": ("push_hard", True, ["push_hard", "push_cart", "shove", "push_heavy", "धक्का देना", "धकेलना"]),
    "Sword_Idle": ("sword_ready", True, ["sword_ready", "on_guard", "draw_sword", "तलवार निकालना"]),
    "Dance_Loop": ("disco", True, ["disco", "disco_dance", "groove", "party_dance", "डिस्को"]),
    "Zombie_Idle_Loop": ("zombie_idle", True, ["zombie_idle", "zombie_stand", "zombie_sway"]),
    "Hit_Knockback_RM": None, "Idle_Loop": None, "A_TPose": None,
}


def _animal(a: str, hindi: list) -> list:
    """The ways a script may ask for acting like an animal ("act_like_monkey", "बंदर जैसा")."""
    return [f"act_like_{a}", f"like_{a}", f"imitate_{a}", f"pretend_{a}", f"{a}_dance", *hindi]


# CMU recording -> (our action name, loops?, words). The recording is <subject>_<take> in data/<subject, 3 digits>/.
# Chosen from the collection's index (cmu-mocap-index-text.txt): clear single actions, mostly the acted ones.
CMU_CLIPS = {
    # feelings
    "79_72": ("cry", True, ["cry", "weep", "sob", "रोना", "रोता", "रोती", "रो"]),
    "79_70": ("laugh", True, ["laugh", "giggle", "हँसना", "हँसता", "हँसती", "हंसना", "हँस"]),
    "79_71": ("feel_sad", True, ["feel_sad", "sad", "sulk", "उदास", "दुखी"]),
    "79_73": ("be_scared", True, ["be_scared", "scared", "tremble", "frightened", "डरना", "डरता", "डरती", "डर"]),
    "79_74": ("upset", True, ["upset", "angry_gesture", "fume", "नाराज़", "ग़ुस्सा"]),
    "79_69": ("rejoice", False, ["rejoice", "overjoyed", "very_happy", "celebrate_wildly", "ख़ुशी से उछलना"]),
    "79_68": ("shiver", True, ["shiver", "feel_cold", "cold", "ठिठुरना", "काँपना", "ठंड"]),
    "141_13": ("stretch", False, ["stretch", "yawn", "stretch_and_yawn", "अंगड़ाई", "जम्हाई", "उबासी"]),
    "141_27": ("mope", True, ["mope", "droop", "मुँह लटकाना"]),
    "141_21": ("shrug_big", False, ["shrug_big"]),
    "80_48": ("argue", True, ["argue", "quarrel", "बहस", "झगड़ना"]),
    # greetings and play
    "79_06": ("shake_hands", False, ["shake_hands", "handshake", "हाथ मिलाना"]),
    "141_22": ("high_five", False, ["high_five", "हाई फ़ाइव", "ताली मारना"]),
    "141_18": ("peek_a_boo", True, ["peek_a_boo", "peekaboo", "झाँकना", "आँख मिचौली"]),
    "141_26": ("bow", False, ["bow", "curtsey", "take_a_bow", "झुककर नमस्ते", "झुकना"]),
    "143_31": ("hopscotch", False, ["hopscotch", "स्टापू", "लंगड़ी"]),
    "143_34": ("chicken_dance", True, ["chicken_dance"]),
    "143_35": ("macarena", True, ["macarena"]),
    "143_36": ("airplane", True, ["airplane", "fly_like_a_plane", "plane", "हवाई जहाज़", "हवाई जहाज"]),
    "49_06": ("cartwheel", False, ["cartwheel", "कार्टव्हील", "पहिया"]),
    "13_29": ("jumping_jacks", True, ["jumping_jacks", "exercise", "workout", "कसरत", "व्यायाम"]),
    "24_01": ("teapot_rhyme", False, ["teapot_rhyme", "im_a_little_teapot", "teapot"]),
    "60_01": ("salsa", True, ["salsa", "salsa_dance"]),
    "93_03": ("charleston", True, ["charleston"]),
    "13_26": ("direct_traffic", True, ["direct_traffic", "signal", "ट्रैफ़िक"]),
    "141_10": ("toss_and_catch", False, ["toss_and_catch", "toss", "catch", "पकड़ना", "उछालना"]),
    "143_24": ("kick", False, ["kick", "लात मारना", "लात"]),
    "10_01": ("kick_ball", False, ["kick_ball", "football", "soccer", "फ़ुटबॉल", "फुटबॉल"]),
    "06_02": ("dribble", True, ["dribble", "basketball", "बास्केटबॉल"]),
    "79_92": ("frisbee", False, ["frisbee", "throw_disc"]),
    "111_03": ("crawl", True, ["crawl", "रेंगना", "घुटनों के बल चलना"]),
    "91_16": ("limp", True, ["limp", "लँगड़ाना", "लंगड़ाना"]),
    "87_04": ("backflip", False, ["backflip", "flip", "कलाबाज़ी लगाना"]),
    # music
    "79_17": ("play_violin", True, ["play_violin", "violin", "वायलिन"]),
    "79_18": ("play_drums", True, ["play_drums", "drums", "drum", "ढोल बजाना", "ढोल", "ड्रम"]),
    "79_19": ("play_piano", True, ["play_piano", "piano", "पियानो"]),
    # everyday life
    "79_04": ("dig", True, ["dig", "shovel", "खोदना", "खोदता", "खोदती"]),
    "79_05": ("sew", True, ["sew", "stitch", "सिलना", "सिलाई"]),
    "79_09": ("slice", True, ["slice", "cut_bread", "ब्रेड काटना"]),
    "79_10": ("cut_vegetables", True, ["cut_vegetables", "chop_onions", "सब्ज़ी काटना", "प्याज़ काटना"]),
    "79_13": ("stir", True, ["stir", "mix", "whisk", "मिलाना", "घोलना", "चलाना"]),
    "79_14": ("knead", True, ["knead", "make_dough", "आटा गूँधना", "गूँधना"]),
    "79_20": ("hang_picture", False, ["hang_picture", "तस्वीर टाँगना"]),
    "79_21": ("put_on_clothes", False, ["put_on_clothes", "dress_up", "get_dressed", "कपड़े पहनना"]),
    "79_23": ("put_on_jacket", False, ["put_on_jacket", "put_on_coat", "जैकेट पहनना"]),
    "79_28": ("put_on_hat", False, ["put_on_hat", "wear_cap", "टोपी पहनना"]),
    "79_25": ("lift_heavy", False, ["lift_heavy", "heave", "carry_heavy", "भारी सामान उठाना"]),
    "79_30": ("push_swing", True, ["push_swing", "झूला झुलाना"]),
    "79_31": ("write_on_board", True, ["write_on_board", "write", "chalkboard", "लिखना", "लिखता", "लिखती"]),
    "80_14": ("teach", True, ["teach", "lecture", "पढ़ाना", "पढ़ाता", "पढ़ाती"]),
    "79_34": ("fish", True, ["fish", "go_fishing", "मछली पकड़ना"]),
    "79_37": ("dial_phone", False, ["dial_phone", "dial", "नंबर मिलाना"]),
    "79_41": ("sip_tea", False, ["sip_tea", "sip_coffee", "चाय पीना", "चुस्की"]),
    "79_43": ("paint", True, ["paint", "paint_wall", "रंगना", "पेंट करना", "रंग करना"]),
    "79_44": ("wash_window", True, ["wash_window", "clean_window", "wipe", "खिड़की साफ़ करना", "पोंछना"]),
    "79_55": ("sweep", True, ["sweep", "broom", "झाड़ू लगाना", "झाड़ू"]),
    "79_77": ("vacuum", True, ["vacuum", "वैक्यूम"]),
    "79_81": ("brush_teeth", True, ["brush_teeth", "brush", "ब्रश करना", "दाँत साफ़ करना"]),
    "79_84": ("comb_hair", True, ["comb_hair", "comb", "कंघी करना", "बाल सँवारना"]),
    "79_85": ("type", True, ["type", "typing", "use_laptop", "टाइप करना"]),
    "79_86": ("shoot_arrow", False, ["shoot_arrow", "bow_and_arrow", "archery", "तीर चलाना", "तीर"]),
    "79_87": ("rake", True, ["rake", "rake_leaves", "पत्ते बटोरना"]),
    "79_88": ("swat_fly", False, ["swat_fly", "swat", "मक्खी भगाना"]),
    "79_89": ("hold_baby", True, ["hold_baby", "cradle", "rock_baby", "गोद में लेना", "बच्चे को झुलाना"]),
    "79_90": ("wash_hands", True, ["wash_hands", "wash", "हाथ धोना", "धोना"]),
    "79_93": ("lift_weights", True, ["lift_weights", "weightlifting", "वज़न उठाना"]),
    "79_94": ("flex", False, ["flex", "show_muscles", "मसल दिखाना"]),
    # acting like animals
    "79_45": ("act_like_bear", True, _animal("bear", ["भालू जैसा", "भालू की तरह"])),
    "79_47": ("act_like_chicken", True, _animal("chicken", ["मुर्गी जैसा", "मुर्गी की तरह"])),
    "79_48": ("act_like_elephant", True, _animal("elephant", ["हाथी जैसा", "हाथी की तरह"])),
    "79_49": ("act_like_monkey", True, _animal("monkey", ["बंदर जैसा", "बंदर की तरह"])),
    "79_50": ("act_like_mouse", True, _animal("mouse", ["चूहे जैसा", "चूहे की तरह"])),
    "79_53": ("act_like_dog", True, _animal("dog", ["कुत्ते जैसा", "कुत्ते की तरह"])),
    "79_54": ("act_like_snake", True, _animal("snake", ["साँप जैसा", "साँप की तरह"])),
    "79_56": ("act_like_dinosaur", True, _animal("dinosaur", ["डायनासोर जैसा", "डायनासोर की तरह"]) + ["act_like_trex"]),
    "79_58": ("act_like_bird", True, _animal("bird", ["चिड़िया जैसा", "चिड़िया की तरह", "flap_wings"])),
    "79_59": ("act_like_cat", True, _animal("cat", ["बिल्ली जैसा", "बिल्ली की तरह"])),
    "79_61": ("act_like_cow", True, _animal("cow", ["गाय जैसा", "गाय की तरह"])),
    "79_63": ("act_like_tiger", True, _animal("tiger", ["शेर जैसा", "बाघ जैसा", "शेर की तरह"]) + ["act_like_lion", "roar"]),
    "79_64": ("act_like_penguin", True, _animal("penguin", ["पेंगुइन जैसा"])),
    "79_65": ("act_like_horse", True, _animal("horse", ["घोड़े जैसा", "घोड़े की तरह"])),
    "80_49": ("act_like_gorilla", True, _animal("gorilla", ["गोरिल्ला जैसा"])),
}


# ---------------------------------------------------------------- a skeleton that can be posed at any time
def _quat_mat(q) -> np.ndarray:
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _axis_mat(axis: str, deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "X":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "Y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class _Glb:
    """A Quaternius glTF file: its skeleton and its recordings (each one an "animation")."""

    def __init__(self, path: Path):
        b = path.read_bytes()
        n = struct.unpack("<I", b[12:16])[0]
        self.j = json.loads(b[20:20 + n])
        off = 20 + n
        blen = struct.unpack("<I", b[off:off + 4])[0]
        self.bin = b[off + 8: off + 8 + blen]
        self.nodes = self.j["nodes"]
        self.parent = {c: i for i, nd in enumerate(self.nodes) for c in nd.get("children", [])}
        self.index = {nd.get("name"): i for i, nd in enumerate(self.nodes)}
        self.anim: dict = {}

    def accessor(self, i: int) -> np.ndarray:
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        data = np.frombuffer(self.bin, dtype=np.float32, count=a["count"] * width, offset=start)
        return data.reshape(a["count"], width) if width > 1 else data

    def bone(self, key: str) -> int | None:
        return next((self.index[n] for n in BONES[key] if n in self.index), None)

    def length(self) -> float:
        return max((float(self.accessor(s["input"]).max()) for s in self.anim.get("samplers", [])), default=0.0)

    def world(self, t: float | None) -> dict:
        """Every bone's world matrix (4x4) at time t (None: the skeleton at rest)."""
        local = {i: [np.array(nd.get("translation", [0, 0, 0]), float), np.array(nd.get("rotation", [0, 0, 0, 1]), float),
                     np.array(nd.get("scale", [1, 1, 1]), float)] for i, nd in enumerate(self.nodes)}
        if t is not None:
            for ch in self.anim.get("channels", []):
                node, path = ch["target"].get("node"), ch["target"]["path"]
                if node is None or path not in ("translation", "rotation", "scale"):
                    continue
                s = self.anim["samplers"][ch["sampler"]]
                local[node][{"translation": 0, "rotation": 1, "scale": 2}[path]] = _sample(
                    self.accessor(s["input"]), self.accessor(s["output"]), t, path == "rotation")
        world: dict = {}

        def get(i):
            if i not in world:
                tr, q, sc = local[i]
                m = np.eye(4)
                m[:3, :3] = _quat_mat(q) * sc
                m[:3, 3] = tr
                world[i] = get(self.parent[i]) @ m if i in self.parent else m
            return world[i]

        for i in range(len(self.nodes)):
            get(i)
        return world


def _sample(times: np.ndarray, values: np.ndarray, t: float, quat: bool) -> np.ndarray:
    if t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    i = int(np.searchsorted(times, t) - 1)
    u = (t - times[i]) / max(1e-6, times[i + 1] - times[i])
    a, b = values[i], values[i + 1]
    if quat and float(np.dot(a, b)) < 0:   # the short way round
        b = -b
    v = a + (b - a) * u
    return v / np.linalg.norm(v) if quat else v


class _Bvh:
    """A CMU BVH file: a skeleton (joints with offsets and rotation channels) and its frames."""

    def __init__(self, path: Path):
        text = path.read_text(encoding="utf-8", errors="replace")
        head, _, motion = text.partition("MOTION")
        self.names, self.parent, self.offset, self.channels = [], [], [], []
        stack: list[int] = []
        pending = None
        for tok_line in head.splitlines():
            tok = tok_line.split()
            if not tok:
                continue
            if tok[0] in ("ROOT", "JOINT"):
                pending = tok[1]
            elif tok[0] == "End":
                pending = None
                stack.append(-1)   # an end point: no channels, nothing to keep
                continue
            elif tok[0] == "{":
                if pending is not None:
                    self.names.append(pending)
                    self.parent.append(next((s for s in reversed(stack) if s >= 0), None))
                    self.offset.append(np.zeros(3))
                    self.channels.append([])
                    stack.append(len(self.names) - 1)
                    pending = None
                elif not stack or stack[-1] != -1:
                    stack.append(-1)
            elif tok[0] == "}":
                if stack:
                    stack.pop()
            elif tok[0] == "OFFSET" and stack and stack[-1] >= 0:
                self.offset[stack[-1]] = np.array([float(v) for v in tok[1:4]])
            elif tok[0] == "CHANNELS" and stack and stack[-1] >= 0:
                self.channels[stack[-1]] = tok[2:2 + int(tok[1])]
        lines = motion.strip().splitlines()
        self.frames = int(re.search(r"Frames:\s*(\d+)", motion).group(1))
        self.dt = float(re.search(r"Frame Time:\s*([\d.]+)", motion).group(1))
        data = [ln for ln in lines if ln.strip() and ln.strip()[0] in "-0123456789."]
        self.motion = np.array([[float(v) for v in ln.split()] for ln in data[:self.frames]])
        self.frames = len(self.motion)
        self.start = []
        k = 0
        for ch in self.channels:
            self.start.append(k)
            k += len(ch)
        self.index = {n: i for i, n in enumerate(self.names)}

    def bone(self, key: str) -> int | None:
        return next((self.index[n] for n in BONES[key] if n in self.index), None)

    def length(self) -> float:
        return self.frames * self.dt

    def world(self, t: float | None) -> dict:
        row = None if t is None else self.motion[min(self.frames - 1, max(0, int(round(t / self.dt))))]
        world: dict = {}
        for i in range(len(self.names)):
            pos, rot = self.offset[i].copy(), np.eye(3)
            if row is not None:
                for j, ch in enumerate(self.channels[i]):
                    v = row[self.start[i] + j]
                    if ch.endswith("position"):
                        pos[{"X": 0, "Y": 1, "Z": 2}[ch[0]]] += v
                    else:
                        rot = rot @ _axis_mat(ch[0], v)
            m = np.eye(4)
            m[:3, :3] = rot
            m[:3, 3] = pos
            p = self.parent[i]
            world[i] = world[p] @ m if p is not None else m
        return world


# ---------------------------------------------------------------- measuring a pose in our joints
def _unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v


def _flat(v):
    return _unit(v - UP * float(v @ UP))


def _measure(sk, b: dict, w: dict, ctx: dict) -> dict:
    """One frame of a recording as our joint angles (radians; lift in metres)."""
    pos = lambda k: w[b[k]][:3, 3]   # noqa: E731
    left = _flat(pos("leg_l") - pos("leg_r"))   # the body's own directions now, from the hips
    fwd = _unit(np.cross(left, UP))
    key = {}

    def toward(a, c):
        return _unit(pos(c) - pos(a))

    def arm(side, a, c):
        v = toward(a, c)
        raise_ = math.atan2(float(v @ fwd), float(-(v @ UP)))
        out = math.atan2(float(v @ left) * side, math.hypot(float(v @ fwd), float(v @ UP)))
        return raise_, out

    # the upper arm points at the elbow, the thigh at the knee; the elbow and the knee bend by the angle between
    # the two parts of the real limb (our characters' limbs have the same two parts: runtime.js limb)
    def bent(a, j, c):
        u, v = toward(a, j), toward(j, c)
        return math.acos(max(-1.0, min(1.0, float(u @ v))))
    key["arm_l_raise"], key["arm_l_out"] = arm(1, "arm_l", "elbow_l")
    key["arm_r_raise"], key["arm_r_out"] = arm(-1, "arm_r", "elbow_r")
    key["elbow_l"], key["elbow_r"] = bent("arm_l", "elbow_l", "hand_l"), bent("arm_r", "elbow_r", "hand_r")
    for side in ("l", "r"):
        v = toward(f"leg_{side}", f"knee_{side}")
        key[f"leg_{side}"] = math.atan2(float(v @ fwd), float(-(v @ UP)))
        key[f"knee_{side}"] = bent(f"leg_{side}", f"knee_{side}", f"foot_{side}")
    sp = toward("hips", "neck")
    lean_real = math.atan2(float(sp @ fwd), float(sp @ UP))
    key["lean"] = lean_real * BODY_BEND
    key["tilt"] = math.atan2(float(-(sp @ left)), float(sp @ UP)) * BODY_BEND
    sf = _unit(np.cross(_flat(pos("arm_l") - pos("arm_r")), UP))
    key["turn"] = math.atan2(float(sf @ left), float(sf @ fwd))
    fh = w[b["head"]][:3, :3] @ ctx["head_rest"].T @ ctx["fwd_rest"]   # where the face points now
    # the head keeps the real head's tilt on top of our (softened) lean; looking down is softened too, so the face
    # stays in view (it is a children's show: faces tell the story)
    nod = math.atan2(float(-(fh @ UP)), math.hypot(float(fh @ fwd), float(fh @ left))) - key["lean"]
    # (looking down: softened, and the lean and the nod together never more than FACE_DOWN, or the face is hidden)
    key["head_nod"] = min(nod * HEAD_DOWN, max(0.0, math.radians(FACE_DOWN) - key["lean"])) if nod > 0 else nod
    key["head_turn"] = math.atan2(float(fh @ left), float(fh @ fwd)) - key["turn"]
    key["lift"] = (float(pos("hips")[1]) - ctx["floor"] - ctx["stand"]) * OUR_HIP / ctx["stand"]
    return key


def convert(sk, name: str, loop: bool, words: list, source: str) -> dict | None:
    """A recording (a _Glb with its animation chosen, or a _Bvh) as a movement: its liveliest stretch of at most
    6 seconds, 8 key poses a second."""
    b = {k: sk.bone(k) for k in BONES}
    if any(v is None for v in b.values()):
        return None
    rest = sk.world(None)
    rp = lambda k: rest[b[k]][:3, 3]   # noqa: E731
    left0 = _flat(rp("leg_l") - rp("leg_r"))
    ctx = {"head_rest": rest[b["head"]][:3, :3], "fwd_rest": _unit(np.cross(left0, UP)),
           "stand": max(1e-3, float(rp("hips")[1] - min(rp("foot_l")[1], rp("foot_r")[1])))}
    length = sk.length()
    if length <= 0:
        return None
    n = max(2, int(length * KEYS_PER_SECOND) + 1)
    frames = [(length * k / (n - 1), sk.world(length * k / (n - 1))) for k in range(n)]
    ctx["floor"] = min(min(float(w[b["foot_l"]][1, 3]), float(w[b["foot_r"]][1, 3])) for _, w in frames)
    keys = [dict(_measure(sk, b, w, ctx), at=t) for t, w in frames]
    # recordings start (and sometimes end) with the actor standing in a "T" (both arms straight out to the side):
    # that and the half second of lowering the arms is not the movement, so it is cut off
    tpose = [k["arm_l_out"] > math.radians(65) and k["arm_r_out"] > math.radians(65)
             and abs(k["arm_l_raise"]) < math.radians(35) and abs(k["arm_r_raise"]) < math.radians(35) for k in keys]
    settle = int(KEYS_PER_SECOND * 0.6)
    first = next((i for i in range(len(keys)) if not any(tpose[max(0, i - settle):i + 1])), 0)
    last = next((i for i in range(len(keys) - 1, -1, -1) if not any(tpose[i:i + settle + 1])), len(keys) - 1)
    if last - first >= KEYS_PER_SECOND:   # (only when enough is left)
        keys = keys[first:last + 1]
        length = keys[-1]["at"] - keys[0]["at"]
    span = min(MAX_SECONDS, max(0.6, length))
    m = max(2, int(round(span * KEYS_PER_SECOND)) + 1)
    if len(keys) > m:   # the liveliest stretch: where the joints move the most
        joints = [j for j in keys[0] if j not in ("at", "lift")]
        move = [sum(abs(keys[i + 1][j] - keys[i][j]) for j in joints) for i in range(len(keys) - 1)]
        start = max(range(len(keys) - m + 1), key=lambda s: sum(move[s:s + m - 1]))
        keys = keys[start:start + m]
    t0 = keys[0]["at"]
    keys = [{j: (round(v - t0, 3) if j == "at" else round(v, 4)) for j, v in k.items()} for k in keys]
    return {"name": name, "words": words, "seconds": round(keys[-1]["at"], 2), "loop": loop, "keys": keys,
            "from": "library", "source": source, "linear": True, "_clean": True}


# ---------------------------------------------------------------- building the library
def _cmu_path(clip: str) -> Path:
    subject = clip.split("_")[0]
    return CMU_SOURCE / f"{int(subject):03d}" / f"{clip}.bvh"


def build(force: bool = False) -> dict:
    """Turn every recording in CLIPS and CMU_CLIPS that is on this computer into key poses and write library.json.
    Returns {name: movement}."""
    if LIBRARY.is_file() and not force:
        return json.loads(LIBRARY.read_text(encoding="utf-8"))
    from studio.anim3d import motions
    out: dict = {}

    def add(rec):
        if rec:
            clean = motions.clean(rec)
            clean.update({"source": rec["source"], "linear": True})
            out[rec["name"]] = clean

    for rel in FILES:   # Quaternius
        p = SOURCE / rel
        if not p.is_file():
            log.warning("motion library file missing: %s (run python -m studio.fetch_assets motions)", p)
            continue
        g = _Glb(p)
        for anim in g.j.get("animations", []):
            spec = CLIPS.get(anim.get("name"))
            if not spec:
                continue
            g.anim = anim
            try:
                add(convert(g, spec[0], spec[1], spec[2], f"Quaternius {anim.get('name')}"))
            except Exception as e:  # noqa: BLE001
                log.warning("could not turn %s into a movement: %s", anim.get("name"), e)
    for clip, (name, loop, words) in CMU_CLIPS.items():   # CMU (optional download)
        p = _cmu_path(clip)
        if name in out or not p.is_file():
            continue
        try:
            add(convert(_Bvh(p), name, loop, words, f"CMU {clip}"))
        except Exception as e:  # noqa: BLE001
            log.warning("could not turn CMU %s into a movement: %s", clip, e)
    if out:
        LIBRARY.parent.mkdir(parents=True, exist_ok=True)
        part = LIBRARY.with_name(LIBRARY.name + ".part")
        part.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        part.replace(LIBRARY)
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    lib = build(force=True)
    print(f"{len(lib)} movements in {LIBRARY} "
          f"({sum(1 for r in lib.values() if r['source'].startswith('CMU'))} from CMU)")
