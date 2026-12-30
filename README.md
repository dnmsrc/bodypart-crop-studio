# Bodypart Crop Studio

**Detect human body parts, crop close-ups at an exact output size, review candidates in a local web UI, and export lossless PNG datasets.**

English | [简体中文](README.zh-CN.md)

Bodypart Crop Studio is a small, AI-controllable dataset preparation tool for images and videos. It uses MediaPipe's human landmarks to locate externally visible body parts, generates the best candidate crops, lets a human approve or reject them in batches, and exports only the approved crops as lossless PNG files with a source manifest.

It is designed for pipelines where a model can drive the scanning and export over CLI/JSON, while a person keeps final control over what enters a dataset.

## Features

- **One detector for external human anatomy** — face, head, facial features, neck, shoulders, torso, arms/hands, legs/feet, and left/right side-specific targets. Internal organs are deferred to a later phase.
- **Images and videos** — scan single files, batches, or directories; video frame sampling is configurable (`--every`, `--max-scan-frames`).
- **Target resolution with quality flags** — request e.g. `512x512` or `768x1024`. Candidates whose native crop has fewer pixels than the target are clearly flagged as **needs upscaling** and can be excluded from export with `--native-only`.
- **Lossless export** — final crops are written as PNG. The scan stores each selected candidate's native crop as a lossless PNG first, so the export never re-reads a compressed video frame. When the native crop already equals the target size, exported pixels are bit-for-bit identical to the source crop.
- **Batch review UI** — filters by status/target, search, multi-select, select-all-visible, keep/delete/pending actions, keyboard shortcuts (`K`/`D`/`U`/`A`), context view showing the full frame with detection box and crop box.
- **AI control** — stable CLI with `--json` output, a local HTTP JSON API, and deterministic candidate/status ids.
- **Zero frontend build** — the review UI is plain HTML/CSS/JS served by Python's standard library HTTP server. No Node, CDN, or cloud service is required.
- **No GPU required** — MediaPipe runs on CPU.

## Installation

Requirements: Python 3.10–3.12 and a Python environment installed under an **ASCII-only path** (MediaPipe's native runtime cannot open its bundled model files from non-ASCII paths on some platforms).

```bash
git clone https://github.com/dnmsrc/bodypart-crop-studio.git
cd bodypart-crop-studio

python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

pip install -e ".[dev]"
```

> MediaPipe is pinned to `0.10.21` because later 0.10.x releases removed the legacy `mp.solutions` API used by this version. Upgrading to the Tasks API is on the roadmap.

## Quick start

### 1. Scan images or videos

```bash
bodypart-crop scan \
  -i /path/to/video.mp4 \
  -i /path/to/photos/ \
  --recursive \
  --targets face,eyes,nose,hands,upper_body \
  --size 512x512 \
  --every 15 \
  --max-candidates 24
```

Useful scan options:

| Option | Default | Meaning |
|---|---|---|
| `--targets` | `face` | Comma-separated targets (see list below) |
| `--size` | `512` | Output size: `512` (square) or `768x1024` |
| `--every` | `15` | Scan every Nth video frame |
| `--max-scan-frames` | `240` | Maximum sampled frames per video |
| `--max-candidates` | `24` | Keep at most this many candidates per target per input |
| `--margin` | per-target | Padding fraction on every side; omit for target-specific defaults |
| `--no-upscale` | off | Only keep candidates whose native crop is at least the target size |
| `--work-dir` | `.bodypart_crop` | Job state directory (or set `BODYPART_CROP_HOME`) |
| `--json` | off | Print machine-readable job summary |

The scan command prints a job id and creates a job directory containing:

```
<job-dir>/
  job.json            # scan progress, config and counts
  candidates.json     # candidate metadata and review status
  crops/              # lossless native-pixel crops (PNG)
  previews/           # small JPEG previews for the UI
  contexts/           # full-frame thumbnails with detection/crop boxes
```

### 2. Review and approve in the browser

```bash
bodypart-crop serve --open --work-dir .bodypart_crop
# -> http://127.0.0.1:8765/
```

The UI loads the newest job by default. Pick another job from the top menu if needed.

- **Click a card** to select/deselect it, or use the checkbox.
- **Click a thumbnail** to open the detail view with both the crop and the original frame (orange = detected region, green = crop box).
- Select multiple cards, then click **保留所选 / 删除所选 / 恢复待审** (or press `K`, `D`, `U`).
- `A` selects/deselects all currently visible candidates; `Esc` clears selection or closes dialogs.
- The **需放大** filter shows only candidates whose native crop is smaller than the target size.
- **导出 PNG** exports all candidates marked `keep` and writes `manifest.jsonl`.

### 3. Export approved crops

From the UI, or from the CLI:

```bash
bodypart-crop decide --job <job-id> --ids c0001,c0002 --set keep --json
bodypart-crop export --job <job-id> --out exports/my-dataset --json
```

Each exported file is `job_target_label_frame_source.png`; duplicate names are disambiguated by candidate id. `manifest.jsonl` records the source file, frame index/time, target, label, bounding boxes, native size, output size, upscale flag, scores, flags, and SHA-256.

Use `--native-only` to skip candidates that would need upscaling:

```bash
bodypart-crop export --job <job-id> --out exports/native-only --native-only
```

## Supported targets

External, visible anatomy only. Internal organs, vascular structures, and non-visible anatomy are not in v1.

**Head / face**

`face`, `head`, `forehead`, `eyebrows`, `left_eyebrow`, `right_eyebrow`, `eyes`, `left_eye`, `right_eye`, `cheeks`, `left_cheek`, `right_cheek`, `nose`, `mouth`, `chin`, `jaw`, `ears`, `left_ear`, `right_ear`

**Neck / torso**

`neck`, `shoulders`, `chest`, `abdomen`, `back`, `waist`, `hips`, `pelvis`, `buttocks`, `armpits`, `torso`, `upper_body`, `body`

**Arms / hands**

`arms`, `left_arm`, `right_arm`, `upper_arm`, `left_upper_arm`, `right_upper_arm`, `forearms`, `left_forearm`, `right_forearm`, `elbows`, `left_elbow`, `right_elbow`, `wrists`, `left_wrist`, `right_wrist`, `hands`, `left_hand`, `right_hand`, `palms`, `left_palm`, `right_palm`, `fingers`, `left_fingers`, `right_fingers`, `thumbs`, `left_thumb`, `right_thumb`

**Legs / feet**

`legs`, `left_leg`, `right_leg`, `thighs`, `left_thigh`, `right_thigh`, `knees`, `left_knee`, `right_knee`, `calves`, `left_calf`, `right_calf`, `shins`, `left_shin`, `right_shin`, `ankles`, `left_ankle`, `right_ankle`, `feet`, `left_foot`, `right_foot`, `toes`, `left_toes`, `right_toes`, `heels`, `left_heel`, `right_heel`, `soles`, `left_sole`, `right_sole`

Notes:

- Face, eye, brow, cheek, nose, mouth, chin, and jaw regions come from MediaPipe Face Mesh. Ear boxes are approximate boxes around side contour landmarks.
- Pose-based regions use MediaPipe Pose landmarks and visibility thresholds; a region is skipped if too few landmarks are visible.
- Torso, back, abdomen, waist, hip, buttock and armpit boxes are **skeletal approximations**: they locate the skeleton, not a precise skin segmentation mask. A dedicated segmentation backend can be added in a later phase.
- Left/right hand labels use MediaPipe's handedness estimate; accuracy depends on image orientation and mirroring.
- One primary face/pose is analyzed per frame; handedness supports up to two hands. This keeps CPU scanning fast. Multi-person detection can be added in a future plugin backend.
- **Resolution is limited by the source.** The detector never invents detail: when a face is only 140 px wide in a 1080p video, asking for a 512 px crop is an upscale and is marked `upscaled: true`. For true 512 px facial detail, capture closer or use higher-resolution source footage. The approval UI makes this trade-off visible before export.

### Not in v1

Internal organs, blood vessels, brain, heart, liver, lungs, intestines, and other non-visible anatomy are deferred to a later phase. Very small or surface-only structures that MediaPipe landmarks do not localize reliably (for example teeth, tongue, nails, eyelashes, scalp/hair, and exact skin segmentation contours) are also not exposed as separate targets yet. A dedicated medical segmentation backend can be added through the analyzer interface described in `docs/architecture.md`.

## AI / automation control

Everything the UI does is available to scripts and agents through the CLI and JSON API.

### CLI

```bash
# List jobs
bodypart-crop jobs --json

# Inspect candidates
bodypart-crop candidates --job <job-id> --status pending --target face --json
bodypart-crop candidates --job <job-id> --upscaled no --json

# Batch decisions
bodypart-crop decide --job <job-id> --ids c0001,c0002 --set delete --json
bodypart-crop decide --job <job-id> --all --filter-status pending --target eyes --set keep --json
bodypart-crop decide --job <job-id> --all --search clip --set pending --json

# Export kept candidates
bodypart-crop export --job <job-id> --out exports/<job-id> --native-only --json

# Runtime check
bodypart-crop doctor --json
```

### HTTP API

Start `bodypart-crop serve --port 8765`; it binds to `127.0.0.1` only.

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Runtime + MediaPipe/OpenCV/NumPy versions |
| `GET` | `/api/jobs` | List jobs with counts |
| `GET` | `/api/jobs/<id>` | Job status, progress, counts |
| `GET` | `/api/jobs/<id>/candidates?status=&target=&upscaled=&q=` | Candidates (optionally filtered) |
| `GET` | `/api/jobs/<id>/candidates/<cid>/preview` | JPEG preview crop |
| `GET` | `/api/jobs/<id>/candidates/<cid>/context` | JPEG full-frame context with boxes |
| `GET` | `/api/jobs/<id>/candidates/<cid>/native` | Lossless native crop PNG |
| `POST` | `/api/scan` | Start a background scan |
| `POST` | `/api/jobs/<id>/decisions` | `{ids:[...], status:"keep"}` or `{all:true, filter_status?, target?, search?, status}` |
| `POST` | `/api/jobs/<id>/export` | `{out_dir?, native_only?}` |

Start a scan over HTTP:

```bash
curl -X POST http://127.0.0.1:8765/api/scan \
  -H 'Content-Type: application/json' \
  -d '{
    "inputs": ["/data/clips"],
    "recursive": true,
    "targets": ["face", "upper_body"],
    "size": "512x512",
    "every": 15,
    "max_candidates": 16,
    "allow_upscale": true
  }'
```

Poll `GET /api/jobs/<id>` until `status` is `completed` or `failed`, then review or batch-decide via the API.

## How lossless extraction works

1. Video frames are read at the source's decoded pixel resolution.
2. Detected regions are expanded by a target-specific margin and fitted to the requested aspect ratio.
3. The native source-pixel crop is immediately encoded to a lossless PNG in the job's `crops/` directory.
4. During export, the native PNG is only resized if the requested output size differs:
   - native crop larger than target → downsampled with Lanczos into PNG;
   - native crop equals target → pixels are preserved exactly (no resampling);
   - native crop smaller than target → upscaled with Lanczos and flagged `upscaled: true`; skip with `--native-only` if not acceptable.
5. Final files are PNG (`compress_level=6`), never JPEG, so there is no lossy compression step in the export.

JPEG previews exist only for fast UI browsing and are not used for export.

## Development

```bash
pip install -e ".[dev]"
pytest
node --check src/bodypart_crop/static/app.js
```

Tests use a deterministic fake detector so they run without models or network access. Local integration smoke checks can be run with real MediaPipe on CPU:

```bash
bodypart-crop scan -i path/to/image.jpg --targets face,eyes --size 512 --work-dir /tmp/crop-test
bodypart-crop serve --work-dir /tmp/crop-test --open
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/architecture.md](docs/architecture.md).

## Troubleshooting

- **`FileNotFoundError: ...mediapipe/modules/...`** — the Python environment is under a path with non-ASCII characters (for example a Chinese folder name). Recreate the virtual environment under an ASCII path such as `C:\venvs\crop`; input and output media paths can still contain non-ASCII characters.
- **`module 'mediapipe' has no attribute 'solutions'`** — a newer MediaPipe 0.10.3x or 1.x is installed. Reinstall the pinned version: `pip install mediapipe==0.10.21`.
- **`Could not decode image`** — unsupported or corrupt file; supported image extensions are `.jpg .jpeg .png .webp .bmp .tif .tiff`, videos `.mp4 .mov .mkv .avi .webm .m4v`.
- **`Could not open video`** — OpenCV cannot decode the codec. Transcode to H.264/MP4 or install an OpenCV build with FFmpeg support.
- **Large scan feels slow** —raise `--every` (fewer frames), lower `--max-scan-frames`, or scan only the targets you need. Scanning `face` alone is much cheaper than enabling pose + hands.

## License

[MIT](LICENSE) © 2026 dnmsrc