"""Video/image scanning pipeline and candidate selection."""

from __future__ import annotations

import heapq
import math
import os
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

import cv2
import numpy as np

from .analyzer import MediaPipeAnalyzer
from .geometry import integer_crop_box, make_crop_box
from .models import Candidate, PENDING, Region, ScanConfig
from .store import WorkStore, _counts, atomic_write_bytes
from .targets import DEFAULT_MARGINS, normalize_targets

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


class ScanError(RuntimeError):
    pass


def load_image_bgr(path: str | os.PathLike[str]) -> np.ndarray:
    """Read an image from a Unicode path on any OS."""
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ScanError("Could not decode image: %s" % path)
    return image


def collect_inputs(paths: Iterable[str | os.PathLike[str]], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a sorted list of image/video paths."""
    accepted = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
    found: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.exists():
            raise FileNotFoundError("Input does not exist: %s" % path)
        if path.is_file():
            if path.suffix.lower() not in accepted:
                raise ValueError("Unsupported input type: %s" % path)
            found.append(path)
        elif path.is_dir():
            iterator = path.rglob("*") if recursive else path.glob("*")
            for item in sorted(iterator):
                if item.is_file() and item.suffix.lower() in accepted:
                    found.append(item)
        else:
            raise ValueError("Unsupported input path: %s" % path)
    # De-duplicate while preserving order.
    seen: set[str] = set()
    unique: list[Path] = []
    for item in found:
        key = str(item.resolve()).lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    if not unique:
        raise FileNotFoundError("No supported images or videos found in the given inputs.")
    return unique


class _FrameSource:
    """Yield sampled frames from an image or video with provenance."""

    def __init__(self, path: Path, frame_step: int, max_scan_frames: int) -> None:
        self.path = path
        self.frame_step = max(1, int(frame_step))
        self.max_scan_frames = max(1, int(max_scan_frames))
        self.is_video = path.suffix.lower() in VIDEO_EXTENSIONS
        self.source_type = "video" if self.is_video else "image"

    def frames(self) -> Iterator[tuple[int, float | None, np.ndarray]]:
        if not self.is_video:
            yield 0, None, load_image_bgr(self.path)
            return

        cap = cv2.VideoCapture(str(self.path))
        if not cap.isOpened():
            raise ScanError("Could not open video: %s" % self.path)
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_index = 0
            emitted = 0
            while emitted < self.max_scan_frames:
                if not cap.grab():
                    break
                if frame_index % self.frame_step == 0:
                    ok, frame = cap.retrieve()
                    if not ok or frame is None:
                        break
                    time_sec = (frame_index / fps) if fps > 0 else None
                    yield frame_index, time_sec, frame
                    emitted += 1
                frame_index += 1
        finally:
            cap.release()


def _ensure_bgr_uint8(frame: np.ndarray) -> np.ndarray:
    if frame.dtype != np.uint8:
        frame = cv2.convertScaleAbs(frame)
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    elif frame.shape[2] == 4:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
    return frame


def _resize_preview(image: np.ndarray, max_side: int) -> np.ndarray:
    h, w = image.shape[:2]
    scale = min(1.0, float(max_side) / float(max(h, w)))
    if scale >= 1.0:
        return image
    return cv2.resize(
        image,
        (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
        interpolation=cv2.INTER_AREA,
    )


def _encode_jpeg(image: np.ndarray, quality: int = 86) -> bytes:
    ok, buf = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise ScanError("JPEG encoding failed")
    return buf.tobytes()


def _encode_png(image: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", image, [int(cv2.IMWRITE_PNG_COMPRESSION), 6])
    if not ok:
        raise ScanError("PNG encoding failed")
    return buf.tobytes()


def _make_context_thumb(
    frame: np.ndarray,
    region_box: tuple[float, float, float, float],
    crop_box: tuple[int, int, int, int],
    max_side: int,
) -> bytes:
    h, w = frame.shape[:2]
    small = _resize_preview(frame, max_side).copy()
    scale = small.shape[1] / float(w)

    def _pt(x: float, y: float) -> tuple[int, int]:
        return int(round(x * scale)), int(round(y * scale))

    rx1, ry1, rx2, ry2 = region_box
    cx1, cy1, cx2, cy2 = crop_box
    thickness = max(1, int(round(min(small.shape[:2]) / 220.0)))
    cv2.rectangle(small, _pt(rx1, ry1), _pt(rx2, ry2), (0, 165, 255), thickness, cv2.LINE_AA)
    cv2.rectangle(small, _pt(cx1, cy1), _pt(cx2, cy2), (80, 230, 120), thickness, cv2.LINE_AA)
    return _encode_jpeg(small, 84)


def _make_preview_thumb(
    native_crop: np.ndarray,
    target_w: int,
    target_h: int,
    max_side: int,
) -> bytes:
    interpolation = cv2.INTER_AREA if (native_crop.shape[1] >= target_w and native_crop.shape[0] >= target_h) else cv2.INTER_LANCZOS4
    preview = cv2.resize(native_crop, (target_w, target_h), interpolation=interpolation)
    preview = _resize_preview(preview, max_side)
    return _encode_jpeg(preview, 88)


def _candidate_key(confidence: float, sharpness: float, coverage: float, upscaled: bool) -> tuple[int, float]:
    native_fit = 0 if upscaled else 1
    sharp_norm = min(1.0, math.log1p(max(0.0, sharpness)) / math.log1p(1000.0))
    quality = confidence * (0.55 + 0.45 * sharp_norm) * (0.55 + 0.45 * min(1.0, coverage))
    return native_fit, float(quality)


def _add_candidate(
    heap: list[tuple[int, float, int, dict[str, Any]]],
    counter: list[int],
    max_candidates: int,
    key: tuple[int, float],
    payload_factory: Callable[[], dict[str, Any]],
    job_tmp: Path,
) -> bool:
    """Bounded top-K heap. Returns True when the candidate was kept."""
    if len(heap) >= max_candidates and key <= (heap[0][0], heap[0][1]):
        return False
    payload = payload_factory()
    counter[0] += 1
    entry = (key[0], key[1], counter[0], payload)
    if len(heap) < max_candidates:
        heapq.heappush(heap, entry)
        return True
    # Replace the weakest entry and remove its temporary crop.
    evicted = heapq.heapreplace(heap, entry)
    try:
        Path(evicted[3]["temp_crop"]).unlink(missing_ok=True)
    except Exception:
        pass
    return True


def run_scan(
    store: WorkStore,
    job: dict[str, Any],
    inputs: list[Path],
    config: ScanConfig,
    analyzer: Any,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Scan *inputs* and write candidates into *store* for *job*."""
    job_id = job["id"]
    job_dir = store.job_dir(job_id)
    job_tmp = job_dir / "tmp"
    job_tmp.mkdir(parents=True, exist_ok=True)
    job["status"] = "scanning"
    job["progress"]["phase"] = "scanning"
    store.save_job(job)

    total_inputs = len(inputs)
    candidates: list[dict[str, Any]] = []
    candidate_counter = 0
    frames_scanned = 0
    last_progress_flush = 0.0

    def notify(message: str = "") -> None:
        if message:
            job["progress"]["message"] = message
        job["progress"]["frames_scanned"] = frames_scanned
        job["updated_at"] = time.time()
        if progress_cb:
            progress_cb(job["progress"])

    try:
        for input_index, input_path in enumerate(inputs):
            source = input_path.name
            source_type = "video" if input_path.suffix.lower() in VIDEO_EXTENSIONS else "image"
            job["progress"]["current_input"] = source
            job["progress"]["inputs_done"] = input_index
            notify("scanning %s" % source)

            source_reader = _FrameSource(input_path, config.frame_step, config.max_scan_frames)
            bucket_heaps: dict[str, list[tuple[int, float, int, dict[str, Any]]]] = {}
            bucket_counters: dict[str, list[int]] = {}

            for frame_index, time_sec, raw_frame in source_reader.frames():
                frame = _ensure_bgr_uint8(raw_frame)
                frame_h, frame_w = frame.shape[:2]
                frames_scanned += 1
                try:
                    regions = analyzer.detect(frame, config.targets)
                except Exception as exc:
                    raise ScanError("Detector failed on %s frame %d: %s" % (source, frame_index, exc)) from exc

                for region in regions:
                    if region.confidence < config.min_confidence:
                        continue
                    if region.target not in config.targets:
                        continue
                    bbox = tuple(float(v) for v in region.bbox)
                    if bbox[2] - bbox[0] < 2 or bbox[3] - bbox[1] < 2:
                        continue
                    margin = config.margin if config.margin is not None else DEFAULT_MARGINS.get(region.target, 0.15)
                    try:
                        crop_box = make_crop_box(
                            bbox, frame_w, frame_h, config.width, config.height, float(margin)
                        )
                    except Exception:
                        continue
                    x1, y1, x2, y2 = crop_box
                    native_w, native_h = x2 - x1, y2 - y1
                    if native_w < 8 or native_h < 8:
                        continue
                    upscaled = native_w < config.width or native_h < config.height
                    if upscaled and not config.allow_upscale:
                        continue

                    native_crop = frame[y1:y2, x1:x2]
                    if native_crop.size == 0:
                        continue
                    gray = cv2.cvtColor(native_crop, cv2.COLOR_BGR2GRAY)
                    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                    coverage = (native_w * native_h) / float(config.width * config.height)
                    key = _candidate_key(region.confidence, sharpness, coverage, upscaled)

                    bucket_key = "%d|%s|%s" % (input_index, source_type, source)
                    heap = bucket_heaps.setdefault(bucket_key + "||" + region.target, [])
                    counter = bucket_counters.setdefault(bucket_key + "||" + region.target, [0])

                    # Cheap early rejection before encoding any images.
                    if len(heap) >= config.max_candidates_per_target and key <= (heap[0][0], heap[0][1]):
                        continue

                    token = uuid.uuid4().hex
                    temp_crop = job_tmp / (token + ".png")
                    atomic_write_bytes(temp_crop, _encode_png(native_crop))
                    preview_bytes = _make_preview_thumb(
                        native_crop, config.width, config.height, config.preview_max_side
                    )
                    context_bytes = _make_context_thumb(
                        frame, bbox, crop_box, config.preview_max_side
                    )

                    def build_payload(
                        temp_crop_path: Path = temp_crop,
                        preview_data: bytes = preview_bytes,
                        context_data: bytes = context_bytes,
                        region_obj: Region = region,
                        crop_box_tuple: tuple[int, int, int, int] = crop_box,
                        bbox_tuple: tuple[float, float, float, float] = bbox,
                        native_size: tuple[int, int] = (native_w, native_h),
                        is_upscaled: bool = upscaled,
                        sharpness_value: float = sharpness,
                        score_value: float = key[1],
                        frame_idx: int = frame_index,
                        time_value: float | None = time_sec,
                    ) -> dict[str, Any]:
                        return {
                            "temp_crop": str(temp_crop_path),
                            "preview_bytes": preview_data,
                            "context_bytes": context_data,
                            "source": source,
                            "source_type": source_type,
                            "frame_index": frame_idx,
                            "time_sec": time_value,
                            "target": region_obj.target,
                            "label": region_obj.label,
                            "bbox": [round(v, 2) for v in bbox_tuple],
                            "crop_box": [int(v) for v in crop_box_tuple],
                            "native_width": native_size[0],
                            "native_height": native_size[1],
                            "output_width": config.width,
                            "output_height": config.height,
                            "upscaled": is_upscaled,
                            "confidence": round(float(region_obj.confidence), 4),
                            "sharpness": round(float(sharpness_value), 3),
                            "score": round(float(score_value), 5),
                            "flags": (
                                (["upscaled"] if is_upscaled else [])
                                + (["approx_landmark"] if region_obj.precision == "approx" else [])
                            ),
                            "note": region_obj.note,
                        }

                    _add_candidate(
                        heap,
                        counter,
                        config.max_candidates_per_target,
                        key,
                        build_payload,
                        job_tmp,
                    )

                now = time.time()
                if now - last_progress_flush >= 1.0:
                    notify("scanning %s (frame %d)" % (source, frame_index))
                    store.save_job(job)
                    last_progress_flush = now

            # Flush this input's buckets into final candidate records.
            for bucket_id, heap in bucket_heaps.items():
                # Sort strongest first so IDs and previews are deterministic.
                ordered = sorted(heap, key=lambda item: (item[0], item[1]), reverse=True)
                for _native_fit, _quality, _seq, payload in ordered:
                    candidate_counter += 1
                    candidate_id = "c%04d" % candidate_counter
                    crop_rel = candidate_id + ".png"
                    preview_rel = candidate_id + ".jpg"
                    context_rel = candidate_id + ".jpg"
                    os.replace(payload["temp_crop"], job_dir / "crops" / crop_rel)
                    atomic_write_bytes(job_dir / "previews" / preview_rel, payload["preview_bytes"])
                    atomic_write_bytes(job_dir / "contexts" / context_rel, payload["context_bytes"])
                    candidate = Candidate(
                        id=candidate_id,
                        source=payload["source"],
                        source_type=payload["source_type"],
                        frame_index=payload["frame_index"],
                        time_sec=payload["time_sec"],
                        target=payload["target"],
                        label=payload["label"],
                        bbox=payload["bbox"],
                        crop_box=payload["crop_box"],
                        native_width=payload["native_width"],
                        native_height=payload["native_height"],
                        output_width=payload["output_width"],
                        output_height=payload["output_height"],
                        upscaled=payload["upscaled"],
                        confidence=payload["confidence"],
                        sharpness=payload["sharpness"],
                        score=payload["score"],
                        flags=payload["flags"],
                        status=PENDING,
                        preview_file=preview_rel,
                        context_file=context_rel,
                        crop_file=crop_rel,
                        note=payload["note"],
                    )
                    candidates.append(candidate.to_dict())
                # Clear per-input heaps.
                bucket_heaps[bucket_id] = []

            job["progress"]["inputs_done"] = input_index + 1
            job["progress"]["candidates_found"] = len(candidates)
            store.save_candidates(job_id, candidates)
            job["counts"] = _counts(candidates)
            notify("finished %s" % source)
            store.save_job(job)

        job["status"] = "completed"
        job["progress"]["phase"] = "done"
        job["progress"]["inputs_done"] = total_inputs
        job["progress"]["frames_scanned"] = frames_scanned
        job["progress"]["candidates_found"] = len(candidates)
        job["progress"]["current_input"] = ""
        job["progress"]["message"] = "scan complete"
        job["counts"] = _counts(candidates)
        store.save_candidates(job_id, candidates)
        store.save_job(job)
        return job
    except Exception as exc:
        job["status"] = "failed"
        job["error"] = str(exc)
        job["progress"]["phase"] = "failed"
        job["progress"]["message"] = str(exc)
        store.save_candidates(job_id, candidates)
        job["counts"] = _counts(candidates)
        store.save_job(job)
        raise
    finally:
        try:
            if hasattr(analyzer, "close"):
                analyzer.close()
        except Exception:
            pass
        store.cleanup_tmp(job_id)


def scan_inputs(
    store: WorkStore,
    inputs: Iterable[str | os.PathLike[str]],
    config: ScanConfig,
    analyzer: Any | None = None,
    recursive: bool = False,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Create a job and run a complete scan with the given (or default) analyzer."""
    config.targets = normalize_targets(config.targets)
    if config.width < 16 or config.height < 16:
        raise ValueError("Output width and height must be at least 16 pixels.")
    if config.max_candidates_per_target < 1:
        raise ValueError("max_candidates_per_target must be >= 1")
    if config.frame_step < 1:
        raise ValueError("frame_step must be >= 1")
    files = collect_inputs(inputs, recursive=recursive)
    job = store.create_job(config, [str(p) for p in files])
    owns_analyzer = analyzer is None
    if analyzer is None:
        analyzer = MediaPipeAnalyzer(min_visibility=config.min_visibility)
    try:
        return run_scan(store, job, files, config, analyzer, progress_cb=progress_cb)
    finally:
        if owns_analyzer and hasattr(analyzer, "close"):
            try:
                analyzer.close()
            except Exception:
                pass