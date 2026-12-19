from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.config import AppConfig
from apps.api.jobs import JobStore
from apps.web.app import app
from apps.web.session_store import WebSessionStore
from lib.config import ElevenLabsConfig


def main_html(response):
    # Ignore reusable JavaScript link strings outside the rendered page content.
    html = response.get_data(as_text=True)
    return html.split("<main", 1)[1].split("</main>", 1)[0]


@pytest.fixture
def export_context(tmp_path: Path, monkeypatch):
    cfg = AppConfig(
        elevenlabs=ElevenLabsConfig("", "https://example.invalid", 1.0),
        flask_secret_key="x" * 32,
        upload_dir=str(tmp_path),
    )
    store = JobStore(tmp_path)
    sessions = WebSessionStore(tmp_path / "web_sessions")
    for key, value in {
        "APP_CONFIG": cfg,
        "JOB_STORE": store,
        "WEB_SESSION_STORE": sessions,
        "SECRET_KEY": cfg.flask_secret_key,
        "TESTING": True,
    }.items():
        monkeypatch.setitem(app.config, key, value)
    return store, sessions


@pytest.mark.parametrize("job_source", ["query", "session"])
def test_missing_bundle_offers_recovery_without_dead_download_links(
    tmp_path: Path, monkeypatch, export_context, job_source
):
    store, sessions = export_context
    job = store.create()
    audio = job.work_dir / "audio"
    audio.mkdir()
    clip = audio / "synthetic.wav"
    clip.write_bytes(b"synthetic saved clip")
    job.update_state(status="complete", export_path=job.work_dir / "bundle.zip")
    recovered = JobStore(tmp_path)
    assert recovered.get(job.job_id).snapshot().status == "interrupted"
    monkeypatch.setitem(app.config, "JOB_STORE", recovered)

    with app.test_client() as client:
        if job_source == "session":
            data = sessions.create(payload={"lastJobId": job.job_id})
            with client.session_transaction() as session:
                session["sid"] = data.session_id
            response = client.get("/exports")
        else:
            response = client.get("/exports", query_string={"job_id": job.job_id})

    assert response.status_code == 200
    html = main_html(response)
    assert "Export unavailable" in html
    assert 'role="status"' in html
    assert "saved audio clips" in html
    assert f'href="/generation?job_id={job.job_id}"' in html
    assert "Return to Generation" in html
    assert f"/api/exports/{job.job_id}." not in html
    assert clip.read_bytes() == b"synthetic saved clip"


def test_ready_bundle_keeps_download_links(export_context):
    store, _sessions = export_context
    job = store.create()
    bundle = job.work_dir / "bundle.zip"
    bundle.write_bytes(b"synthetic retained export")
    job.update_state(status="complete", export_path=bundle)

    with app.test_client() as client:
        response = client.get("/exports", query_string={"job_id": job.job_id})

    assert response.status_code == 200
    html = main_html(response)
    assert "Download ZIP" in html
    for extension in ["zip", "json", "csv", "srt", "vtt", "rpp"]:
        assert f'href="/api/exports/{job.job_id}.{extension}"' in html
    assert "Export unavailable" not in html


def test_exports_without_job_keeps_generation_entry(export_context):
    with app.test_client() as client:
        response = client.get("/exports")

    assert response.status_code == 200
    html = main_html(response)
    assert "Start a generation job to enable exports" in html
    assert 'href="/generation"' in html
    assert "Download ZIP" not in html
