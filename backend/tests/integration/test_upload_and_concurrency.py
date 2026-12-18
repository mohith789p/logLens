from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi.testclient import TestClient

from app.api.routes import investigations as inv_routes
from app.log_processing.pipeline import run_preprocessing
from tests.integration.conftest import auth_headers


def test_duplicate_filename_uploads_preserve_files_and_names(client: TestClient, tmp_path: Path):
    headers = auth_headers(client, "dup@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Dup Uploads"}, headers=headers).json()["id"]

    first_bytes = b"2026-12-16 10:00:01 ERROR auth-service Token expired\n"
    second_bytes = b"2026-12-16 10:00:02 ERROR billing-service Charge failed\n"

    r1 = client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("app.log", first_bytes, "text/plain"))],
        headers=headers,
    )
    r2 = client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("app.log", second_bytes, "text/plain"))],
        headers=headers,
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()[0]["filename"] == "app.log"
    assert r2.json()[0]["filename"] == "app.log"

    inv_dir = tmp_path / "storage" / "investigations" / inv_id
    stored_files = sorted(inv_dir.iterdir())
    assert len(stored_files) == 2
    contents = {p.read_bytes() for p in stored_files}
    assert contents == {first_bytes, second_bytes}

    prep = run_preprocessing([(p, "app.log") for p in stored_files])
    assert len(prep["records"]) == 2
    assert {rec["source_file"] for rec in prep["records"]} == {"app.log"}


def test_concurrent_analyze_requests_allow_only_one_run(client: TestClient, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(inv_routes, "run_investigation_job", lambda inv_id: calls.append(inv_id))

    headers = auth_headers(client, "race@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Concurrency"}, headers=headers).json()["id"]
    client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("service.log", b"2026-12-16 10:00:01 ERROR svc Boom\n", "text/plain"))],
        headers=headers,
    )

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(lambda _: client.post(f"/api/investigations/{inv_id}/analyze", headers=headers), range(4))
        )

    statuses = sorted(r.status_code for r in responses)
    assert statuses == [200, 409, 409, 409]
    assert calls == [inv_id]

    upload_during_run = client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("extra.log", b"2026-12-16 10:00:02 INFO svc Late\n", "text/plain"))],
        headers=headers,
    )
    assert upload_during_run.status_code == 409


def test_upload_rollback_cleans_up_written_files(client: TestClient, tmp_path: Path, monkeypatch):
    headers = auth_headers(client, "rollback@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Rollback"}, headers=headers).json()["id"]

    from sqlalchemy.orm import Session
    def broken_commit(self):
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(Session, "commit", broken_commit)
    try:
        client.post(
            f"/api/investigations/{inv_id}/files",
            files=[("files", ("fail.log", b"2026-12-16 10:00:01 ERROR svc Fail\n", "text/plain"))],
            headers=headers,
        )
    except RuntimeError:
        pass

    inv_dir = tmp_path / "storage" / "investigations" / inv_id
    assert not any(inv_dir.iterdir()) if inv_dir.exists() else True
