// 할 일 API 테스트 — Node.js 내장 테스트 실행기(node:test)와 전역 fetch만 사용 (SW-006, MIT)
//   node --test            (이 폴더에서: *.test.mjs 를 자동으로 찾음)
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { after, before, describe, test } from 'node:test';
import { createApp, VALIDATION_TYPE } from './tasks-api.mjs';

let server;
let base;

before(async () => {
  server = createApp({ maxBodyBytes: 10 * 1024 });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve)); // 0 = 빈 포트를 OS가 고름
  base = `http://127.0.0.1:${server.address().port}`;
});

after(() => new Promise((resolve) => server.close(resolve)));

async function call(method, path, { json, body, type } = {}) {
  const headers = {};
  if (json !== undefined) headers['Content-Type'] = type ?? 'application/json';
  else if (type) headers['Content-Type'] = type;
  const res = await fetch(base + path, { method, headers, body: json !== undefined ? JSON.stringify(json) : body });
  const text = await res.text();
  const ct = res.headers.get('content-type') ?? '';
  return { res, status: res.status, ct, data: ct.includes('json') && text ? JSON.parse(text) : text };
}

function assertProblem(r, status) {
  assert.equal(r.status, status);
  assert.ok(r.ct.startsWith('application/problem+json'), `problem+json이어야 함: ${r.ct}`);
  assert.equal(r.data.status, status, 'status 멤버는 실제 상태 코드와 같아야 함(RFC 9457)');
  assert.ok(r.data.title && r.data.detail);
}

describe('만들기·읽기 (POST·GET)', () => {
  test('POST /tasks → 201, Location, 앞뒤 공백 제거', async () => {
    const r = await call('POST', '/tasks', { json: { title: '  보고서 초안 쓰기  ' } });
    assert.equal(r.status, 201);
    assert.equal(r.res.headers.get('location'), `/tasks/${r.data.id}`);
    assert.equal(r.data.title, '보고서 초안 쓰기');
    assert.equal(r.data.done, false);
  });

  test('GET /tasks/{id} → 200, 없는 id → 404 problem', async () => {
    const created = await call('POST', '/tasks', { json: { title: '회의 준비' } });
    const r = await call('GET', `/tasks/${created.data.id}`);
    assert.equal(r.status, 200);
    assert.equal(r.data.title, '회의 준비');
    const missing = await call('GET', '/tasks/999999');
    assertProblem(missing, 404);
    assert.equal(missing.data.type, 'about:blank');
    assert.equal(missing.data.title, 'Not Found', 'about:blank이면 title은 상태 문구(RFC 9457 4.2.1)');
  });

  test('GET /tasks?done= 필터, 잘못된 값 → 400', async () => {
    const all = await call('GET', '/tasks');
    assert.equal(all.status, 200);
    assert.equal(all.data.total, all.data.items.length);
    const open = await call('GET', '/tasks?done=false');
    assert.ok(open.data.items.every((t) => t.done === false));
    assertProblem(await call('GET', '/tasks?done=maybe'), 400);
  });
});

describe('입력 오류 (400·413·415·422)', () => {
  test('Content-Type이 JSON이 아니면 415', async () => {
    assertProblem(await call('POST', '/tasks', { body: 'title=x', type: 'application/x-www-form-urlencoded' }), 415);
  });

  test('JSON 문법 오류 → 400', async () => {
    assertProblem(await call('POST', '/tasks', { body: '{"title": ', type: 'application/json' }), 400);
  });

  test('빈 제목 → 422, 검증 문제 유형과 errors 목록', async () => {
    const r = await call('POST', '/tasks', { json: { title: '   ' } });
    assertProblem(r, 422);
    assert.equal(r.data.type, VALIDATION_TYPE);
    assert.deepEqual(r.data.errors.map((e) => e.field), ['title']);
  });

  test('201자 제목 → 422', async () => {
    assertProblem(await call('POST', '/tasks', { json: { title: '가'.repeat(201) } }), 422);
  });

  test('10 KiB 넘는 본문 → 413', async () => {
    assertProblem(await call('POST', '/tasks', { json: { title: 'x', note: 'a'.repeat(11 * 1024) } }), 413);
  });

  test('검증 문제 유형 주소를 열면 사람이 읽을 설명(HTML)', async () => {
    const r = await call('GET', VALIDATION_TYPE);
    assert.equal(r.status, 200);
    assert.ok(r.ct.startsWith('text/html'));
  });
});

describe('부분 수정·삭제 (PATCH·DELETE)', () => {
  test('PATCH merge-patch {done:true} → 200, updatedAt 갱신', async () => {
    const c = await call('POST', '/tasks', { json: { title: '빨래' } });
    await new Promise((r) => setTimeout(r, 5));
    const r = await call('PATCH', `/tasks/${c.data.id}`, { json: { done: true }, type: 'application/merge-patch+json' });
    assert.equal(r.status, 200);
    assert.equal(r.data.done, true);
    assert.equal(r.data.title, '빨래', '보내지 않은 필드는 그대로(merge patch)');
    assert.ok(r.data.updatedAt > c.data.updatedAt);
  });

  test('PATCH를 application/json으로 보내면 415와 Accept-Patch 헤더(RFC 5789 SHOULD)', async () => {
    const c = await call('POST', '/tasks', { json: { title: '장보기' } });
    const r = await call('PATCH', `/tasks/${c.data.id}`, { json: { done: true } });
    assertProblem(r, 415);
    assert.equal(r.res.headers.get('accept-patch'), 'application/merge-patch+json');
  });

  test('PATCH null·모르는 필드 → 422', async () => {
    const c = await call('POST', '/tasks', { json: { title: '운동' } });
    const r = await call('PATCH', `/tasks/${c.data.id}`, { json: { title: null, priority: 1 }, type: 'application/merge-patch+json' });
    assertProblem(r, 422);
    assert.deepEqual(r.data.errors.map((e) => e.field).sort(), ['priority', 'title']);
  });

  test('DELETE → 204 본문 없음, 다시 GET → 404', async () => {
    const c = await call('POST', '/tasks', { json: { title: '지울 일' } });
    const d = await call('DELETE', `/tasks/${c.data.id}`);
    assert.equal(d.status, 204);
    assert.equal(d.data, '');
    assertProblem(await call('GET', `/tasks/${c.data.id}`), 404);
  });
});

describe('라우팅 (405·404)', () => {
  test('지원하지 않는 메서드 → 405와 Allow 헤더(RFC 9110 MUST)', async () => {
    const a = await call('PUT', '/tasks', { json: { title: 'x' } });
    assertProblem(a, 405);
    assert.equal(a.res.headers.get('allow'), 'GET, HEAD, POST');
    const b = await call('POST', '/tasks/1', { json: { title: 'x' } });
    assertProblem(b, 405);
    assert.equal(b.res.headers.get('allow'), 'GET, HEAD, PATCH, DELETE');
  });

  test('HEAD는 GET과 같은 상태·헤더, 본문 없음(RFC 9110 9.3.2)', async () => {
    const get = await call('GET', '/tasks');
    const head = await call('HEAD', '/tasks');
    assert.equal(head.status, 200);
    assert.equal(head.data, '', 'HEAD 응답에는 본문이 없어야 함');
    assert.equal(head.ct, get.ct);
    assert.equal(head.res.headers.get('content-length'), get.res.headers.get('content-length'));
    const missing = await call('HEAD', '/tasks/999999');
    assert.equal(missing.status, 404);
    assert.equal(missing.data, '');
  });

  test('없는 경로 → 404 problem', async () => {
    assertProblem(await call('GET', '/nothing'), 404);
  });
});

describe('설계 문서와 구현 일치 (openapi.json 계약 시험)', () => {
  const spec = JSON.parse(readFileSync(new URL('./openapi.json', import.meta.url), 'utf8'));

  test('필수 필드(openapi·info.title·info.version)와 응답 description', () => {
    assert.match(spec.openapi, /^3\.1\./);
    assert.ok(spec.info.title && spec.info.version);
    for (const [path, item] of Object.entries(spec.paths)) {
      for (const [method, op] of Object.entries(item)) {
        if (method === 'parameters') continue;
        for (const [code, resp] of Object.entries(op.responses)) {
          const r = resp.$ref ? spec.components.responses[resp.$ref.split('/').pop()] : resp;
          assert.ok(r.description, `${method.toUpperCase()} ${path} ${code} description`);
        }
      }
    }
  });

  test('문서에 있는 모든 작업이 구현되어 있고, 문서에 적힌 상태 코드로 응답', async () => {
    const seed = await call('POST', '/tasks', { json: { title: '계약 시험용' } });
    const checked = [];
    for (const [path, item] of Object.entries(spec.paths)) {
      for (const [method, op] of Object.entries(item)) {
        if (method === 'parameters') continue;
        const content = op.requestBody?.content ?? {};
        const [type] = Object.keys(content);
        const r = await call(method.toUpperCase(), path.replace('{id}', seed.data.id), type ? { json: content[type].example, type } : {});
        assert.notEqual(r.status, 405, `${method} ${path}가 구현되지 않음`);
        assert.ok(Object.keys(op.responses).includes(String(r.status)), `${method.toUpperCase()} ${path} → ${r.status}는 문서에 없는 상태 코드`);
        checked.push(`${method.toUpperCase()} ${path} ${r.status}`);
      }
    }
    assert.equal(checked.length, 7); // GET·HEAD·POST /tasks, GET·HEAD·PATCH·DELETE /tasks/{id}
  });
});
