# Vendored copy

This folder is a copy of `elevenlabs_transport` from the private
`ryan258/components` repository, commit `ae689b0` (package last changed in
`bccb481`, 2026-10-04). It is bundled so a fresh clone of this repo installs
without that repository.

`components` stays the owner. To update this copy:

1. Change the package in `components/elevenlabs_transport` and run its tests there.
2. Copy `pyproject.toml`, `README.md`, `docs/` and `src/` over this folder.
3. Update the commit above, then run `uv lock` and `./scripts/check.sh` here.

Do not edit the code here directly, or the two copies drift apart.
