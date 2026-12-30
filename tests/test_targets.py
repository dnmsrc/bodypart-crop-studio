from __future__ import annotations

from types import SimpleNamespace

from bodypart_crop.analyzer import MediaPipeAnalyzer
from bodypart_crop.targets import (
    DEFAULT_MARGINS,
    TARGETS,
    _TARGET_ALIASES,
    normalize_targets,
    targets_need_face,
    targets_need_hands,
    targets_need_pose,
)


class _LM:
    def __init__(self, x: float = 0.5, y: float = 0.5, visibility: float = 0.9) -> None:
        self.x = x
        self.y = y
        self.visibility = visibility


def _face_lms() -> list[_LM]:
    return [_LM() for _ in range(478)]


def _pose_lms() -> list[_LM]:
    return [_LM(x=0.3 + 0.01 * i, y=0.2 + 0.012 * i) for i in range(33)]


def test_every_target_has_margin_and_alias_resolves():
    for target in TARGETS:
        assert target in DEFAULT_MARGINS, target
        assert normalize_targets(target) == [target]
    for alias, canonical in _TARGET_ALIASES.items():
        assert canonical in TARGETS, (alias, canonical)


def test_backend_requires_are_consistent():
    assert targets_need_face(["cheeks", "left_eyebrow"])
    assert targets_need_pose(["left_thigh", "buttocks"])
    assert targets_need_hands(["thumbs", "right_palm"])
    assert not targets_need_face(["legs"])
    assert not targets_need_hands(["hands"]) is False


def test_face_targets_return_regions_with_synthetic_mesh():
    analyzer = MediaPipeAnalyzer()
    face_targets = [
        "face", "head", "forehead", "eyebrows", "left_eyebrow", "right_eyebrow",
        "eyes", "left_eye", "right_eye", "cheeks", "left_cheek", "right_cheek",
        "nose", "mouth", "chin", "jaw", "ears", "left_ear", "right_ear",
    ]
    for target in face_targets:
        regions = analyzer._face_regions(target, _face_lms(), 640, 480)
        assert regions, target
        assert all(r.target == target for r in regions)


def test_pose_torso_targets_return_regions():
    analyzer = MediaPipeAnalyzer()
    targets = [
        "neck", "shoulders", "chest", "abdomen", "back", "waist", "hips",
        "pelvis", "buttocks", "armpits", "torso", "upper_body", "body",
    ]
    for target in targets:
        regions = analyzer._pose_torso_regions(target, _pose_lms(), _face_lms(), 640, 480)
        assert regions, target


def test_pose_arm_targets_return_regions():
    analyzer = MediaPipeAnalyzer()
    targets = [
        "arms", "left_arm", "right_arm", "upper_arm", "left_upper_arm",
        "right_upper_arm", "forearms", "left_forearm", "right_forearm",
        "elbows", "left_elbow", "right_elbow", "wrists", "left_wrist", "right_wrist",
    ]
    for target in targets:
        regions = analyzer._pose_limb_regions(target, _pose_lms(), 640, 480)
        assert regions, target


def test_pose_leg_targets_return_regions():
    analyzer = MediaPipeAnalyzer()
    targets = [
        "legs", "left_leg", "right_leg", "thighs", "left_thigh", "right_thigh",
        "knees", "left_knee", "right_knee", "calves", "left_calf", "right_calf",
        "shins", "left_shin", "right_shin", "ankles", "left_ankle", "right_ankle",
        "feet", "left_foot", "right_foot", "toes", "left_toes", "right_toes",
        "heels", "left_heel", "right_heel", "soles", "left_sole", "right_sole",
    ]
    for target in targets:
        regions = analyzer._pose_leg_regions(target, _pose_lms(), 640, 480)
        assert regions, target


def _hand_result(side: str = "Left") -> SimpleNamespace:
    landmark = [_LM(x=0.2 + 0.01 * i, y=0.2 + 0.01 * i) for i in range(21)]
    classification = SimpleNamespace(label=side, score=0.9)
    handedness = SimpleNamespace(classification=[classification])
    return SimpleNamespace(multi_hand_landmarks=[SimpleNamespace(landmark=landmark)],
                           multi_handedness=[handedness])


def test_hand_targets_return_regions_and_side_filter():
    analyzer = MediaPipeAnalyzer()
    for target in ["hands", "palms", "fingers", "thumbs"]:
        regions = analyzer._hand_regions(target, _hand_result("Left"), 640, 480)
        assert regions, target
    left_only = analyzer._hand_regions("left_palm", _hand_result("Left"), 640, 480)
    assert left_only and left_only[0].label.startswith("left")
    right_only = analyzer._hand_regions("right_hand", _hand_result("Left"), 640, 480)
    assert right_only == []