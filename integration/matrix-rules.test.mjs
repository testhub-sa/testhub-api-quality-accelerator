/**
 * Guard test: the Studio must generate every scenario category that Thabiso's
 * AutoPilot matrix (life.xlsx, 21 rows) covers — from ONE tester input.
 * Run: node integration/matrix-rules.test.mjs   (exits non-zero on regression)
 */
import fs from 'fs';
const js = fs.readFileSync('frontend/request-generator.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const rules = js.match(/const NEG_RULES = \{[\s\S]*?\n  \};/)[0];
const fn = js.match(/function buildNegativeRows\(base\) \{[\s\S]*?\n  \}/)[0];
fs.writeFileSync('/tmp/m2.mjs', `const bodyMethods=new Set(['POST','PUT','PATCH']);\n${rules}\n${fn}\nexport {buildNegativeRows};`);
const { buildNegativeRows } = await import('/tmp/m2.mjs');

const base = { name:'NHupdatePauseCardV1', endpoint:'/api/users/2', method:'POST', expectedStatus:201,
  authType:'apikey', headers:{'Content-Type':'application/json','Accept':'application/json'},
  __requestJson:{name:'morpheus',job:'leader'}, requestBodyFile:'test-data/request/json/users/happy.json' };

// exact pack-time expansion, as patched into dl-pack
const fRows = [];
for (const r of [base]) { fRows.push({ ...r, name: r.name + ' - Happy path' }); fRows.push(...buildNegativeRows(r)); }

const got = fRows.map(r => r.name.replace('NHupdatePauseCardV1 - ',''));
const his = ['Happy path','Empty payload','Missing name','Missing job','Invalid name','Invalid job','Invalid JSON',
  'Invalid Endpoint','Invalid Header XML','Invalid Header HTML','Invalid Header TEXT','Invalid Header PNG',
  'Invalid Header PDF','Invalid Content Type','Unsupported GET','Unsupported PUT','Unsupported PATCH',
  'Unsupported DELETE','Unsupported OPTIONS','Unsupported HEAD'];
const missing = his.filter(h => !got.includes(h));
console.log(`rows generated: ${fRows.length}`);
console.log(`Thabiso's categories covered: ${his.length-missing.length}/${his.length}`, missing.length?('MISSING '+missing):'✔ ALL');
console.log('payload files:', new Set(fRows.filter(r=>r.requestBodyFile).map(r=>r.requestBodyFile)).size);
// GET must skip payload scenarios (his rule)
const g = [{...base, method:'GET', __requestJson:null, requestBodyFile:''}];
const gRows = buildNegativeRows(g[0]);
const gp = gRows.filter(r=>r.payloadMutation||String(r.name).includes('Header')||String(r.name).includes('Content Type'));
console.log('GET skips payload/header negatives:', gp.length===0 ? '✔' : '✘ '+gp.map(r=>r.name));
console.log('GET still gets:', gRows.map(r=>r.name.replace('NHupdatePauseCardV1 - ','')).join(', '));

if (missing.length || gp.length) { console.error('MATRIX REGRESSION'); process.exit(1); }
console.log('MATRIX RULES INTACT');
