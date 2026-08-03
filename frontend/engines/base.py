"""
TestHub Automation Studio — engine contract.

Every testing capability in the rail (UI, Mobile, Salesforce, Performance,
Security, Agentforce, AI Agentic) is an Engine. An Engine turns captured test
intent into governed, runnable assets.

The contract exists to stop the thing that would otherwise kill this codebase:
`generator.py` already carries six near-duplicate renderers and four
near-duplicate matrix builders across ONE axis (body format). Adding engines as
a second axis by the same copy-paste method is multiplicative. A new engine is
a new module implementing this interface plus one line of registration — no
edits to shared files.

Two capabilities are declared separately and honestly:

    emits_assets     — the engine can produce governed assets offline.
    can_execute      — the engine's runtime exists and can be driven locally.

Nothing may claim `can_execute` unless it has been proven to run. Mobile needs a
booted device; Performance needs the k6 binary; Agentforce and AI Agentic need
live endpoints that do not exist on a laptop. Declaring that truthfully in code
is what keeps the rail's badges honest.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol


@dataclass
class Row:
    """One governed scenario. Becomes one test and one spreadsheet row."""
    name: str
    kind: str                       # 'positive' | 'negative'
    detail: str = ''
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Assets:
    """What an engine produced. `files` maps absolute path -> content."""
    files: dict[Path, str | bytes] = field(default_factory=dict)
    rows: int = 0
    sheet: str = ''

    def add(self, path: Path, content: str | bytes) -> None:
        self.files[path] = content


def field(key, label, kind='text', placeholder='', hint='', options=None,
          required=False, width='half', default=''):
    """One control in an engine's intent form.

    Engines describe their form declaratively and the Studio renders it. This is
    the same registry principle applied to the UI: a new engine ships a schema
    and needs zero frontend code.
    """
    return {'key': key, 'label': label, 'kind': kind, 'placeholder': placeholder,
            'hint': hint, 'options': options or [], 'required': required,
            'width': width, 'default': default}


def section(title, fields, note=''):
    return {'title': title, 'fields': fields, 'note': note}


class Engine(Protocol):
    id: str
    title: str
    emits_assets: bool
    can_execute: bool

    def schema(self) -> list[dict]:
        """Declarative intent form — a list of section() dicts."""
        ...

    def preflight(self) -> tuple[bool, str]:
        """Is this engine's runtime actually available here?

        Returns (ready, human-readable reason). The Studio shows the reason
        verbatim rather than a stack trace or a silent no-op — a missing k6
        binary must read as 'k6 is not installed', never as a failed run.
        """
        ...

    def build_matrix(self, cfg: dict) -> list[Row]:
        """Captured intent -> the governed scenario set. No I/O."""
        ...

    def render(self, cfg: dict, rows: list[Row]) -> Assets:
        """Scenario set -> files. Pure: same input, same bytes.

        Purity is what makes golden-file tests possible, which is the gap
        `generator.py` currently has.
        """
        ...


# ───────────────────────── registry ─────────────────────────

_ENGINES: dict[str, Engine] = {}


def register(engine: Engine) -> Engine:
    if engine.id in _ENGINES:
        raise ValueError(f'engine id already registered: {engine.id}')
    _ENGINES[engine.id] = engine
    return engine


def get(engine_id: str) -> Engine | None:
    return _ENGINES.get(engine_id)


def catalog() -> list[dict]:
    """Everything the rail needs to render honest badges."""
    out = []
    for e in _ENGINES.values():
        ready, reason = e.preflight()
        out.append({
            'id': e.id,
            'title': e.title,
            'emitsAssets': e.emits_assets,
            'canExecute': e.can_execute,
            'ready': ready,
            'reason': reason,
            # An engine with no schema() is not an error: `api`, `ui` and `sf`
            # predate the declarative panel and ship hand-built HTML instead.
            # But the two cases must stay TELLABLE APART. A bare `else []` reads
            # in the payload as "this engine has zero fields", which is exactly
            # what a NEW engine wired to the generic panel and missing its
            # schema also looks like — and that renders as an empty panel with
            # no error anywhere. `hasSchema` lets the frontend say "bespoke
            # panel" instead of silently drawing nothing.
            'hasSchema': hasattr(e, 'schema'),
            'schema': e.schema() if hasattr(e, 'schema') else [],
        })
    return sorted(out, key=lambda d: d['id'])


def write(assets: Assets) -> list[str]:
    """Commit an Assets bundle to disk. Returns the paths written."""
    written = []
    for path, content in assets.files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding='utf-8')
        written.append(str(path))
    return written
