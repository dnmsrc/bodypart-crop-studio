"""Data models shared by the scanner, store, CLI and HTTP server."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

PENDING = "pending"
KEEP = "keep"
DELETE = "delete"
VALID_DECISIONS = (PENDING, KEEP, DELETE)


@dataclass
class Region:
    """A detected body-part bounding box in source-image pixel coordinates."""

    target: str
    label: str
    bbox: tuple[float, float, float, float]
    confidence: float = 1.0
    precision: str = "landmark"
    points_used: int = 0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScanConfig:
    """Configuration for one scan job."""

    targets: list[str] = field(default_factory=lambda: ["face"])
    width: int = 512
    height: int = 512
    frame_step: int = 15
    max_scan_frames: int = 240
    max_candidates_per_target: int = 24
    margin: float | None = None
    min_confidence: float = 0.35
    min_visibility: float = 0.3
    allow_upscale: bool = True
    preview_max_side: int = 480

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScanConfig":
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Candidate:
    """One proposed crop, ready for review."""

    id: str
    source: str
    source_type: str
    frame_index: int
    time_sec: float | None
    target: str
    label: str
    bbox: list[float]
    crop_box: list[int]
    native_width: int
    native_height: int
    output_width: int
    output_height: int
    upscaled: bool
    confidence: float
    sharpness: float
    score: float
    flags: list[str] = field(default_factory=list)
    status: str = PENDING
    preview_file: str = ""
    context_file: str = ""
    crop_file: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Candidate":
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class ExportResult:
    job_id: str
    output_dir: str
    exported: int
    skipped_upscaled: int
    manifest_path: str
    files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)