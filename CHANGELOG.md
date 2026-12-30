# Changelog

## 0.1.0 — 2026-12-30

Initial public release.

- MediaPipe detection for external body parts: face, head, eyes, nose, mouth, ears, neck, shoulders, torso, upper body, body, hands, arms, legs, feet.
- Image and video scanning with target resolution and configurable frame sampling.
- Top-K candidate selection per input/target using confidence, sharpness, and native-resolution fit.
- Local review UI with filters, search, multi-select, keyboard shortcuts, context lightbox, and PNG export.
- Lossless PNG export with `manifest.jsonl`; upscaled candidates flagged and filterable.
- AI-control CLI with `--json` and local HTTP JSON API.
- Unit tests with deterministic fake detector; CI workflow.