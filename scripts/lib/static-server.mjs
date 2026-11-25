// 테스트용 최소 정적 서버: dist 폴더를 그대로 제공한다(외부 의존성 없음).
// dist에 _headers가 있으면 경로 규칙을 적용한다 → E2E가 배포와 같은 보안 헤더(CSP 등) 아래에서 돈다.
import { createServer } from 'node:http';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, isAbsolute, join, normalize, relative } from 'node:path';
import { headersFor, parseHeaders } from './deploy-files.mjs';

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.xml': 'application/xml',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
  '.pf_meta': 'application/octet-stream',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.wasm': 'application/wasm',
};

export function serveDist(dir, port = 0) {
  const hf = join(dir, '_headers');
  const rules = existsSync(hf) ? parseHeaders(readFileSync(hf, 'utf8')) : [];
  const server = createServer((req, res) => {
    const url = new URL(req.url ?? '/', 'http://localhost');
    for (const [k, v] of headersFor(rules, url.pathname)) res.setHeader(k, v);
    let pathname;
    try {
      pathname = decodeURIComponent(url.pathname);
    } catch {
      res.writeHead(400).end(); // 잘못된 % 인코딩에 프로세스가 죽지 않게(검토 L-7)
      return;
    }
    let p = normalize(join(dir, pathname));
    // 접두어 비교는 'dist-private' 같은 형제 폴더를 통과시킨다 → 상대 경로로 판정(검토 L-7)
    const rel = relative(dir, p);
    if (rel.startsWith('..') || isAbsolute(rel)) {
      res.writeHead(403).end();
      return;
    }
    if (existsSync(p) && statSync(p).isDirectory()) p = join(p, 'index.html');
    if (!existsSync(p)) {
      // 빌드된 404 페이지가 있으면 그것을 404 상태로 돌려준다
      const nf = join(dir, '404.html');
      if (existsSync(nf)) res.writeHead(404, { 'content-type': 'text/html; charset=utf-8' }).end(readFileSync(nf));
      else res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' }).end('404');
      return;
    }
    res.writeHead(200, { 'content-type': TYPES[extname(p)] ?? 'application/octet-stream' });
    res.end(readFileSync(p));
  });
  return new Promise((resolve) => server.listen(port, '127.0.0.1', () => resolve(server)));
}
