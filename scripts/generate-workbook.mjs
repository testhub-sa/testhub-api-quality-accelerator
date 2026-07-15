#!/usr/bin/env node
/**
 * generate-workbook.mjs
 * ---------------------------------------------------------------
 * Auto-generates the Excel-driven test workbook for the
 * testhub-api-quality-accelerator, one sheet per user journey,
 * in the exact column schema the DataLoader expects.
 *
 * Inputs:
 *   --spec      OpenAPI 3.x file (yaml or json). Source of truth for
 *               endpoints, methods, status codes, request bodies, auth.
 *   --journeys  Journey config (json). Maps product -> journeys ->
 *               ordered steps. Each step references an operationId
 *               (or METHOD + path) and declares chaining/cleanup.
 *   --out       Output .xlsx path (default: crud-tests.generated.xlsx)
 *   --json-dir  Where expected-response JSON skeletons are written
 *               (default: test-data/json/generated)
 *   --auto      No journey config: derive one CRUD journey per
 *               resource straight from the spec.
 *
 * Column schema (order is load-bearing — matches the README):
 *   name | endpoint | method | expectedStatus | service | authType |
 *   headers | requestBodyFile | expectedFile | maxResponseMs |
 *   extractField | injectAs | cleanupEndpoint | cleanupMethod |
 *   contractFile
 * ---------------------------------------------------------------
 */
import fs from 'fs';
import path from 'path';
import * as XLSX from 'xlsx';
import * as yaml from 'js-yaml';

const COLUMNS = [
  'name', 'endpoint', 'method', 'expectedStatus', 'service', 'authType',
  'headers', 'requestBodyFile', 'expectedFile', 'maxResponseMs',
  'extractField', 'injectAs', 'cleanupEndpoint', 'cleanupMethod', 'contractFile',
];

// DataLoader.loadParity schema — the migration-assurance headline.
const PARITY_COLUMNS = [
  'name', 'endpoint', 'method', 'authType', 'headers', 'requestBody',
  'legacyService', 'candidateService', 'ignorePaths', 'intendedPaths', 'latencyBudgetMs',
];

/** NOISE candidates derived from the contract: server-owned volatile fields.
 *  Same heuristic that makes __DEFINED__ tokens in functional skeletons —
 *  if the server owns the value, its difference across systems is noise.
 *  INTENDED paths are NEVER derived: a declared migration change must be
 *  declared by a human, or it isn't declared at all. */
function deriveNoisePaths(schema, prefix = '', depth = 0) {
  schema = deref(schema);
  if (!schema || depth > 5) return [];
  const out = [];
  if (schema.type === 'object') {
    for (const [k, v] of Object.entries(schema.properties ?? {})) {
      const p = prefix ? `${prefix}.${k}` : k;
      const s = deref(v);
      if (/^(id|.*Id|createdAt|updatedAt)$/.test(k) || s?.readOnly) out.push(p);
      else out.push(...deriveNoisePaths(v, p, depth + 1));
    }
  }
  if (schema.type === 'array') out.push(...deriveNoisePaths(schema.items, prefix, depth + 1));
  return out;
}

function buildParityRow(step, journey, journeyName) {
  const ref = ops[step.operation];
  if (!ref) throw new Error(`Parity journey "${journeyName}": operation "${step.operation}" is not in the contract.`);
  const { path: rawPath, method, op } = ref;
  const name = step.name ?? op.summary ?? `${method} ${rawPath} — parity`;

  let requestBody = '';
  const rb = deref(op.requestBody), rbs = rb?.content?.['application/json']?.schema;
  if (['POST', 'PUT', 'PATCH'].includes(method) && rbs)
    requestBody = JSON.stringify(step.requestBody ?? exampleFromSchema(rbs));

  // auto-derive NOISE from the 2xx response schema; merge with declared
  const status = step.expectedStatus ?? successStatus(op, method);
  const respSchema = deref(op.responses?.[String(status)])?.content?.['application/json']?.schema;
  const autoNoise = respSchema ? deriveNoisePaths(respSchema) : [];
  const declaredNoise = step.ignorePaths ? String(step.ignorePaths).split(',').map(s => s.trim()) : [];
  const ignorePaths = [...new Set([...autoNoise, ...declaredNoise])].join(', ');

  return {
    name,
    endpoint: rawPath.replace(/\{(\w+)\}/g, '123'),
    method,
    authType: step.authType ?? journey.authType ?? authTypeOf(op),
    headers: JSON.stringify(step.headers ?? { Accept: 'application/json' }),
    requestBody,
    legacyService: step.legacyService ?? journey.legacyService ?? '',
    candidateService: step.candidateService ?? journey.candidateService ?? '',
    ignorePaths,
    intendedPaths: step.intendedPaths ?? '', // human-declared only, never derived
    latencyBudgetMs: step.latencyBudgetMs ?? journey.latencyBudgetMs ?? '',
  };
}

// ---------- args ----------
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, arr) => {
    if (a.startsWith('--')) acc.push([a.slice(2), arr[i + 1]?.startsWith('--') || arr[i + 1] === undefined ? true : arr[i + 1]]);
    return acc;
  }, [])
);
if (!args.spec) {
  console.error('Usage: node generate-workbook.mjs --spec <openapi.(yaml|json)> [--journeys <journeys.json>] [--out <file.xlsx>] [--json-dir <dir>] [--request-dir <dir>] [--auto]');
  process.exit(1);
}

// ---------- load spec ----------
const rawSpec = fs.readFileSync(args.spec, 'utf8');
const spec = args.spec.endsWith('.json') ? JSON.parse(rawSpec) : yaml.load(rawSpec);
const contractFile = path.relative(process.cwd(), args.spec).replaceAll('\\', '/');
// Opt-in only (--with-contract-validation): ContractValidator.validate() does an
// exact api.paths[endpoint] lookup against the OpenAPI path KEY (e.g. '/clients/{clientId}').
// Generated endpoints are resolved values or {{ctx:*}} tokens, neither of which match
// that key — populating this by default causes an uncaught TypeError, not a graceful skip.
const emitContractFile = !!args['with-contract-validation'];

// Index operations by operationId and by "METHOD path"
const ops = {};
for (const [p, methods] of Object.entries(spec.paths ?? {})) {
  for (const [m, op] of Object.entries(methods)) {
    if (!['get', 'post', 'put', 'patch', 'delete'].includes(m)) continue;
    const entry = { path: p, method: m.toUpperCase(), op };
    if (op.operationId) ops[op.operationId] = entry;
    ops[`${m.toUpperCase()} ${p}`] = entry;
  }
}

// ---------- helpers ----------
const deref = (node) => {
  if (node && node.$ref) {
    const parts = node.$ref.replace(/^#\//, '').split('/');
    return deref(parts.reduce((acc, k) => acc?.[k], spec));
  }
  return node;
};

function exampleFromSchema(schema, depth = 0) {
  schema = deref(schema);
  if (!schema || depth > 6) return null;
  if (schema.example !== undefined) return schema.example;
  if (schema.enum) return schema.enum[0];
  switch (schema.type) {
    case 'object': {
      const out = {};
      for (const [k, v] of Object.entries(schema.properties ?? {})) out[k] = exampleFromSchema(v, depth + 1);
      return out;
    }
    case 'array': return [exampleFromSchema(schema.items, depth + 1)];
    case 'integer': case 'number': return schema.default ?? 1;
    case 'boolean': return schema.default ?? true;
    default: return schema.format === 'date-time' ? '2026-01-01T00:00:00Z'
      : schema.format === 'date' ? '2026-01-01'
      : schema.format === 'email' ? 'test@example.com'
      : (schema.default ?? 'sample');
  }
}

/** Tolerant expected-response skeleton: server-owned fields become
 *  __DEFINED__ / __REGEX__ tokens so the comparator stays honest
 *  without manufacturing brittleness. */
function expectedSkeleton(schema, depth = 0) {
  schema = deref(schema);
  if (!schema || depth > 6) return '__DEFINED__';
  switch (schema.type) {
    case 'object': {
      const out = {};
      for (const [k, v] of Object.entries(schema.properties ?? {})) {
        const s = deref(v);
        if (/^(id|.*Id|createdAt|updatedAt)$/.test(k)) out[k] = '__DEFINED__';
        else if (s?.enum) out[k] = '__ONE_OF__:' + s.enum.join(',');
        else if (s?.format === 'email') out[k] = '__REGEX__:.+@.+\\..+';
        else if (s?.format === 'uri') out[k] = '__REGEX__:https?://.*';
        else if (s?.readOnly) out[k] = '__DEFINED__';
        else out[k] = expectedSkeleton(v, depth + 1);
      }
      return out;
    }
    case 'array': return [expectedSkeleton(schema.items, depth + 1)];
    case 'integer': case 'number': case 'boolean': return '__DEFINED__';
    default: return '__NOT_NULL__';
  }
}

function successStatus(op, method) {
  const codes = Object.keys(op.responses ?? {}).filter((c) => /^2\d\d$/.test(c)).sort();
  if (codes.length) return Number(codes[0]);
  return method === 'POST' ? 201 : method === 'DELETE' ? 204 : 200;
}

function authTypeOf(op) {
  const sec = op.security ?? spec.security ?? [];
  if (!sec.length) return 'none';
  const name = Object.keys(sec[0] ?? {})[0];
  const scheme = deref(spec.components?.securitySchemes?.[name]);
  if (!scheme) return 'none';
  if (scheme.type === 'oauth2') return 'oauth2';
  if (scheme.type === 'http' && scheme.scheme === 'bearer') return 'bearer';
  if (scheme.type === 'apiKey') return 'apikey';
  if (scheme.type === 'http' && scheme.scheme === 'basic') return 'basic';
  return 'none';
}

function substitutePathParams(p, chain) {
  // {orderId} -> {{ctx:orderId}} when a prior step injected it; else a sample literal
  return p.replace(/\{(\w+)\}/g, (_, name) =>
    chain.has(name) ? `{{ctx:${name}}}` : '123');
}

// ---------- row builder ----------
const jsonDir = args['json-dir'] ?? 'test-data/response/json/generated';
fs.mkdirSync(jsonDir, { recursive: true });
// Engine contract (14 Jul): request payloads as files, wired via requestBodyFile
const requestDir = args['request-dir'] ?? 'test-data/request/json/generated';
fs.mkdirSync(requestDir, { recursive: true });
const writtenJson = [];

function buildRow(step, journeyName, chain, service, journeyAuth) {
  const ref = ops[step.operation];
  if (!ref) throw new Error(`Journey "${journeyName}": operation "${step.operation}" not found in spec`);
  const { path: rawPath, method, op } = ref;

  const status = step.expectedStatus ?? successStatus(op, method);
  const name = step.name ?? op.summary ?? `${method} ${rawPath}`;

  // request payload from the contract — written as a file per the engine contract
  let requestBodyFile = '';
  const rb = deref(op.requestBody);
  const rbSchema = rb?.content?.['application/json']?.schema;
  if (['POST', 'PUT', 'PATCH'].includes(method) && rbSchema) {
    const payload = step.requestBody ?? exampleFromSchema(rbSchema);
    const rfname = `${journeyName.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.json`;
    const rfpath = path.join(requestDir, rfname);
    fs.writeFileSync(rfpath, JSON.stringify(payload, null, 2));
    writtenJson.push(rfpath);
    requestBodyFile = rfpath.replaceAll('\\', '/');
  }

  // expected-response skeleton file from the contract (2xx JSON only)
  let expectedFile = '';
  const respSchema = deref(op.responses?.[String(status)])?.content?.['application/json']?.schema;
  if (respSchema && step.expectedFile !== false) {
    const fname = `${journeyName.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.json`;
    const fpath = path.join(jsonDir, fname);
    fs.writeFileSync(fpath, JSON.stringify(expectedSkeleton(respSchema), null, 2));
    writtenJson.push(fpath);
    expectedFile = fpath.replaceAll('\\', '/');
  }

  const row = {
    name,
    endpoint: substitutePathParams(rawPath, chain),
    method,
    expectedStatus: status,
    service: step.service ?? service ?? '',
    authType: step.authType ?? journeyAuth ?? authTypeOf(op),
    headers: JSON.stringify(step.headers ?? { Accept: 'application/json' }),
    requestBodyFile,
    expectedFile,
    maxResponseMs: step.maxResponseMs ?? 3000,
    extractField: step.extractField ?? '',
    injectAs: step.injectAs ?? '',
    cleanupEndpoint: step.cleanupEndpoint ?? '',
    cleanupMethod: step.cleanupEndpoint ? (step.cleanupMethod ?? 'DELETE') : '',
    contractFile: emitContractFile ? contractFile : undefined,
  };
  if (step.injectAs) chain.add(step.injectAs);
  return row;
}

// ---------- journeys ----------
let journeys;
if (args.journeys) {
  journeys = JSON.parse(fs.readFileSync(args.journeys, 'utf8'));
} else {
  // --auto: one CRUD journey per top-level resource discovered in the spec
  journeys = { product: path.basename(args.spec).replace(/\..+$/, ''), journeys: [] };
  const resources = {};
  for (const key of Object.keys(ops)) {
    if (!key.includes(' ')) continue;
    const [method, p] = key.split(' ');
    const root = p.split('/').filter(Boolean)[0];
    (resources[root] ??= []).push({ method, p });
  }
  for (const [res, list] of Object.entries(resources)) {
    const idParam = (list.find((x) => /\{\w+\}/.test(x.p))?.p.match(/\{(\w+)\}/) ?? [])[1];
    const order = { POST: 0, GET: 1, PUT: 2, PATCH: 3, DELETE: 4 };
    const steps = list
      .sort((a, b) => (order[a.method] ?? 9) - (order[b.method] ?? 9) || a.p.length - b.p.length)
      .map((x, i) => {
        const s = { operation: `${x.method} ${x.p}` };
        if (x.method === 'POST' && !/\{\w+\}/.test(x.p) && idParam && i === 0) {
          s.extractField = 'data.id';
          s.injectAs = idParam;
          s.cleanupEndpoint = `${x.p}/{{ctx:${idParam}}}`;
        }
        return s;
      });
    journeys.journeys.push({ name: `${res}-CRUD`, steps });
  }
}


/** Action 3 (MoM): generate spec.ts per sheet from the template file. */
const SPEC_TPL = fs.readFileSync(new URL('./spec-template.ts.txt', import.meta.url), 'utf8');
const specTemplate = (excelPath, sheetName, describeName) =>
  SPEC_TPL.replaceAll('__EXCEL__', excelPath)
          .replaceAll('__SHEET__', sheetName)
          .replaceAll('__DESCRIBE__', describeName);

// ---------- build workbook ----------
const wb = XLSX.utils.book_new();
const service = journeys.service ?? '';
let parityJson = [];
for (const j of journeys.journeys) {
  const isParity = j.type === 'parity';
  const cols = isParity ? PARITY_COLUMNS : COLUMNS;
  let rows;
  if (isParity) {
    if (!j.legacyService && !j.steps.every((s) => s.legacyService))
      throw new Error(`Parity journey "${j.name}" needs legacyService and candidateService (journey-level or per-step).`);
    rows = j.steps.map((s) => buildParityRow(s, j, j.name));
    parityJson.push(...rows.map((r) => ({ ...r,
      headers: r.headers ? JSON.parse(r.headers) : undefined,
      requestBody: r.requestBody ? JSON.parse(r.requestBody) : undefined,
      latencyBudgetMs: r.latencyBudgetMs === '' ? undefined : Number(r.latencyBudgetMs) })));
  } else {
    const chain = new Set(j.seedContext ?? []);
    rows = j.steps.map((s) => buildRow(s, j.name, chain, j.service ?? service, j.authType));
  }
  const ws = XLSX.utils.json_to_sheet(rows, { header: cols });
  ws['!cols'] = cols.map((c) => ({
    wch: Math.max(c.length, ...rows.map((r) => String(r[c] ?? '').length)) + 2,
  })).map((w) => ({ wch: Math.min(w.wch, 60) }));
  // Sheet names cap at 31 chars in Excel
  XLSX.utils.book_append_sheet(wb, ws, j.name.slice(0, 31));
}
// Parity rows also emitted as JSON — loadParity accepts it, and CI prefers
// a text fixture over a binary one.
if (parityJson.length) {
  const pj = (args.out ?? 'crud-tests.generated.xlsx').replace(/\.xlsx$/, '.parity.json');
  fs.writeFileSync(pj, JSON.stringify(parityJson, null, 2));
  console.log(`  parity JSON fixture: ${pj}`);
}

const out = args.out ?? 'crud-tests.generated.xlsx';
XLSX.writeFile(wb, out);

// Action 3: one spec.ts per functional sheet, from the template
if (args['specs-dir']) {
  fs.mkdirSync(args['specs-dir'], { recursive: true });
  const excelRel = out.replaceAll('\\', '/');
  let n = 0;
  for (const j of journeys.journeys) {
    if (j.type === 'parity') continue; // parity runs through parityMigration flow
    const sheet = j.name.slice(0, 31);
    const safe = sheet.replace(/[^A-Za-z0-9]+/g, '');
    const fp = path.join(args['specs-dir'], `${safe}.spec.ts`);
    fs.writeFileSync(fp, specTemplate(excelRel, sheet, `${sheet} API Tests - Excel Driven`));
    n++;
  }
  console.log(`  specs: ${n} -> ${args['specs-dir']}/`);
}

console.log(`✔ ${out}`);
console.log(`  sheets: ${journeys.journeys.map((j) => j.name.slice(0, 31)).join(', ')}`);
console.log(`  expected JSON skeletons: ${writtenJson.length} → ${jsonDir}/`);
