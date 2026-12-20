import http from 'node:http';

const PORT = Number(process.env.PORT || 8790);

function send(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

async function generate(prompt, width, height) {
  const url = `https://image.pollinations.ai/prompt/${encodeURIComponent(prompt)}?width=${width}&height=${height}&model=flux&nologo=true&safe=false&referrer=openmaic-local`;
  let lastErr;
  for (let attempt = 1; attempt <= 3; attempt++) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 180000);
    try {
      const r = await fetch(url, { signal: ctrl.signal });
      if (!r.ok) {
        const text = (await r.text()).slice(0, 200);
        lastErr = new Error(`pollinations ${r.status}: ${text}`);
        if (r.status === 429 || r.status >= 500) {
          await new Promise((resolve) => setTimeout(resolve, attempt * 5000));
          continue;
        }
        throw lastErr;
      }
      const buf = Buffer.from(await r.arrayBuffer());
      return buf.toString('base64');
    } catch (e) {
      lastErr = e;
      if (attempt < 3) await new Promise((resolve) => setTimeout(resolve, attempt * 5000));
    } finally {
      clearTimeout(timer);
    }
  }
  throw lastErr || new Error('image generation failed');
}

const server = http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://localhost');
  if (req.method === 'GET' && /^\/v1\/models\/.+/.test(u.pathname)) {
    const id = decodeURIComponent(u.pathname.split('/').pop());
    return send(res, 200, { id, object: 'model', created: Math.floor(Date.now() / 1000), owned_by: 'pollinations' });
  }
  if (req.method === 'GET' && u.pathname === '/v1/models') {
    return send(res, 200, { object: 'list', data: [{ id: 'flux', object: 'model' }] });
  }
  if (req.method === 'GET' && u.pathname === '/health') {
    return send(res, 200, { ok: true, service: 'image-shim' });
  }
  if (req.method === 'POST' && u.pathname === '/v1/images/generations') {
    try {
      const body = JSON.parse((await readBody(req)) || '{}');
      const prompt = String(body.prompt || '');
      const n = clamp(Number(body.n || 1), 1, 4);
      let w = 1024, h = 1024;
      if (typeof body.size === 'string' && /^\d+x\d+$/.test(body.size)) {
        const [a, b] = body.size.split('x').map(Number);
        w = clamp(a, 256, 2048); h = clamp(b, 256, 2048);
      }
      const data = [];
      for (let i = 0; i < n; i++) {
        const b64 = await generate(prompt, w, h);
        data.push({ b64_json: b64 });
      }
      return send(res, 200, { created: Math.floor(Date.now() / 1000), data });
    } catch (e) {
      console.error('image error:', e);
      return send(res, 500, { error: { message: String(e), type: 'server_error' } });
    }
  }
  send(res, 404, { error: { message: 'not found' } });
});

server.listen(PORT, '127.0.0.1', () => console.log(`image-shim listening on ${PORT}`));
