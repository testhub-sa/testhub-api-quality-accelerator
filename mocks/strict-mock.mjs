// Strict clients mock — validates what the negative matrix expects.
// Order of checks mirrors realistic API behaviour:
//   unknown path -> 404 | known path wrong method -> 405 | bad Accept -> 406
//   bad Content-Type -> 415 | invalid/missing fields -> 400 | valid -> 201
// Usage: node strict-mock.mjs --port 4017
import http from 'http';

const port = Number(process.argv[process.argv.indexOf('--port') + 1] || 4017);
const db = new Map();
const JSON_CT = 'application/json';

const server = http.createServer((req, res) => {
  let raw = '';
  req.on('data', c => raw += c);
  req.on('end', () => {
    const send = (status, body) => {
      res.writeHead(status, { 'Content-Type': JSON_CT });
      res.end(body !== undefined ? JSON.stringify(body) : '');
      console.log(`${req.method} ${req.url} -> ${status}`);
    };
    const url = (req.url || '').split('?')[0];

    // 404 — unknown route
    if (url !== '/clients' && !url.startsWith('/clients/')) {
      return send(404, { error: 'NOT_FOUND', path: url });
    }

    // /clients collection
    if (url === '/clients') {
      // 405 — only POST is supported on the collection
      if (req.method !== 'POST') {
        res.setHeader('Allow', 'POST');
        return send(405, { error: 'METHOD_NOT_ALLOWED', allow: ['POST'] });
      }
      // 406 — client must accept JSON (absent Accept counts as */*)
      const accept = req.headers['accept'] || '*/*';
      if (!accept.includes('application/json') && !accept.includes('*/*')) {
        return send(406, { error: 'NOT_ACCEPTABLE', accept });
      }
      // 400 — empty or unparsable body (checked before content-type so a raw
      // empty/malformed wire payload is reported as the payload fault it is)
      if (!raw || !raw.trim()) return send(400, { error: 'EMPTY_PAYLOAD' });
      let body;
      try { body = JSON.parse(raw); } catch { return send(400, { error: 'INVALID_JSON' }); }
      // 415 — parsable body but wrong declared media type
      const ct = req.headers['content-type'] || '';
      if (!ct.includes('application/json')) {
        return send(415, { error: 'UNSUPPORTED_MEDIA_TYPE', contentType: ct });
      }
      for (const f of ['id', 'name']) {
        if (body[f] === undefined || body[f] === null) return send(400, { error: 'MISSING_FIELD', field: f });
        if (typeof body[f] !== 'string' || !body[f].trim()) return send(400, { error: 'INVALID_FIELD', field: f });
      }
      // 201 — valid
      const rec = { id: body.id, name: body.name, createdAt: new Date().toISOString() };
      db.set(rec.id, rec);
      return send(201, { id: rec.id, createdAt: rec.createdAt });
    }

    // /clients/{id}
    const cid = url.split('/')[2];
    if (req.method === 'GET')    return db.has(cid) ? send(200, db.get(cid)) : send(404, { error: 'CLIENT_NOT_FOUND' });
    if (req.method === 'DELETE') return db.delete(cid) ? send(204) : send(404, { error: 'CLIENT_NOT_FOUND' });
    res.setHeader('Allow', 'GET, DELETE');
    return send(405, { error: 'METHOD_NOT_ALLOWED', allow: ['GET', 'DELETE'] });
  });
});

server.listen(port, () => console.log(`strict clients mock listening on :${port} — 404/405/406/415/400 semantics enforced`));
