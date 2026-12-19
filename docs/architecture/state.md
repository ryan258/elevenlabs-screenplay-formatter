# State Management (Orthogonality)

## Principle: Every stateful component is isolated. Changing one MUST NOT cascade to others.

## Stateful Components (exhaustive list)

### 1. AppConfig (`apps/api/config.py`)
- **Scope**: Process-global singleton
- **Mutability**: FROZEN. Created once at startup via `load_config_from_env()`.
- **Location**: `app.state.config` (FastAPI) / `current_app.config["APP_CONFIG"]` (Flask)
- **Rule**: Never reassign. Never monkey-patch. Never read env vars after startup.

### 2. JobStore (`apps/api/jobs.py`)
- **Scope**: Process-global singleton, initialized from existing job directories on disk
- **Mutability**: Thread-safe mutable (protected by `threading.Lock`)
- **Contains**: `_jobs: Dict[str, Job]`, backed by atomic per-job receipts (`UPLOAD_DIR/jobs/<job_id>/job-state.json`, schema v1)
- **Mutation rules**:
  - `create()` — allocates a new job directory, persists initial `job-state.json`, and registers the job (does NOT auto-delete old jobs)
  - `get()` — read-only lookup
  - `cancel()` — requests cooperative cancellation, persists state, and emits a status event
  - `start_generation()` — spawns background worker thread
  - `cleanup_old_jobs()` — explicit retention pruning (never invoked automatically during `create()`)
- **Recovery**: On startup (`_recover_jobs()`), scans `UPLOAD_DIR/jobs/<32-hex-id>/`; completed jobs with intact `bundle.zip` remain exportable, in-progress or receiptless legacy jobs reopen as `interrupted` without retrying provider calls, and corrupt receipts are logged and left untouched.
- **Rule**: Never access `_jobs` directly. Always go through public API.
- **Orthogonality**: JobStore knows nothing about HTTP, Flask, or templates.

### 3. Job (`apps/api/jobs.py`)
- **Scope**: Per-job instance
- **Mutability**: Thread-safe mutable (protected by `threading.Condition`)
- **Contains**: `_events: Deque`, `status`, `current`, `total`, `message`, `error`, `export_path`, `work_dir`, `cancel_requested`, `_on_update` persistence callback
- **Mutation rules**:
  - `update_state(**kwargs)` — thread-safe field updates + atomic receipt write via `_on_update`
  - `request_cancel()` — transitions active jobs to `cancelling`; no-op for terminal states
  - `add_event()` — append-only in-memory event log (capped at 2000; not written to `job-state.json`)
  - `snapshot()` — returns `JobSnapshot` including `export_ready` and symlink-safe `retained_audio_files`
- **Rule**: States follow `queued -> running -> (cancelling -> cancelled) | complete | error`, plus `interrupted` on restart recovery. Terminal states (`complete`, `error`, `cancelled`, `interrupted`) are one-way.
- **Orthogonality**: Job knows nothing about which route created it.

### 4. WebSessionStore (`apps/web/session_store.py`)
- **Scope**: Flask-only
- **Mutability**: Mutable (disk-backed JSON in `UPLOAD_DIR/web_sessions/`, written atomically via temp file)
- **Contains**: Session payloads keyed by UUID
- **Mutation rules**:
  - `create()` — writes new session file
  - `patch()` — merge-updates existing session
  - `delete()` — removes session file
- **Rule**: Never share between FastAPI and Flask routes.
- **Orthogonality**: Completely independent from JobStore. They serve different lifecycles.

### 5. RateLimiter (`lib/utils_web.py`)
- **Scope**: Process-global singleton (`generation_limiter`)
- **Mutability**: Thread-safe mutable (protected by `threading.Lock`)
- **Contains**: `_requests: Dict[str, List[float]]` — IP -> timestamp list
- **Rule**: Process-local only. Does NOT survive restarts. Does NOT distribute.

## State Isolation Rules

- **UI state** (session, form data) is in `WebSessionStore` — Flask only
- **Job state** (progress, events) is in `JobStore` — shared across FastAPI/Flask via `app.config`
- **Config state** is in `AppConfig` — immutable, injected everywhere
- **API client state** is NONE — `ElevenLabsClient` is stateless (created per-request or per-job)

## Anti-Patterns to Avoid
- Do NOT store state in module-level dicts outside the above components
- Do NOT use Flask `session` for generation state (it's cookie-sized)
- Do NOT cache parsed scripts in memory (parse is fast, cache invalidation is hard)
- Do NOT pass `request` objects into `lib/` functions (breaks orthogonality)
- Do NOT add database/Redis without rearchitecting all 5 state components above
