#!/usr/bin/env node
/**
 * protect-framework.mjs — compile the TypeScript framework runtime out of a
 * distribution, while leaving everything a QA team has to read and edit in
 * plain source.
 *
 * The split this relies on: generated specs and payload data import the
 * runtime by relative path, and nothing else does. So the runtime can be
 * replaced with compiled output at those same paths and the swap is invisible
 * to a tester.
 *
 * What ships after this runs:
 *   src/_core.js            one minified, name-mangled bundle, the whole runtime
 *   <public module>.js      a one-line shim re-exporting its slice of _core
 *   <public module>.d.ts    types, so specs still typecheck and autocomplete
 *   src/tests/**            untouched, readable, editable  <- the deliverable
 *   src/requestPayload/**   untouched, readable, editable  <- the deliverable
 *
 * ONE BUNDLE, NOT ONE PER ENTRY, AND THAT IS DELIBERATE.
 * Several runtime modules hold module-level state. `ContextStore` keeps a
 * `private static store` and is touched by 13 files; it is what carries
 * extractField -> injectAs between chained tests. Bundling per entry point
 * would give each consumer its OWN copy of that state, chaining would quietly
 * stop working, and the failure would look like a flaky test rather than a
 * packaging bug. One bundle keeps every singleton single.
 *
 * Modules nothing outside the runtime imports are inlined into the bundle and
 * never appear as files at all. That is the real protection here: the internal
 * structure disappears, not just the formatting.
 *
 * This does NOT encrypt anything. See docs/IP-PROTECTION.md.
 */

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const REPO = path.resolve(import.meta.dirname, '..');
const DIST = process.argv[2];
if (!DIST) {
    console.error('usage: protect-framework.mjs <dist-dir>');
    process.exit(1);
}

// Directories holding the runtime. Everything else under src/ is either
// generated for the client or the client's own work, and stays readable.
const RUNTIME_DIRS = ['src/auth', 'src/builders', 'src/client', 'src/parsers',
                      'src/reporters', 'src/services', 'src/ui', 'src/utils',
                      'src/validators', 'config'];

// Consumers: everything that is allowed to import the runtime.
const CONSUMER_DIRS = ['src/tests', 'src/requestPayload', 'scripts'];
const CONSUMER_FILES = ['playwright.config.ts'];

const listTs = (dir) => {
    const abs = path.join(DIST, dir);
    if (!fs.existsSync(abs)) return [];
    return fs.readdirSync(abs, { recursive: true })
        .filter(f => typeof f === 'string' && f.endsWith('.ts') && !f.endsWith('.d.ts'))
        .map(f => path.join(dir, f));
};

const runtimeFiles = RUNTIME_DIRS.flatMap(listTs);
const consumerFiles = [...CONSUMER_DIRS.flatMap(listTs),
                       ...CONSUMER_FILES.filter(f => fs.existsSync(path.join(DIST, f)))];

// ── Work out the public surface by reading the imports, not by guessing ──
// Hardcoding this list would rot the first time somebody adds an engine that
// imports a new helper, and it would rot silently: the spec would fail to
// resolve at run time, in a client's environment.
const moduleKey = (p) => p.replace(/\.ts$/, '');
const runtimeKeys = new Set(runtimeFiles.map(moduleKey));
const publicKeys = new Set();

for (const rel of consumerFiles) {
    const src = fs.readFileSync(path.join(DIST, rel), 'utf8');
    const dir = path.dirname(rel);
    for (const m of src.matchAll(/(?:from|require\()\s*['"](\.[^'"]+)['"]/g)) {
        const resolved = path.normalize(path.join(dir, m[1]));
        if (runtimeKeys.has(resolved)) publicKeys.add(resolved);
    }
}

const publicList = [...publicKeys].sort();
console.log(`  runtime modules      ${runtimeFiles.length}`);
console.log(`  public surface       ${publicList.length}  (the rest get inlined and vanish)`);
if (publicList.length === 0) {
    console.error('  refusing to continue: no public modules found, the import scan is wrong');
    process.exit(1);
}

// ── Types first, while the sources still exist ───────────────────────────
console.log('  emitting .d.ts so generated specs still typecheck');
try {
    execFileSync('npx', ['tsc', '--emitDeclarationOnly', '--declaration',
                         '--outDir', DIST, '--rootDir', '.', '--noEmitOnError', 'false'],
                 { cwd: DIST, stdio: 'pipe' });
} catch (err) {
    // tsc exits non-zero on pre-existing type errors in the repo, and the
    // declarations are still written in that case. So a non-zero exit is not
    // itself fatal. What IS fatal is emitting nothing, which is what happens
    // when tsc cannot resolve at all (no node_modules). Counting the output is
    // the only way to tell those two apart, and the earlier version of this
    // script reported a total failure as a benign note.
    const out = (err.stdout?.toString() || '') + (err.stderr?.toString() || '');
    if (process.env.VERBOSE) console.log(out.split('\n').slice(0, 5).join('\n'));
}

// Count OUR declarations only. A recursive walk of the dist tree follows the
// node_modules symlink and finds thousands of dependency .d.ts files, so a
// naive count passes even when tsc emitted nothing for us, which is precisely
// the silent failure this check exists to catch.
const declCount = fs.readdirSync(DIST, { recursive: true })
    .filter(f => typeof f === 'string'
              && f.endsWith('.d.ts')
              && !f.split(path.sep).includes('node_modules')).length;
if (declCount === 0) {
    console.error('  ✘ tsc emitted no .d.ts files.');
    console.error('    Generated specs would lose type checking and IDE completion,');
    console.error('    which is the half of the deal we promised the QA team.');
    console.error('    Usual cause: node_modules is not resolvable from the dist tree.');
    process.exit(1);
}
console.log(`  ${declCount} .d.ts emitted`);

// ── One bundle ───────────────────────────────────────────────────────────
const entry = path.join(DIST, '__entry.js');
fs.writeFileSync(entry,
    'module.exports = {\n' +
    publicList.map(k => `  ${JSON.stringify(k)}: require(${JSON.stringify('./' + k)})`).join(',\n') +
    '\n};\n');

console.log('  bundling the runtime into one minified core');
execFileSync('npx', ['esbuild', '__entry.js', '--bundle', '--minify',
                     '--platform=node', '--format=cjs', '--packages=external',
                     '--outfile=src/_core.js', '--log-level=error'],
             { cwd: DIST, stdio: 'inherit' });
fs.unlinkSync(entry);

// ── Shims at the original paths ──────────────────────────────────────────
const core = path.join(DIST, 'src/_core.js');
for (const key of publicList) {
    const outFile = path.join(DIST, key + '.js');
    const relCore = path.relative(path.dirname(outFile), core).split(path.sep).join('/');
    fs.mkdirSync(path.dirname(outFile), { recursive: true });
    fs.writeFileSync(outFile,
        `module.exports = require(${JSON.stringify(relCore.startsWith('.') ? relCore : './' + relCore)})[${JSON.stringify(key)}];\n`);
}

// ── Remove the runtime sources from the distribution ─────────────────────
let removed = 0;
for (const rel of runtimeFiles) {
    const abs = path.join(DIST, rel);
    if (fs.existsSync(abs)) { fs.unlinkSync(abs); removed++; }
}
// Drop directories that are now empty because everything in them was internal.
for (const dir of RUNTIME_DIRS) {
    const abs = path.join(DIST, dir);
    if (!fs.existsSync(abs)) continue;
    for (const sub of fs.readdirSync(abs, { recursive: true }).reverse()) {
        const p = path.join(abs, sub);
        if (fs.statSync(p).isDirectory() && fs.readdirSync(p).length === 0) fs.rmdirSync(p);
    }
}

const coreSize = (fs.statSync(core).size / 1024).toFixed(0);
console.log(`  removed ${removed} runtime .ts source files`);
console.log(`  src/_core.js is ${coreSize} KB`);

// ── Report honestly ──────────────────────────────────────────────────────
const coreText = fs.readFileSync(core, 'utf8');
const leaks = [
    ['identifier mangling', !/function\s+buildRequestFromExcelRow/.test(coreText)],
    ['comments stripped',   !coreText.includes('/**')],
    ['export names visible', true],
];
console.log('  what the bundle still reveals:');
for (const [label, good] of leaks) {
    if (label === 'export names visible')
        console.log(`    - export names are readable (unavoidable: specs call them)`);
    else
        console.log(`    - ${label}: ${good ? 'yes' : 'NO'}`);
}
