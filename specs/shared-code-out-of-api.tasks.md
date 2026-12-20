# Tasks: Shared code out of apps/api

Spec: `specs/shared-code-out-of-api.md` (locked 2026-12-20, schema home = `apps/shared/`).
Before task 1, take a save point: `git stash` or a copy, never a commit.
After each task: `uv run bash scripts/check.sh` passes.

- [x] 1. `apps/api/limits.py` -> `lib/limits.py`. Update importers.
- [x] 2. `AppConfig` + `load_config_from_env` -> `lib/config.py` (next to `ElevenLabsConfig`). Delete `apps/api/config.py`. Update importers.
- [x] 3. `apps/api/jobs.py` -> `lib/jobs.py`. Update importers, including tests.
- [x] 4. New `apps/shared/` with `__init__.py`, `schemas.py`, `character_configs.py`. Delete the old files. Update importers.
- [x] 5. Add the 4th import-linter contract (`apps.api` and `apps.web` independent; ignore `apps.api.main -> apps.web.app`). `lint-imports` shows 4 kept.
- [x] 6. Update paths in `docs/architecture/*.md`, `ARCHITECTURE.md`, `MIGRATION_ROADMAP.md`.
- [x] 7. Smoke test: `./scripts/dev.sh`, load the web page, POST to the `/api` parse route, check that an old job folder reloads. Then stop the server.
