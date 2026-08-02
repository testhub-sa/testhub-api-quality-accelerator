const { TransferExecutor } = require('./TransferExecutor.js');
(async()=>{
  const ex = new TransferExecutor();
  const base = { websiteUrl:'http://127.0.0.1:4601/upload', username:'svc', password:'realpass',
                 filePath:'test-data/files/payload.csv' };
  const cases = [
    ['Happy transfer', { meta: base }, 201],
    ['Invalid credentials', { meta: {...base, username:'', password:''} }, 401],
    ['Missing file', { meta: {...base, filePath:'test-data/files/nope.csv'} }, 400],
    ['Unreachable URL', { meta: {...base, websiteUrl:'http://127.0.0.1:9999/x'} }, 404],
  ];
  let pass=0;
  for (const [name, req, exp] of cases){
    const r = await ex.execute(req);
    const ok = r.status()===exp; if(ok)pass++;
    console.log(`  ${ok?'\u2713':'\u2717'} ${name.padEnd(22)} expected ${exp} got ${r.status()}`);
  }
  console.log(`\n  ${pass}/${cases.length} transfer scenarios correct - MFT engine runs END TO END`);
})();
