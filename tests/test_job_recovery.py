"""Progress receipts and synthetic paid-output preservation, no providers."""

import json
from pathlib import Path
from lib.jobs import JobStore


def test_interrupted_job_reopens_without_provider_retry(tmp_path):
    store = JobStore(tmp_path)
    job = store.create()
    (job.work_dir / "audio").mkdir()
    clip = job.work_dir / "audio" / "01-speaker.mp3"
    clip.write_bytes(b"synthetic saved audio")
    job.update_state(status="running", current=1, total=2)
    recovered = JobStore(tmp_path).get(job.job_id)
    assert recovered is not None
    assert recovered.snapshot().status == "interrupted"
    assert recovered.snapshot().retained_audio_files == [clip.name]
    assert "no provider request was retried" in recovered.snapshot().message
    assert clip.read_bytes() == b"synthetic saved audio"


def test_completed_job_and_export_survive_restart_and_new_job(tmp_path):
    store = JobStore(tmp_path)
    job = store.create()
    export = job.work_dir / "bundle.zip"
    export.write_bytes(b"synthetic export")
    job.update_state(status="complete", export_path=export, updated_at_s=0)
    receipt = job.work_dir / "job-state.json"
    state = json.loads(receipt.read_text())
    state["updated_at_s"] = 0
    receipt.write_text(json.dumps(state))
    old = JobStore(tmp_path)
    assert old.get(job.job_id).snapshot().export_ready
    old.create()
    assert export.read_bytes() == b"synthetic export"


def test_cancel_keeps_completed_clips_and_persists_status(tmp_path):
    store = JobStore(tmp_path)
    job = store.create()
    (job.work_dir / "audio").mkdir()
    clip = job.work_dir / "audio" / "take.mp3"
    clip.write_bytes(b"already generated")
    store._mark_cancelled(job, message="Stopped deliberately.")
    assert clip.read_bytes() == b"already generated"
    assert JobStore(tmp_path).get(job.job_id).snapshot().status == "cancelled"


def test_corrupt_receipt_and_legacy_job_are_never_deleted(tmp_path):
    folder = tmp_path / "jobs"
    corrupt = folder / ("a" * 32)
    corrupt.mkdir(parents=True)
    (corrupt / "job-state.json").write_text("not json")
    malformed = folder / ("c" * 32)
    malformed.mkdir()
    (malformed / "job-state.json").write_text("[]")
    legacy = folder / ("b" * 32)
    legacy.mkdir()
    (legacy / "bundle.zip").write_bytes(b"legacy export")
    store = JobStore(tmp_path)
    assert store.get(corrupt.name) is None
    assert store.get(malformed.name) is None
    assert (malformed / "job-state.json").read_text() == "[]"
    assert (corrupt / "job-state.json").read_text() == "not json"
    assert store.get(legacy.name).snapshot().status == "interrupted"
    assert (legacy / "bundle.zip").read_bytes() == b"legacy export"


def test_receipt_has_no_script_or_provider_configuration(tmp_path):
    job = JobStore(tmp_path).create()
    receipt = json.loads((job.work_dir / "job-state.json").read_text())
    assert receipt["schema_version"] == 1
    assert set(receipt) == {
        "schema_version",
        "job_id",
        "status",
        "created_at_s",
        "updated_at_s",
        "current",
        "total",
        "message",
        "error",
        "export_ready",
        "retained_audio_files",
    }


def test_overflowed_timestamp_does_not_hide_other_recovered_jobs(tmp_path: Path):
    store = JobStore(tmp_path)
    malformed = store.create()
    valid = store.create()
    export = valid.work_dir / "bundle.zip"
    export.write_bytes(b"synthetic retained export")
    valid.update_state(status="complete", export_path=export)
    receipt = malformed.work_dir / "job-state.json"
    state = json.loads(receipt.read_text())
    state["created_at_s"] = 10**1000
    receipt.write_text(json.dumps(state))
    malformed_bytes = receipt.read_bytes()

    recovered = JobStore(tmp_path)

    assert recovered.get(malformed.job_id) is None
    assert recovered.get(valid.job_id).snapshot().export_ready
    assert export.read_bytes() == b"synthetic retained export"
    assert receipt.read_bytes() == malformed_bytes
