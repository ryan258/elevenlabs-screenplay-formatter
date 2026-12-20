#!/bin/bash
# Double-click launcher. Installs dev tools (adds import-linter), then checks the module walls.
# Changes: updates uv.lock and the project's .venv. Does not change source code.
cd "$(dirname "$0")/.." || exit 1
OUT="walls-report.txt"
{
  echo "== check walls $(date) =="
  uv sync --extra dev --inexact
  echo
  uv run lint-imports
  echo "lint-imports exit: $?"
} > "$OUT" 2>&1
cat "$OUT"
echo
echo "Report: elevenlabs-screenplay-formatter/$OUT"
echo "You can close this window."
