#!/usr/bin/env node
/**
 * obfuscate-frontend.mjs — minify the Studio UI JavaScript in a staged copy of
 * static/index.html, before the backend build bundles it.
 *
 * The Studio serves this page to the client's browser, so its ~86KB of inline
 * JavaScript is the one part of the product that ships as literal source no
 * matter what we do to the backend. This strips every comment and collapses
 * the whitespace, so the shipped page is a wall of minified code rather than a
 * readable, commented application.
 *
 * HONEST LIMIT: browser JavaScript is handed to the browser to run, so this
 * cannot make it secret — a determined reader still recovers the logic with a
 * formatter. It raises the cost of casual reading. It is not encryption and
 * must not be described as such.
 *
 * Identifiers are deliberately NOT renamed. The page has three <script> blocks
 * that share globals across block boundaries; renaming per block would break
 * those references. Whitespace + syntax minification removes the comments and
 * the readability, which is the goal, without that risk.
 *
 * Runs on a staged copy only. static/index.html in the working tree keeps its
 * comments and formatting for whoever maintains it.
 */

import { transformSync } from 'esbuild';
import fs from 'node:fs';
import vm from 'node:vm';

const target = process.argv[2];
if (!target || !fs.existsSync(target)) {
  console.error(`  ✘ obfuscate-frontend: no index.html at ${target}`);
  process.exit(1);
}

const html = fs.readFileSync(target, 'utf8');
const scriptRe = /(<script\b[^>]*>)([\s\S]*?)(<\/script>)/g;

let blocks = 0, before = 0, after = 0, failed = 0;
const out = html.replace(scriptRe, (whole, open, body, close) => {
  // Skip non-JS script tags (JSON-LD, importmap, empty) — only touch real JS.
  if (/type\s*=\s*["'](?!text\/javascript|module|application\/javascript)/i.test(open)) return whole;
  if (body.trim().length < 2) return whole;

  blocks++; before += body.length;
  let code;
  try {
    code = transformSync(body, {
      loader: 'js',
      minifyWhitespace: true,
      minifySyntax: true,
      minifyIdentifiers: false,   // shared cross-block globals must keep their names
      legalComments: 'none',
      charset: 'utf8',
    }).code;
  } catch (err) {
    failed++;
    console.error(`  ✘ minify failed on a script block: ${String(err).split('\n')[0]}`);
    return whole;
  }

  // Prove the minified block still parses before it ships. A broken block
  // would white-screen the whole Studio.
  try {
    new vm.Script(code);
  } catch (err) {
    failed++;
    console.error(`  ✘ minified block does not parse: ${String(err).split('\n')[0]}`);
    return whole;
  }

  after += code.length;
  return open + code + close;
});

if (failed) {
  console.error('  ✘ obfuscate-frontend: left index.html untouched due to failures');
  process.exit(1);
}
if (blocks === 0) {
  console.error('  ✘ obfuscate-frontend: no JS blocks matched');
  process.exit(1);
}

fs.writeFileSync(target, out);
const pct = before ? Math.round((1 - after / before) * 100) : 0;
console.log(`  minified ${blocks} script block(s): ${before.toLocaleString()} -> ${after.toLocaleString()} chars (-${pct}%), comments stripped`);
