# Architecture

## Overview

```
CLI / HTTP API / Browser UI
            │
            ▼
        server.py  (stdlib ThreadingHTTPServer, 127.0.0.1)
            │  job.json / candidates.json / previews / crops
            ▼
        pipeline.py  ── analyzer.py (MediaPipe FaceMesh / Pose / Hands)
            │
            ▼
        store.py  ── export PNG + manifest.jsonl
```

## Modules

| Module | Responsibility |
|---|---|
| `targets.py` | Target aliases, landmark index groups, default margins, backend requirements |
| `geometry.py` | Bounding boxes, margin expansion, aspect-ratio fitting, frame clamping |
| `analyzer.py` | MediaPipe wrapper: face mesh details, pose torso/limb targets, hand sub-regions, left/right side filtering |
| `pipeline.py` | Input discovery, image/video frame sampling, candidate scoring and top-K selection, preview/context generation |
| `store.py` | Job directories, atomic JSON writes, review decisions, lossless export and manifest |
| `server.py` | Local HTTP JSON API and static UI serving; single background scan at a time |
| `cli.py` | `scan`, `jobs`, `show`, `candidates`, `decide`, `export`, `serve`, `doctor` |
| `static/` | Plain HTML/CSS/JS approval UI |

## Job layout

```
<job-dir>/
  job.json
  candidates.json
  crops/<cid>.png       # native source-pixel crop, lossless
  previews/<cid>.jpg    # UI crop preview (not used for export)
  contexts/<cid>.jpg    # full-frame thumbnail with region/crop rectangles
  tmp/                  # scratch during scan; cleaned up at end
```

## Candidate selection

For each input and target, the pipeline keeps at most `max_candidates_per_target` candidates in a bounded min-heap ordered by:

1. `native_fit`: 1 when native crop width/height both meet the output size, 0 when upscaling is needed;
2. `quality`: `confidence × sharpness_factor × coverage_factor`.

Sharpness is the variance of the Laplacian of the native crop; coverage is `native_pixels / target_pixels` capped at 1. Native crops are written as lossless PNG immediately, so top-K eviction removes temporary files and the surviving candidates keep exact source pixels.

## Export semantics

- Final images are always PNG.
- If `native size == target size`, no resampling is performed and pixels are identical to the source crop.
- If resampling is needed, Pillow's Lanczos implementation is used; `upscaled` is recorded when source pixels are insufficient.
- `manifest.jsonl` includes source basename, frame/time, boxes, sizes, scores, flags, and SHA-256 of the output file.

## Threading / storage safety

- JSON files are written with temp file + `os.replace` for crash safety.
- The HTTP server allows only one scan thread at a time (`409` otherwise).
- Job media endpoints resolve candidate ids against stored metadata and only serve known preview/context/crop files.
- The server binds to loopback by default; there is no authentication because it is a local-only tool. Do not expose it to untrusted networks.

## Extending detectors

`pipeline.run_scan` accepts any analyzer object with `detect(frame_bgr, targets) -> list[Region]` and optional `close()`. To add another backend (e.g., multi-person pose), implement that interface and wire it to the CLI/API; keep `Region.target` normalized to names in `targets.py`.