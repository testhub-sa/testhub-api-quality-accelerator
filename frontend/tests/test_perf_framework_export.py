"""
Tests for the k6 engine's SECOND output shape — the k6-performance-framework pair.

Why this file exists
--------------------
These two files cannot be proved by running them here. Their imports resolve only
from inside the framework repo, so the pytest gate has to assert their SHAPE. Both
were executed against the real framework on 2026-08-30 (createUser: 2 VUs/5s, 201,
8/8 checks; getUsers: 3 VUs/4s, 200, 12/12) — this file stops that shape regressing
between such runs.

What is asserted
----------------
1. ONE NAME — payload, script and report all derive from the test name, so a rename
   cannot leave the script opening a payload that no longer exists.
2. LOAD COMES FROM THE ENVIRONMENT — a single-stage run emits `vus: ENV.USERS` and
   `duration: ENV.DURATION`, never literals. That is the whole point of the change:
   one script serves a smoke and a soak of the same journey.
3. A RAMP SAYS SO — a multi-stage run cannot be two scalars, so it emits stages and
   states that -e USERS/DURATION do not apply rather than ignoring them silently.
4. NO PHANTOM ARTIFACTS — a GET emits no payload file, and an unset auth env var
   emits no Authorization header.
"""

from __future__ import annotations

import sys
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))

from engines.perf_k6 import engine  # noqa: E402


def cfg(**over) -> dict:
    base = {
        'assetName': 'users', 'serviceName': 'user-service',
        'method': 'POST', 'baseUrl': 'https://reqres.in', 'endpoint': '/api/users',
        'payload': '{ "name": "morpheus", "job": "leader" }',
        'expectedStatus': '201', 'profile': 'load',
        'vus': '25', 'duration': '5m', 'testName': 'createUser',
    }
    base.update(over)
    return base


def emit(c: dict) -> dict[str, str]:
    """Generated files keyed by path, so tests read by path rather than by index.

    Keys are matched by SUFFIX below. app.py resolves an engine's relative output
    dirs against REPO_ROOT before writing, so production paths are absolute; keying
    on the tail keeps these assertions about the layout the framework repo needs
    rather than about where this checkout happens to sit.
    """
    assets = engine.render(c, engine.build_matrix(c))
    return {Path(p).as_posix(): v for p, v in assets.files.items()}


def one(files: dict[str, str], suffix: str) -> str:
    """The single generated file ending in `suffix` — fails loudly on 0 or 2."""
    hits = [p for p in files if p.endswith(suffix)]
    assert len(hits) == 1, f'expected exactly one {suffix}, got {hits} of {sorted(files)}'
    return files[hits[0]]


def has(files: dict[str, str], suffix: str) -> bool:
    return any(p.endswith(suffix) for p in files)


# ───────────────────── 1. one name drives every artifact ─────────────────────

def test_both_files_and_the_report_derive_from_the_test_name():
    files = emit(cfg(testName='createUser'))
    assert has(files, 'perf/framework/test-data/payloads/createUser.json'), sorted(files)
    script = one(files, 'perf/framework/tests/load/createUser.js')

    # The script must open the payload it was emitted beside, and name its report
    # from the same slug. Three uses, one source.
    assert "open(\"../../test-data/payloads/createUser.json\")" in script
    assert 'buildSummary(data, "createUser-report")' in script


def test_test_name_defaults_to_asset_and_service():
    files = emit(cfg(testName=''))
    assert has(files, 'perf/framework/tests/load/users-user-service.js'), sorted(files)


# ──────────────── 2. load is read from the environment, not baked ────────────

def test_single_stage_run_reads_users_and_duration_from_the_environment():
    """`k6 run -e USERS=25 -e DURATION=5m` must actually change the run.

    Literals here would mean the Studio's Virtual Users / Duration were frozen into
    the file at generation time, and one journey would need one script per load shape.
    """
    js = one(emit(cfg()), 'perf/framework/tests/load/createUser.js')
    assert 'vus: ENV.USERS,' in js
    assert 'duration: ENV.DURATION,' in js
    assert 'vus: 25' not in js and "duration: '5m'" not in js


def test_multi_stage_ramp_emits_stages_and_says_env_does_not_apply():
    # No duration override, so the stress profile's own 4-stage ramp stands.
    js = one(emit(cfg(profile='stress', duration='', vus='', testName='ramped')),
             'perf/framework/tests/stress/ramped.js')
    assert 'stages: [' in js
    # Assert on the OPTIONS, not on the prose: the header explains why ENV does not
    # apply here, so a bare substring search for 'ENV.USERS' matches the comment.
    assert 'vus: ENV.USERS' not in js and 'duration: ENV.DURATION' not in js
    # Silently ignoring -e flags is the failure being prevented; it must be stated.
    assert 'does NOT read ENV.USERS / ENV.DURATION' in js
    assert 'ramp' in js


# ─────────────────────── 3. no artifact that lies ────────────────────────────

def test_a_get_emits_no_payload_file():
    """An empty {} beside a GET is an artifact the script never reads.

    A reviewer counts files in the tree as evidence; one that nothing opens is a
    claim of coverage that is not there.
    """
    files = emit(cfg(method='GET', payload='', endpoint='/api/users?page=2',
                     expectedStatus='200', testName='getUsers'))
    assert not [p for p in files if 'test-data/payloads' in p], sorted(files)
    js = one(files, 'perf/framework/tests/load/getUsers.js')
    assert 'open(' not in js and 'payload' not in js


def test_unset_auth_env_var_emits_no_authorization_header():
    """Regression guard, 2026-08-30.

    `_safe('')` falls back to the string 'asset', which is truthy — so every perf
    script generated without a token carried a dead `__ENV.asset` Authorization
    check that read, to anyone reviewing it, as a real authenticated request.
    """
    for key in ('perf/framework/tests/load/createUser.js',
                'perf/users-user-service.load.k6.js'):
        js = one(emit(cfg(authEnvVar='')), key)
        assert '__ENV.asset' not in js, key
        assert 'Authorization' not in js, key


def test_a_named_auth_env_var_is_referenced_by_name_only():
    js = one(emit(cfg(authEnvVar='API_TOKEN')), 'perf/framework/tests/load/createUser.js')
    assert '__ENV.API_TOKEN' in js
    assert 'Bearer ${__ENV.API_TOKEN}' in js


# ───────────── 4. the existing output shape is untouched ─────────────────────

def test_the_self_contained_script_and_ortoni_gate_are_still_emitted():
    """The framework pair is additive.

    Vijay's framework reports through its own buildSummary into reports/, which
    Ortoni never sees — and "every engine reports into Ortoni" is a team standard.
    Dropping the gate spec here would take performance out of the release report.
    """
    files = emit(cfg())
    assert has(files, 'perf/users-user-service.load.k6.js')
    assert has(files, 'perf/users-user-service.load.xlsx')
    assert has(files, 'src/tests/users/users-user-service.load.k6.spec.ts')


# ───────── 5. the same _safe() trap, found in the ZAP engine ─────────────────

def test_zap_plan_emits_no_bearer_token_when_the_env_var_is_blank():
    """Same bug class as above, found by grepping for the pattern after fixing perf.

    `_safe('')` returns 'asset' in every engine that defines it. ZAP gates on
    `if hdr and env_var`, so it only bites when an auth header is configured with no
    token name — and then the plan carries a literal `Bearer ${asset}`, which reads
    to a reviewer as a configured credential rather than a missing one.
    """
    from engines.security_zap import engine as zap  # noqa: E402

    c = {'assetName': 'a', 'serviceName': 's', 'baseUrl': 'https://example.test',
         'authorisationRef': 'SELF-OWNED example.test',
         'authHeader': 'Authorization', 'authEnvVar': ''}
    plans = [v for p, v in zap.render(c, zap.build_matrix(c)).files.items()
             if str(p).endswith('.zap.yaml')]
    assert plans, 'ZAP emitted no plan to check'
    for plan in plans:
        assert 'Bearer ${asset}' not in plan
        assert '${asset}' not in plan


# ───────── 6. the editable options workbook (MoM 30 Aug 2026) ────────────────

def _options_sheet(c: dict):
    """The generated options workbook, as {profile: {col: value}}."""
    from io import BytesIO
    from openpyxl import load_workbook

    blob = next(v for p, v in engine.render(c, engine.build_matrix(c)).files.items()
                if str(p).endswith('.options.xlsx'))
    ws = load_workbook(BytesIO(blob)).active
    rows = list(ws.iter_rows(values_only=True))
    cols = list(rows[0])
    return cols, {r[0]: dict(zip(cols, ('' if v is None else v for v in r))) for r in rows[1:]}


def test_options_sheet_matches_the_mom_table_verbatim():
    """Columns and the three seeded rows come from the MoM table, not from taste.

    Pinned exactly, because this sheet is the contract between the Studio and
    whoever edits it — a renamed column or a shifted default is a silent change
    to what a run does.
    """
    cols, sheet = _options_sheet(cfg(profile='load'))
    assert cols == ['profile', 'vus', 'duration', 'iterations', 'stages',
                    'p95_ms', 'p99_ms', 'errorRate']

    assert sheet['smoke'] == {'profile': 'smoke', 'vus': 1, 'duration': '', 'iterations': 1,
                              'stages': '', 'p95_ms': 2000, 'p99_ms': '', 'errorRate': 0.01}
    assert sheet['stress']['stages'] == '30s:20, 1m:50, 30s:0'
    assert sheet['stress']['p95_ms'] == 2000 and sheet['stress']['errorRate'] == 0.05
    # p99 is a column in the table with no value in any row. It stays empty rather
    # than being invented — an unrequested threshold is one nobody agreed to.
    assert all(r['p99_ms'] == '' for r in sheet.values())


def test_no_profile_row_is_left_blank():
    """A blank row in an INPUT sheet reads as "configured to do nothing"."""
    _, sheet = _options_sheet(cfg())
    for name, row in sheet.items():
        assert any(str(row[c]).strip() for c in ('vus', 'duration', 'iterations', 'stages')), \
            f'{name} has no load configured at all'


def test_the_stages_cell_can_be_read_back_by_the_engine():
    """Regression, 2026-08-30.

    The override path wrote `30s:20 → 1m:50 → 30s:0` while the seed rows used
    commas — and _parse_stages splits on commas. That made the one column a tester
    is most likely to edit the one column that could not be parsed back.
    """
    from engines.perf_k6 import _parse_stages

    _, sheet = _options_sheet(cfg(profile='stress', stages='30s:20, 1m:50, 30s:0',
                                  duration='', vus=''))
    assert '→' not in sheet['stress']['stages']
    assert _parse_stages(sheet['stress']['stages']) == [('30s', 20), ('1m', 50), ('30s', 0)]
    for name, row in sheet.items():
        if row['stages']:
            assert _parse_stages(row['stages']), f'{name} stages do not parse'


def test_the_options_sheet_is_not_the_scenario_matrix():
    """Two workbooks, opposite directions — an input the tester edits, and an
    output recording what was generated. One filename each, never merged."""
    files = {Path(p).name for p in emit(cfg())}
    assert 'users-user-service.options.xlsx' in files
    assert 'users-user-service.load.xlsx' in files
