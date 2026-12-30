"""Target names and anatomy landmark definitions for MediaPipe backends.

The tool targets externally visible body parts (face, eyes, nose, mouth, ears,
head, neck, torso, limbs, hands and feet). It does not detect internal organs.
"""

from __future__ import annotations

from typing import Final

# Canonical target name -> aliases accepted on the CLI / API.
_TARGET_ALIASES: Final[dict[str, str]] = {
    "face": "face",
    "faces": "face",
    "eye": "eyes",
    "eyes": "eyes",
    "left_eye": "left_eye",
    "right_eye": "right_eye",
    "nose": "nose",
    "mouth": "mouth",
    "lips": "mouth",
    "ear": "ears",
    "ears": "ears",
    "left_ear": "left_ear",
    "right_ear": "right_ear",
    "head": "head",
    "neck": "neck",
    "body": "body",
    "full_body": "body",
    "person": "body",
    "upper_body": "upper_body",
    "torso": "torso",
    "shoulders": "shoulders",
    "shoulder": "shoulders",
    "hand": "hands",
    "hands": "hands",
    "left_hand": "left_hand",
    "right_hand": "right_hand",
    "arm": "arms",
    "arms": "arms",
    "left_arm": "left_arm",
    "right_arm": "right_arm",
    "leg": "legs",
    "legs": "legs",
    "left_leg": "left_leg",
    "right_leg": "right_leg",
    "foot": "feet",
    "feet": "feet",
    "left_foot": "left_foot",
    "right_foot": "right_foot",
}

# Canonical targets in a stable order, used for help text and validation.
TARGETS: Final[tuple[str, ...]] = (
    "face",
    "head",
    "eyes",
    "left_eye",
    "right_eye",
    "nose",
    "mouth",
    "ears",
    "left_ear",
    "right_ear",
    "neck",
    "shoulders",
    "torso",
    "upper_body",
    "body",
    "hands",
    "left_hand",
    "right_hand",
    "arms",
    "left_arm",
    "right_arm",
    "legs",
    "left_leg",
    "right_leg",
    "feet",
    "left_foot",
    "right_foot",
)

# Default padding added on every side, as a fraction of the region's width/height.
DEFAULT_MARGINS: Final[dict[str, float]] = {
    "face": 0.16,
    "head": 0.24,
    "eyes": 0.38,
    "left_eye": 0.45,
    "right_eye": 0.45,
    "nose": 0.38,
    "mouth": 0.32,
    "ears": 0.32,
    "left_ear": 0.35,
    "right_ear": 0.35,
    "neck": 0.2,
    "shoulders": 0.14,
    "torso": 0.1,
    "upper_body": 0.1,
    "body": 0.08,
    "hands": 0.25,
    "left_hand": 0.25,
    "right_hand": 0.25,
    "arms": 0.12,
    "left_arm": 0.12,
    "right_arm": 0.12,
    "legs": 0.1,
    "left_leg": 0.1,
    "right_leg": 0.1,
    "feet": 0.16,
    "left_foot": 0.16,
    "right_foot": 0.16,
}

# --- MediaPipe Face Mesh landmark groups -----------------------------------
# Face oval contour (0-467 mesh; iris points 468-477 are excluded).
FACE_OVAL_INDICES: Final[tuple[int, ...]] = (
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379,
    378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127,
    162, 21, 54, 103, 67, 109,
)
LEFT_EYE_INDICES: Final[tuple[int, ...]] = (
    33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161,
    246, 468, 469, 470, 471, 472,
)
RIGHT_EYE_INDICES: Final[tuple[int, ...]] = (
    263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388,
    466, 473, 474, 475, 476, 477,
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
LEFT_EAR_INDICES: Final[tuple[int, ...]] = (234, 127, 132, 58, 172, 136, 150, 149, 176, 148, 152)
RIGHT_EAR_INDICES: Final[tuple[int, ...]] = (454, 356, 361, 288, 397, 365, 379, 378, 400, 377, 152)
CHIN_INDEX: Final[int] = 152

# --- MediaPipe Pose landmark indices ---------------------------------------
NOSE_POSE = 0
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_ELBOW, RIGHT_ELBOW = 13, 14
LEFT_WRIST, RIGHT_WRIST = 15, 16
LEFT_HIP, RIGHT_HIP = 23, 24
LEFT_KNEE, RIGHT_KNEE = 25, 26
LEFT_ANKLE, RIGHT_ANKLE = 27, 28
LEFT_HEEL, RIGHT_HEEL = 29, 30
LEFT_FOOT_INDEX, RIGHT_FOOT_INDEX = 31, 32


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
    face_targets = {
        "face", "head", "eyes", "left_eye", "right_eye", "nose", "mouth",
        "ears", "left_ear", "right_ear", "neck",
    }
    return any(t in face_targets for t in targets)


def targets_need_pose(targets: list[str]) -> bool:
    pose_targets = {
        "body", "upper_body", "torso", "shoulders", "arms", "left_arm",
        "right_arm", "legs", "left_leg", "right_leg", "feet", "left_foot",
        "right_foot", "neck",
    }
    return any(t in pose_targets for t in targets)


def targets_need_hands(targets: list[str]) -> bool:
    hand_targets = {"hands", "left_hand", "right_hand"}
    return any(t in hand_targets for t in targets)