# Feature: Shared code out of apps/api

## Goal
Make `apps/web` stop importing `apps/api` by moving their shared code to a neutral home, then lock that with an import wall.

## Who uses it, when
Ryan or an agent, when changing either adapter without breaking the other.

## Constraints
- `lib/` stays free of pydantic, fastapi, flask, uvicorn and `apps` (tech-stack.md, existing walls).
- Move code as-is. No behavior, limit, or lock changes. `MAX_SCRIPT_CHARS` / `MAX_DIALOGUE_CHUNKS` keep their values.
- No re-export shims at the old paths. Update every importer instead.
- `apps/api/main.py` mounting the Flask app is the composition root: the one allowed api -> web import.

## Requirements
- `limits.py`, `AppConfig` + `load_config_from_env`, and `jobs.py` (`JobStore`, `Job`) move into `lib/`. They already use only stdlib + `lib`.
- `schemas.py` (pydantic) and `character_configs.py` move to a new `apps/shared/`, so pydantic stays in adapters.
- Every importer is updated: about 25 sites in apps/, tests/, docs/architecture/*.md, ARCHITECTURE.md.
- New import-linter contract: `apps.api` and `apps.web` independent, ignoring only `apps.api.main -> apps.web.app`.

## Acceptance Criteria (EARS style)
- WHEN `uv run lint-imports` runs, the system SHALL report 4 contracts kept, 0 broken.
- WHEN `uv run bash scripts/check.sh` runs, it SHALL exit 0 with all 57 tests passing.
- IF any file imports `apps.api.{jobs,config,limits,schemas,character_configs}`, THEN the check SHALL fail (old paths are gone).
- WHEN the server starts with `./scripts/dev.sh`, the web page and `/api` parse route SHALL respond as before.
- WHEN a job folder from before the move exists in `UPLOAD_DIR/jobs/`, `JobStore` SHALL reload it as before.

## Out of Scope
- Splitting `routes.py` (1,300 lines) or `jobs.py` (600 lines).
- Changing JobStore's threading, receipts, or storage format.
- Any new feature, endpoint, or dependency.

## Finish line
v1 = every acceptance criterion above passes. No date.
