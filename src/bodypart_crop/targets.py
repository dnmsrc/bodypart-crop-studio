"""Target names and anatomy landmark definitions for MediaPipe backends.

The first release covers externally visible, non-sensitive anatomy that can be
localized from FaceMesh, Pose, or Hand landmarks. Internal organs are deferred
to a later phase. Some torso/back/buttock regions are skeletal approximations:
landmarks locate the skeleton, not a precise skin segmentation mask.
"""

from __future__ import annotations

from typing import Final

# Canonical target name -> aliases accepted on the CLI / API.
_TARGET_ALIASES: Final[dict[str, str]] = {
    # Head / face
    "face": "face",
    "faces": "face",
    "head": "head",
    "scalp": "head",
    "forehead": "forehead",
    "brow": "eyebrows",
    "brows": "eyebrows",
    "eyebrows": "eyebrows",
    "left_brow": "left_eyebrow",
    "right_brow": "right_eyebrow",
    "left_eyebrow": "left_eyebrow",
    "right_eyebrow": "right_eyebrow",
    "eye": "eyes",
    "eyes": "eyes",
    "left_eye": "left_eye",
    "right_eye": "right_eye",
    "cheek": "cheeks",
    "cheeks": "cheeks",
    "left_cheek": "left_cheek",
    "right_cheek": "right_cheek",
    "nose": "nose",
    "mouth": "mouth",
    "lips": "mouth",
    "lip": "mouth",
    "chin": "chin",
    "jaw": "jaw",
    "jawline": "jaw",
    "ear": "ears",
    "ears": "ears",
    "left_ear": "left_ear",
    "right_ear": "right_ear",
    # Neck / torso
    "neck": "neck",
    "throat": "neck",
    "shoulder": "shoulders",
    "shoulders": "shoulders",
    "chest": "chest",
    "breast": "chest",
    "abdomen": "abdomen",
    "belly": "abdomen",
    "back": "back",
    "upper_back": "back",
    "lower_back": "back",
    "waist": "waist",
    "hip": "hips",
    "hips": "hips",
    "pelvis": "pelvis",
    "buttock": "buttocks",
    "buttocks": "buttocks",
    "axilla": "armpits",
    "armpit": "armpits",
    "armpits": "armpits",
    "torso": "torso",
    "upper_body": "upper_body",
    "body": "body",
    "full_body": "body",
    "person": "body",
    # Arms / hands
    "arm": "arms",
    "arms": "arms",
    "left_arm": "left_arm",
    "right_arm": "right_arm",
    "upper_arm": "upper_arm",
    "left_upper_arm": "left_upper_arm",
    "right_upper_arm": "right_upper_arm",
    "forearm": "forearms",
    "forearms": "forearms",
    "left_forearm": "left_forearm",
    "right_forearm": "right_forearm",
    "elbow": "elbows",
    "elbows": "elbows",
    "left_elbow": "left_elbow",
    "right_elbow": "right_elbow",
    "wrist": "wrists",
    "wrists": "wrists",
    "left_wrist": "left_wrist",
    "right_wrist": "right_wrist",
    "hand": "hands",
    "hands": "hands",
    "left_hand": "left_hand",
    "right_hand": "right_hand",
    "palm": "palms",
    "palms": "palms",
    "left_palm": "left_palm",
    "right_palm": "right_palm",
    "finger": "fingers",
    "fingers": "fingers",
    "left_fingers": "left_fingers",
    "right_fingers": "right_fingers",
    "thumb": "thumbs",
    "thumbs": "thumbs",
    "left_thumb": "left_thumb",
    "right_thumb": "right_thumb",
    # Legs / feet
    "leg": "legs",
    "legs": "legs",
    "left_leg": "left_leg",
    "right_leg": "right_leg",
    "thigh": "thighs",
    "thighs": "thighs",
    "left_thigh": "left_thigh",
    "right_thigh": "right_thigh",
    "knee": "knees",
    "knees": "knees",
    "left_knee": "left_knee",
    "right_knee": "right_knee",
    "calf": "calves",
    "calves": "calves",
    "left_calf": "left_calf",
    "right_calf": "right_calf",
    "shin": "shins",
    "shins": "shins",
    "left_shin": "left_shin",
    "right_shin": "right_shin",
    "ankle": "ankles",
    "ankles": "ankles",
    "left_ankle": "left_ankle",
    "right_ankle": "right_ankle",
    "foot": "feet",
    "feet": "feet",
    "left_foot": "left_foot",
    "right_foot": "right_foot",
    "toe": "toes",
    "toes": "toes",
    "left_toes": "left_toes",
    "right_toes": "right_toes",
    "heel": "heels",
    "heels": "heels",
    "left_heel": "left_heel",
    "right_heel": "right_heel",
    "sole": "soles",
    "soles": "soles",
    "left_sole": "left_sole",
    "right_sole": "right_sole",
}

# Canonical targets in a stable order, used for help text and validation.
TARGETS: Final[tuple[str, ...]] = (
    # Head / face
    "face", "head", "forehead", "eyebrows", "left_eyebrow", "right_eyebrow",
    "eyes", "left_eye", "right_eye", "cheeks", "left_cheek", "right_cheek",
    "nose", "mouth", "chin", "jaw", "ears", "left_ear", "right_ear",
    # Neck / torso
    "neck", "shoulders", "chest", "abdomen", "back", "waist", "hips",
    "pelvis", "buttocks", "armpits", "torso", "upper_body", "body",
    # Arms / hands
    "arms", "left_arm", "right_arm", "upper_arm", "left_upper_arm",
    "right_upper_arm", "forearms", "left_forearm", "right_forearm",
    "elbows", "left_elbow", "right_elbow", "wrists", "left_wrist",
    "right_wrist", "hands", "left_hand", "right_hand", "palms", "left_palm",
    "right_palm", "fingers", "left_fingers", "right_fingers", "thumbs",
    "left_thumb", "right_thumb",
    # Legs / feet
    "legs", "left_leg", "right_leg", "thighs", "left_thigh", "right_thigh",
    "knees", "left_knee", "right_knee", "calves", "left_calf", "right_calf",
    "shins", "left_shin", "right_shin", "ankles", "left_ankle", "right_ankle",
    "feet", "left_foot", "right_foot", "toes", "left_toes", "right_toes",
    "heels", "left_heel", "right_heel", "soles", "left_sole", "right_sole",
)

TARGET_GROUPS: Final[dict[str, tuple[str, ...]]] = {
    "head_face": ("face", "head", "forehead", "eyebrows", "left_eyebrow",
                  "right_eyebrow", "eyes", "left_eye", "right_eye", "cheeks",
                  "left_cheek", "right_cheek", "nose", "mouth", "chin", "jaw",
                  "ears", "left_ear", "right_ear"),
    "neck_torso": ("neck", "shoulders", "chest", "abdomen", "back", "waist",
                   "hips", "pelvis", "buttocks", "armpits", "torso", "upper_body",
                   "body"),
    "arms_hands": ("arms", "left_arm", "right_arm", "upper_arm", "left_upper_arm",
                   "right_upper_arm", "forearms", "left_forearm", "right_forearm",
                   "elbows", "left_elbow", "right_elbow", "wrists", "left_wrist",
                   "right_wrist", "hands", "left_hand", "right_hand", "palms",
                   "left_palm", "right_palm", "fingers", "left_fingers", "right_fingers",
                   "thumbs", "left_thumb", "right_thumb"),
    "legs_feet": ("legs", "left_leg", "right_leg", "thighs", "left_thigh",
                 "right_thigh", "knees", "left_knee", "right_knee", "calves",
                 "left_calf", "right_calf", "shins", "left_shin", "right_shin",
                 "ankles", "left_ankle", "right_ankle", "feet", "left_foot",
                 "right_foot", "toes", "left_toes", "right_toes", "heels",
                 "left_heel", "right_heel", "soles", "left_sole", "right_sole"),
}

# Default padding added on every side, as a fraction of the region's width/height.
DEFAULT_MARGINS: Final[dict[str, float]] = {
    "face": 0.16, "head": 0.24, "forehead": 0.32,
    "eyebrows": 0.36, "left_eyebrow": 0.42, "right_eyebrow": 0.42,
    "eyes": 0.38, "left_eye": 0.45, "right_eye": 0.45,
    "cheeks": 0.24, "left_cheek": 0.28, "right_cheek": 0.28,
    "nose": 0.38, "mouth": 0.32, "chin": 0.34, "jaw": 0.22,
    "ears": 0.32, "left_ear": 0.35, "right_ear": 0.35,
    "neck": 0.2, "shoulders": 0.14, "chest": 0.14, "abdomen": 0.14,
    "back": 0.14, "waist": 0.16, "hips": 0.14, "pelvis": 0.16,
    "buttocks": 0.16, "armpits": 0.22, "torso": 0.1, "upper_body": 0.1,
    "body": 0.08,
    "arms": 0.12, "left_arm": 0.12, "right_arm": 0.12,
    "upper_arm": 0.14, "left_upper_arm": 0.14, "right_upper_arm": 0.14,
    "forearms": 0.14, "left_forearm": 0.14, "right_forearm": 0.14,
    "elbows": 0.24, "left_elbow": 0.24, "right_elbow": 0.24,
    "wrists": 0.24, "left_wrist": 0.24, "right_wrist": 0.24,
    "hands": 0.25, "left_hand": 0.25, "right_hand": 0.25,
    "palms": 0.24, "left_palm": 0.24, "right_palm": 0.24,
    "fingers": 0.18, "left_fingers": 0.18, "right_fingers": 0.18,
    "thumbs": 0.28, "left_thumb": 0.28, "right_thumb": 0.28,
    "legs": 0.1, "left_leg": 0.1, "right_leg": 0.1,
    "thighs": 0.12, "left_thigh": 0.12, "right_thigh": 0.12,
    "knees": 0.2, "left_knee": 0.2, "right_knee": 0.2,
    "calves": 0.12, "left_calf": 0.12, "right_calf": 0.12,
    "shins": 0.12, "left_shin": 0.12, "right_shin": 0.12,
    "ankles": 0.22, "left_ankle": 0.22, "right_ankle": 0.22,
    "feet": 0.16, "left_foot": 0.16, "right_foot": 0.16,
    "toes": 0.28, "left_toes": 0.28, "right_toes": 0.28,
    "heels": 0.24, "left_heel": 0.24, "right_heel": 0.24,
    "soles": 0.18, "left_sole": 0.18, "right_sole": 0.18,
}

# --- MediaPipe Face Mesh landmark groups -----------------------------------
FACE_OVAL_INDICES: Final[tuple[int, ...]] = (
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379,
    378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127,
    162, 21, 54, 103, 67, 109,
)
FOREHEAD_INDICES: Final[tuple[int, ...]] = (
    10, 151, 9, 8, 285, 336, 297, 332, 351, 266,
)
LEFT_EYEBROW_INDICES: Final[tuple[int, ...]] = (
    70, 63, 105, 66, 107, 55, 65, 52, 53, 46,
)
RIGHT_EYEBROW_INDICES: Final[tuple[int, ...]] = (
    300, 334, 336, 296, 285, 332, 333, 299, 293, 276,
)
LEFT_EYE_INDICES: Final[tuple[int, ...]] = (
    33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161,
    246, 468, 469, 470, 471, 472,
)
RIGHT_EYE_INDICES: Final[tuple[int, ...]] = (
    263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388,
    466, 473, 474, 475, 476, 477,
)
LEFT_CHEEK_INDICES: Final[tuple[int, ...]] = (
    234, 127, 117, 116, 118, 101, 109, 108,
)
RIGHT_CHEEK_INDICES: Final[tuple[int, ...]] = (
    454, 356, 346, 347, 345, 330, 338, 337,
)
NOSE_INDICES: Final[tuple[int, ...]] = (
    1, 2, 4, 5, 6, 19, 94, 168, 195, 197, 98, 327, 326, 129, 358, 49, 279,
    48, 278, 64, 294, 102, 331, 45, 220, 440, 218, 438,
)
MOUTH_INDICES: Final[tuple[int, ...]] = (
    61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267,
    0, 37, 39, 40, 185, 78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308,
    415, 310, 311, 312, 13, 82, 81, 80, 191,
)
JAW_INDICES: Final[tuple[int, ...]] = (
    172, 136, 150, 149, 176, 148, 152, 148, 176, 136, 58, 132, 93, 234,
    454, 356, 361, 288, 397, 365, 379, 378, 400, 377,
)
LEFT_EAR_INDICES: Final[tuple[int, ...]] = (234, 127, 132, 58, 172, 136, 150, 149, 176, 148, 152)
RIGHT_EAR_INDICES: Final[tuple[int, ...]] = (454, 356, 361, 288, 397, 365, 379, 378, 400, 377, 152)
CHIN_INDEX: Final[int] = 152

# --- MediaPipe Pose landmark indices ---------------------------------------
NOSE_POSE = 0
LEFT_EAR_POSE, RIGHT_EAR_POSE = 7, 8
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_ELBOW, RIGHT_ELBOW = 13, 14
LEFT_WRIST, RIGHT_WRIST = 15, 16
LEFT_HIP, RIGHT_HIP = 23, 24
LEFT_KNEE, RIGHT_KNEE = 25, 26
LEFT_ANKLE, RIGHT_ANKLE = 27, 28
LEFT_HEEL, RIGHT_HEEL = 29, 30
LEFT_FOOT_INDEX, RIGHT_FOOT_INDEX = 31, 32

# --- MediaPipe Hand landmark groups ----------------------------------------
HAND_PALM_INDICES: Final[tuple[int, ...]] = (0, 5, 9, 13, 17)
HAND_THUMB_INDICES: Final[tuple[int, ...]] = (1, 2, 3, 4)
HAND_FINGER_INDICES: Final[tuple[int, ...]] = (
    5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
)
HAND_ALL_INDICES: Final[tuple[int, ...]] = tuple(range(21))

# Targets whose detection requires the FaceMesh backend.
_FACE_TARGETS: Final[set[str]] = {
    "face", "head", "forehead", "eyebrows", "left_eyebrow", "right_eyebrow",
    "eyes", "left_eye", "right_eye", "cheeks", "left_cheek", "right_cheek",
    "nose", "mouth", "chin", "jaw", "ears", "left_ear", "right_ear",
}

# Targets whose detection requires the Pose backend.
_POSE_TARGETS: Final[set[str]] = {
    "neck", "shoulders", "chest", "abdomen", "back", "waist", "hips", "pelvis",
    "buttocks", "armpits", "torso", "upper_body", "body", "arms", "left_arm",
    "right_arm", "upper_arm", "left_upper_arm", "right_upper_arm", "forearms",
    "left_forearm", "right_forearm", "elbows", "left_elbow", "right_elbow",
    "wrists", "left_wrist", "right_wrist", "legs", "left_leg", "right_leg",
    "thighs", "left_thigh", "right_thigh", "knees", "left_knee", "right_knee",
    "calves", "left_calf", "right_calf", "shins", "left_shin", "right_shin",
    "ankles", "left_ankle", "right_ankle", "feet", "left_foot", "right_foot",
    "toes", "left_toes", "right_toes", "heels", "left_heel", "right_heel",
    "soles", "left_sole", "right_sole",
}

# Targets whose detection requires the Hand backend.
_HAND_TARGETS: Final[set[str]] = {
    "hands", "left_hand", "right_hand", "palms", "left_palm", "right_palm",
    "fingers", "left_fingers", "right_fingers", "thumbs", "left_thumb",
    "right_thumb",
}


def normalize_targets(raw_targets: list[str] | tuple[str, ...] | str) -> list[str]:
    """Normalize user target names, de-duplicating while preserving order."""
    if isinstance(raw_targets, str):
        items: list[str] = [raw_targets]
    else:
        items = [str(item) for item in raw_targets]
    flat: list[str] = []
    for item in items:
        flat.extend(part.strip() for part in item.split(","))
    result: list[str] = []
    invalid: list[str] = []
    for raw in flat:
        if not raw or not str(raw).strip():
            continue
        key = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
        canonical = _TARGET_ALIASES.get(key)
        if canonical is None:
            invalid.append(raw)
            continue
        if canonical not in result:
            result.append(canonical)
    if invalid:
        raise ValueError(
            "Unknown target(s): %s. Valid targets: %s"
            % (", ".join(invalid), ", ".join(TARGETS))
        )
    if not result:
        raise ValueError("At least one target is required.")
    return result


def targets_need_face(targets: list[str]) -> bool:
    return any(t in _FACE_TARGETS for t in targets)


def targets_need_pose(targets: list[str]) -> bool:
    return any(t in _POSE_TARGETS for t in targets)


def targets_need_hands(targets: list[str]) -> bool:
    return any(t in _HAND_TARGETS for t in targets)