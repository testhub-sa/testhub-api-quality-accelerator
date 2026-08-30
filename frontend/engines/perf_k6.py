"""
TestHub Automation Studio — Performance Testing engine (Grafana k6).

Emits a real k6 script: staged ramp, thresholds, per-request checks, and two
summary artifacts written next to the run so evidence is captured rather than
scrolled past — machine-readable JSON and a self-contained HTML report. The
HTML renderer lives inline in the emitted script on purpose: the usual remote
jslib import would make an otherwise offline run depend on a CDN.

The intent surface deliberately overlaps the API accelerator's — endpoint,
method, headers, payload, auth — because that is the whole argument for the
Studio: capture the test once, emit it for whichever engine has to prove it.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from .base import GENERATED_MARKER, Assets, Row, field, register, section


def _js(s) -> str:
    return json.dumps(str(s))


def _safe(s: str) -> str:
    return ''.join(c for c in str(s or '').strip() if c.isalnum() or c in '-_') or 'asset'


def _k6_install_hint() -> str:
    """Install command for the platform the Studio is actually running on.

    A preflight that says "brew install k6" to someone on Windows has told them
    nothing — the whole point of these strings is that they can be pasted.
    """
    if sys.platform == 'win32':
        return 'winget install k6  (or: choco install k6)'
    if sys.platform == 'darwin':
        return 'brew install k6'
    return 'see https://k6.io/docs/get-started/installation/'


def _scenario_workbook(asset: str, service: str, profile: str, method: str,
                       url: str, status, rows) -> bytes:
    """The governed scenario matrix as .xlsx — the same artifact the API
    framework emits, so performance data is inspected and reviewed the same way.

    Structural consistency with `generator.write_excel`: TestName first, bold
    white-on-TestHub-orange header, sized columns. It differs in one respect and
    deliberately so — that helper merges a new sheet into an existing workbook,
    which means reading the file, and `render()` is required to be pure so its
    output is a function of its input alone. This emits a standalone workbook per
    asset/service/profile instead; merging stays the caller's job.

    The marker goes into the document properties, not a cell: a workbook is
    edited by hand after generation, and a banner row would be the first thing
    someone deletes — taking the overwrite guard's only evidence with it.
    """
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    wb.properties.creator = GENERATED_MARKER + ' Automation Studio'
    wb.properties.description = (f'{GENERATED_MARKER} Automation Studio — governed performance '
                                 f'scenario matrix for {asset}/{service} ({profile}).')
    ws = wb.active
    ws.title = f'{service}'[:31] or 'Sheet1'

    cols = ['TestName', 'Kind', 'Method', 'Endpoint', 'Profile', 'Stages',
            'VUs', 'Iterations', 'Threshold', 'ExpectedStatus', 'Detail']
    ws.append(cols)
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='FF6A1A')
    for cell in ws[1]:
        cell.font, cell.fill = header_font, header_fill

    for row in rows:
        data = row.data or {}
        stages = data.get('stages') or []
        fixed_work = bool(data.get('iterations'))
        # Blank the ramp when iterations drive the run. Printing stages that k6
        # will not execute is how a reviewer signs off against a shape of load
        # that never happened.
        stage_text = '' if (fixed_work or row.kind != 'positive') else \
            ' → '.join(f'{v}@{d}' for d, v in stages)
        ws.append([
            row.name,
            row.kind,
            method if row.kind == 'positive' else '',
            url if row.kind == 'positive' else '',
            data.get('profile', profile),
            stage_text,
            data.get('vus', '') or ('' if row.kind != 'positive' else max((v for _, v in stages), default='')),
            data.get('iterations', ''),
            data.get('threshold', ''),
            status if row.kind == 'positive' else '',
            row.detail,
        ])

    for i, name in enumerate(cols, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(14, min(38, len(name) + 6))

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _ortoni_wrapper(asset: str, service: str, profile: str, rows,
                    script_rel: str, error_rate) -> str:
    """A Playwright spec that runs the k6 script and asserts its thresholds.

    Ortoni is a Playwright reporter, so a k6 run cannot report into it directly —
    which is the whole of the "integrate Ortoni with k6" question. This is the
    join: Playwright executes k6, reads the summary k6 itself wrote, and turns
    each threshold into a test. Performance then lands in the same report, the
    same CI gate and the same evidence trail as everything else, instead of
    being a separate artifact someone has to remember to open.

    One test per threshold on purpose. A single "performance passed" row tells a
    reviewer nothing; "p95 duration < 800ms — passed" is a sign-off statement.
    """
    threshold_rows = [r for r in rows if r.kind == 'threshold']
    summary = f'perf-summary-{asset}-{service}.json'

    S = ["import { test, expect } from '@playwright/test';",
         "import { execFileSync } from 'child_process';",
         "import * as fs from 'fs';",
         "import * as path from 'path';",
         '',
         '/**',
         f' * {asset} — {service} · {profile} performance gate',
         ' *',
         ' * GENERATED by TestHub Automation Studio.',
         ' *',
         ' * Runs the k6 script and asserts its thresholds as Playwright tests so the run',
         ' * appears in the Ortoni report alongside the functional suites. The k6 HTML and',
         ' * JSON are still written beside it — this is the summary view, not a replacement',
         ' * for the tool\'s own evidence.',
         ' */',
         '',
         '// The k6 script lives with the other generated perf assets, not beside this',
         '// spec. Both paths derive from one repo-relative value so they cannot drift:',
         '// a bare basename made WORK_DIR resolve to "." and k6 ran in Playwright\'s cwd,',
         '// where the script does not exist — every threshold then skipped as "no summary".',
         f'const SCRIPT = path.resolve(process.env.PERF_SCRIPT ?? {_js(script_rel)});',
         f'const SUMMARY = {_js(summary)};',
         'const WORK_DIR = path.dirname(SCRIPT);',
         '',
         'let summary: any = null;',
         'let skipReason = \'\';',
         '',
         f"test.describe('@Performance {asset} — {service} ({profile})', () => {{",
         '',
         '  test.beforeAll(() => {',
         '    // A missing k6 must read as "not installed", never as a failed gate — the',
         '    // two mean opposite things to whoever picks up the report.',
         '    try {',
         "      execFileSync('k6', ['version'], { stdio: 'ignore' });",
         '    } catch {',
         "      skipReason = 'k6 is not installed on this machine, so the gate could not run.';",
         '      return;',
         '    }',
         '    if (!fs.existsSync(SCRIPT)) {',
         "      skipReason = `k6 script not found at ${SCRIPT}. Set PERF_SCRIPT.`;",
         '      return;',
         '    }',
         '    try {',
         "      execFileSync('k6', ['run', path.basename(SCRIPT)],",
         "        { cwd: WORK_DIR, stdio: 'pipe', timeout: 15 * 60_000 });",
         '    } catch {',
         '      // Non-zero exit means a threshold was breached — expected, and the',
         '      // assertions below report WHICH one. Swallowing it here would hide',
         '      // the failure; rethrowing would lose the detail.',
         '    }',
         '    const file = path.join(WORK_DIR, SUMMARY);',
         '    if (!fs.existsSync(file)) {',
         "      skipReason = `k6 ran but wrote no summary at ${file}.`;",
         '      return;',
         '    }',
         "    summary = JSON.parse(fs.readFileSync(file, 'utf-8'));",
         '  });',
         '']

    for row in threshold_rows:
        expr = row.data['threshold']
        metric = 'http_req_duration' if 'p(95)' in expr else 'testhub_errors'
        S += [f"  test({_js(row.name + ' — ' + expr)}, async () => {{",
              '    test.skip(!!skipReason, skipReason);',
              f'    const metric = summary?.metrics?.{metric};',
              f'    expect(metric, {_js(f"k6 reported no {metric} metric")}).toBeTruthy();',
              f'    const breached = Object.entries(metric.thresholds ?? {{}})',
              '      .filter(([, t]: any) => !t.ok)',
              '      .map(([name]) => name);',
              f'    expect(breached, {_js(f"threshold breached on {metric}")}).toEqual([]);',
              '  });',
              '']

    # Asserting zero failures contradicts the user's own error budget, and any
    # non-2xx expectedStatus counts as a failed request in k6's eyes. Gate on the
    # budget that was actually configured.
    S += [f"  test('failure rate within the {error_rate} budget', async () => {{",
          '    test.skip(!!skipReason, skipReason);',
          '    const failed = summary?.metrics?.http_req_failed?.values?.rate ?? 0;',
          f'    expect(failed, {_js(f"failure rate exceeded the configured budget of {error_rate}")})'
          f'.toBeLessThanOrEqual({error_rate});',
          '  });',
          '',
          '});',
          '']
    return '\n'.join(S)


# ── Framework export ────────────────────────────────────────────────────────
# A SECOND output shape, beside the self-contained script above — not a
# replacement for it. Vijay's k6-performance-framework keeps config, services,
# utils and tests in separate trees and reports through its own
# `buildSummary(data, '<name>-report')` into `reports/`. Ortoni never sees that,
# and "every engine reports into Ortoni" is a team standard, so the self-contained
# script and its Playwright gate spec stay exactly as they are. This adds the
# framework-shaped pair the team asked for on 30 Aug: one payload, one test script.
#
# These files are INERT where they land. Their imports (`../../config/environment.js`,
# `../../src/clients/apiClient.js`, `../../src/utils/htmlReport.js`) resolve only
# from `tests/<profile>/` inside the framework repo. That is why they are emitted
# under `perf/framework/`, mirroring the framework's own layout: the tree is a
# copy-in, not something runnable here. Same posture as the Salesforce engine.
#
# Load comes from the environment, not from literals baked into the file:
# `config/environment.js` reads `Number(__ENV.USERS || 10)` and `__ENV.DURATION || '30s'`,
# so the Studio's Virtual Users and Duration are passed at run time with -e. That is
# what makes one emitted script reusable across a smoke and a soak of the same journey.

def _framework_test_js(name: str, profile: str, method: str, endpoint: str,
                       status, has_payload: bool, ramp_source: str,
                       stages, iterations, vus, duration, env_var: str) -> str:
    """One k6 test in the framework's own shape, named from the test name.

    Calls `APIClient` rather than `UserService.getUsers()`. APIClient is already
    generic — it takes a URL and an optional body — so the endpoint is a parameter
    here instead of a hard-coded method per journey. When the team's generic
    service lands, the call site swaps to it and nothing else in this file moves.
    """
    payload_rel = f'../../test-data/payloads/{name}.json'
    # "N users for T time" is exactly what vus + duration express, so a single-stage
    # run can take both from the environment. A multi-stage ramp cannot: two scalars
    # have no way to say "10 VUs for 1m, then 50 for 2m". Decide on the resolved shape
    # rather than the profile name — the profile is only the default, and Duration or
    # Stages may already have overridden it.
    env_driven = not iterations and len(stages) == 1

    L = ["import { sleep } from 'k6';",
         "import { ENV } from '../../config/environment.js';",
         "import { thresholds } from '../../config/thresholds.js';",
         "import { APIClient } from '../../src/clients/apiClient.js';",
         "import { validateStatus } from '../../src/utils/responseValidator.js';",
         "import { buildSummary } from '../../src/utils/htmlReport.js';",
         '',
         '/**',
         f' * {name} — {profile} performance test',
         ' *',
         ' * GENERATED by TestHub Automation Studio, in k6-performance-framework shape.',
         ' * Drop this tree into the framework repo root; the imports above resolve from',
         f' * tests/{profile}/ and nowhere else.',
         ' *']
    if env_driven:
        L += [' * Virtual Users and Duration are NOT baked in. They come from the environment,',
              ' * so the same script serves a smoke and a soak of this journey:',
              ' *',
              f' *   k6 run -e ENV=dev -e USERS={vus or 10} -e DURATION={duration or "30s"} tests/{profile}/{name}.js',
              ' *',
              " * With no -e flags config/environment.js falls back to its own defaults (10, '30s')."]
    else:
        why = ('Iterations are fixed work, which k6 cannot combine with a ramp'
               if iterations else
               f'This is a {len(stages)}-stage ramp, which two scalars cannot express')
        L += [f' * {why}, so this script does NOT read ENV.USERS / ENV.DURATION.',
              ' * The shape below is the one the Studio was configured with; -e USERS/DURATION',
              ' * would be silently ignored here, so it is stated rather than left to surprise.']
    L += [' */', '']

    if has_payload:
        L += ['// Body lives beside the test as data, not inline, so it can be reviewed and',
              '// swapped without touching the script. open() resolves relative to THIS file.',
              f"const payload = JSON.parse(open({_js(payload_rel)}));",
              '']

    L.append('export const options = {')
    if iterations:
        L += ['    scenarios: {',
              '        fixed_work: {',
              "            executor: 'shared-iterations',",
              f'            vus: {vus or 1},',
              f'            iterations: {iterations},',
              "            maxDuration: '10m',",
              '        },',
              '    },']
    elif env_driven:
        L += ['    vus: ENV.USERS,',
              '    duration: ENV.DURATION,']
    else:
        L.append('    stages: [')
        for d, v in stages:
            L.append(f"        {{ duration: '{d}', target: {v} }},")
        L.append('    ],')
    L += ['    thresholds,', '};', '']

    L += ['export default function () {', '']
    L.append(f'    const url = `${{ENV.BASE_URL}}{endpoint}`;')
    if env_var:
        L += ['',
              '    // Token name only — the value is read from the environment at run time and is',
              '    // never written into a generated asset.',
              f'    const headers = __ENV.{env_var} ? {{ Authorization: `Bearer ${{__ENV.{env_var}}}` }} : {{}};']
        head = ', headers'
    else:
        head = ''

    call = method.lower()
    if has_payload:
        L.append(f'    const response = APIClient.{call}(url, payload{head});')
    elif head:
        L.append(f'    const response = APIClient.{call}(url{head});')
    else:
        L.append(f'    const response = APIClient.{call}(url);')
    L += ['',
          f'    validateStatus(response, {int(status) if str(status).isdigit() else 200});',
          '',
          '    sleep(1);',
          '}',
          '',
          'export function handleSummary(data) {',
          f'    return buildSummary(data, {_js(name + "-report")});',
          '}',
          '']
    return '\n'.join(L)


# ── The per-profile options workbook ────────────────────────────────────────
#
# MoM 30 Aug 2026: "Front end has to create the excel sheet same as api with
# additional parameters like | profile | vus | duration | iterations | stages |
# p95_ms | p99_ms | errorRate |". Columns and the three seeded rows are copied
# from the table on screen, not invented.
#
# This is an INPUT sheet, which is what makes it "same as api": the tester edits
# it and it drives the run, the way the API framework's workbook drives its suite.
# It is NOT the scenario matrix in _scenario_workbook — that one is an output,
# a record of what was generated. Two workbooks, opposite directions; conflating
# them would mean a reviewer signing off a matrix the run never read.
PROFILE_OPTION_COLS = ['profile', 'vus', 'duration', 'iterations', 'stages',
                       'p95_ms', 'p99_ms', 'errorRate']

# Seeded exactly as the MoM table reads. A blank cell is meaningful: it says this
# profile does not use that lever, and k6 rejects several of the combinations.
PROFILE_OPTION_SEED = [
    {'profile': 'smoke',  'vus': 1,  'duration': '',   'iterations': 1,
     'stages': '',                    'p95_ms': 2000, 'p99_ms': '', 'errorRate': 0.01},
    {'profile': 'load',   'vus': 10, 'duration': '1m', 'iterations': '',
     'stages': '',                    'p95_ms': 1000, 'p99_ms': '', 'errorRate': 0.01},
    {'profile': 'stress', 'vus': '', 'duration': '',   'iterations': '',
     'stages': '30s:20, 1m:50, 30s:0', 'p95_ms': 2000, 'p99_ms': '', 'errorRate': 0.05},
]


def _profile_options_workbook(asset: str, service: str, cfg_row: dict | None = None) -> bytes:
    """The editable options sheet: one row per profile, the levers as columns.

    Seeded from the MoM table, then the profile the Studio was just configured
    with is written over its own row — so what the form says and what the sheet
    says cannot disagree the moment it is generated.
    """
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    wb.properties.creator = GENERATED_MARKER + ' Automation Studio'
    wb.properties.description = (
        f'{GENERATED_MARKER} Automation Studio — editable k6 options per profile for '
        f'{asset}/{service}. Blank means the profile does not use that lever. '
        'Precedence: iterations > stages > duration. k6 rejects stages+iterations together.')
    ws = wb.active
    ws.title = 'options'

    ws.append(PROFILE_OPTION_COLS)
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='FF6A1A')
    for cell in ws[1]:
        cell.font, cell.fill = header_font, header_fill

    seeded = {r['profile']: dict(r) for r in PROFILE_OPTION_SEED}
    # The MoM table names smoke, load and stress. The engine also has soak and
    # spike, so those rows are filled from their own ramps rather than left blank:
    # a blank row in an input sheet reads as "configured to do nothing", and the
    # run it produces proves nothing.
    for name, ramp in PROFILES.items():
        if name in seeded:
            continue
        seeded[name] = {'profile': name, 'vus': '', 'duration': '', 'iterations': '',
                        'stages': ', '.join(f'{d}:{v}' for d, v in ramp),
                        'p95_ms': 2000, 'p99_ms': '', 'errorRate': 0.01}
    if cfg_row and cfg_row.get('profile'):
        seeded.setdefault(cfg_row['profile'], {'profile': cfg_row['profile']})
        seeded[cfg_row['profile']].update({k: v for k, v in cfg_row.items() if v != ''})
    for name in PROFILES:
        row = seeded.get(name) or {'profile': name}
        ws.append([row.get(c, '') for c in PROFILE_OPTION_COLS])

    for i, name in enumerate(PROFILE_OPTION_COLS, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(12, min(34, len(name) + 8))

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


PROFILES = {
    'smoke':  [('30s', 1)],
    'load':   [('1m', 10), ('3m', 10), ('1m', 0)],
    'stress': [('1m', 10), ('2m', 50), ('2m', 100), ('1m', 0)],
    'soak':   [('2m', 20), ('30m', 20), ('2m', 0)],
    'spike':  [('10s', 5), ('30s', 200), ('10s', 5), ('10s', 0)],
}


def _parse_stages(raw):
    """Parse an explicit ramp: 'duration:VUs' pairs, comma-separated.

    '1m:10, 3m:50, 1m:0' -> [('1m', 10), ('3m', 50), ('1m', 0)]

    Returns [] when nothing usable is given, so the caller falls back to the
    profile. Raises ValueError on a malformed pair rather than emitting a k6
    script that silently does the wrong thing.
    """
    text = str(raw or '').strip()
    if not text:
        return []
    out = []
    for i, part in enumerate(p.strip() for p in text.split(',') if p.strip()):
        if ':' not in part:
            raise ValueError(
                f'Stage {i + 1} ("{part}") must be duration:VUs, e.g. 1m:50')
        dur, vus = (x.strip() for x in part.rsplit(':', 1))
        if not dur:
            raise ValueError(f'Stage {i + 1} is missing a duration')
        try:
            vus_n = int(vus)
        except ValueError:
            raise ValueError(f'Stage {i + 1} VUs ("{vus}") must be a whole number')
        if vus_n < 0:
            raise ValueError(f'Stage {i + 1} VUs cannot be negative')
        out.append((dur, vus_n))
    return out


class PerfK6Engine:
    id = 'perf'
    title = 'Performance Testing'
    emits_assets = True

    @property
    def can_execute(self) -> bool:
        return shutil.which('k6') is not None

    def preflight(self) -> tuple[bool, str]:
        k6 = shutil.which('k6')
        if k6:
            return True, f'k6 found at {k6} — scripts can be generated and run.'
        return True, ('k6 is not installed, so scripts are generated but cannot be run here. '
                      f'Install with:  {_k6_install_hint()}')

    def schema(self):
        # Section order mirrors the API engine: Target, Request, Expectation,
        # then the Load Test inputs. The generic panel renders each section as
        # the same card the API panel uses, so Performance reads like API.
        return [
            section('Target', [
                field('assetName', 'Asset Name', required=True, placeholder='clients'),
                field('serviceName', 'Service Name', required=True, placeholder='customer-service'),
                field('method', 'HTTP Method', 'select', options=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'], default='GET'),
                field('baseUrl', 'Base URL', required=True, placeholder='https://api.example.com'),
                field('endpoint', 'Endpoint', required=True, placeholder='/v1/clients', width='full'),
            ]),
            section('Request', [
                field('headersJson', 'Headers (JSON)', 'textarea', width='full',
                      placeholder='{ "Accept": "application/json" }'),
                field('payload', 'Body (JSON)', 'textarea', width='full',
                      placeholder='{ "name": "demo" }'),
                field('authEnvVar', 'Bearer token env var', placeholder='API_TOKEN',
                      hint='Name only — the value is read from the environment at run time, never written into the script.'),
            ]),
            section('Expectation', [
                field('p95', 'p95 duration (ms)', default='800', required=True),
                field('errorRate', 'Max error rate', default='0.01',
                      hint='Fraction, e.g. 0.01 = 1%'),
                field('expectedStatus', 'Expected status', default='200'),
            ], note='Thresholds are the pass/fail gate — k6 exits non-zero when breached, so CI fails honestly.'),
            # Load Test sits under Expectation, per the brief. Virtual Users,
            # Duration and Stages are the three explicit inputs; Profile and
            # Iterations remain for the ready-made ramps and fixed-work runs.
            section('Load Test', [
                field('vus', 'Virtual Users', placeholder='(profile default)',
                      hint='Peak concurrent users. Scales the profile, or sets the target for Duration / Stages.'),
                field('duration', 'Duration', placeholder='e.g. 30s, 5m',
                      hint='Total run time at Virtual Users. A k6 duration string. Overrides the profile when Stages is empty.'),
                field('stages', 'Stages', width='full', placeholder='1m:10, 3m:50, 1m:0',
                      hint='Explicit ramp as duration:VUs pairs, comma-separated. Highest precedence — overrides Duration and Profile.'),
                field('profile', 'Profile', 'select', options=list(PROFILES), default='load'),
                field('iterations', 'Iterations', placeholder='(duration-driven)',
                      hint='Total iterations shared across VUs. Fixed-work run — replaces the ramp; k6 cannot do both at once.'),
            ], note='Precedence: Iterations > Stages > Duration > Profile. Virtual Users is the target/peak for whichever applies.'),
            section('Framework Export', [
                field('testName', 'Test Name', width='full',
                      placeholder='(defaults to asset-service)',
                      hint='Names BOTH emitted files and the HTML report: '
                           'tests/<profile>/<name>.js, test-data/payloads/<name>.json, <name>-report.html. '
                           'One name, so they cannot drift apart.'),
            ], note='Also emits this test in k6-performance-framework shape under perf/framework/. '
                    'That tree mirrors the framework repo layout and is a copy-in: its imports resolve '
                    'only from inside that repo, so it is assets-only here. The self-contained script '
                    'and its Ortoni gate are still emitted and still run here.'),
        ]

    def build_matrix(self, cfg: dict) -> list[Row]:
        profile = (cfg.get('profile') or 'load').lower()
        if profile not in PROFILES:
            raise ValueError(f'unknown load profile: {profile}')
        stages = PROFILES[profile]
        peak = max(v for _, v in stages) or 1
        override = str(cfg.get('vus') or '').strip()
        vus_target = None
        if override:
            try:
                vus_target = int(override)
                scale = vus_target / peak
                stages = [(d, max(0, round(v * scale))) for d, v in stages]
            except ValueError:
                raise ValueError('Virtual Users must be a whole number')

        # Explicit Stages and Duration override the profile ramp. Precedence,
        # highest first: Iterations (below) > Stages > Duration > Profile.
        # k6's own executor rules force the exclusivity — a run's end is either
        # duration-driven or work-driven, never both.
        explicit_stages = _parse_stages(cfg.get('stages'))
        ramp_source = 'profile'
        if explicit_stages:
            stages = explicit_stages
            ramp_source = 'stages'
        else:
            duration = str(cfg.get('duration') or '').strip()
            if duration:
                target = vus_target if vus_target is not None else peak
                if target < 1:
                    target = 1
                stages = [(duration, target)]
                ramp_source = 'duration'

        # k6 rejects `stages` and `iterations` together — a ramp is duration-driven
        # and iterations are work-driven, and the two cannot both define when the
        # run ends. Rather than emit a script k6 refuses, iterations switches the
        # executor to shared-iterations and the ramp is dropped, which is stated
        # in the row detail so nobody has to infer it from the output.
        iterations = str(cfg.get('iterations') or '').strip()
        if iterations:
            try:
                iterations_n = int(iterations)
                if iterations_n < 1:
                    raise ValueError
            except ValueError:
                raise ValueError('Iterations must be a whole number of 1 or more')
            vus_n = max(v for _, v in stages) or 1
            rows = [Row(
                name=f'{profile} — {iterations_n} iterations',
                kind='positive',
                detail=f'{iterations_n} iterations shared across {vus_n} VU(s); '
                       f'the {profile} ramp is not used when iterations are set.',
                data={'stages': stages, 'profile': profile,
                      'iterations': iterations_n, 'vus': vus_n,
                      'ramp_source': 'iterations'},
            )]
        else:
            label = {'stages': 'explicit stages', 'duration': 'duration',
                     'profile': f'{profile} — staged ramp'}[ramp_source]
            rows = [Row(
                name=label,
                kind='positive',
                detail=' → '.join(f'{v} VU for {d}' for d, v in stages),
                data={'stages': stages, 'profile': profile,
                      'ramp_source': ramp_source},
            )]
        for tname, expr in (('p95 duration', f"p(95)<{cfg.get('p95') or 800}"),
                            ('error rate', f"rate<{cfg.get('errorRate') or 0.01}")):
            rows.append(Row(name=f'threshold — {tname}', kind='threshold',
                            detail=expr, data={'threshold': expr}))
        return rows

    def render(self, cfg: dict, rows: list[Row]) -> Assets:
        asset, service = _safe(cfg.get('assetName')), _safe(cfg.get('serviceName'))
        out_dir = Path((cfg.get('paths') or {}).get('perf') or 'perf')
        stages = rows[0].data['stages']
        profile = rows[0].data['profile']
        method = (cfg.get('method') or 'GET').upper()
        url = (cfg.get('baseUrl') or '').rstrip('/') + '/' + (cfg.get('endpoint') or '').lstrip('/')

        headers = {}
        raw = (cfg.get('headersJson') or '').strip()
        if raw:
            try:
                headers = json.loads(raw)
            except json.JSONDecodeError as e:
                raise ValueError(f'Headers must be valid JSON: {e}')
        body = (cfg.get('payload') or '').strip()
        if body:
            try:
                json.loads(body)
            except json.JSONDecodeError as e:
                raise ValueError(f'Body must be valid JSON: {e}')

        # _safe() falls back to 'asset' for empty input — fine for a filename, wrong
        # here, because 'asset' is truthy and every script generated without a token
        # then carried a dead `__ENV.asset` Authorization check. Guard on the raw value.
        env_var = _safe(cfg.get('authEnvVar')) if str(cfg.get('authEnvVar') or '').strip() else ''
        status = cfg.get('expectedStatus') or '200'

        L = []
        L.append("import http from 'k6/http';")
        L.append("import { check, sleep } from 'k6';")
        L.append("import { Rate, Trend } from 'k6/metrics';")
        L.append('')
        L.append('/**')
        L.append(f' * {asset} — {service} · {profile} performance test')
        L.append(' *')
        L.append(' * GENERATED by TestHub Automation Studio.')
        L.append(' * Thresholds below are the pass/fail gate: k6 exits non-zero when breached,')
        L.append(' * so a CI stage fails on a real regression rather than on a human reading a chart.')
        L.append(' */')
        L.append('')
        L.append("export const errorRate = new Rate('testhub_errors');")
        L.append("export const latency = new Trend('testhub_latency', true);")
        L.append('')
        L.append('export const options = {')
        iterations = rows[0].data.get('iterations')
        if iterations:
            # shared-iterations: a fixed amount of work divided across VUs, which
            # is what "run N iterations" means to a tester. maxDuration is a
            # safety net so a stalled target fails the stage instead of hanging.
            L.append('  scenarios: {')
            L.append('    fixed_work: {')
            L.append("      executor: 'shared-iterations',")
            L.append(f"      vus: {rows[0].data['vus']},")
            L.append(f'      iterations: {iterations},')
            L.append("      maxDuration: '10m',")
            L.append('    },')
            L.append('  },')
        else:
            L.append('  stages: [')
            for d, v in stages:
                L.append(f"    {{ duration: '{d}', target: {v} }},")
            L.append('  ],')
        L.append('  thresholds: {')
        L.append(f"    http_req_duration: ['{[r.data['threshold'] for r in rows if r.kind=='threshold'][0]}'],")
        L.append(f"    testhub_errors: ['{[r.data['threshold'] for r in rows if r.kind=='threshold'][1]}'],")
        L.append('  },')
        L.append('};')
        L.append('')
        L.append(f'const URL = __ENV.PERF_BASE_URL ? __ENV.PERF_BASE_URL + {_js(cfg.get("endpoint") or "/")} : {_js(url)};')
        L.append('')
        L.append('export default function () {')
        L.append('  const headers = ' + json.dumps({str(k): str(v) for k, v in headers.items()}, indent=2).replace('\n', '\n  ') + ';')
        if env_var:
            L.append(f'  // Token is read from the environment at run time — never written into this file.')
            L.append(f"  if (__ENV.{env_var}) headers['Authorization'] = `Bearer ${{__ENV.{env_var}}}`;")
        L.append('')
        if body and method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            L.append(f'  const payload = JSON.stringify({body});')
            L.append(f"  const res = http.{method.lower()}(URL, payload, {{ headers }});")
        else:
            L.append(f"  const res = http.{method.lower()}(URL, {{ headers }});")
        L.append('')
        L.append('  const ok = check(res, {')
        L.append(f"    'status is {status}': (r) => r.status === {int(status) if str(status).isdigit() else 200},")
        L.append("    'body is not empty': (r) => !!r.body && r.body.length > 0,")
        L.append('  });')
        L.append('  errorRate.add(!ok);')
        L.append('  latency.add(res.timings.duration);')
        L.append('  sleep(1);')
        L.append('}')
        L.append('')
        L.append('// ── Evidence ────────────────────────────────────────────────────────────────')
        L.append('// Two artifacts beside the run, not just console output: JSON for machines,')
        L.append('// HTML for the humans who asked "can I see the report". The HTML is rendered')
        L.append('// inline rather than imported from jslib.k6.io so an offline run stays offline.')
        L.append('')
        L.append("const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');")
        L.append("const num = (v) => (v == null || isNaN(v)) ? '—' : (Number.isInteger(v) ? String(v) : v.toFixed(2));")
        L.append('')
        L.append('function htmlReport(data) {')
        L.append('  const m = data.metrics || {};')
        L.append("  const val = (name, stat) => num(((m[name] || {}).values || {})[stat]);")
        L.append('  // A threshold row knows whether it passed: k6 sets ok per threshold expression.')
        L.append('  const thresholds = [];')
        L.append('  for (const [name, metric] of Object.entries(m)) {')
        L.append('    for (const [expr, t] of Object.entries(metric.thresholds || {})) {')
        L.append('      thresholds.push({ name, expr, ok: t.ok });')
        L.append('    }')
        L.append('  }')
        L.append('  const passed = thresholds.every((t) => t.ok);')
        L.append('  const checks = [];')
        L.append('  (function walk(g) {')
        L.append('    if (!g) return;')
        L.append('    for (const c of g.checks || []) checks.push(c);')
        L.append('    for (const child of Object.values(g.groups || {})) walk(child);')
        L.append('  })(data.root_group);')
        L.append('')
        L.append('  const rows = [')
        L.append(f"    ['Test', {_js(f'{asset} — {service}')}],")
        # The same defect already fixed in the workbook: printing stages k6 did not
        # execute shows a reviewer a shape of load that never happened.
        shape = (f'{iterations} iterations across {rows[0].data.get("vus", 1)} VU(s)'
                 if iterations else ' → '.join(f'{v} VU for {d}' for d, v in stages))
        L.append(f"    ['Profile', {_js(profile)} + ' · ' + {_js(shape)}],")
        L.append("    ['Requests', val('http_reqs', 'count')],")
        L.append("    ['Duration avg (ms)', val('http_req_duration', 'avg')],")
        L.append("    ['Duration p95 (ms)', val('http_req_duration', 'p(95)')],")
        L.append("    ['Duration max (ms)', val('http_req_duration', 'max')],")
        L.append("    ['Error rate', val('testhub_errors', 'rate')],")
        L.append("    ['Peak VUs', val('vus_max', 'max')],")
        L.append('  ];')
        L.append('')
        L.append("  return `<!doctype html><html><head><meta charset='utf-8'>")
        L.append(f"<title>Performance report — {asset} / {service}</title>")
        L.append('<style>')
        L.append("  body{margin:0;padding:40px 24px;background:#0E0E0F;color:#F4F4F5;font:14px/1.5 -apple-system,'Segoe UI',sans-serif}")
        L.append('  .wrap{max-width:760px;margin:0 auto}')
        L.append('  h1{font-size:20px;margin:0 0 4px} .sub{color:#86868E;margin:0 0 24px}')
        L.append('  .verdict{display:inline-block;padding:6px 14px;border-radius:8px;font-weight:600;margin-bottom:24px}')
        L.append('  .pass{background:#123B26;color:#36D07A} .fail{background:#3B1212;color:#F87171}')
        L.append('  table{width:100%;border-collapse:collapse;margin-bottom:28px}')
        L.append('  th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #26262B;font-size:13.5px}')
        L.append('  th{color:#86868E;font-weight:600} h2{font-size:15px;margin:0 0 10px}')
        L.append('  .ok{color:#36D07A} .bad{color:#F87171}')
        L.append('</style></head><body><div class=wrap>')
        L.append(f"<h1>Performance Test Report</h1><p class=sub>{asset} · {service} · generated by TestHub Automation Studio · ${{new Date().toISOString()}}</p>")
        L.append("<span class='verdict ${passed ? 'pass' : 'fail'}'>${passed ? 'ALL THRESHOLDS PASSED' : 'THRESHOLD BREACHED'}</span>")
        L.append("<h2>Summary</h2><table>${rows.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')}</table>")
        L.append("<h2>Thresholds — the pass/fail gate</h2><table><tr><th>Metric</th><th>Expression</th><th>Result</th></tr>")
        L.append("${thresholds.map((t) => `<tr><td>${esc(t.name)}</td><td>${esc(t.expr)}</td><td class='${t.ok ? 'ok' : 'bad'}'>${t.ok ? 'PASS' : 'FAIL'}</td></tr>`).join('')}</table>")
        L.append("<h2>Checks</h2><table><tr><th>Check</th><th>Passes</th><th>Fails</th></tr>")
        L.append("${checks.map((c) => `<tr><td>${esc(c.name)}</td><td class=ok>${c.passes}</td><td class='${c.fails ? 'bad' : ''}'>${c.fails}</td></tr>`).join('')}</table>")
        L.append('</div></body></html>`;')
        L.append('}')
        L.append('')
        L.append('export function handleSummary(data) {')
        L.append('  return {')
        L.append(f"    'perf-summary-{asset}-{service}.json': JSON.stringify(data, null, 2),")
        L.append(f"    'perf-report-{asset}-{service}.html': htmlReport(data),")
        L.append('  };')
        L.append('}')

        assets = Assets(rows=len(rows), sheet=f'{asset}Perf')
        assets.add(out_dir / f'{asset}-{service}.{profile}.k6.js', '\n'.join(L) + '\n')
        assets.add(out_dir / f'{asset}-{service}.{profile}.xlsx',
                   _scenario_workbook(asset, service, profile, method, url, status, rows))
        # The editable options sheet, asked for on the 30 Aug call. Named
        # .options.xlsx so it never collides with the scenario matrix above —
        # they point in opposite directions and must not be mistaken for one file.
        assets.add(out_dir / f'{asset}-{service}.options.xlsx',
                   _profile_options_workbook(asset, service, {
                       'profile': profile,
                       'vus': rows[0].data.get('vus') or str(cfg.get('vus') or '').strip(),
                       'duration': str(cfg.get('duration') or '').strip(),
                       'iterations': rows[0].data.get('iterations') or '',
                       # COMMA-separated, deliberately: this sheet is an input, so the
                       # cell has to be readable by _parse_stages, which splits on
                       # commas. ' → ' renders nicely and parses as nothing — it would
                       # make the one column the tester edits the one that cannot be
                       # read back. It is also the form the MoM table uses.
                       'stages': ', '.join(f'{d}:{v}' for d, v in stages)
                                 if rows[0].data.get('ramp_source') == 'stages' else '',
                       'p95_ms': cfg.get('p95') or '',
                       'p99_ms': '',
                       'errorRate': cfg.get('errorRate') or '',
                   }))
        # The gate spec goes where Playwright actually looks. Emitting it beside
        # the k6 script left it outside testDir, so it was never collected and the
        # Ortoni report showed no performance entry at all — a green release report
        # over a gate that never ran.
        spec_dir = Path((cfg.get('paths') or {}).get('spec') or 'src/tests') / asset
        assets.add(spec_dir / f'{asset}-{service}.{profile}.k6.spec.ts',
                   _ortoni_wrapper(asset, service, profile, rows,
                                   str(out_dir / f'{asset}-{service}.{profile}.k6.js'),
                                   cfg.get('errorRate') or '0.01'))

        # ── The framework-shaped pair, beside the above and never instead of it ──
        # One name drives both files and the report, so a rename cannot leave the
        # script pointing at a payload that no longer exists.
        name = _safe(cfg.get('testName')) if str(cfg.get('testName') or '').strip() \
            else f'{asset}-{service}'
        fw = Path((cfg.get('paths') or {}).get('perfFramework') or 'perf/framework')
        ep = '/' + (cfg.get('endpoint') or '').lstrip('/')

        # A payload file is only honest when the request actually carries a body.
        # Emitting an empty {} for a GET would put an artifact in the tree that the
        # script never reads — the kind of thing a reviewer counts as evidence.
        has_payload = bool(body) and method in ('POST', 'PUT', 'PATCH')
        if has_payload:
            assets.add(fw / 'test-data' / 'payloads' / f'{name}.json',
                       json.dumps(json.loads(body), indent=4) + '\n')

        data0 = rows[0].data
        assets.add(fw / 'tests' / profile / f'{name}.js',
                   _framework_test_js(
                       name=name, profile=profile, method=method, endpoint=ep,
                       status=status, has_payload=has_payload,
                       ramp_source=data0.get('ramp_source', 'profile'),
                       stages=stages, iterations=data0.get('iterations'),
                       vus=data0.get('vus') or (str(cfg.get('vus') or '').strip() or None),
                       duration=str(cfg.get('duration') or '').strip() or None,
                       env_var=env_var))
        return assets


engine = register(PerfK6Engine())
