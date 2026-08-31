#!/usr/bin/env bash
#
# stress-test.sh — hammer the framework, the Studio generator, and the mocks.
#
# Phases:
#   1. Determinism      — run the committed suite N times; every run must be
#                         132/132 (catches any flakiness / port races).
#   2. Generator fuzz   — stress_gen.py: variable field counts, unicode keys,
#                         edge values, every format, regen idempotency.
#   3. Strict generated — regenerate all formats, run generated HTTP suites 3x
#                         under MOCK=1; must be stable & green each time.
#   4. Concurrency      — run the whole suite at high parallelism to stress the
#                         per-suite dynamic-port mock isolation.
#
# No network, no secrets. Leaves the repo pristine. Non-zero exit on any failure.
#
# Usage:  bash scripts/stress-test.sh [DETERMINISM_RUNS]   (default 15)

set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

RUNS="${1:-15}"
VENV="$ROOT/frontend/.venv"
PY="$VENV/bin/python"
GREEN=$'\033[32m'; RED=$'\033[31m'; BOLD=$'\033[1m'; DIM=$'\033[2m'; NC=$'\033[0m'
TMP="$(mktemp -d)"
fail=0

hdr(){ printf '\n%s%s== %s ==%s\n' "$BOLD" "$GREEN" "$1" "$NC"; }
note(){ printf '%s%s%s\n' "$DIM" "$1" "$NC"; }

cleanup(){
  find src/tests src/requestPayload -maxdepth 1 -name 'studio*' -exec rm -rf {} + 2>/dev/null || true
  find src/tests src/requestPayload -maxdepth 1 -name 'stress*' -exec rm -rf {} + 2>/dev/null || true
  find test-data -name 'studio*' -exec rm -rf {} + 2>/dev/null || true
  find test-data -name 'stress*' -exec rm -rf {} + 2>/dev/null || true
}
trap cleanup EXIT
cleanup

# set-e/pipefail-safe: a log with no "failed" (all green) must not abort the script.
pass_count(){ { grep -oE '[0-9]+ passed' "$1" || true; } | grep -oE '[0-9]+' | head -1 || true; }
fail_count(){ { grep -oE '[0-9]+ failed' "$1" || true; } | grep -oE '[0-9]+' | head -1 || true; }
time_of(){ { grep -oE '\([0-9.]+s\)' "$1" || true; } | tail -1 | tr -d '()s' || true; }

# ---------------------------------------------------------------- phase 1
hdr "Phase 1 · Determinism ($RUNS runs of the committed suite)"
declare -a times
for i in $(seq 1 "$RUNS"); do
  log="$TMP/det_$i.log"
  npx cross-env ENVIRONMENT=dev playwright test --reporter=line >"$log" 2>&1 || true
  p="$(pass_count "$log")"; f="$(fail_count "$log")"; f="${f:-0}"
  t="$(time_of "$log")"
  if [[ "$p" == "132" && "$f" == "0" ]]; then
    printf '  run %2d/%d  %s132 passed%s  %ss\n' "$i" "$RUNS" "$GREEN" "$NC" "${t:-?}"
    times+=("${t:-0}")
  else
    printf '  run %2d/%d  %sFAIL — %s passed / %s failed%s\n' "$i" "$RUNS" "$RED" "${p:-0}" "$f" "$NC"
    fail=1
  fi
done

# ---------------------------------------------------------------- phase 2
hdr "Phase 2 · Generator fuzz (variable inputs, unicode, edge values)"
if [[ -x "$PY" ]]; then
  ( cd frontend && "$PY" stress_gen.py ) || fail=1
else
  note "  (skipped — frontend/.venv missing; run scripts/demo.sh once first)"
fi

# ---------------------------------------------------------------- phase 3
hdr "Phase 3 · Strict generated suites (3x under MOCK=1)"
if [[ -x "$PY" ]]; then
  ( cd frontend && "$PY" gen_driver.py ) >"$TMP/gen.log" 2>&1 || { cat "$TMP/gen.log"; fail=1; }
  for i in 1 2 3; do
    log="$TMP/strict_$i.log"
    MOCK=1 npx cross-env ENVIRONMENT=dev playwright test \
      src/tests/studioJson src/tests/studioXml src/tests/studioForm \
      src/tests/studioUrlenc src/tests/studioBinaryGen --reporter=line >"$log" 2>&1 || true
    p="$(pass_count "$log")"; f="$(fail_count "$log")"; f="${f:-0}"
    if [[ "$f" == "0" && -n "$p" ]]; then
      printf '  run %d/3  %s%s passed%s (generated, strict)\n' "$i" "$GREEN" "$p" "$NC"
    else
      printf '  run %d/3  %sFAIL — %s passed / %s failed%s\n' "$i" "$RED" "${p:-0}" "$f" "$NC"; fail=1
    fi
  done
  cleanup
else
  note "  (skipped — venv missing)"
fi

# ---------------------------------------------------------------- phase 4
hdr "Phase 4 · Concurrency (high parallelism — mock port isolation)"
log="$TMP/conc.log"
npx cross-env ENVIRONMENT=dev playwright test --workers=8 --reporter=line >"$log" 2>&1 || true
p="$(pass_count "$log")"; f="$(fail_count "$log")"; f="${f:-0}"
if [[ "$p" == "132" && "$f" == "0" ]]; then
  printf '  %s132 passed at 8 workers%s — no port races\n' "$GREEN" "$NC"
else
  printf '  %sFAIL — %s passed / %s failed at high parallelism%s\n' "$RED" "${p:-0}" "$f" "$NC"; fail=1
fi

# ---------------------------------------------------------------- verdict
hdr "Verdict"
if [[ "$fail" == "0" ]]; then
  printf '  %s%sSTRESS TEST PASSED%s — deterministic, robust, concurrent, strict.\n' "$BOLD" "$GREEN" "$NC"
else
  printf '  %s%sSTRESS TEST FAILED%s — see phases above.\n' "$BOLD" "$RED" "$NC"
fi
exit "$fail"
