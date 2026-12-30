from __future__ import annotations

import json
import threading
import urllib.request

from bodypart_crop.models import KEEP, ScanConfig
from bodypart_crop.pipeline import scan_inputs
from bodypart_crop.server import create_server
from bodypart_crop.store import WorkStore

from conftest import FakeAnalyzer, make_image


def _request(url, method="GET", body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        return resp.status, resp.headers.get("Content-Type", ""), raw


def test_http_api_review_flow(work_dir, tmp_path):
    image_path = tmp_path / "api.png"
    make_image(image_path, 1024, 1024)
    store = WorkStore(work_dir)
    job = scan_inputs(
        store,
        [image_path],
        ScanConfig(targets=["face"], width=512, height=512, max_candidates_per_target=1),
        analyzer=FakeAnalyzer(),
    )
    server = create_server(store, "127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        status, ctype, raw = _request(base + "/")
        assert status == 200 and "text/html" in ctype and b"Bodypart Crop Studio" in raw

        status, _, raw = _request(base + "/api/health")
        health = json.loads(raw)
        assert health["ok"] is True

        status, _, raw = _request(base + "/api/jobs")
        jobs = json.loads(raw)["jobs"]
        assert any(j["id"] == job["id"] for j in jobs)

        status, _, raw = _request(base + f"/api/jobs/{job['id']}/candidates")
        data = json.loads(raw)
        candidates = data["candidates"]
        assert len(candidates) == 1
        cid = candidates[0]["id"]

        status, ctype, raw = _request(base + f"/api/jobs/{job['id']}/candidates/{cid}/preview")
        assert status == 200 and ctype == "image/jpeg" and len(raw) > 100

        status, _, raw = _request(
            base + f"/api/jobs/{job['id']}/decisions",
            method="POST",
            body={"ids": [cid], "status": KEEP},
        )
        assert json.loads(raw)["counts"]["keep"] == 1

        status, _, raw = _request(
            base + f"/api/jobs/{job['id']}/export",
            method="POST",
            body={"out_dir": str(tmp_path / "api_export")},
        )
        result = json.loads(raw)
        assert result["exported"] == 1
        assert (tmp_path / "api_export" / result["files"][0]).is_file()

        status, _, raw = _request(
            base + f"/api/jobs/{job['id']}/decisions",
            method="POST",
            body={"all": True, "filter_status": "keep", "status": "pending"},
        )
        assert json.loads(raw)["counts"]["pending"] == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)