"""
Tests for the engine catalog — the payload the rail renders itself from.

Why this file exists
--------------------
Every engine in the rail claims a capability to a client. Those claims are
generated, not written by hand, so the thing worth testing is that the catalog
cannot quietly make a claim the machine can't back.

The specific trap this guards: an engine wired to the generic panel but missing
its schema() renders an EMPTY panel — no fields, no error, no log line. It looks
like a UI bug, and the engine that has a hand-built panel on purpose looks
identical in the payload. `hasSchema` separates them.

Run:  frontend/.venv/bin/python -m pytest frontend/tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))

import engines  # noqa: E402

# Engines that predate the declarative panel and ship hand-built HTML.
# Anything NOT in here is expected to drive the generic panel from a schema.
BESPOKE_PANEL = {'api', 'ui', 'sf'}


def test_every_engine_reports_readiness_with_a_reason():
    """A badge without a reason is an unexplained amber light. The reason is
    what tells someone which binary to install."""
    for m in engines.catalog():
        assert isinstance(m['ready'], bool), f"{m['id']} has a non-boolean ready"
        assert (m['reason'] or '').strip(), f"{m['id']} is missing a reason string"


def test_generic_panel_engines_all_carry_a_schema():
    """The regression that motivated this file: a schema-driven engine whose
    schema is missing renders an empty panel and reports nothing."""
    for m in engines.catalog():
        if m['id'] in BESPOKE_PANEL:
            continue
        assert m['hasSchema'], f"{m['id']} drives the generic panel but has no schema()"
        assert m['schema'], f"{m['id']} has schema() but it is empty"


def test_bespoke_engines_are_flagged_rather_than_looking_empty():
    """`ui` genuinely has no schema(). That must be distinguishable from a
    schema-driven engine that lost one, which is the whole point of hasSchema."""
    ui = next(m for m in engines.catalog() if m['id'] == 'ui')
    assert ui['hasSchema'] is False
    assert ui['schema'] == []


def test_schema_fields_are_renderable():
    """The frontend renders these without defensive checks, so a malformed
    field is a blank input the user cannot fill in."""
    for m in engines.catalog():
        for sec in m['schema']:
            assert (sec.get('title') or '').strip(), f"{m['id']} has an untitled section"
            for f in sec['fields']:
                assert (f.get('key') or '').strip(), f"{m['id']} has a field with no key"
                assert (f.get('label') or '').strip(), f"{m['id']}.{f['key']} has no label"
                assert (f.get('kind') or '').strip(), f"{m['id']}.{f['key']} has no kind"


def test_no_engine_claims_execution_it_cannot_do():
    """emitsAssets/canExecute are the rail's promises to a client. An engine
    that can execute must be able to emit the thing it executes."""
    for m in engines.catalog():
        if m['canExecute']:
            assert m['emitsAssets'], \
                f"{m['id']} claims it can execute assets it never emits"
