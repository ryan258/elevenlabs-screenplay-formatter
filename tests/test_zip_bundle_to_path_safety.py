from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from lib.exports.zip_bundle import build_zip_bundle_to_path
from lib.models import ManifestEntry


def test_build_zip_bundle_to_path_strips_paths(tmp_path: Path) -> None:
    audio_path = tmp_path / "audio.bin"
    audio_path.write_bytes(b"data")
    out = tmp_path / "bundle.zip"

    build_zip_bundle_to_path(
        audio_files=[("../evil.mp3", audio_path), ("nested/ok.mp3", audio_path)],
        manifest_entries=[
            ManifestEntry(
                index=0,
                character="A",
                filename="../evil.mp3",
                text="Hello",
                estimated_duration_ms=1000,
            )
        ],
        output_path=out,
    )

    with zipfile.ZipFile(out, "r") as zf:
        names = zf.namelist()
        assert "evil.mp3" in names
        assert "ok.mp3" in names


@pytest.mark.parametrize("failure_stage", ["audio", "extra", "replace"])
def test_failed_export_preserves_previous_bundle(tmp_path, monkeypatch, failure_stage):
    import os

    out = tmp_path / "bundle.zip"
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("previous.mp3", b"retained paid work")
    retained = out.read_bytes()
    clip = tmp_path / "clip.mp3"
    clip.write_bytes(b"new synthetic clip")
    missing = tmp_path / "missing.mp3"
    audio_files = [("clip.mp3", clip)]
    extra_files = []
    if failure_stage == "audio":
        audio_files.append(("missing.mp3", missing))
    elif failure_stage == "extra":
        extra_files.append(("subtitles.srt", missing))
    else:

        def deny_replace(*args):
            raise OSError("synthetic publish failure")

        monkeypatch.setattr(os, "replace", deny_replace)

    before_names = {path.name for path in tmp_path.iterdir()}
    with pytest.raises(OSError):
        build_zip_bundle_to_path(
            audio_files=audio_files,
            manifest_entries=[],
            output_path=out,
            extra_files=extra_files,
        )

    assert out.read_bytes() == retained
    assert {path.name for path in tmp_path.iterdir()} == before_names
    assert clip.read_bytes() == b"new synthetic clip"


def test_failed_first_export_leaves_no_partial_bundle(tmp_path):
    out = tmp_path / "bundle.zip"
    with pytest.raises(FileNotFoundError):
        build_zip_bundle_to_path(
            audio_files=[("missing.mp3", tmp_path / "missing.mp3")],
            manifest_entries=[],
            output_path=out,
        )
    assert not out.exists()
    assert list(tmp_path.iterdir()) == []


def test_successful_export_replaces_previous_bundle(tmp_path):
    clip = tmp_path / "clip.mp3"
    clip.write_bytes(b"new synthetic clip")
    out = tmp_path / "bundle.zip"
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("previous.mp3", b"retained paid work")

    build_zip_bundle_to_path(
        audio_files=[("clip.mp3", clip)],
        manifest_entries=[],
        output_path=out,
    )

    with zipfile.ZipFile(out) as archive:
        assert archive.namelist() == ["clip.mp3"]
        assert archive.read("clip.mp3") == b"new synthetic clip"
    assert {path.name for path in tmp_path.iterdir()} == {"bundle.zip", "clip.mp3"}
