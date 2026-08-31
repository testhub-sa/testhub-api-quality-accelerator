#!/usr/bin/env bash
#
# package-release.sh — produce the client-deployable distribution and zip it.
#
#   framework (TypeScript)  -> scripts/protect-framework.mjs
#   backend   (Python)      -> scripts/build-protected.sh
#   generated assets        -> shipped as readable source, on purpose
#
# The distribution is VERIFIED before it is zipped: the full Playwright suite
# runs against the protected framework, with the runtime sources deleted. A
# package that has not been run is a package nobody has tested.
#
# Nothing here is encrypted. docs/IP-PROTECTION.md has the measurements, and
# READ-ME-FIRST.md is written into the zip so the recipient gets the same
# caveats we do.
#
# Usage:  scripts/package-release.sh [output-dir]
#
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STAMP="$(date +%Y-%m-%d)"
OUT="${1:-$(dirname "$REPO")/testhub-release}"
NAME="testhub-studio-protected-$STAMP"
STAGE="$OUT/$NAME"

rm -rf "$STAGE"; mkdir -p "$STAGE"

echo "▸ staging a clean tree"
# .env is excluded deliberately. .env.example carries the same keys with no
# values and is what a client should be given.
rsync -a \
    --exclude node_modules --exclude .git --exclude .build-venv \
    --exclude 'frontend/.venv' --exclude '__pycache__' \
    --exclude test-results --exclude ortoni-report --exclude playwright-report \
    --exclude 'dist-protected' --exclude '.env' --exclude '*.pyc' \
    --exclude '.DS_Store' --exclude 'logs' \
    "$REPO/" "$STAGE/"

# Linked before protecting, not after: tsc needs to resolve types from here to
# emit declarations, and esbuild needs it to mark packages external.
ln -sfn "$REPO/node_modules" "$STAGE/node_modules"

echo "▸ protecting the TypeScript framework"
node "$REPO/scripts/protect-framework.mjs" "$STAGE"

# ── Verify before packaging ──────────────────────────────────────────────
echo "▸ verifying the protected framework actually runs"
cp "$STAGE/.env.example" "$STAGE/.env" 2>/dev/null || true
SUITE="$(cd "$STAGE" && npx cross-env ENVIRONMENT=dev playwright test --reporter=line 2>&1 | tail -3 || true)"
PASSED="$(printf '%s' "$SUITE" | grep -oE '[0-9]+ passed' | head -1 || true)"
FAILED="$(printf '%s' "$SUITE" | grep -oE '[0-9]+ failed' | head -1 || true)"
rm -f "$STAGE/node_modules" "$STAGE/.env"
if [[ -n "$FAILED" || -z "$PASSED" ]]; then
    echo "  ✘ suite did not pass against the protected framework: ${FAILED:-no result}"
    printf '%s\n' "$SUITE"
    echo "REFUSING TO PACKAGE. A distribution that fails its own suite must not ship." >&2
    exit 1
fi
echo "  ✓ $PASSED against the protected framework, runtime sources removed"

# ── Native backend, when one has been built for this platform ────────────
BIN_SRC="$(dirname "$REPO")/testhub-studio-dist/app.dist"
if [[ -d "$BIN_SRC" ]]; then
    PLAT="$(uname -s | tr 'A-Z' 'a-z')-$(uname -m)"
    echo "▸ including the compiled backend for $PLAT"
    mkdir -p "$STAGE/dist/$PLAT"
    rsync -a "$BIN_SRC/" "$STAGE/dist/$PLAT/"
else
    echo "▸ no compiled backend found; the zip ships the build script instead"
fi

# ── Tell the recipient the truth, in the package ─────────────────────────
cat > "$STAGE/READ-ME-FIRST.md" <<'EOF'
# TestHub Automation Studio, protected distribution

Built by `scripts/package-release.sh`. Read this before describing the
contents to anyone outside the team.

## This is not encrypted

Nothing in here is encrypted, and it should not be described that way in a
proposal, a tender response or a client conversation. Code that runs on a
machine we do not control cannot be kept secret from whoever controls that
machine, because the runtime has to decrypt it in order to run it.

What this build does is raise the cost of reading our work. That is a real
thing to sell. It is not secrecy. `docs/IP-PROTECTION.md` has the measurements
behind every claim on this page, including the ones that went against us.

## What is protected

**The TypeScript framework runtime.** 42 modules were compiled into a single
minified, name-mangled bundle at `src/_core.js`. 28 of them were internal,
imported by nothing outside the runtime, and no longer exist as files at all.
The remaining 14 are reachable through one-line shims at their original paths.
Comments, docstrings and design rationale are gone. Class and function names
are mangled.

**The Python backend.** Compiled to a native binary through C. There is no
Python bytecode in the output, so the decompiler route that opens up a
PyInstaller build does not apply here. Docstrings and asserts are stripped.

## What is deliberately NOT protected

**Everything the QA team has to use.** Generated specs under `src/tests/`,
payload data under `src/requestPayload/`, the Excel test data, the reports and
the configuration are all plain, readable, editable source. That is the
product. Protecting it would mean shipping something nobody can work with.

## What still leaks, honestly

- **String constants in the framework bundle.** Header names and short
  literals survive in `src/_core.js`. The Python backend's template constants
  are encrypted (see below), but the TypeScript bundle's are not yet.
- **Backend templates: encrypted.** The generator templates that a short
  script previously reassembled from the binary are encrypted at build time.
  Every template hallmark now returns zero from the binary. This is still not
  secrecy: the key ships in the binary, so a reverse-engineering effort
  recovers them. It is a reverse-engineering job now, not a grep.
- **Export names.** The framework's public API names are readable, because the
  generated specs call them by name. Unavoidable by design.
- **Method, from output.** The Studio's value is the assets it generates, and
  those ship in clear text. Someone who reads enough generated output can
  infer a great deal about how it was produced.

## Verification

This distribution was not packaged until the full Playwright suite ran green
against it with the runtime sources deleted. The packaging script refuses to
produce a zip otherwise.

To rebuild the backend on your own platform:

    scripts/build-protected.sh

It pins the Python version, refuses an experimental toolchain, verifies the
binary boots and registers its engines, and prints what remains readable on
every single build.
EOF

# ── Zip ──────────────────────────────────────────────────────────────────
echo "▸ zipping"
( cd "$OUT" && rm -f "$NAME.zip" && zip -q -r "$NAME.zip" "$NAME" -x '*.DS_Store' )
SIZE="$(du -h "$OUT/$NAME.zip" | cut -f1 | tr -d ' ')"
echo
echo "✓ $OUT/$NAME.zip  ($SIZE)"
echo "  suite: $PASSED against the protected framework"
echo "  Do not call it encrypted. READ-ME-FIRST.md inside says why."
