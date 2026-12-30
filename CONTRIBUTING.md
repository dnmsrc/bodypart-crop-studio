# Contributing

Thanks for helping improve Bodypart Crop Studio.

## Development setup

1. Use Python 3.10–3.12 in an ASCII-only virtual environment path.
2. Install editable with test dependencies: `pip install -e ".[dev]"`.
3. Run checks before opening a PR:

   ```bash
   pytest
   node --check src/bodypart_crop/static/app.js
   ```

4. Keep the UI dependency-free: plain HTML/CSS/JS, no CDN or build step.
5. Do not commit images/videos from personal datasets, job state, exports, model weights, or credentials.

## Design guidelines

- Keep the CLI and HTTP API JSON deterministic and script-friendly.
- Candidate decisions are `pending`, `keep`, or `delete`; export only emits `keep`.
- Never silently upscale without setting `upscaled: true` and the `upscaled` flag.
- Final export must remain lossless PNG; JPEG is allowed only for UI previews.
- Preserve Unicode path support for media files and output directories.
- Add tests for geometry, pipeline, and API changes.

## Reporting bugs / requesting features

Use the GitHub issue templates. Include the command or API request, expected behavior, actual behavior, OS/Python/MediaPipe versions from `bodypart-crop doctor --json`, and a minimal reproduction if possible. Do not attach private images or personal data.

## Pull requests

- Keep changes focused and describe the user-visible behavior.
- Update README / README.zh-CN / CHANGELOG when CLI, API, or behavior changes.
- Maintain backwards compatibility for stored job directories unless a migration is documented.