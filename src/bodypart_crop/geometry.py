"""Bounding-box and aspect-ratio geometry helpers."""

from __future__ import annotations

from typing import Iterable

import numpy as np

Box = tuple[float, float, float, float]


def points_bbox(points: Iterable[tuple[float, float]]) -> Box:
    """Return the tight (x1, y1, x2, y2) box around a point collection."""
    pts = list(points)
    if not pts:
        raise ValueError("cannot compute a bounding box from zero points")
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def union_boxes(boxes: Iterable[Box]) -> Box:
    items = list(boxes)
    if not items:
        raise ValueError("cannot union zero boxes")
    return (
        min(b[0] for b in items),
        min(b[1] for b in items),
        max(b[2] for b in items),
        max(b[3] for b in items),
    )


def expand_box(box: Box, margin: float) -> Box:
    """Expand a box by ``margin`` times its width/height on every side."""
    x1, y1, x2, y2 = box
    w = max(1.0, x2 - x1)
    h = max(1.0, y2 - y1)
    dx, dy = w * margin, h * margin
    return (x1 - dx, y1 - dy, x2 + dx, y2 + dy)


def fit_aspect_ratio(box: Box, aspect: float) -> Box:
    """Expand (never shrink) a box around its center until it has ``aspect`` = w/h."""
    if aspect <= 0:
        raise ValueError("aspect must be positive")
    x1, y1, x2, y2 = box
    w = max(1.0, x2 - x1)
    h = max(1.0, y2 - y1)
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    target_w = max(w, h * aspect)
    target_h = max(h, w / aspect)
    return (cx - target_w / 2.0, cy - target_h / 2.0, cx + target_w / 2.0, cy + target_h / 2.0)


def clamp_box_to_frame(box: Box, width: int, height: int) -> Box:
    """Slide a box back inside the frame while preserving its size when possible."""
    x1, y1, x2, y2 = box
    w = x2 - x1
    h = y2 - y1
    if w > width:
        w = float(width)
        x1 = 0.0
    elif x1 < 0:
        x1 = 0.0
    elif x2 > width:
        x1 = float(width) - w
    if h > height:
        h = float(height)
        y1 = 0.0
    elif y1 < 0:
        y1 = 0.0
    elif y2 > height:
        y1 = float(height) - h
    return (x1, y1, x1 + w, y1 + h)


def integer_crop_box(box: Box, width: int, height: int) -> tuple[int, int, int, int]:
    """Round a float box outward, then clamp it to an integer pixel rectangle."""
    x1 = max(0, min(width - 1, int(np.floor(box[0]))))
    y1 = max(0, min(height - 1, int(np.floor(box[1]))))
    x2 = max(x1 + 1, min(width, int(np.ceil(box[2]))))
    y2 = max(y1 + 1, min(height, int(np.ceil(box[3]))))
    return x1, y1, x2, y2


def make_crop_box(
    bbox: Box,
    frame_width: int,
    frame_height: int,
    target_width: int,
    target_height: int,
    margin: float,
) -> tuple[int, int, int, int]:
    """Build a target-aspect crop rectangle from a detected region."""
    box = expand_box(bbox, margin)
    box = fit_aspect_ratio(box, target_width / target_height)
    box = clamp_box_to_frame(box, frame_width, frame_height)
    return integer_crop_box(box, frame_width, frame_height)