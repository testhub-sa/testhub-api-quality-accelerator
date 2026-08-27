#!/usr/bin/env bash
#
# build-protected.sh — build the Studio backend as a native binary for
# deployment into a client QA environment.
#
# Replaces frontend/build_exe.bat. That script produces a PyInstaller bundle,
# which unpacks with one off-the-shelf tool into Python bytecode that reads
# back as source. This one compiles through C to machine code, so there is no
# bytecode for a decompiler to work on, and strips the docstrings that
# otherwise hand over our design and security reasoning verbatim.
#
# What this protects and what it does not is measured in docs/IP-PROTECTION.md.
# Read it before quoting this capability to a client. The short version:
# control flow is protected, generator templates are not yet, and the assets
# the Studio generates stay readable on purpose because the QA team needs them.
#
# Usage:
#   scripts/build-protected.sh [output-dir]
#
# Verify an artefact without rebuilding it (for CI, or to prove the checks
# below actually fire):
#   VERIFY_ONLY=1 scripts/build-protected.sh <output-dir>
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Default output lives OUTSIDE the repo on purpose. A packaging step that
# zips the repo root must never be able to ship the native binary alongside
# the source it was built to replace.
OUT_DIR="${1:-$(dirname "$REPO_ROOT")/testhub-studio-dist}"
BUILD_VENV="$REPO_ROOT/.build-venv"

# Compile from a staged copy, never the working tree. The template-encryption
# pass rewrites string constants in place, and it must never touch maintained
# source. STAGE is built fresh each run and removed at exit.
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
cp -R "$REPO_ROOT/frontend/." "$STAGE/"
rm -rf "$STAGE/.venv" "$STAGE/__pycache__" "$STAGE"/**/__pycache__ 2>/dev/null || true
cd "$STAGE"
VERIFY_ONLY="${VERIFY_ONLY:-0}"

if [[ "$VERIFY_ONLY" != "1" ]]; then
# ── Python version gate ──────────────────────────────────────────────────
# Nuitka 4.1.3 warns that 3.14 is only experimentally supported. It does
# produce a working binary, but "experimental" is not a thing to hand a
# client. Prefer 3.13. Override deliberately with ALLOW_EXPERIMENTAL=1.
PY="${PYTHON:-}"
if [[ -z "$PY" ]]; then
    for candidate in python3.13 python3.12 python3; do
        command -v "$candidate" >/dev/null 2>&1 && { PY="$candidate"; break; }
    done
fi
[[ -n "$PY" ]] || { echo "no python found; set PYTHON=/path/to/python3.13" >&2; exit 1; }

PY_VER="$("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
echo "▸ building with $PY (Python $PY_VER)"
if [[ "$PY_VER" != "3.13" && "$PY_VER" != "3.12" && "${ALLOW_EXPERIMENTAL:-0}" != "1" ]]; then
    cat >&2 <<EOF

  REFUSING TO BUILD on Python $PY_VER.

  Nuitka treats this version as experimental. A client build must not come
  off an experimental toolchain: if it miscompiles, it does so silently and
  we find out in their QA environment.

  Either:  PYTHON=\$(which python3.13) scripts/build-protected.sh
  Or, knowingly:  ALLOW_EXPERIMENTAL=1 scripts/build-protected.sh

EOF
    exit 1
fi

# ── Build toolchain, kept out of the app venv ────────────────────────────
if [[ ! -d "$BUILD_VENV" ]]; then
    echo "▸ creating build venv at $BUILD_VENV"
    "$PY" -m venv "$BUILD_VENV"
fi
"$BUILD_VENV/bin/pip" install --quiet --upgrade pip
"$BUILD_VENV/bin/pip" install --quiet nuitka flask openpyxl pyyaml

# ── Encrypt the emitted-template constants ───────────────────────────────
# Native compilation removes the bytecode but not the string constants, and
# our engines are template emitters. Without this pass a short script
# reassembles a generator template near-verbatim from the binary (measured:
# 3,674 chars). This rewrites those constants in the STAGED copy only.
if [[ "${SKIP_TEMPLATE_ENCRYPTION:-0}" != "1" ]]; then
    echo "▸ encrypting template constants"
    "$PY" "$REPO_ROOT/scripts/encrypt-templates.py" "$STAGE"
    HELPER_FLAG="--include-module=_thsec"
else
    echo "▸ SKIP_TEMPLATE_ENCRYPTION=1 — templates will be readable in the binary"
    HELPER_FLAG=""
fi

# ── Obfuscate the browser UI JavaScript ──────────────────────────────────
# static/index.html is served to the client's browser, so its inline JS is
# the one part of the product that ships as literal source. Minify it (strip
# comments + whitespace) in the staged copy before it is bundled. Raises the
# cost of reading; not secrecy. Needs node; skipped with a warning if absent.
if [[ "${SKIP_UI_OBFUSCATION:-0}" != "1" ]] && command -v node >/dev/null 2>&1; then
    echo "▸ obfuscating the Studio UI JavaScript"
    node "$REPO_ROOT/scripts/obfuscate-frontend.mjs" "$STAGE/static/index.html" \
        || { echo "  ✘ UI obfuscation failed" >&2; exit 1; }
else
    echo "▸ UI obfuscation skipped (SKIP_UI_OBFUSCATION or node missing) — UI JS ships readable"
fi

# ── Compile ──────────────────────────────────────────────────────────────
# --include-package=engines: the registry in engines/__init__.py imports every
#   engine statically, so Nuitka follows them all. Keep it that way. If anyone
#   switches the registry to dynamic discovery, this build silently loses
#   engines and the Studio ships with capabilities missing.
# --python-flag=no_docstrings: measured as the single biggest reduction in
#   what a client can read back out of the binary.
echo "▸ compiling (several minutes; C compilation is the slow part)"
"$BUILD_VENV/bin/python" -m nuitka \
    --standalone \
    --assume-yes-for-downloads \
    --python-flag=no_docstrings \
    --python-flag=no_asserts \
    --include-package=engines \
    --include-module=generator \
    --include-module=runner \
    --include-module=metrics \
    ${HELPER_FLAG:+$HELPER_FLAG} \
    --include-data-dir=static=static \
    --output-dir="$OUT_DIR" \
    --remove-output \
    --output-filename=TestHubStudio \
    app.py

fi   # end of build phase

BINARY="$OUT_DIR/app.dist/TestHubStudio"
[[ -x "$BINARY" ]] || { echo "build produced no binary" >&2; exit 1; }

# ── Verify, do not assume ────────────────────────────────────────────────
# A compile that succeeds is not a build that works. Nuitka's failure mode is
# a missing import that only surfaces at runtime, so prove the thing boots and
# registers its engines before anyone ships it.
echo "▸ verifying the binary actually runs"
LOG="$(mktemp)"; trap 'rm -f "$LOG"' EXIT
( cd "$OUT_DIR/app.dist" && BROWSER=/usr/bin/true ./TestHubStudio >"$LOG" 2>&1 & echo $! >"$LOG.pid" )
for _ in $(seq 1 40); do grep -q 'Studio →' "$LOG" 2>/dev/null && break; sleep 0.5; done
URL="$(grep -o 'http://127.0.0.1:[0-9]*' "$LOG" | head -1 || true)"
STUDIO_PID="$(cat "$LOG.pid" 2>/dev/null || true)"

FAILED=0
if [[ -z "$URL" ]]; then
    echo "  ✘ the binary never started serving"; sed -n '1,15p' "$LOG"; FAILED=1
else
    CODE="$(curl -s -o /dev/null -w '%{http_code}' "$URL/" || echo 000)"
    [[ "$CODE" == "200" ]] && echo "  ✓ serves the Studio UI (HTTP $CODE)" \
                           || { echo "  ✘ UI returned HTTP $CODE"; FAILED=1; }
    PYJSON="$BUILD_VENV/bin/python"; [[ -x "$PYJSON" ]] || PYJSON="$(command -v python3)"
    ENGINES="$(curl -s "$URL/api/engines" | "$PYJSON" -c \
        'import sys,json;print(len(json.load(sys.stdin)["engines"]))' 2>/dev/null || echo 0)"
    [[ "$ENGINES" -ge 9 ]] && echo "  ✓ $ENGINES engines registered" \
                           || { echo "  ✘ only $ENGINES engines registered"; FAILED=1; }
fi
[[ -n "${STUDIO_PID:-}" ]] && kill "$STUDIO_PID" 2>/dev/null || true
rm -f "$LOG.pid"

# ── Report what the client can still read ────────────────────────────────
# Printed every build on purpose. The moment this is silent, somebody starts
# describing the output as "encrypted" in a proposal.
echo "▸ what remains readable in the binary"
leak() {
    local n; n="$(grep -ca "$2" "$BINARY" 2>/dev/null || true)"; n="${n:-0}"
    printf '    %-34s %s\n' "$1" "$([[ "$n" -gt 0 ]] && echo "PRESENT ($n)" || echo 'removed')"
}
leak "design/security rationale" "SEC-1/2/3"
leak "engine docstrings"         "Performance Testing engine"
leak "generator templates"       "import { test, expect }"
leak "k6 template"               "export const options"
leak "provenance marker"         "GENERATED by TestHub"

# The template constants are the IP, and whether they survived depends on
# whether the encryption pass ran. Check the actual binary rather than assume.
TPL_HITS=0
for probe in "import { test, expect }" "export const options" "GENERATED by TestHub"; do
    n="$(grep -ca "$probe" "$BINARY" 2>/dev/null || true)"; TPL_HITS=$((TPL_HITS + ${n:-0}))
done
if [[ "$TPL_HITS" -eq 0 ]]; then
    cat <<'EOF'

  Templates encrypted: no template hallmark survives in the binary. The
  reassembly attack that recovered 3,674 chars now returns nothing.

  This still is NOT encryption in the security sense. The key ships inside the
  binary, so someone who reverses the decryption routine recovers the
  templates. It is a reverse-engineering job now, not a grep. Do not call the
  build "encrypted" to a client. See docs/IP-PROTECTION.md.

EOF
else
    cat <<'EOF'

  WARNING: template hallmarks are still present in this binary. The
  encryption pass did not run (SKIP_TEMPLATE_ENCRYPTION=1?) or did not match.
  A short script reassembles the templates near-verbatim. Do not ship this as
  protected. See docs/IP-PROTECTION.md.

EOF
fi

[[ "$FAILED" == "0" ]] || { echo "BUILD VERIFICATION FAILED — do not ship this." >&2; exit 1; }
echo "✓ $BINARY"
