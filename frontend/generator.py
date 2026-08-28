"""
TestHub Automation Studio — backend asset generator.

Given the form data captured by the frontend, writes four assets into the
user-configured paths (never duplicating files or folders — existing files
are overwritten in place, existing folders are reused):

  1. <requestPayload>/<Asset>/<Service>.data.ts   — dynamic payload builder
  2. <tests>/<Asset>/<Service>.test.ts            — Playwright excel-driven spec
  3. <excel>/<Asset>.xlsx  (sheet = <Service>)    — governed scenario matrix
  4. <json>/<Asset>/<Service>.json                — expected response body

Generic by design: any payload fields, any service/asset name, GET with a
body OR with query params, duplicated field names renamed Field, Field_1 ...
consistently across the excel sheet and the .data.ts.
"""

import json
import re
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

# ─────────────────────────────── helpers ───────────────────────────────

def _pascal(s: str) -> str:
    parts = re.split(r'[^A-Za-z0-9]+', s or '')
    return ''.join(p[:1].upper() + p[1:] for p in parts if p) or 'Service'

def _camel(s: str) -> str:
    p = _pascal(s)
    return p[:1].lower() + p[1:]

def _safe_name(s: str) -> str:
    """Filesystem-safe folder / file stem."""
    return re.sub(r'[^A-Za-z0-9._ -]+', '-', (s or '').strip()).strip('-') or 'asset'

def lenient_json_parse(text: str):
    """
    Accepts strict JSON *and* JS-style objects like { name: 'morpheus' }.
    Preserves duplicate keys by renaming: Field, Field_1, Field_2 ...
    Returns (ordered list of (unique_key, value), original_key_map) or None.
    original_key_map maps unique_key -> the key as typed by the user.
    """
    if not text or not text.strip():
        return None
    t = text.strip()
    # normalise JS-ish syntax → JSON
    t = re.sub(r"'([^'\\]*)'", r'"\1"', t)                       # single → double quotes
    t = re.sub(r'([{,]\s*)([A-Za-z_$][A-Za-z0-9_$]*)\s*:', r'\1"\2":', t)  # bare keys
    t = re.sub(r',\s*([}\]])', r'\1', t)                          # trailing commas

    pairs_out, orig_map = [], {}

    def hook(pairs):
        # only apply dedup at the top level; nested objects come through as dicts
        return dict(pairs) if pairs_out else _dedup(pairs)

    def _dedup(pairs):
        seen = {}
        for k, v in pairs:
            if k in seen:
                seen[k] += 1
                uk = f"{k}_{seen[k]}"
            else:
                seen[k] = 0
                uk = k
            pairs_out.append((uk, v))
            orig_map[uk] = k
        return dict(pairs_out)

    try:
        parsed = json.loads(t, object_pairs_hook=hook)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    if not pairs_out:  # top level was empty object
        return [], {}
    return pairs_out, orig_map


def _cell(v):
    if v is None:
        return ''
    if isinstance(v, (dict, list)):
        return json.dumps(v)
    return v

# ───────────────────────── scenario matrix ─────────────────────────

INVALID_ACCEPTS = [
    ('Invalid Header XML',  'application/xml'),
    ('Invalid Header HTML', 'text/html'),
    ('Invalid Header TEXT', 'text/plain'),
    ('Invalid Header PNG',  'image/png'),
    ('Invalid Header PDF',  'application/pdf'),
]

UNSUPPORTED = [('GET', '200'), ('PUT', '200'), ('PATCH', '200'),
               ('DELETE', '204'), ('OPTIONS', '204'), ('HEAD', '200')]


def build_matrix(cfg, fields, create_method):
    """Returns (columns, rows) for the excel sheet, mirroring the governed matrix."""
    method     = (cfg.get('method') or 'GET').upper()
    endpoint   = cfg.get('endpoint') or '/'
    status     = str(cfg.get('expectedStatus') or '200')
    auth       = cfg.get('authType') or 'apikey'
    ct         = cfg.get('contentType') or 'application/json'
    accept     = cfg.get('accept') or 'application/json'
    svc        = cfg.get('serviceName') or 'service'
    expected_file = cfg.get('expectedFileRel') or ''
    contract      = cfg.get('contractRel') or ''
    has_params    = bool(cfg.get('params'))
    has_body      = bool(fields)

    field_cols = [k for k, _ in fields]
    cols = ['TestName', 'Method', 'Endpoint', 'PayloadMethod'] + field_cols
    if has_params:
        cols.append('Params')
    cols += ['ExpectedStatus', 'ExpectedFile', 'Contract', 'authType', 'ContentType', 'Accept']

    base_vals = {k: _cell(v) for k, v in fields}
    params_json = json.dumps(cfg.get('params')) if has_params else None

    def row(test, m=method, ep=endpoint, pm=create_method, vals=None,
            st=status, ef='', ctr='', c_type=ct, acc=accept):
        r = {'TestName': test, 'Method': m, 'Endpoint': ep, 'PayloadMethod': pm,
             'ExpectedStatus': st, 'ExpectedFile': ef, 'Contract': ctr,
             'authType': auth, 'ContentType': c_type, 'Accept': acc}
        for k in field_cols:
            r[k] = (vals or base_vals).get(k, '')
        if has_params:
            r['Params'] = params_json
        return r

    rows = [row(f'{_pascal(svc)} Happy Path', ef=expected_file, ctr=contract)]

    if not cfg.get('negative'):
        return cols, rows

    if has_body:
        rows.append(row('Mandatory Only', pm='mandatoryOnly'))
        rows.append(row('Empty Payload', pm='emptyPayload'))
        for k in field_cols:                       # missing each field
            vals = dict(base_vals); vals[k] = ''
            rows.append(row(f'Missing {_pascal(k)}', pm='missingField', vals=vals))
        for k in field_cols:                       # invalid each field
            vals = dict(base_vals); vals[k] = 'defect'
            rows.append(row(f'Invalid {_pascal(k)}', pm='invalidField', vals=vals))
        rows.append(row('Invalid JSON', pm='invalidJson', st='400'))

    rows.append(row('Invalid Endpoint', ep='/invalid' + endpoint, st='404'))

    for m, st in UNSUPPORTED:
        if m != method:
            rows.append(row(f'Unsupported {m}', m=m, st=st))

    for name, acc in INVALID_ACCEPTS:
        rows.append(row(name, acc=acc))
    rows.append(row('Invalid Content Type', c_type='defect'))
    return cols, rows

# ───────────────────────── file writers ─────────────────────────

def write_excel(path: Path, sheet: str, cols, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = (sheet or 'Sheet1')[:31]
    ws.append(cols)
    hdr = Font(bold=True, color='FFFFFF')
    fill = PatternFill('solid', fgColor='FF6A1A')
    for c in ws[1]:
        c.font, c.fill = hdr, fill
    for r in rows:
        ws.append([r.get(c, '') for c in cols])
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(14, min(38, len(c) + 6))
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def render_data_ts(cfg, fields, create_method) -> str:
    cls = _pascal(cfg.get('serviceName') or cfg.get('assetName'))
    has_body = bool(fields)
    lines_payload = '\n'.join(f"            {k}: data.{k}," for k, _ in fields).rstrip(',')
    keys_arr = ', '.join(f"'{k}'" for k, _ in fields)
    mandatory = cfg.get('mandatoryFields') or [k for k, _ in fields]
    lines_mand = '\n'.join(f"            {k}: data.{k}," for k in mandatory if any(k == fk for fk, _ in fields)).rstrip(',')
    raw_invalid = json.dumps({(fields[0][0] if fields else 'field'): 'value'})[:-1]  # broken JSON on purpose

    params_method = ''
    if cfg.get('params'):
        params_method = f'''
    /** Query params for {(cfg.get('method') or 'GET').upper()} services that use params instead of a body. */
    async params(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {{
        const data = await this.getData(excelName, sheetName, testName);
        return data.Params ? JSON.parse(data.Params) : {{}};
    }}
'''

    if not has_body:
        return f'''import {{ readTestDataFromExcel }} from '../../utils/excelUtils';

type ExcelTestData = Record<string, any>;

/**
 * {cls} — generated by TestHub Automation Studio.
 * This service carries no request body ({(cfg.get('method') or 'GET').upper()});
 * params (if any) are read from the excel Params column.
 */
export default class {cls} {{
    private async getData(excelName: string, sheetName: string, testName: string): Promise<ExcelTestData> {{
        return await readTestDataFromExcel(excelName, sheetName, testName);
    }}
{params_method}
    async build(_excelName: string, _sheetName: string, _testName: string, _payloadMethod: string): Promise<any> {{
        return undefined; // no request payload for this service
    }}
}}
'''

    return f'''import {{ readTestDataFromExcel }} from '../../utils/excelUtils';

type ExcelTestData = Record<string, any>;

const FIELDS = [{keys_arr}];

export default class {cls} {{
    private async getData(excelName: string, sheetName: string, testName: string): Promise<ExcelTestData> {{
        return await readTestDataFromExcel(excelName, sheetName, testName);
    }}

    async {create_method}(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {{
        const data = await this.getData(excelName, sheetName, testName);
        return {{
{lines_payload}
        }};
    }}

    async mandatoryOnly(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {{
        const data = await this.getData(excelName, sheetName, testName);
        return {{
{lines_mand}
        }};
    }}

    async emptyPayload(): Promise<Record<string, any>> {{
        return {{}};
    }}

    async missingField(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {{
        const data = await this.getData(excelName, sheetName, testName);
        const payload: Record<string, any> = {{}};
        for (const f of FIELDS) {{
            // a blank excel cell means the field is intentionally missing for this row
            if (data[f] !== undefined && data[f] !== null && data[f] !== '') payload[f] = data[f];
        }}
        if (data.MissingField) delete payload[data.MissingField];
        return payload;
    }}

    async invalidField(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {{
        const data = await this.getData(excelName, sheetName, testName);
        const payload: Record<string, any> = {{}};
        for (const f of FIELDS) payload[f] = data[f];
        if (data.InvalidField) payload[data.InvalidField] = data.InvalidValue ?? 'defect';
        return payload;
    }}

    async invalidJson(): Promise<string> {{
        return `{raw_invalid}
        `;
    }}
{params_method}
    async build(excelName: string, sheetName: string, testName: string, payloadMethod: string): Promise<any> {{
        switch (payloadMethod) {{
            case '{create_method}':
                return await this.{create_method}(excelName, sheetName, testName);
            case 'mandatoryOnly':
                return await this.mandatoryOnly(excelName, sheetName, testName);
            case 'emptyPayload':
                return await this.emptyPayload();
            case 'missingField':
                return await this.missingField(excelName, sheetName, testName);
            case 'invalidField':
                return await this.invalidField(excelName, sheetName, testName);
            case 'invalidJson':
                return await this.invalidJson();
            default:
                throw new Error(`Unknown Payload Method : ${{payloadMethod}}`);
        }}
    }}
}}
'''


def render_test_ts(cfg, asset_dir: str, service: str, excel_name: str, has_body: bool, has_params: bool) -> str:
    cls = _pascal(service)
    inst = _camel(service)
    tag = _pascal(cfg.get('assetName') or 'Suite')
    params_block = ''
    if has_params:
        params_block = '''
                //--------------------------------------------
                // Query Params (GET-style services)
                //--------------------------------------------
                const queryParams = row.Params ? JSON.parse(row.Params) : undefined;
'''
    params_arg = '\n                        params: queryParams,' if has_params else ''
    return f'''import {{ test, expect }} from '@playwright/test';
import path from 'path';
import fs from 'fs';

import {cls} from '../../requestPayload/{asset_dir}/{service}.data';
import {{ Config }} from '../../../config/config';
import {{ APIClient }} from '../../client/apiClient';
import {{ loadExcel }} from '../../utils/excelUtils';
import {{ RequestBuilder }} from '../../utils/requestBuilder';
import {{ SmartComparator }} from '../../utils/smartComparator';
import {{ ContractValidator }} from '../../validators/contractValidator';
import {{ ResponseValidator }} from '../../utils/responseValidator';
import {{ ReportHelper }} from '../../utils/reportHelper';
import {{ ContextStore }} from '../../utils/contextStore';
import {{ AuthStrategyResolver }} from '../../auth/AuthStrategyResolver';
import {{ HealMode }} from '../../utils/healMode';

const excelName = '{excel_name}';
const sheetName = '{service}';
const {inst} = new {cls}();
const testData = loadExcel(excelName, sheetName);
test.describe.configure({{ mode: 'serial' }});

test.describe('{tag} Excel Driven API Tests', () => {{
    for (const [index, row] of testData.entries()) {{
        test(`'@{tag}_API @regression' [${{index + 1}}] ${{row.Method}} ${{row.Endpoint}} — ${{row.TestName}}`, async ({{}}, testInfo) => {{
                //--------------------------------------------
                // Smart Run verify pass: rows flagged as open
                // defects (HTTP 5xx on a non-proxy endpoint) are
                // excluded here; their evidence lives in the
                // defect report produced by the heal step.
                //--------------------------------------------
                const defect = HealMode.openDefect(`${{sheetName}}::${{row.TestName}}`);
                if (defect) {{
                    testInfo.annotations.push({{
                        type: 'Defect',
                        description: `${{defect.id}} — HTTP ${{defect.status}} on ${{row.Method}} ${{row.Endpoint}}. See the defect report.`
                    }});
                }}
                test.skip(!!defect, defect
                    ? `Open defect ${{defect.id}} (HTTP ${{defect.status}}) — excluded from evidence run`
                    : '');

                const client = new APIClient();
                await client.init();
                //--------------------------------------------
                // Base URL
                //--------------------------------------------
                const baseUrl = Config.getServiceUrl(row.service);
                //--------------------------------------------
                // Authentication
                //--------------------------------------------
                const auth = AuthStrategyResolver.resolve(row.authType);
                //--------------------------------------------
                // Build Payload (undefined for no-body services)
                //--------------------------------------------
                const requestBody = await {inst}.build(excelName, sheetName, row.TestName, row.PayloadMethod);
{params_block}
                const request = await RequestBuilder.build(
                    {{
                        method: row.Method,
                        endpoint: row.Endpoint,
                        expectedStatus: row.ExpectedStatus,
                        headers: {{
                            "Content-Type": row.ContentType,
                            "Accept": row.Accept
                        }},
                        requestBody,{params_arg}
                        authType: row.authType
                    }},
                    baseUrl,
                    auth
                );
                ReportHelper.attachRequest(testInfo, request);
                //--------------------------------------------
                // Execute Request
                //--------------------------------------------
                const response = await client.send(request);
                const status = response.status();
                const body = status === 204 ? null : await response.json();

                ReportHelper.attachResponse(testInfo, status, body);
                //--------------------------------------------
                // Validate Status
                //--------------------------------------------
                const expectedStatus = Number(row.expected?.status ?? row.ExpectedStatus);
                // Smart Run capture pass: record the ACTUAL status + full
                // evidence instead of asserting. The accept/defect decision
                // is made by the Studio heal step (proxy URL: any status;
                // non-proxy: < 500; >= 500 becomes a defect).
                const healCapture = HealMode.capturing();
                if (healCapture) {{
                    HealMode.record({{
                        suite:          '{asset_dir}/{service}',
                        excelName,
                        sheetName,
                        rowIndex:       index,
                        rowName:        row.TestName,
                        method:         row.Method,
                        endpoint:       row.Endpoint,
                        resolvedUrl:    request.url,
                        proxy:          HealMode.isProxyUrl(request.url),
                        expectedStatus,
                        actualStatus:   status,
                        elapsedMs:      response.elapsedMs,
                        requestHeaders: HealMode.redactHeaders(request.headers),
                        requestBody:    request.body,
                        responseBody:   body,
                        environment:    HealMode.environment(),
                        capturedAt:     new Date().toISOString()
                    }});
                    testInfo.annotations.push({{
                        type: 'Heal',
                        description: `captured: expected ${{expectedStatus}}, actual ${{status}}`
                            + (HealMode.isProxyUrl(request.url) ? ' (proxy endpoint)' : '')
                    }});
                }} else {{
                    expect(status, `Expected ${{expectedStatus}} but got ${{status}}`).toBe(expectedStatus);
                }}
                //--------------------------------------------
                // Validate Response Time
                //--------------------------------------------
                if (!healCapture && row.expected?.maxResponseMs !== undefined) {{
                    expect(response.elapsedMs).toBeLessThanOrEqual(row.expected.maxResponseMs);
                }}
                //--------------------------------------------
                // Response Validator
                //--------------------------------------------
                if (!healCapture) {{
                    await ResponseValidator.validate(response, {{
                        status: Number(row.ExpectedStatus),
                        file: row.ExpectedFile
                    }});
                }}
                //--------------------------------------------
                // Smart Comparator
                //--------------------------------------------
                if (!healCapture && body && row.ExpectedFile) {{
                    const expectedFile = path.join(process.cwd(), row.ExpectedFile);
                    if (fs.existsSync(expectedFile)) {{
                        const expected = JSON.parse(fs.readFileSync(expectedFile, 'utf8'));
                        SmartComparator.compare(body, expected);
                    }}
                }}
                //--------------------------------------------
                // Contract Validation
                //--------------------------------------------
                if (!healCapture && body && row.ContractFile) {{
                    try {{
                        await ContractValidator.validate(row.ContractFile, row.Endpoint, row.Method, status, body);
                    }} catch (err: any) {{
                        if (err.message?.startsWith('No schema found')) {{
                            testInfo.annotations.push({{
                                type: 'Schema',
                                description: `No schema found for ${{row.Method}} ${{row.Endpoint}}`
                            }});
                        }} else {{
                            throw err;
                        }}
                    }}
                }}
                //--------------------------------------------
                // Extract Context
                //--------------------------------------------
                if (body && row.extractField && row.injectAs) {{
                    const value = ContextStore.extract(body, row.extractField);
                    if (value !== undefined && value !== null) ContextStore.set(row.injectAs, value);
                }}
                //--------------------------------------------
                // Cleanup
                //--------------------------------------------
                if (row.cleanupEndpoint) {{
                    const cleanupRequest = await RequestBuilder.build(
                        {{
                            endpoint: row.cleanupEndpoint,
                            method: row.cleanupMethod ?? 'DELETE',
                            headers: row.headers,
                            requestBody: undefined
                        }},
                        baseUrl,
                        auth
                    );
                    await client.send(cleanupRequest);
                }}
                //--------------------------------------------
                // Governed negative-matrix assertions
                //--------------------------------------------
                if (!healCapture && ['invalidJson', 'emptyPayload', 'missingMandatory', 'missingField', 'invalidField'].includes(row.PayloadMethod)) {{
                    expect(status).toBe(Number(row.ExpectedStatus));
                }}

                const acceptHeader = row.headers?.Accept ?? row.headers?.accept ?? row.Accept;
                const invalidAcceptHeaders = ['application/xml', 'text/html', 'text/plain', 'image/png', 'application/pdf'];
                if (!healCapture && acceptHeader && invalidAcceptHeaders.includes(acceptHeader)) {{
                    expect(status).toBe(Number(row.ExpectedStatus));
                }}

                if (!healCapture && ['OPTIONS', 'HEAD', 'TRACE'].includes(row.Method.toUpperCase())) {{
                    expect(status).toBe(Number(row.ExpectedStatus));
                }}

                if (!healCapture && (row.Endpoint.includes('invalid') || row.Endpoint.includes('notfound') || row.Endpoint.includes('404'))) {{
                    expect(status).toBe(404);
                }}
            }});
    }}
}});
'''

# ───────────────────────── main entry ─────────────────────────

def generate(payload: dict) -> dict:
    """
    payload: everything the frontend sends — form fields + paths.
    Writes assets to disk. Returns manifest of written files.
    """
    asset   = _safe_name(payload.get('assetName'))
    service = _safe_name(payload.get('serviceName'))
    method  = (payload.get('method') or 'GET').upper()

    paths = payload.get('paths') or {}
    p_req  = Path(paths.get('request')  or 'src/requestPayload')
    p_test = Path(paths.get('spec')     or 'src/tests')
    p_xls  = Path(paths.get('excel')    or 'test-data/excel')
    p_resp = Path(paths.get('response') or 'test-data/json')

    # payload fields — lenient parse, duplicate keys renamed Field, Field_1 …
    fields, params = [], None
    body_methods = {'POST', 'PUT', 'PATCH', 'DELETE'}
    raw_payload = payload.get('requestPayload') or ''
    parsed = lenient_json_parse(raw_payload)
    if parsed:
        pairs, _orig = parsed
        if method in body_methods or payload.get('getBody'):
            fields = pairs                      # GET-with-body supported
        else:
            params = dict(pairs)               # GET without body → params

    # explicit params field (if the frontend sends one) wins for GET
    if payload.get('queryParams'):
        qp = lenient_json_parse(payload['queryParams'])
        if qp:
            params = dict(qp[0])

    create_method = 'create' + _pascal(service)

    expected_json_raw = payload.get('expectedResponse') or ''
    expected_parsed = None
    if expected_json_raw.strip():
        ep = lenient_json_parse(expected_json_raw)
        expected_parsed = dict(ep[0]) if ep else None

    resp_dir  = p_resp / asset
    resp_file = resp_dir / f'{service}.json'
    expected_rel = str(resp_file).replace('\\', '/') if expected_parsed is not None else ''

    cfg = {
        'assetName': asset,
        'serviceName': service,
        'method': method,
        'endpoint': payload.get('endpoint') or '/',
        'expectedStatus': payload.get('expectedStatus') or '200',
        'authType': payload.get('authType') or 'apikey',
        'contentType': (payload.get('headers') or {}).get('Content-Type')
                       or (payload.get('headers') or {}).get('ContentType')
                       or 'application/json',
        'accept': (payload.get('headers') or {}).get('Accept') or 'application/json',
        'negative': payload.get('negative', True),
        'params': params,
        'expectedFileRel': expected_rel,
        'contractRel': payload.get('contract') or '',
        'mandatoryFields': payload.get('mandatoryFields'),
    }

    written = []

    # 1 — request payload builder  <request>/<asset>/<service>.data.ts
    data_dir = p_req / asset
    data_dir.mkdir(parents=True, exist_ok=True)         # reuse, never duplicate
    data_file = data_dir / f'{service}.data.ts'
    data_file.write_text(render_data_ts(cfg, fields, create_method), encoding='utf-8')
    written.append(str(data_file))

    # 2 — test spec  <spec>/<asset>/<service>.test.ts
    test_dir = p_test / asset
    test_dir.mkdir(parents=True, exist_ok=True)
    test_file = test_dir / f'{service}.test.ts'
    test_file.write_text(
        render_test_ts(cfg, asset, service, f'{asset}.xlsx', bool(fields), bool(params)),
        encoding='utf-8')
    written.append(str(test_file))

    # 3 — excel matrix  <excel>/<asset>.xlsx, sheet <service>
    cols, rows = build_matrix(cfg, fields, create_method)
    xls_file = p_xls / f'{asset}.xlsx'
    write_excel(xls_file, service, cols, rows)
    written.append(str(xls_file))

    # 4 — expected response  <response>/<asset>/<service>.json
    if expected_parsed is not None:
        resp_dir.mkdir(parents=True, exist_ok=True)
        resp_file.write_text(json.dumps(expected_parsed, indent=4), encoding='utf-8')
        written.append(str(resp_file))

    return {'ok': True, 'files': written, 'rows': len(rows), 'sheet': service}
