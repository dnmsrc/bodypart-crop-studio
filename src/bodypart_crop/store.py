"""Persistent job storage, review decisions and lossless export."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Iterable

from .models import (
    Candidate,
    DELETE,
    ExportResult,
    KEEP,
    PENDING,
    ScanConfig,
    VALID_DECISIONS,
)

DEFAULT_WORK_DIR = ".bodypart_crop"


def atomic_write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _safe_stem(name: str, max_len: int = 56) -> str:
    stem = Path(name).stem
    stem = re.sub(r"[^\w.-]+", "_", stem, flags=re.UNICODE).strip("._-")
    if not stem:
        stem = "item"
    return stem[:max_len]


def _counts(candidates: Iterable[dict[str, Any]]) -> dict[str, Any]:
    items = list(candidates)
    by_target: dict[str, int] = {}
    by_status = {PENDING: 0, KEEP: 0, DELETE: 0}
    upscaled = 0
    for item in items:
        target = str(item.get("target", "unknown"))
        by_target[target] = by_target.get(target, 0) + 1
        status = str(item.get("status", PENDING))
        if status in by_status:
            by_status[status] += 1
        if item.get("upscaled"):
            upscaled += 1
    return {
        "total": len(items),
        "pending": by_status[PENDING],
        "keep": by_status[KEEP],
        "delete": by_status[DELETE],
        "upscaled": upscaled,
        "by_target": by_target,
    }


class WorkStore:
    """File-backed store under ``<root>/jobs/<job_id>/``."""

    def __init__(self, root: str | os.PathLike[str] | None = None) -> None:
        if root is None:
            root = os.environ.get("BODYPART_CROP_HOME", DEFAULT_WORK_DIR)
        self.root = Path(root).expanduser().resolve()
        self.jobs_dir = self.root / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Job lifecycle
    # ------------------------------------------------------------------
    def job_dir(self, job_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", job_id):
            raise ValueError("invalid job id")
        return self.jobs_dir / job_id

    def job_file(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "job.json"

    def candidates_file(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "candidates.json"

    def create_job(self, config: ScanConfig, inputs: list[str]) -> dict[str, Any]:
        job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
        job_dir = self.job_dir(job_id)
        for sub in ("previews", "contexts", "crops", "tmp"):
            (job_dir / sub).mkdir(parents=True, exist_ok=True)
        now = time.time()
        job = {
            "id": job_id,
            "created_at": now,
            "updated_at": now,
            "status": "queued",
            "error": None,
            "config": config.to_dict(),
            "inputs": list(inputs),
            "progress": {
                "phase": "queued",
                "inputs_total": len(inputs),
                "inputs_done": 0,
                "frames_scanned": 0,
                "candidates_found": 0,
                "current_input": "",
                "message": "",
            },
            "counts": _counts([]),
        }
        atomic_write_json(self.job_file(job_id), job)
        atomic_write_json(self.candidates_file(job_id), [])
        return job

    def save_job(self, job: dict[str, Any]) -> None:
        job["updated_at"] = time.time()
        atomic_write_json(self.job_file(job["id"]), job)

    def load_job(self, job_id: str) -> dict[str, Any]:
        path = self.job_file(job_id)
        if not path.exists():
            raise FileNotFoundError("job not found: %s" % job_id)
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def load_candidates(self, job_id: str) -> list[dict[str, Any]]:
        path = self.candidates_file(job_id)
        if not path.exists():
            raise FileNotFoundError("job not found: %s" % job_id)
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def save_candidates(self, job_id: str, candidates: list[dict[str, Any]]) -> None:
        atomic_write_json(self.candidates_file(job_id), candidates)

    def list_jobs(self) -> list[dict[str, Any]]:
        jobs: list[dict[str, Any]] = []
        for path in sorted(self.jobs_dir.glob("*/job.json"), reverse=True):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    job = json.load(fh)
            except Exception:
                continue
            try:
                job["counts"] = _counts(self.load_candidates(job["id"]))
            except Exception:
                job.setdefault("counts", _counts([]))
            jobs.append(job)
        jobs.sort(key=lambda j: float(j.get("created_at", 0)), reverse=True)
        return jobs

    def job_summary(self, job_id: str) -> dict[str, Any]:
        job = self.load_job(job_id)
        candidates = self.load_candidates(job_id)
        job["counts"] = _counts(candidates)
        return job

    # ------------------------------------------------------------------
    # Review decisions
    # ------------------------------------------------------------------
    def set_decisions(
        self,
        job_id: str,
        ids: list[str],
        status: str,
    ) -> dict[str, Any]:
        if status not in VALID_DECISIONS:
            raise ValueError("status must be one of: %s" % ", ".join(VALID_DECISIONS))
        wanted = set(ids)
        candidates = self.load_candidates(job_id)
        found = 0
        for item in candidates:
            if item["id"] in wanted:
                item["status"] = status
                found += 1
        unknown = wanted - {item["id"] for item in candidates}
        if unknown:
            raise KeyError("unknown candidate id(s): %s" % ", ".join(sorted(unknown)[:10]))
        self.save_candidates(job_id, candidates)
        job = self.load_job(job_id)
        job["counts"] = _counts(candidates)
        self.save_job(job)
        return {"updated": found, "counts": job["counts"]}

    def set_all_matching(
        self,
        job_id: str,
        status: str,
        filter_status: str | None = None,
        target: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        if status not in VALID_DECISIONS:
            raise ValueError("status must be one of: %s" % ", ".join(VALID_DECISIONS))
        candidates = self.load_candidates(job_id)
        needle = (search or "").strip().lower()
        updated = 0
        for item in candidates:
            if filter_status and item.get("status") != filter_status:
                continue
            if target and item.get("target") != target:
                continue
            if needle:
                haystack = " ".join(
                    str(item.get(k, ""))
                    for k in ("id", "source", "target", "label", "note")
                ).lower()
                if needle not in haystack:
                    continue
            item["status"] = status
            updated += 1
        self.save_candidates(job_id, candidates)
        job = self.load_job(job_id)
        job["counts"] = _counts(candidates)
        self.save_job(job)
        return {"updated": updated, "counts": job["counts"]}

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def export_job(
        self,
        job_id: str,
        out_dir: str | os.PathLike[str] | None = None,
        native_only: bool = False,
    ) -> dict[str, Any]:
        from PIL import Image

        job = self.load_job(job_id)
        candidates = self.load_candidates(job_id)
        job_dir = self.job_dir(job_id)
        if out_dir is None:
            out_path = self.root / "exports" / job_id
        else:
            out_path = Path(out_dir).expanduser().resolve()
        out_path.mkdir(parents=True, exist_ok=True)

        kept = [c for c in candidates if c.get("status") == KEEP]
        exported: list[str] = []
        skipped_upscaled = 0
        manifest_path = out_path / "manifest.jsonl"
        manifest_lines: list[str] = []

        for candidate in kept:
            if native_only and candidate.get("upscaled"):
                skipped_upscaled += 1
                continue
            crop_path = job_dir / "crops" / str(candidate.get("crop_file") or (candidate["id"] + ".png"))
            if not crop_path.exists():
                continue
            out_w = int(candidate["output_width"])
            out_h = int(candidate["output_height"])
            with Image.open(crop_path) as img:
                img = img.convert("RGB")
                if img.size == (out_w, out_h):
                    final_img = img.copy()
                else:
                    final_img = img.resize((out_w, out_h), Image.Resampling.LANCZOS)
                out_name = "%s_%s_%s_f%06d_%s.png" % (
                    job_id,
                    candidate["target"],
                    candidate["label"],
                    int(candidate.get("frame_index", 0)),
                    _safe_stem(candidate.get("source", "source"), 40),
                )
                # Make duplicate source/frame/target exports unique.
                out_file = out_path / out_name
                if out_file.exists():
                    out_file = out_path / (Path(out_name).stem + "_" + candidate["id"] + ".png")
                final_img.save(out_file, format="PNG", compress_level=6)

            digest = hashlib.sha256(out_file.read_bytes()).hexdigest()
            record = {
                "file": out_file.name,
                "candidate_id": candidate["id"],
                "source": candidate.get("source"),
                "frame_index": candidate.get("frame_index"),
                "time_sec": candidate.get("time_sec"),
                "target": candidate.get("target"),
                "label": candidate.get("label"),
                "bbox": candidate.get("bbox"),
                "crop_box": candidate.get("crop_box"),
                "native_width": candidate.get("native_width"),
                "native_height": candidate.get("native_height"),
                "output_width": out_w,
                "output_height": out_h,
                "upscaled": bool(candidate.get("upscaled")),
                "confidence": candidate.get("confidence"),
                "sharpness": candidate.get("sharpness"),
                "score": candidate.get("score"),
                "flags": candidate.get("flags", []),
                "sha256": digest,
            }
            manifest_lines.append(json.dumps(record, ensure_ascii=False))
            exported.append(out_file.name)

        with open(manifest_path, "w", encoding="utf-8") as fh:
            for line in manifest_lines:
                fh.write(line + "\n")
        # Remove stale files from a previous export into the same directory.
        # Only files named by this export run are tracked; leave other files alone.

        result = ExportResult(
            job_id=job_id,
            output_dir=str(out_path),
            exported=len(exported),
            skipped_upscaled=skipped_upscaled,
            manifest_path=str(manifest_path),
            files=exported,
        )
        return result.to_dict()

    def cleanup_tmp(self, job_id: str) -> None:
        tmp = self.job_dir(job_id) / "tmp"
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True, exist_ok=True)


def suggest_job_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]