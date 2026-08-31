#!/usr/bin/env python3
"""
encrypt-templates.py — encrypt the emitted-template string constants in a
STAGED COPY of the backend, immediately before Nuitka compiles it.

Why this exists
---------------
Native compilation removes the bytecode, so there is no decompiler route into
a build. It does nothing for string constants, and our engines are template
emitters, so the templates are string constants. Measured on our own hardened
binary: the constants blob stores fragments adjacent and in source order, and a
six-line script reassembled 3,674 characters of the Agentforce gate template
near-verbatim. Compilation was protecting the scaffolding and leaving the IP
readable. This closes that.

What it does NOT do
-------------------
This is not secrecy and must never be described as if it were. The key has to
ship inside the binary, because the binary has to decrypt the templates in
order to emit them. Anyone who finds the decryption routine and lifts the key
gets the templates back. What changes is the cost: today it is `grep` plus six
lines of Python. Afterwards it is a reverse-engineering job against compiled
machine code. That is the difference between "our templates leaked" and
"someone worked for them", and it is the honest claim to make.

How it works
------------
Runs over a staged copy. The maintained source is never touched, so nobody has
to write or read encrypted literals while working on an engine.

  * plain string constants at or above THRESHOLD become  _thsec.d('<b64>')
  * f-strings are rebuilt as concatenations so their literal segments can be
    encrypted too. Those segments are exactly what made the earlier
    reassembly work, so leaving them would defeat the point.
  * docstrings are left alone: --python-flag=no_docstrings already removes
    them, and rewriting them here would turn them into runtime calls that the
    flag can no longer strip.
"""

from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import os
import secrets
import sys
from pathlib import Path

# Short strings are not worth encrypting: they carry little on their own, and
# every one of them adds a runtime call. The fragments that made the measured
# reassembly readable were 30 characters and up, so this sits comfortably below
# them while skipping 'GET', 'utf-8' and friends.
THRESHOLD = 16

HELPER_NAME = '_thsec'

# Files that must not be rewritten. tests/ is not shipped, and the helper
# cannot encrypt itself.
SKIP = {'_thsec.py'}
SKIP_DIRS = {'tests', '__pycache__', '.venv', 'static'}


# ── cipher ───────────────────────────────────────────────────────────────
# SHA-256 keystream, XOR, base64. Deliberately dependency-free: pulling in
# pycryptodome or cryptography would add a native dependency that Nuitka then
# has to bundle, for no gain. The threat model here is "make reading it a
# reverse-engineering job", not "withstand cryptanalysis", and against an
# attacker who already has the key on disk a stronger cipher buys nothing.

def _keystream(key: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out += hashlib.sha256(key + counter.to_bytes(4, 'big')).digest()
        counter += 1
    return bytes(out[:length])


def encrypt(text: str, key: bytes) -> str:
    raw = text.encode('utf-8')
    ks = _keystream(key, len(raw))
    return base64.b64encode(bytes(a ^ b for a, b in zip(raw, ks))).decode('ascii')


HELPER_SOURCE = '''"""Runtime string table. Generated at build time; do not edit or commit."""
import base64 as _b
import hashlib as _h

# Split and recombined so the key is not one contiguous blob in the binary.
# This raises the effort of finding it. It does not hide it, and nothing here
# should be described as if it did.
_A = {a!r}
_B = {b!r}
_K = bytes(x ^ y for x, y in zip(_A, _B))

_c = {{}}


def d(s):
    v = _c.get(s)
    if v is None:
        raw = _b.b64decode(s)
        ks = bytearray()
        n = 0
        while len(ks) < len(raw):
            ks += _h.sha256(_K + n.to_bytes(4, "big")).digest()
            n += 1
        v = bytes(a ^ b for a, b in zip(raw, ks)).decode("utf-8")
        _c[s] = v
    return v
'''


# ── transform ────────────────────────────────────────────────────────────

class Encoder(ast.NodeTransformer):
    def __init__(self, key: bytes):
        self.key = key
        self.count = 0
        self.docstrings: set[int] = set()

    def mark_docstrings(self, tree: ast.AST) -> None:
        """Record the id() of every docstring node so visit_Constant skips them."""
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef,
                                 ast.FunctionDef, ast.AsyncFunctionDef)):
                body = getattr(node, 'body', None)
                if (body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and isinstance(body[0].value.value, str)):
                    self.docstrings.add(id(body[0].value))

    def _call(self, text: str) -> ast.Call:
        self.count += 1
        return ast.Call(
            func=ast.Attribute(value=ast.Name(id=HELPER_NAME, ctx=ast.Load()),
                               attr='d', ctx=ast.Load()),
            args=[ast.Constant(value=encrypt(text, self.key))],
            keywords=[])

    def visit_Constant(self, node: ast.Constant):
        if (isinstance(node.value, str)
                and len(node.value) >= THRESHOLD
                and id(node) not in self.docstrings):
            return self._call(node.value)
        return node

    def visit_JoinedStr(self, node: ast.JoinedStr):
        """Rebuild an f-string as a concatenation so its literals can be encrypted.

        Left alone when no literal segment is long enough to be worth it, so
        the vast majority of f-strings keep their original shape and the diff
        against the working source stays small.
        """
        worth_it = any(isinstance(v, ast.Constant) and isinstance(v.value, str)
                       and len(v.value) >= THRESHOLD for v in node.values)
        if not worth_it:
            return self.generic_visit(node)

        parts: list[ast.expr] = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                parts.append(self._call(v.value) if len(v.value) >= THRESHOLD
                             else ast.Constant(value=v.value))
            elif isinstance(v, ast.FormattedValue):
                parts.append(self._formatted(v))
            else:
                parts.append(v)

        if not parts:
            return ast.Constant(value='')
        expr = parts[0]
        # A leading encrypted call is a str, so `+` is string concatenation
        # throughout. If the first part were a formatted value it would still
        # be a str, because _formatted() always wraps in format().
        for p in parts[1:]:
            expr = ast.BinOp(left=expr, op=ast.Add(), right=p)
        return expr

    def _formatted(self, node: ast.FormattedValue) -> ast.expr:
        """Reproduce one {...} slot faithfully, conversions and format specs included.

        f-string semantics are format(conversion(value), spec). Getting this
        wrong would silently corrupt every generated asset that uses !r or a
        width, so it is spelled out rather than approximated with str().
        """
        value = self.generic_visit(node.value) if isinstance(node.value, ast.AST) else node.value
        conv = {114: 'repr', 97: 'ascii', 115: 'str'}.get(node.conversion)
        if conv:
            value = ast.Call(func=ast.Name(id=conv, ctx=ast.Load()),
                             args=[value], keywords=[])
        spec: ast.expr
        if node.format_spec is not None:
            # Left unencrypted on purpose: a format spec is machine grammar
            # like '>8.2f', it carries no IP, and rewriting it is pure risk.
            spec = node.format_spec
        else:
            spec = ast.Constant(value='')
        return ast.Call(func=ast.Name(id='format', ctx=ast.Load()),
                        args=[value, spec], keywords=[])


def needs_helper_import(tree: ast.Module) -> bool:
    return any(isinstance(n, ast.Name) and n.id == HELPER_NAME for n in ast.walk(tree))


def insert_import(tree: ast.Module) -> None:
    """Add `import _thsec` after any __future__ import, which must stay first."""
    idx = 0
    for i, stmt in enumerate(tree.body):
        if isinstance(stmt, ast.ImportFrom) and stmt.module == '__future__':
            idx = i + 1
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            idx = max(idx, i + 1)          # module docstring
        else:
            break
    tree.body.insert(idx, ast.Import(names=[ast.alias(name=HELPER_NAME, asname=None)]))


def main() -> int:
    global THRESHOLD
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', help='staged copy of frontend/ to rewrite in place')
    ap.add_argument('--threshold', type=int, default=THRESHOLD)
    args = ap.parse_args()

    stage = Path(args.stage)
    if not (stage / 'app.py').exists():
        print(f'  ✘ {stage} does not look like the backend (no app.py)', file=sys.stderr)
        return 1

    THRESHOLD = args.threshold

    key = secrets.token_bytes(32)
    mask = secrets.token_bytes(32)
    (stage / f'{HELPER_NAME}.py').write_text(
        HELPER_SOURCE.format(a=bytes(x ^ y for x, y in zip(key, mask)), b=mask),
        encoding='utf-8')

    targets = [p for p in sorted(stage.rglob('*.py'))
               if p.name not in SKIP
               and not any(part in SKIP_DIRS for part in p.relative_to(stage).parts)]

    total_strings = 0
    changed_files = 0
    for path in targets:
        source = path.read_text(encoding='utf-8')
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            print(f'  ✘ could not parse {path.name}: {exc}', file=sys.stderr)
            return 1

        enc = Encoder(key)
        enc.mark_docstrings(tree)
        tree = enc.visit(tree)
        if enc.count == 0:
            continue

        if needs_helper_import(tree):
            insert_import(tree)
        ast.fix_missing_locations(tree)

        try:
            rewritten = ast.unparse(tree)
        except Exception as exc:
            print(f'  ✘ could not unparse {path.name}: {exc}', file=sys.stderr)
            return 1

        # Compile-check before writing: a file that will not compile must not
        # reach the Nuitka step, where the error would be far less legible.
        try:
            compile(rewritten, str(path), 'exec')
        except SyntaxError as exc:
            print(f'  ✘ rewritten {path.name} does not compile: {exc}', file=sys.stderr)
            return 1

        path.write_text(rewritten, encoding='utf-8')
        total_strings += enc.count
        changed_files += 1

    print(f'  encrypted {total_strings} string constants across {changed_files} modules')
    if total_strings == 0:
        print('  ✘ nothing was encrypted; the transform is not matching anything',
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
