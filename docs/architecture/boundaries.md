# Boundaries (Design by Contract)

## Dependency Direction Law
```
lib/ (pure)  <--  apps/shared/ (pydantic request schemas)
             <--  apps/api/ (FastAPI)  -->  apps/shared/
             <--  apps/web/ (Flask)    -->  apps/shared/
```
- `lib/elevenlabs/` may import the framework-free `elevenlabs_transport` package. It owns HTTP execution only; application policy stays in `lib/`.
- `lib/` NEVER imports from `apps/`. Violation = architectural breach.
- `apps/api/` and `apps/web/` NEVER import from each other. Code both need lives in `lib/` (pure) or `apps/shared/` (pydantic). The one exception is `apps/api/main.py`, which mounts the Flask app (`apps.web.app`).
- `uv run lint-imports` enforces these rules (contracts in `pyproject.toml`).
- All cross-layer communication flows through frozen dataclasses defined in `lib/models.py`.

## Seam 1: Script Parsing
- **Contract**: `lib/parser.parse_script(script_text: str, preserve_stage_directions: bool) -> ParsedScript`
- **Precondition**: `script_text` is a non-empty string, <= `MAX_SCRIPT_CHARS`
- **Postcondition**: Returns `ParsedScript` with `.characters`, `.dialogue_chunks`, `.diagnostics`
- **Invariant**: Pure function. No side effects. No I/O. Thread-safe.

## Seam 2: Audio Generation
- **Contract**: `lib/generation.generate_all_audio_iter(client, dialogue_chunks, character_configs, ...) -> Iterator[GeneratedAudio]`
- **Precondition**: `client` is a configured `ElevenLabsClient`; every character in chunks has a matching config
- **Postcondition**: Yields `GeneratedAudio(filename, audio_bytes, timing)` per chunk
- **Failure**: Raises `GenerationError` with `.completed` (partial results) and `.failed_index`

## Seam 3: ZIP Export
- **In-memory contract**: `lib/exports/zip_bundle.build_zip_bundle(audio_files, manifest_entries, extra_files) -> bytes`
  - **Precondition**: `audio_files` is list of `(filename, bytes)` tuples
  - **Postcondition**: Returns valid ZIP archive as `bytes`. No disk I/O.
- **Disk contract**: `lib/exports/zip_bundle.build_zip_bundle_to_path(audio_files, manifest_entries, output_path, extra_files) -> None`
  - **Precondition**: `audio_files` is iterable of `(filename, Path)` tuples
  - **Postcondition**: Writes to a sibling temporary file, flushes and `fsync`s, then atomically replaces `output_path` via `os.replace()`. On failure, cleans up the temporary file and leaves any previously retained bundle untouched.

## Seam 4: Config Injection
- **FastAPI**: `apps/api/deps.get_config(request) -> AppConfig` via `Depends()`
- **Flask**: `apps/web/routes._get_cfg() -> current_app.config["APP_CONFIG"]`
- **Invariant**: `AppConfig` is frozen. Never mutated after startup.

## Seam 5: Job Lifecycle
- **Create**: `job_store.create() -> Job` — allocates UUID work dir and atomically persists initial `job-state.json` (never triggers automatic cleanup of older jobs)
- **Recover**: `JobStore.__init__()` — scans `UPLOAD_DIR/jobs/<32-hex-id>/` on startup; preserves completed exports, reopens in-progress/legacy jobs as `interrupted` without retrying provider requests, and leaves corrupt receipts untouched
- **Mutate**: `job.update_state(...)` (persists atomic `job-state.json` receipt), `job_store.cancel(job_id)`, and `job.add_event(type, data)` — thread-safe via `threading.Condition`
- **Read**: `job.snapshot() -> JobSnapshot` — point-in-time copy including `export_ready` and symlink-safe `retained_audio_files`
- **Wait**: `job.wait_for_events(last_event_id, timeout_s)` — blocking SSE-style poll
- **Cleanup**: `job_store.cleanup_old_jobs(max_age_s=86400)` — explicit, lock-protected retention cleanup (never run automatically during `create()`)

## Seam 6: Session Persistence (Flask only)
- **Contract**: `WebSessionStore.create(payload) -> SessionData`
- **Storage**: Disk-backed JSON in `UPLOAD_DIR/web_sessions/`
- **Invariant**: Session IDs are UUIDs. Payloads are serialized dicts.

## Seam 7: Validation
- **Contract**: `lib/validation.validate_character_configs(chunks, configs) -> List[str]`
- **Returns error strings, not exceptions.** Caller decides severity.

## Seam 8: Security Boundaries
- `lib/filenames.safe_basename(value, default)` — strips path traversal, null bytes
- `apps/api/http_safety.sanitize_filename()` / `sanitize_fieldname()` — HTTP header safety
- All user-supplied filenames MUST pass through these before touching disk or headers
