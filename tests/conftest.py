"""Shared test fixtures and a deterministic fake detector."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from bodypart_crop.models import Region


class FakeAnalyzer:
    """Deterministic stand-in for MediaPipe; exercises pipeline logic without models."""

    def __init__(self, regions: dict[str, list[Region]] | None = None) -> None:
        self._regions = regions
        self.calls = 0
        self.closed = False

    def detect(self, frame: np.ndarray, targets: list[str]) -> list[Region]:
        self.calls += 1
        h, w = frame.shape[:2]
        if self._regions is not None:
            return [r for r in self._regions.get("all", []) if r.target in targets]
        out: list[Region] = []
        for target in targets:
            if target == "face":
                out.append(Region("face", "face", (w * 0.22, h * 0.16, w * 0.78, h * 0.84), 0.95, "landmark", 36))
            elif target == "eyes":
                out.append(Region("eyes", "left_eye", (w * 0.30, h * 0.34, w * 0.43, h * 0.42), 0.95, "landmark", 21))
                out.append(Region("eyes", "right_eye", (w * 0.57, h * 0.34, w * 0.70, h * 0.42), 0.95, "landmark", 21))
            elif target == "hands":
                out.append(Region("hands", "left_hand", (w * 0.05, h * 0.55, w * 0.18, h * 0.85), 0.8, "hand", 21))
        return out

    def close(self) -> None:
        self.closed = True


def make_image(path, width: int = 1024, height: int = 1024) -> np.ndarray:
    """Create a deterministic BGR test image with a textured center region."""
    y, x = np.mgrid[0:height, 0:width]
    image = np.zeros((height, width, 3), dtype=np.uint8)
    image[:, :, 0] = (x * 255 // max(1, width - 1)).astype(np.uint8)
    image[:, :, 1] = (y * 255 // max(1, height - 1)).astype(np.uint8)
    image[:, :, 2] = ((x ^ y) % 256).astype(np.uint8)
    cv2.rectangle(image, (width // 3, height // 4), (width * 2 // 3, height * 3 // 4), (40, 180, 220), 3)
    cv2.circle(image, (width // 2, height // 2), width // 8, (220, 120, 40), -1)
    ok, buf = cv2.imencode(".png", image)
    assert ok
    buf.tofile(str(path))
    return image


@pytest.fixture()
def work_dir(tmp_path):
    return tmp_path / "state"