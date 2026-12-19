# ElevenLabs Screenplay Formatter

A Python modular monolith that converts screenplay dialogue into AI-generated audio files using the ElevenLabs text-to-speech API.

## Python Migration (v1.0 in progress)

This repo is actively migrating to a Python modular monolith:

- UI: Flask + Jinja2 + HTMX
- API/jobs: FastAPI
- Core logic: `lib/` (portable, typed)

See [ROADMAP.md](ROADMAP.md), [MIGRATION_ROADMAP.md](MIGRATION_ROADMAP.md), and `docs/architecture/` for architecture and planning details.

## Current Status (Python)

- Flask UI wizard works end-to-end: paste script → parse → assign voices (auto-fill + browse voices) → start/stop async generation → live progress via SSE → timeline playback → exports.
- FastAPI API + jobs are implemented (`/api/parse`, `/api/projects/validate`, `/api/generate`, `/api/jobs/*`, `/api/exports/*`).
- Exports page gates download links on actual bundle availability, guiding back to Generation when an export is unavailable so saved clips can be recovered.
- Export ZIP bundles (`build_zip_bundle_to_path`) are written atomically via temp file + `fsync` + `os.replace`, preserving any prior bundle on failure.
- Core library exists in `lib/` (parser, ElevenLabs client adapter, generation, ZIP/manifest) with pytest coverage.

## Shared ElevenLabs Transport

HTTP requests, transient retries, and voice discovery come from
[`elevenlabs-transport`](../components/elevenlabs_transport/README.md), owned by
`components/elevenlabs_transport`. Keep that sibling checkout available for
`uv sync`; the local editable source is pinned in this project's lockfile.
For an independent installation, install a wheel of the shared package with this
application. The package has not been published to a registry.

This application continues to own its UI, creative workflow, request payloads,
audio formats, output files, and job behavior. Verification uses fake provider
responses and does not generate paid audio.

## Local Restart and Audio Recovery

Jobs save an atomic progress receipt (`job-state.json`, schema v1) in their existing job folder (`uploads/jobs/<job_id>/`). After a process restart:

- Running, queued, or cancelling jobs reopen as **interrupted**; no provider request is automatically repeated.
- Completed jobs with intact `bundle.zip` exports remain available for download.
- Legacy jobs without receipts are labelled **interrupted** (uncertain) rather than silently marked complete.
- Reopen **Generation** to see retained clip links under *Recover saved audio clips*.
- Cancellation and generation failure preserve already-generated clips.
- Creating a new job does not automatically delete old jobs; deliberate retention cleanup (`cleanup_old_jobs`) remains a separate operation.
- Corrupt receipts are left untouched and logged without blocking recovery of other jobs.

This preserves paid work; it does not promise automatic partial-generation resumption or exactly-once provider billing.

## Prerequisites

### Required

- **Python** (3.9 or higher)
- **ElevenLabs API Key** - [Get your key here](https://elevenlabs.io/)

## Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/ryan258/elevenlabs-screenplay-formatter.git
   cd elevenlabs-screenplay-formatter
   ```

2. **Install Python dependencies**

   Using `uv` (recommended — requires the sibling `../components/elevenlabs_transport` checkout):

   ```bash
   uv sync
   ```

   Or with a manual venv (install a wheel or editable path for `elevenlabs-transport` first if not using `uv`):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python3 -m pip install -U pip
   python3 -m pip install -e ../components/elevenlabs_transport
   python3 -m pip install -e ".[dev]"
   ```

3. **Configure environment variables**

   ```bash
   cp .env.example .env
   ```

   Set `ELEVENLABS_API_KEY`. Keep `.env` local (it is gitignored).

## Quick Start

### Run the combined app (FastAPI mounting Flask)

```bash
uv run python -m apps.api
```

Open `http://localhost:8000`.

The Flask UI uses HTMX for progressive enhancement. The template tries `/static/htmx.min.js` first and falls back to `https://unpkg.com/` if it’s not present. If HTMX can’t load, you can still use the app via full page loads (no partial swaps).

If you want hot reload during development:

```bash
UVICORN_RELOAD=1 uv run python -m apps.api
```

### Tests

```bash
PYTHONDONTWRITEBYTECODE=1 uv run pytest -q
```

### Developer Commands

```bash
# Dev server with reload
./scripts/dev.sh

# Lint, format check, type check, tests
./scripts/check.sh
```

Optional pre-commit hooks:

```bash
python3 -m pip install -e ".[dev]"
pre-commit install
```

### Python CLI (replacement in progress)

```bash
python3 -m py_cli --script path/to/screenplay.txt --config path/to/elevenlabs_project.json
```

## API Endpoints (FastAPI)

- `POST /api/parse`
- `POST /api/projects/validate`
- `POST /api/generate.zip` (sync ZIP)
- `POST /api/generate` (async job)
- `GET /api/jobs/{job_id}`
- `GET /api/jobs/{job_id}/events` (SSE; supports `Last-Event-ID`)
- `GET /api/jobs/{job_id}/audio/{filename}` (per-line clips)
- `GET /api/exports/{job_id}.zip`
- `GET /api/exports/{job_id}.json` (manifest)
- `GET /api/exports/{job_id}.csv` (manifest)
- `GET /api/exports/{job_id}.srt` (subtitles)
- `GET /api/exports/{job_id}.vtt` (subtitles)
- `GET /api/exports/{job_id}.rpp` (Reaper project)

## Project Structure (Python)

```
elevenlabs-screenplay-formatter/
├── apps/
│   ├── api/                  # FastAPI app (JSON + jobs + SSE); mounts Flask
│   └── web/                  # Flask UI (Jinja2 templates + HTMX)
├── lib/                      # reusable core (typed; no web/framework imports)
├── py_cli/                   # Python CLI (replacement in progress)
├── tests/                    # pytest
├── pyproject.toml
└── README.md
```

## Environment Variables

Use `.env` in the repo root (copy from `.env.example`):

```bash
ELEVENLABS_API_KEY=...
ELEVENLABS_BASE_URL=https://api.elevenlabs.io
ELEVENLABS_TIMEOUT_S=30
FLASK_SECRET_KEY=dev
UPLOAD_DIR=uploads
```

Never commit `.env` (gitignored). If a key is ever exposed in logs/chat/screenshots, rotate it immediately in ElevenLabs.

## Screenplay Formats

The parser supports:

- Standard “Characters:” list + dialogue blocks
- Fountain-style scripts (no character list required)

See `EXAMPLE_SCREENPLAY.md` and `EXAMPLE_FOUNTAIN.md`.

## Troubleshooting

### `ModuleNotFoundError: No module named 'uvicorn'` (or `fastapi`)

If you are using `uv` (recommended):

```bash
uv sync
```

Then run the app or tests with `uv run ...`, because `/usr/bin/python3` will not see packages installed in the project `.venv`.

If you want to install into your currently active interpreter instead:

```bash
python3 -m pip install -e ".[dev]"
```

### `Missing ELEVENLABS_API_KEY`

Set `ELEVENLABS_API_KEY` in `.env` (copy from `.env.example`).

## Tech Stack

### Current (Python)

- Flask + Jinja2 + HTMX (UI, Candlelight theme)
- FastAPI + Uvicorn (API + jobs + SSE)
- `elevenlabs-transport` (shared stdlib `urllib` HTTP transport + voice discovery)
- pytest + ruff + mypy (tooling)

## License

MIT License - Feel free to use this project for personal or commercial purposes.
