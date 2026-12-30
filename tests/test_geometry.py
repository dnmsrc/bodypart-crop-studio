from bodypart_crop.geometry import (
    clamp_box_to_frame,
    expand_box,
    fit_aspect_ratio,
    integer_crop_box,
    make_crop_box,
    points_bbox,
    union_boxes,
)
from bodypart_crop.targets import TARGETS, normalize_targets, targets_need_face, targets_need_pose


def test_points_bbox_and_union():
    assert points_bbox([(1, 2), (5, 8), (3, 4)]) == (1, 2, 5, 8)
    assert union_boxes([(0, 0, 2, 2), (1, 1, 5, 4)]) == (0, 0, 5, 4)


def test_expand_and_aspect_ratio():
    box = expand_box((10, 20, 50, 60), 0.2)
    assert box == (2.0, 12.0, 58.0, 68.0)
    fitted = fit_aspect_ratio((0, 0, 100, 50), 1.0)
    assert fitted == (0.0, -25.0, 100.0, 75.0)


def test_clamp_and_integer_rounding():
    assert clamp_box_to_frame((-10, -5, 90, 45), 100, 100) == (0.0, 0.0, 100.0, 50.0)
    assert clamp_box_to_frame((120, 80, 240, 140), 100, 100) == (0.0, 40.0, 100.0, 100.0)
    assert clamp_box_to_frame((0, 0, 200, 50), 100, 100) == (0.0, 0.0, 100.0, 50.0)
    assert integer_crop_box((-2.2, 1.1, 30.7, 40.2), 100, 100) == (0, 1, 31, 41)


def test_make_crop_box_matches_target_aspect():
    box = make_crop_box((200, 300, 300, 420), 1000, 1000, 512, 512, 0.2)
    x1, y1, x2, y2 = box
    assert 0 <= x1 < x2 <= 1000
    assert 0 <= y1 < y2 <= 1000
    assert abs((x2 - x1) - (y2 - y1)) <= 1


def test_target_normalization_and_backend_needs():
    assert normalize_targets("face,eyes,left-hand") == ["face", "eyes", "left_hand"]
    assert normalize_targets(["full_body", "face", "face"]) == ["body", "face"]
    assert "face" in TARGETS and "body" in TARGETS and "nose" in TARGETS
    assert targets_need_face(["nose"])
    assert targets_need_pose(["body"])
    try:
        normalize_targets(["unknown_part"])
    except ValueError as exc:
        assert "Unknown target" in str(exc)
    else:
        raise AssertionError("expected ValueError")