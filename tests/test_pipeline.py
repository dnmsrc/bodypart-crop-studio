from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from bodypart_crop.models import KEEP, PENDING, ScanConfig
from bodypart_crop.pipeline import collect_inputs, scan_inputs
from bodypart_crop.store import WorkStore

from conftest import FakeAnalyzer, make_image


def test_scan_images_creates_candidates_and_previews(work_dir, tmp_path):
    image_path = tmp_path / "sample 01.png"
    make_image(image_path, 1024, 1024)
    store = WorkStore(work_dir)
    config = ScanConfig(
        targets=["face", "eyes"],
        width=512,
        height=512,
        max_candidates_per_target=3,
    )
    job = scan_inputs(store, [image_path], config, analyzer=FakeAnalyzer())
    assert job["status"] == "completed"
    summary = store.job_summary(job["id"])
    candidates = store.load_candidates(job["id"])
    assert summary["counts"]["total"] == len(candidates) == 3  # 1 face + 2 eyes
    faces = [c for c in candidates if c["target"] == "face"]
    eyes = [c for c in candidates if c["target"] == "eyes"]
    assert len(faces) == 1 and faces[0]["upscaled"] is False
    assert len(eyes) == 2
    assert all(c["upscaled"] is True for c in eyes)  # eye boxes are small at 1024px
    assert all(c["status"] == PENDING for c in candidates)

    job_dir = store.job_dir(job["id"])
    for c in candidates:
        assert (job_dir / "crops" / c["crop_file"]).is_file()
        assert (job_dir / "previews" / c["preview_file"]).is_file()
        assert (job_dir / "contexts" / c["context_file"]).is_file()
    assert not list((job_dir / "tmp").glob("*"))


def test_decisions_export_and_lossless_png(work_dir, tmp_path):
    image_path = tmp_path / "source.png"
    image = make_image(image_path, 800, 640)
    store = WorkStore(work_dir)

    # First scan at a known size to learn the exact native crop geometry.
    probe_cfg = ScanConfig(targets=["face"], width=512, height=512, max_candidates_per_target=1)
    probe_job = scan_inputs(store, [image_path], probe_cfg, analyzer=FakeAnalyzer())
    probe = store.load_candidates(probe_job["id"])[0]
    x1, y1, x2, y2 = probe["crop_box"]
    native_w, native_h = x2 - x1, y2 - y1

    # Now scan with the target equal to the native crop size: export must be pixel-exact.
    exact_cfg = ScanConfig(targets=["face"], width=native_w, height=native_h, max_candidates_per_target=1)
    job = scan_inputs(store, [image_path], exact_cfg, analyzer=FakeAnalyzer())
    cand = store.load_candidates(job["id"])[0]
    assert cand["upscaled"] is False

    store.set_decisions(job["id"], [cand["id"]], KEEP)
    out_dir = tmp_path / "exported"
    result = store.export_job(job["id"], out_dir=out_dir)
    assert result["exported"] == 1
    exported_file = out_dir / result["files"][0]
    assert exported_file.suffix == ".png"
    with Image.open(exported_file) as exported:
        arr = np.asarray(exported.convert("RGB"))
    source_rgb = cv2.cvtColor(image[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)
    assert arr.shape == source_rgb.shape
    assert np.array_equal(arr, source_rgb), "export must preserve native pixels exactly"
    manifest = [json.loads(line) for line in Path(result["manifest_path"]).read_text(encoding="utf-8").splitlines()]
    assert len(manifest) == 1
    assert manifest[0]["sha256"] and manifest[0]["file"] == result["files"][0]


def test_native_only_skips_upscaled_candidates(work_dir, tmp_path):
    image_path = tmp_path / "source.png"
    make_image(image_path, 1024, 1024)
    store = WorkStore(work_dir)
    config = ScanConfig(targets=["face", "eyes"], width=512, height=512, max_candidates_per_target=2)
    job = scan_inputs(store, [image_path], config, analyzer=FakeAnalyzer())
    candidates = store.load_candidates(job["id"])
    store.set_decisions(job["id"], [c["id"] for c in candidates], KEEP)
    result = store.export_job(job["id"], out_dir=tmp_path / "native", native_only=True)
    assert result["skipped_upscaled"] == 2
    assert result["exported"] == 1
    for name in result["files"]:
        with Image.open(tmp_path / "native" / name) as img:
            assert img.size == (512, 512)


def test_video_sampling_with_fake_detector(work_dir, tmp_path):
    video_path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (640, 480))
    if not writer.isOpened():
        import pytest
        pytest.skip("MJPG VideoWriter is not available in this OpenCV build")
    try:
        for i in range(30):
            frame = np.full((480, 640, 3), 20 + i * 5, dtype=np.uint8)
            cv2.rectangle(frame, (100, 80), (500, 420), (200, 150, 80), -1)
            writer.write(frame)
    finally:
        writer.release()
    store = WorkStore(work_dir)
    config = ScanConfig(
        targets=["face"], width=256, height=256, frame_step=5,
        max_scan_frames=4, max_candidates_per_target=2,
    )
    analyzer = FakeAnalyzer()
    job = scan_inputs(store, [video_path], config, analyzer=analyzer)
    assert job["progress"]["frames_scanned"] == 4
    assert analyzer.calls == 4
    candidates = store.load_candidates(job["id"])
    assert len(candidates) == 2
    assert sorted(c["frame_index"] for c in candidates) == [0, 5]
    assert all(c["source_type"] == "video" for c in candidates)


def test_collect_inputs_filters_and_dedupes(tmp_path):
    make_image(tmp_path / "a.png", 64, 64)
    make_image(tmp_path / "b.jpg", 64, 64)
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")
    files = collect_inputs([tmp_path, tmp_path / "a.png"])
    assert [f.name for f in files] == ["a.png", "b.jpg"]