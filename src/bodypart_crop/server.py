"""Dependency-free local HTTP API and review UI server."""

from __future__ import annotations

import json
import mimetypes
import os
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .analyzer import MediaPipeAnalyzer, capability_report
from .models import ScanConfig
from .pipeline import collect_inputs, run_scan
from .store import WorkStore
from .targets import normalize_targets

STATIC_DIR = Path(__file__).parent / "static"


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], store: WorkStore) -> None:
        super().__init__(address, StudioHandler)
        self.store = store
        self.scan_lock = threading.Lock()
        self.scan_active = False


class StudioHandler(BaseHTTPRequestHandler):
    server: StudioServer

    # Keep console output quiet and predictable.
    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        return

    # ------------------------------------------------------------------
    # Small response helpers
    # ------------------------------------------------------------------
    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        status: int = 200,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, data: Any, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(payload, "application/json; charset=utf-8", status)

    def _send_file(self, path: Path, content_type: str | None = None) -> None:
        if not path.is_file():
            raise ApiError(404, "file not found")
        if content_type is None:
            content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        self._send_bytes(path.read_bytes(), content_type)

    def _read_json_body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ApiError(400, "invalid Content-Length")
        if length > 10 * 1024 * 1024:
            raise ApiError(413, "request body too large")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ApiError(400, "invalid JSON body: %s" % exc)
        if not isinstance(body, dict):
            raise ApiError(400, "JSON body must be an object")
        return body

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        try:
            self._route_get()
        except ApiError as exc:
            self._send_json({"error": exc.message}, exc.status)
        except FileNotFoundError as exc:
            self._send_json({"error": str(exc)}, 404)
        except Exception as exc:  # pragma: no cover - defensive
            traceback.print_exc()
            self._send_json({"error": "internal error: %s" % exc}, 500)

    def do_POST(self) -> None:  # noqa: N802
        try:
            self._route_post()
        except ApiError as exc:
            self._send_json({"error": exc.message}, exc.status)
        except (FileNotFoundError, KeyError) as exc:
            self._send_json({"error": str(exc)}, 404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
        except Exception as exc:  # pragma: no cover - defensive
            traceback.print_exc()
            self._send_json({"error": "internal error: %s" % exc}, 500)

    def _route_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/":
            self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path == "/favicon.ico":
            self._send_bytes(b"", "image/x-icon", 204)
            return
        if path.startswith("/static/"):
            name = Path(path[len("/static/"):]).name
            if not name or name.startswith("."):
                raise ApiError(404, "not found")
            self._send_file(STATIC_DIR / name)
            return
        if path == "/api/health":
            self._send_json(
                {
                    "ok": True,
                    "version": __version__,
                    "store": str(self.server.store.root),
                    "capabilities": capability_report(),
                    "scan_active": self.server.scan_active,
                }
            )
            return
        if path == "/api/jobs":
            self._send_json({"jobs": self.server.store.list_jobs()})
            return

        parts = [part for part in path.split("/") if part]
        # /api/jobs/<job_id>[/candidates[/<cid>/<kind>]]
        if len(parts) >= 3 and parts[0] == "api" and parts[1] == "jobs":
            job_id = parts[2]
            if len(parts) == 3:
                self._send_json(self.server.store.job_summary(job_id))
                return
            if parts[3] == "candidates":
                if len(parts) == 4:
                    self._get_candidates(job_id, query)
                    return
                if len(parts) == 6 and parts[5] in {"preview", "context", "native"}:
                    self._get_candidate_media(job_id, parts[4], parts[5])
                    return
        raise ApiError(404, "not found")

    def _route_post(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        parts = [part for part in path.split("/") if part]

        if path == "/api/scan":
            self._start_scan(self._read_json_body())
            return
        if len(parts) == 4 and parts[:2] == ["api", "jobs"] and parts[3] == "decisions":
            self._post_decisions(parts[2], self._read_json_body())
            return
        if len(parts) == 4 and parts[:2] == ["api", "jobs"] and parts[3] == "export":
            self._post_export(parts[2], self._read_json_body())
            return
        raise ApiError(404, "not found")

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------
    def _get_candidates(self, job_id: str, query: dict[str, list[str]]) -> None:
        job = self.server.store.job_summary(job_id)
        candidates = self.server.store.load_candidates(job_id)
        status = (query.get("status") or [""])[0]
        target = (query.get("target") or [""])[0]
        search = (query.get("q") or [""])[0].strip().lower()
        upscaled = (query.get("upscaled") or [""])[0].lower()
        filtered: list[dict[str, Any]] = []
        for item in candidates:
            if status and item.get("status") != status:
                continue
            if target and item.get("target") != target:
                continue
            if upscaled in {"1", "true", "yes"} and not item.get("upscaled"):
                continue
            if upscaled in {"0", "false", "no"} and item.get("upscaled"):
                continue
            if search:
                haystack = " ".join(
                    str(item.get(k, "")) for k in ("id", "source", "target", "label")
                ).lower()
                if search not in haystack:
                    continue
            filtered.append(item)
        self._send_json({"job": job, "candidates": filtered, "counts": job.get("counts", {})})

    def _get_candidate_media(self, job_id: str, candidate_id: str, kind: str) -> None:
        candidates = self.server.store.load_candidates(job_id)
        candidate = next((c for c in candidates if c["id"] == candidate_id), None)
        if candidate is None:
            raise ApiError(404, "candidate not found")
        if kind == "preview":
            rel, content_type = candidate.get("preview_file"), "image/jpeg"
        elif kind == "context":
            rel, content_type = candidate.get("context_file"), "image/jpeg"
        else:
            rel, content_type = candidate.get("crop_file"), "image/png"
        if not rel:
            raise ApiError(404, "media not found")
        name = Path(str(rel)).name
        sub = {"preview": "previews", "context": "contexts", "native": "crops"}[kind]
        path = self.server.store.job_dir(job_id) / sub / name
        self._send_file(path, content_type)

    def _start_scan(self, body: dict[str, Any]) -> None:
        raw_inputs = body.get("inputs")
        if isinstance(raw_inputs, str):
            raw_inputs = [raw_inputs]
        if not raw_inputs or not isinstance(raw_inputs, list):
            raise ApiError(400, "inputs must be a non-empty list of file or directory paths")
        try:
            targets = normalize_targets(body.get("targets", ["face"]))
        except ValueError as exc:
            raise ApiError(400, str(exc))

        width, height = _parse_size(body)
        known = {
            "targets": targets,
            "width": width,
            "height": height,
            "frame_step": int(body.get("frame_step", body.get("every", 15))),
            "max_scan_frames": int(body.get("max_scan_frames", 240)),
            "max_candidates_per_target": int(
                body.get("max_candidates_per_target", body.get("max_candidates", 24))
            ),
            "margin": body.get("margin"),
            "min_confidence": float(body.get("min_confidence", 0.35)),
            "min_visibility": float(body.get("min_visibility", 0.3)),
            "allow_upscale": bool(body.get("allow_upscale", True)),
        }
        try:
            config = ScanConfig(**known)
        except Exception as exc:
            raise ApiError(400, "invalid scan configuration: %s" % exc)

        try:
            files = collect_inputs(raw_inputs, recursive=bool(body.get("recursive", False)))
        except (FileNotFoundError, ValueError) as exc:
            raise ApiError(400, str(exc))

        with self.server.scan_lock:
            if self.server.scan_active:
                raise ApiError(409, "another scan is already running")
            self.server.scan_active = True
            job = self.server.store.create_job(config, [str(p) for p in files])

        thread = threading.Thread(
            target=_scan_worker,
            args=(self.server, job["id"], files, config),
            daemon=True,
            name="bodypart-crop-scan-%s" % job["id"],
        )
        thread.start()
        self._send_json({"job": self.server.store.job_summary(job["id"])}, 202)

    def _post_decisions(self, job_id: str, body: dict[str, Any]) -> None:
        status = str(body.get("status", "")).strip().lower()
        if status not in {"pending", "keep", "delete"}:
            raise ApiError(400, "status must be pending, keep or delete")
        if body.get("all"):
            result = self.server.store.set_all_matching(
                job_id,
                status,
                filter_status=body.get("filter_status"),
                target=body.get("target"),
                search=body.get("search"),
            )
        else:
            ids = body.get("ids")
            if isinstance(ids, str):
                ids = [ids]
            if not isinstance(ids, list) or not ids:
                raise ApiError(400, "ids must be a non-empty list (or pass all=true)")
            try:
                result = self.server.store.set_decisions(job_id, [str(i) for i in ids], status)
            except KeyError as exc:
                raise ApiError(404, str(exc))
        self._send_json(result)

    def _post_export(self, job_id: str, body: dict[str, Any]) -> None:
        job = self.server.store.load_job(job_id)
        out_dir = body.get("out_dir")
        result = self.server.store.export_job(
            job_id,
            out_dir=str(out_dir) if out_dir else None,
            native_only=bool(body.get("native_only", False)),
        )
        self._send_json({"job_id": job_id, "job_name": job.get("config", {}).get("name"), **result})


def _parse_size(body: dict[str, Any]) -> tuple[int, int]:
    size = body.get("size")
    if isinstance(size, str) and size.strip():
        text = size.strip().lower().replace("×", "x")
        if "x" in text:
            left, right = text.split("x", 1)
            try:
                return int(left), int(right)
            except ValueError:
                raise ApiError(400, "size must look like 512 or 512x768")
        try:
            value = int(text)
            return value, value
        except ValueError:
            raise ApiError(400, "size must look like 512 or 512x768")
    try:
        width = int(body.get("width", 512))
        height = int(body.get("height", width))
    except (TypeError, ValueError):
        raise ApiError(400, "width and height must be integers")
    return width, height


def _scan_worker(server: StudioServer, job_id: str, files: list[Path], config: ScanConfig) -> None:
    try:
        job = server.store.load_job(job_id)
        analyzer = MediaPipeAnalyzer(min_visibility=config.min_visibility)
        run_scan(server.store, job, files, config, analyzer)
    except Exception as exc:
        try:
            job = server.store.load_job(job_id)
            job["status"] = "failed"
            job["error"] = str(exc)
            job["progress"]["phase"] = "failed"
            job["progress"]["message"] = str(exc)
            server.store.save_job(job)
        except Exception:
            traceback.print_exc()
    finally:
        with server.scan_lock:
            server.scan_active = False


def create_server(store: WorkStore, host: str = "127.0.0.1", port: int = 8765) -> StudioServer:
    return StudioServer((host, port), store)


def serve(
    store: WorkStore,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = False,
) -> None:
    server = create_server(store, host, port)
    url = "http://%s:%d/" % (host, server.server_address[1])
    print("bodypart-crop review UI: %s" % url)
    print("state directory: %s" % store.root)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nstopping server")
    finally:
        server.server_close()