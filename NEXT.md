# NEXT

**Finish line:** Ryan or an agent can change either adapter safely · 5 of 5 acceptance criteria pass (v1 reached 2026-12-20) · no date
**Next:** Confirm a fresh clone of the public repo runs `uv sync --locked`. The bundled transport (`vendor/elevenlabs_transport`) is committed in `b6b92ba` and `main` matches `origin/main` (checked 2026-12-20). Parked candidates after that: split `routes.py` or `jobs.py` (spec, Out of Scope).
**Done when:** The bundle is pushed and a fresh clone of the public repo runs `uv sync --locked`.
**Updated:** 2026-12-24 (dead-code pass only: removed two uncalled cleanup methods from `lib/jobs.py` and unused `ConcatenateResponse` from `apps/shared/schemas.py`; Next and Done when unchanged)
**Spec:** `specs/shared-code-out-of-api.md`
