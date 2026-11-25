// 출처 링크 점검: 실제 인터넷 대신 이 테스트가 띄우는 로컬 HTTP 서버로 응답 코드·리다이렉트·시간 초과를 재현한다.
import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseGuideSource } from '@/lib/pipeline/guideDoc';
import { buildReport, checkLinks, checkUrl, collectLinks, reportToMarkdown } from '@/lib/pipeline/links';

let server: Server;
let base = '';
const seenUA: string[] = [];

beforeAll(async () => {
  server = createServer((req, res) => {
    seenUA.push(String(req.headers['user-agent']));
    const path = new URL(req.url ?? '/', 'http://x').pathname;
    const go = (code: number, to: string) => res.writeHead(code, { location: to }).end();
    switch (path) {
      case '/ok':
        return res.writeHead(200, { 'content-type': 'text/html' }).end(req.method === 'GET' ? '<p>ok</p>' : undefined);
      case '/moved':
        return go(308, '/ok');
      case '/chain':
        return go(301, `${base}/moved`);
      case '/other-host':
        return go(302, `${base.replace('127.0.0.1', 'localhost')}/ok`);
      case '/gone':
        return res.writeHead(404).end();
      case '/boom':
        return res.writeHead(500).end();
      case '/no-head':
        return res.writeHead(req.method === 'HEAD' ? 405 : 200).end();
      case '/loop-a':
        return go(302, '/loop-b');
      case '/loop-b':
        return go(302, '/loop-a');
      case '/slow':
        return setTimeout(() => res.writeHead(200).end(), 1500);
      default:
        return res.writeHead(404).end();
    }
  });
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => {
  server.closeAllConnections();
  server.close();
});

describe('URL 점검', () => {
  it('200 → ok', async () => {
    const r = await checkUrl(`${base}/ok`);
    expect(r).toMatchObject({ outcome: 'ok', status: 200, redirected: false, finalUrl: `${base}/ok` });
    expect(r.hops).toEqual([{ url: `${base}/ok`, method: 'HEAD', status: 200, location: null }]);
    expect(r.checkedAt).toMatch(/^\d{4}-\d{2}-\d{2}T/);
  });

  it('308 리다이렉트를 따라가며 단계별 코드를 남긴다', async () => {
    const r = await checkUrl(`${base}/chain`);
    expect(r.outcome).toBe('redirect');
    expect(r.hops.map((h) => h.status)).toEqual([301, 308, 200]);
    expect(r.finalUrl).toBe(`${base}/ok`);
    expect(r.hostChanged).toBe(false);
  });

  it('다른 호스트로 가는 리다이렉트 표시(예: developers.openai.com → learn.chatgpt.com)', async () => {
    const r = await checkUrl(`${base}/other-host`);
    expect(r.outcome).toBe('redirect');
    expect(r.hostChanged).toBe(true);
  });

  it('404·500 → broken', async () => {
    expect((await checkUrl(`${base}/gone`)).outcome).toBe('broken');
    const boom = await checkUrl(`${base}/boom`);
    expect(boom).toMatchObject({ outcome: 'broken', status: 500 });
    // HEAD 실패 후 GET으로 다시 물었는지
    expect(boom.hops[0].method).toBe('GET');
  });

  it('HEAD를 거부하면 GET으로 다시 묻는다', async () => {
    const r = await checkUrl(`${base}/no-head`);
    expect(r).toMatchObject({ outcome: 'ok', status: 200 });
    expect(r.hops[0].method).toBe('GET');
  });

  it('리다이렉트 반복·시간 초과·연결 실패 → error', async () => {
    expect((await checkUrl(`${base}/loop-a`)).error).toMatch(/반복/);
    const slow = await checkUrl(`${base}/slow`, { timeoutMs: 200 });
    expect(slow.outcome).toBe('error');
    expect(slow.error).toMatch(/시간 초과/);
    const refused = await checkUrl('http://127.0.0.1:9/nothing', { timeoutMs: 2000 });
    expect(refused.outcome).toBe('error');
  });

  it('요청 식별자에 사용자 정보를 넣지 않는다', () => {
    expect(seenUA.every((ua) => ua.startsWith('guide-link-check/'))).toBe(true);
  });
});

describe('링크 수집과 보고서', () => {
  const doc = parseGuideSource(
    'g/SW-001.mdx',
    '/repo/g/SW-001.mdx',
    [
      '---',
      'id: SW-001',
      "source_urls: ['https://a.example.dev/docs', 'https://b.example.dev/x']",
      "hands_on_test_evidence: ['CI 결과 https://ci.example.dev/run/1']",
      '---',
      '[공식](https://a.example.dev/docs) [내부](/guides/x/) ![스크린샷: s](./s.png)',
      '```',
      '[코드 안](https://code.example.dev/)',
      '```',
    ].join('\n'),
  );

  it('source_urls·본문·증거에서 외부 URL만 모으고 중복은 참조를 합친다', () => {
    const links = collectLinks([doc]);
    expect([...links.keys()].sort()).toEqual(['https://a.example.dev/docs', 'https://b.example.dev/x', 'https://ci.example.dev/run/1']);
    expect(links.get('https://a.example.dev/docs')?.map((r) => r.field)).toEqual(['source_urls', 'body']);
    expect([...collectLinks([doc], { includeBody: false }).keys()]).toHaveLength(3);
  });

  it('여러 URL을 점검해 보고서(JSON·Markdown)를 만든다', async () => {
    const links = new Map([
      [`${base}/ok`, [{ file: 'a', id: 'SW-001', field: 'source_urls' }]],
      [`${base}/moved`, [{ file: 'a', id: 'SW-001', field: 'source_urls' }]],
      [`${base}/gone`, [{ file: 'b', id: 'AU-001', field: 'body' }]],
    ]);
    const seen: string[] = [];
    const results = await checkLinks(links, { concurrency: 2, onResult: (r) => seen.push(r.url) });
    expect(seen).toHaveLength(3);
    const rep = buildReport(results, '2026-11-25T00:00:00.000Z');
    expect(rep.totals).toEqual({ all: 3, ok: 1, redirect: 1, broken: 1, error: 0 });
    expect(rep.results[0].outcome).toBe('broken'); // 깨진 것부터
    const md = reportToMarkdown(rep);
    expect(md).toContain('HEAD 308 → HEAD 200');
    expect(md).toContain('AU-001 (body)');
    expect(md).toContain('2026-11-25T00:00:00.000Z');
  });
});
