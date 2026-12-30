"""Command line interface for AI-controlled and human workflows."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

from . import __version__
from .analyzer import capability_report
from .models import ScanConfig
from .pipeline import scan_inputs
from .server import serve
from .store import WorkStore
from .targets import TARGETS, normalize_targets


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _store_from_args(args: argparse.Namespace) -> WorkStore:
    return WorkStore(getattr(args, "work_dir", None))


def _resolve_job(store: WorkStore, job_id: str | None) -> str:
    if job_id:
        return job_id
    jobs = store.list_jobs()
    if not jobs:
        raise SystemExit("No scan jobs found. Run 'bodypart-crop scan ...' first.")
    return str(jobs[0]["id"])


def _parse_size_arg(value: str) -> tuple[int, int]:
    text = value.strip().lower().replace("×", "x")
    if "x" in text:
        left, right = text.split("x", 1)
        return int(left), int(right)
    number = int(text)
    return number, number


def _cmd_scan(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    try:
        width, height = _parse_size_arg(args.size)
    except ValueError:
        raise SystemExit("--size must look like 512 or 512x768")
    try:
        targets = normalize_targets(args.targets or ["face"])
    except ValueError as exc:
        raise SystemExit(str(exc))
    config = ScanConfig(
        targets=targets,
        width=width,
        height=height,
        frame_step=args.every,
        max_scan_frames=args.max_scan_frames,
        max_candidates_per_target=args.max_candidates,
        margin=args.margin,
        min_confidence=args.min_confidence,
        min_visibility=args.min_visibility,
        allow_upscale=not args.no_upscale,
    )

    def progress(progress_data: dict[str, Any]) -> None:
        if args.json:
            return
        print(
            "[scan] %s/%s inputs | frames=%s | candidates=%s | %s"
            % (
                progress_data.get("inputs_done", 0),
                progress_data.get("inputs_total", 0),
                progress_data.get("frames_scanned", 0),
                progress_data.get("candidates_found", 0),
                progress_data.get("current_input", ""),
            ),
            file=sys.stderr,
        )

    started = time.time()
    job = scan_inputs(
        store,
        inputs=args.input,
        config=config,
        recursive=args.recursive,
        progress_cb=progress,
    )
    summary = store.job_summary(job["id"])
    summary["elapsed_sec"] = round(time.time() - started, 2)
    if args.json:
        _print_json(summary)
    else:
        counts = summary["counts"]
        print("Job: %s  (%s)" % (summary["id"], summary["status"]))
        print("Candidates: %d total, %d pending, %d need upscaling" % (
            counts["total"], counts["pending"], counts["upscaled"]
        ))
        print("Work dir: %s" % store.job_dir(summary["id"]))
        print("Next: bodypart-crop serve --open")
        print("      bodypart-crop decide --job %s --ids c0001 --set keep" % summary["id"])
        print("      bodypart-crop export --job %s --out exports/%s" % (summary["id"], summary["id"]))
    return 0


def _cmd_jobs(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    jobs = store.list_jobs()
    if args.json:
        _print_json({"jobs": jobs})
        return 0
    if not jobs:
        print("No jobs.")
        return 0
    for job in jobs:
        counts = job.get("counts", {})
        print(
            "%s  %-10s total=%s keep=%s delete=%s pending=%s upscaled=%s"
            % (
                job["id"],
                job.get("status", "?"),
                counts.get("total", 0),
                counts.get("keep", 0),
                counts.get("delete", 0),
                counts.get("pending", 0),
                counts.get("upscaled", 0),
            )
        )
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    job_id = _resolve_job(store, args.job)
    summary = store.job_summary(job_id)
    if args.json:
        _print_json(summary)
    else:
        _print_json(summary)
    return 0


def _cmd_candidates(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    job_id = _resolve_job(store, args.job)
    candidates = store.load_candidates(job_id)
    filtered = []
    for item in candidates:
        if args.status and item.get("status") != args.status:
            continue
        if args.target and item.get("target") != args.target:
            continue
        if args.upscaled == "yes" and not item.get("upscaled"):
            continue
        if args.upscaled == "no" and item.get("upscaled"):
            continue
        filtered.append(item)
    if args.json:
        _print_json({"job_id": job_id, "candidates": filtered})
    else:
        for item in filtered:
            size_text = "%dx%d -> %dx%d" % (
                item["native_width"],
                item["native_height"],
                item["output_width"],
                item["output_height"],
            )
            flag = " [UPSCALED]" if item.get("upscaled") else ""
            print(
                "%s  %-9s %-11s %-10s %s score=%.3f status=%s%s"
                % (
                    item["id"],
                    item.get("target", ""),
                    item.get("label", ""),
                    item.get("source", ""),
                    size_text,
                    float(item.get("score", 0)),
                    item.get("status", "pending"),
                    flag,
                )
            )
    return 0


def _cmd_decide(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    job_id = _resolve_job(store, args.job)
    status = args.set
    if args.all:
        result = store.set_all_matching(
            job_id,
            status,
            filter_status=args.filter_status,
            target=args.target,
            search=args.search,
        )
    else:
        ids: list[str] = []
        for chunk in args.ids or []:
            ids.extend(part.strip() for part in chunk.split(",") if part.strip())
        if not ids:
            raise SystemExit("Pass --ids c0001,c0002 or --all with optional filters.")
        try:
            result = store.set_decisions(job_id, ids, status)
        except KeyError as exc:
            raise SystemExit(str(exc))
    if args.json:
        _print_json(result)
    else:
        print("Updated %d candidate(s). Counts: %s" % (result["updated"], result["counts"]))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    job_id = _resolve_job(store, args.job)
    result = store.export_job(job_id, out_dir=args.out, native_only=args.native_only)
    if args.json:
        _print_json(result)
    else:
        print("Exported %d PNG file(s) to: %s" % (result["exported"], result["output_dir"]))
        if result["skipped_upscaled"]:
            print("Skipped %d upscaled candidate(s) (--native-only)." % result["skipped_upscaled"])
        print("Manifest: %s" % result["manifest_path"])
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    serve(store, host=args.host, port=args.port, open_browser=args.open)
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    store = _store_from_args(args)
    report = {
        "version": __version__,
        "python": sys.version.split()[0],
        "capabilities": capability_report(),
        "work_dir": str(store.root),
        "targets": list(TARGETS),
        "mediapipe_note": (
            "If MediaPipe fails to open bundled model files, move the Python environment "
            "to an ASCII-only path (e.g. C:\\venvs\\crop)."
        ),
    }
    if args.json:
        _print_json(report)
    else:
        for key, value in report.items():
            print("%s: %s" % (key, value))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bodypart-crop",
        description="Detect human body parts, crop close-ups, review them in a web UI and export lossless PNGs.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--work-dir", default=None, help="State directory (default: .bodypart_crop or BODYPART_CROP_HOME)")

    p_scan = sub.add_parser("scan", parents=[common], help="Scan images/videos and create review candidates")
    p_scan.add_argument("-i", "--input", action="append", required=True, help="Input image/video or directory (repeatable)")
    p_scan.add_argument("-t", "--targets", action="append", default=None, help="Comma-separated targets (default: face)")
    p_scan.add_argument("--size", default="512", help="Output size: 512 or 768x512 (default: 512)")
    p_scan.add_argument("--every", type=int, default=15, help="Scan every Nth video frame (default: 15)")
    p_scan.add_argument("--max-scan-frames", type=int, default=240, help="Max sampled frames per video (default: 240)")
    p_scan.add_argument("--max-candidates", type=int, default=24, help="Max candidates per target per input (default: 24)")
    p_scan.add_argument("--margin", type=float, default=None, help="Override padding fraction on each side")
    p_scan.add_argument("--min-confidence", type=float, default=0.35)
    p_scan.add_argument("--min-visibility", type=float, default=0.3)
    p_scan.add_argument("--no-upscale", action="store_true", help="Skip crops whose native pixels are smaller than the output size")
    p_scan.add_argument("--recursive", action="store_true", help="Recurse into input directories")
    p_scan.add_argument("--json", action="store_true")
    p_scan.set_defaults(func=_cmd_scan)

    p_jobs = sub.add_parser("jobs", parents=[common], help="List scan jobs")
    p_jobs.add_argument("--json", action="store_true")
    p_jobs.set_defaults(func=_cmd_jobs)

    p_show = sub.add_parser("show", parents=[common], help="Show one job and its counts")
    p_show.add_argument("--job", default=None)
    p_show.add_argument("--json", action="store_true")
    p_show.set_defaults(func=_cmd_show)

    p_cands = sub.add_parser("candidates", parents=[common], help="List candidates of a job")
    p_cands.add_argument("--job", default=None)
    p_cands.add_argument("--status", choices=["pending", "keep", "delete"], default=None)
    p_cands.add_argument("--target", default=None)
    p_cands.add_argument("--upscaled", choices=["yes", "no"], default=None)
    p_cands.add_argument("--json", action="store_true")
    p_cands.set_defaults(func=_cmd_candidates)

    p_decide = sub.add_parser("decide", parents=[common], help="Set review decisions")
    p_decide.add_argument("--job", default=None)
    p_decide.add_argument("--ids", action="append", default=None, help="Comma-separated candidate ids")
    p_decide.add_argument("--all", action="store_true", help="Apply to all candidates matching optional filters")
    p_decide.add_argument("--filter-status", choices=["pending", "keep", "delete"], default=None, dest="filter_status")
    p_decide.add_argument("--target", default=None)
    p_decide.add_argument("--search", default=None)
    p_decide.add_argument("--set", choices=["pending", "keep", "delete"], required=True)
    p_decide.add_argument("--json", action="store_true")
    p_decide.set_defaults(func=_cmd_decide)

    p_export = sub.add_parser("export", parents=[common], help="Export kept candidates as lossless PNGs")
    p_export.add_argument("--job", default=None)
    p_export.add_argument("--out", default=None, help="Output directory (default: <work-dir>/exports/<job-id>)")
    p_export.add_argument("--native-only", action="store_true", help="Skip candidates flagged as upscaled")
    p_export.add_argument("--json", action="store_true")
    p_export.set_defaults(func=_cmd_export)

    p_serve = sub.add_parser("serve", parents=[common], help="Start the local review UI and JSON API")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.add_argument("--open", action="store_true", help="Open the UI in the default browser")
    p_serve.set_defaults(func=_cmd_serve)

    p_doctor = sub.add_parser("doctor", parents=[common], help="Check runtime capabilities")
    p_doctor.add_argument("--json", action="store_true")
    p_doctor.set_defaults(func=_cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())