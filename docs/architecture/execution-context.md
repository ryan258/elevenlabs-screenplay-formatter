# Execution Context & Error Handling (Pragmatic Paranoia)

## Principle: Every external call will fail. Every input is hostile. Partial success is the norm.

## Error Taxonomy

### Layer 1: lib/ Errors (Business Logic)
- `NonRetryableError(RuntimeError)` — ElevenLabs client/auth failures (HTTP 400, 401, 403) translated from `elevenlabs_transport.RequestError`. Stop immediately.
- `RequestError(RuntimeError)` (from `elevenlabs_transport`) — transient or unhandled provider/network failures with machine-readable `.status`.
- `GenerationCancelled(RuntimeError)` — cooperative stop raised between chunks when cancellation is requested.
- `GenerationError(RuntimeError)` — TTS failure mid-batch. Carries `.completed` (partial results), `.failed_index`, `.failed_character`.
- Validation functions return `List[str]` — never raise.

### Layer 2: apps/ Errors (HTTP)
- `HTTPException(400)` — malformed input, parse failure, validation errors
- `JSONResponse(429)` — rate limit exceeded (checked before any generation)
- `HTTPException(404)` — job not found, session not found
- `HTTPException(500)` — unhandled; should never occur if contracts are honored

## Retry Strategy (lib/elevenlabs/client.py + elevenlabs_transport)
- **Max retries**: 2 (total attempts = 3) for `generate_audio()`
- **Retryable**: HTTP 408, 429, 500, 502, 503, 504, and transient network/timeout errors (`URLError`, `TimeoutError`, `OSError`) — decided by status code inside `elevenlabs_transport.request_bytes`
- **Non-retryable**: Other HTTP statuses fail immediately; HTTP 400, 401, 403 are translated to `NonRetryableError` in `ElevenLabsClient.generate_audio()`
- **Backoff**: Exponential backoff (`min(backoff_cap, 2 ** attempt)`, default cap 5s) implemented in `elevenlabs_transport`
- **Rule**: Never retry generation-level errors or automatically replay interrupted jobs after a restart. Only retry individual transient HTTP calls within an active request.

## Partial Failure Handling (Critical Pattern)
```
generate_all_audio_iter() yields N chunks:
  - Chunk 1: OK -> yield GeneratedAudio (written to UPLOAD_DIR/jobs/<job_id>/audio/)
  - Chunk 2: OK -> yield GeneratedAudio (written to UPLOAD_DIR/jobs/<job_id>/audio/)
  - Chunk 3: FAIL -> raise GenerationError(completed=[chunk1, chunk2], failed_index=2)
```
- **Callers MUST handle partial results.** Already-generated clips are paid provider output and are retained on disk on failure, cancellation, or restart.
- Job runner retains generated audio clips, persists the terminal status (`error` or `cancelled`) to `job-state.json`, and exposes retained clip links on the Generation page.
- Export packaging (`build_zip_bundle_to_path`) publishes atomically via temp file + `fsync` + `os.replace`, preserving any existing `bundle.zip` on failure.
- Sync endpoint (`/api/generate.zip`) aborts entirely on failure (no partial ZIP).

## Input Validation Order (Defense in Depth)
1. **Size gate**: `len(script_text) <= MAX_SCRIPT_CHARS` (routes)
2. **Pydantic validation**: Schema shape and types (FastAPI auto)
3. **Parse validation**: `parse_script()` returns diagnostics, not exceptions
4. **Character validation**: `validate_character_configs()` returns error list
5. **Filename sanitization**: `safe_basename()` strips traversal before any disk write
6. **Rate limiting**: `generation_limiter.check_limit(ip)` before generation

## Path Traversal Defense
- `safe_basename(value, default)` — null byte check FIRST, then strip `/`, `\`, reject `.`, `..`
- `sanitize_filename(value)` — HTTP Content-Disposition safety
- **Rule**: Every user-supplied string that touches a filesystem path or HTTP header MUST pass through these.

## Thread Safety Protocol
- `JobStore`: All access through `_lock: threading.Lock()`
- `Job._events`: All access through `_event_cond: threading.Condition()`
- `_RateLimiter`: All access through `_lock: threading.Lock()`
- **Rule**: Never hold two locks simultaneously. Never call `lib/` functions while holding a lock.

## Job State Machine
```
queued -> running -> complete
                  -> error (retained clips preserved)
                  -> cancelling -> cancelled (retained clips preserved)
(on restart) queued | running | cancelling | complete-without-bundle | legacy -> interrupted
```
- Transitions to terminal states (`complete`, `error`, `cancelled`, `interrupted`) are one-way. No automatic restarts or provider retries at job level.
- Each state change persists an atomic progress receipt (`job-state.json`, schema v1) containing only safe metadata (never API keys, script text, or SSE payloads).
- Corrupt or unreadable receipts are logged and left untouched without hiding other recovered jobs.
- SSE (`/api/jobs/{job_id}/events`) treats `complete`, `error`, `cancelled`, and `interrupted` as terminal, emitting `snapshot` + `done` and closing.
- `/exports` gates download links on `export_ready`; unavailable exports guide users back to Generation to inspect status and recover retained clips.
- Retention cleanup (`cleanup_old_jobs`) is explicit; creating a new job does not automatically delete older jobs or paid audio clips.

## Config Validation (Startup Paranoia)
- `ELEVENLABS_BASE_URL` is REQUIRED — no hardcoded fallback
- `FLASK_SECRET_KEY` must be 32+ chars (bypassed only when value is literal `"dev"`)
- `ELEVENLABS_API_KEY` is REQUIRED — empty string fails fast
- Missing env vars raise `ValueError` at startup, not at first request

## Disk Space Check
- `lib/utils.check_disk_space(path, min_bytes)` — called before large writes
- Returns bool. Caller decides to abort or warn.

## Execution Flow: What to Trust
- **Trust**: Frozen dataclasses from `lib/models.py` (immutable by construction)
- **Trust**: `AppConfig` after startup (frozen, validated)
- **Distrust**: All `request.form` / `request.json` data (validate first)
- **Distrust**: ElevenLabs API responses (check status codes, handle timeouts)
- **Distrust**: File paths from users (sanitize before use)
- **Distrust**: Job existence and export availability (always handle `None` from `job_store.get()` and verify `export_ready` before linking exports)
