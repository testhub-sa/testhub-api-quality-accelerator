#!/usr/bin/env bash
#
# demo.sh — one-command, offline, deterministic pilot demo for TestHub Studio.
#
# What it does, in order:
#   1. Ensures Node deps are installed (npm ci if node_modules is missing).
#   2. Runs the deterministic framework suite (132 tests, self-mocking, offline).
#   3. Ensures a Python venv exists under frontend/ with flask + openpyxl.
#   4. Generates all 6 body formats via frontend/gen_driver.py (the Studio engine).
#   5. Runs the 5 generated HTTP suites against the bundled mock (MOCK=1).
#      (MFT is an integration format needing a real transfer target — excluded.)
#   6. Prints a clean summary and removes the generated studio* artifacts so the
#      repo stays clean.
#
# Idempotent and safe to re-run. No network access and no real secrets required.
#
# Usage:  bash scripts/demo.sh

set -euo pipefail

# --- locate repo root (this script lives in <root>/scripts) -------------------
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VENV="$ROOT/frontend/.venv"
VENV_PY="$VENV/bin/python"
LOG_DIR="$(mktemp -d)"
FRAMEWORK_LOG="$LOG_DIR/framework.log"
STUDIO_LOG="$LOG_DIR/studio.log"

# --- pretty section headers ---------------------------------------------------
section() { printf '\n\033[1;36m========================================\n%s\n========================================\033[0m\n' "$1"; }
info()    { printf '  \033[0;90m%s\033[0m\n' "$1"; }

# --- remove all generated studio* assets (repo root paths gen_driver writes) --
cleanup_studio() {
  find src/requestPayload src/tests -maxdepth 1 -name 'studio*' -exec rm -rf {} + 2>/dev/null || true
  find test-data/excel -maxdepth 1 \( -name 'studio*.xlsx' -o -name '~$studio*.xlsx' \) -delete 2>/dev/null || true
  find test-data/json  -maxdepth 1 -name 'studio*' -exec rm -rf {} + 2>/dev/null || true
}

# Always leave the repo clean, even if something fails midway.
trap 'cleanup_studio; rm -rf "$LOG_DIR"' EXIT

# Parse "N passed" out of a Playwright log tail.
passed_count() { grep -oE '[0-9]+ passed' "$1" | tail -1 || true; }

# =============================================================================
section "1/5  Node dependencies"
if [ ! -d node_modules ]; then
  info "node_modules missing — running npm ci"
  npm ci
else
  info "node_modules present — skipping npm ci"
fi

# =============================================================================
section "2/5  Deterministic framework suite (offline, self-mocking)"
# Start from a clean slate so any leftover studio* assets can't inflate the count.
cleanup_studio
info "running: npx cross-env ENVIRONMENT=dev playwright test"
npx cross-env ENVIRONMENT=dev playwright test 2>&1 | tee "$FRAMEWORK_LOG"
FRAMEWORK_RESULT="$(passed_count "$FRAMEWORK_LOG")"

# =============================================================================
section "3/5  Python venv (flask + openpyxl)"
if [ ! -x "$VENV_PY" ]; then
  info "creating venv at frontend/.venv"
  python3 -m venv "$VENV"
fi
if ! "$VENV_PY" -c 'import flask, openpyxl' 2>/dev/null; then
  info "installing flask + openpyxl"
  "$VENV_PY" -m pip install --quiet --upgrade pip
  "$VENV_PY" -m pip install --quiet flask openpyxl
else
  info "flask + openpyxl already installed"
fi

# =============================================================================
section "4/5  Generate all 6 formats via the Studio engine"
info "running: frontend/.venv/bin/python gen_driver.py"
( cd "$ROOT/frontend" && "$VENV_PY" gen_driver.py )

# =============================================================================
section "5/5  Run the 5 generated HTTP suites against the mock (MOCK=1)"
info "running: MOCK=1 npx cross-env ENVIRONMENT=dev playwright test src/tests/studio{Json,Xml,Form,Urlenc,BinaryGen}"
MOCK=1 npx cross-env ENVIRONMENT=dev playwright test \
  src/tests/studioJson \
  src/tests/studioXml \
  src/tests/studioForm \
  src/tests/studioUrlenc \
  src/tests/studioBinaryGen 2>&1 | tee "$STUDIO_LOG"
STUDIO_RESULT="$(passed_count "$STUDIO_LOG")"

# =============================================================================
section "DEMO SUMMARY"
printf '  Framework suite (offline) : \033[1;32m%s\033[0m\n' "${FRAMEWORK_RESULT:-see log}"
printf '  Generated HTTP suites     : \033[1;32m%s\033[0m  (json, xml, form, urlencoded, binary; MOCK=1)\n' "${STUDIO_RESULT:-see log}"
printf '  Generated + verified      : all 6 formats (MFT generated; run live as integration)\n'
printf '  Generated artifacts       : cleaned up — repo is left pristine\n'
printf '\n  \033[1;32mDEMO OK\033[0m — deterministic, offline, repeatable.\n\n'
