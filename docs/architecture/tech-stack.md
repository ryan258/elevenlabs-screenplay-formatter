# Tech Stack & Hard Constraints

## Runtime
- **Python**: 3.9+ (mypy strict target)
- **Server**: Single-process uvicorn on port 8000
- **OS**: Bare metal Darwin/Linux. No containers.

## Frameworks & Core Dependencies (pinned in pyproject.toml)
- `elevenlabs-transport==0.1.0` — stdlib-only shared ElevenLabs HTTP transport & voice discovery (bundled copy at `vendor/elevenlabs_transport` via `[tool.uv.sources]`; owned by `components/elevenlabs_transport`)
- `fastapi>=0.110` — ASGI app, serves `/api/*` JSON routes
- `flask>=3.0` — WSGI app, mounted under FastAPI via `WSGIMiddleware`, serves `/` HTML routes
- `jinja2>=3.1` — Template engine (Flask-bound)
- `pydantic>=2.6` — Request/response validation (FastAPI-bound only)
- `uvicorn>=0.27` — ASGI server, single worker
- `python-multipart>=0.0.9` — Form data parsing

## Dev Tooling
- `ruff>=0.6`, `mypy>=1.8` (strict), `pytest>=7.0`, `pre-commit>=3.7`

## Forbidden Technologies
- **NO** npm, node_modules, webpack, or any JS build toolchain
- **NO** Docker, docker-compose, Kubernetes
- **NO** Redis, Celery, or external task queues
- **NO** React, Vue, Svelte, or any JS framework
- **NO** SQLAlchemy, Postgres, or any database engine
- **NO** python-dotenv (custom .env loader in `lib/config.py`)
- **NO** requests, httpx, aiohttp (uses stdlib `urllib` through shared `elevenlabs_transport`, adapted by `lib/elevenlabs/client.py`)

## Hard Limits
- `MAX_SCRIPT_CHARS = 2_000_000` (2MB input ceiling)
- `MAX_DIALOGUE_CHUNKS = 5_000` (parser output ceiling)
- `_RateLimiter`: 5 requests / 60s per IP (process-local, not distributed)
- `ElevenLabsClient.max_retries = 2`
- `Job._events`: `deque(maxlen=2000)` — event log cap per job
- `JobStore.cleanup_old_jobs(max_age_s=86400)`: explicit retention cleanup (not auto-triggered on job creation)

## External Dependencies
- **ElevenLabs API**: `ELEVENLABS_BASE_URL` (required, no hardcoded endpoint)
- **Shared transport package**: bundled at `vendor/elevenlabs_transport`, so `uv sync` needs no sibling checkout. Update it from `components` per `vendor/elevenlabs_transport/VENDORED.md`.
- **Disk**: `UPLOAD_DIR` (default `uploads/`), storing `web_sessions/` and `jobs/<job_id>/` (audio clips, atomic `job-state.json` receipts, and exports)
- **Env vars**: `ELEVENLABS_API_KEY`, `FLASK_SECRET_KEY` (32+ chars, "dev" bypasses)

## Single-Process Assumption
- Live SSE coordination and rate limiting (`JobStore` in-memory index, `RateLimiter`) are process-local
- Job receipts (`job-state.json`), generated audio clips, and completed exports survive local restarts for recovery without automatic provider retries
- Multi-worker deployments break rate limiting and live SSE tracking — do not scale horizontally without rearchitecting state
