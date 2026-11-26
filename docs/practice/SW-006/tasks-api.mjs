// 할 일(tasks) REST API — 가이드 SW-006 실습 자료 (MIT, docs/practice/LICENSE)
// Node.js 내장 모듈만 사용한다(node:http). 저장소는 메모리(서버를 끄면 사라짐).
//
// 설계 근거 (2026-11-26 확인):
// - RFC 9110 HTTP Semantics: 201 Created + Location, 204 No Content, 400, 404,
//   405(Allow 헤더 MUST), 413 Content Too Large, 415 Unsupported Media Type, 422 Unprocessable Content
// - RFC 5789 PATCH: 변경 내용은 미디어 타입으로 식별되는 '패치 문서'로 보낸다
// - RFC 7396 JSON Merge Patch: application/merge-patch+json, null은 '필드 제거'를 뜻한다
// - RFC 9457 Problem Details: 오류 본문은 application/problem+json, type·title·status·detail
import http from 'node:http';

// RFC 9110 15장의 상태 문구(about:blank 문제 유형의 title로 쓴다 — RFC 9457 4.2.1)
const REASON = {
  400: 'Bad Request',
  404: 'Not Found',
  405: 'Method Not Allowed',
  413: 'Content Too Large',
  415: 'Unsupported Media Type',
  422: 'Unprocessable Content',
  500: 'Internal Server Error',
};
export const VALIDATION_TYPE = '/problems/validation-error';
const TITLE_MAX = 200;

class HttpProblem extends Error {
  constructor(status, detail, extra = {}) {
    super(detail);
    this.status = status;
    this.extra = extra;
  }
}

function send(res, status, body, headers = {}) {
  const payload = body === undefined ? '' : JSON.stringify(body);
  const type = status >= 400 ? 'application/problem+json' : 'application/json; charset=utf-8';
  res.writeHead(status, body === undefined ? headers : { 'Content-Type': type, ...headers });
  res.end(payload);
}

function sendProblem(res, err, instance) {
  const status = err.status ?? 500;
  const { type = 'about:blank', title = REASON[status], headers = {}, ...members } = err.extra ?? {};
  send(res, status, { type, title, status, detail: err.message, instance, ...members }, headers);
}

// 본문을 끝까지 읽되, 한도를 넘는 부분은 버리고 '넘었음'만 기억한다(연결을 갑자기 끊지 않기 위해)
function readBody(req, maxBytes) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    let tooLarge = false;
    req.on('data', (c) => {
      size += c.length;
      if (size > maxBytes) tooLarge = true;
      else chunks.push(c);
    });
    req.on('end', () => (tooLarge ? reject(new HttpProblem(413, `요청 본문이 ${maxBytes}바이트를 넘습니다.`)) : resolve(Buffer.concat(chunks).toString('utf8'))));
    req.on('error', reject);
  });
}

function mediaType(req) {
  return (req.headers['content-type'] ?? '').split(';')[0].trim().toLowerCase();
}

async function readJson(req, expected, maxBytes) {
  if (mediaType(req) !== expected) throw new HttpProblem(415, `Content-Type은 ${expected} 이어야 합니다.`);
  const text = await readBody(req, maxBytes);
  try {
    return JSON.parse(text);
  } catch {
    throw new HttpProblem(400, '본문이 올바른 JSON이 아닙니다.');
  }
}

function validationProblem(errors) {
  return new HttpProblem(422, '입력값 검증에 실패했습니다.', { type: VALIDATION_TYPE, title: 'Validation failed', errors });
}

function checkTitle(value, errors) {
  if (typeof value !== 'string' || !value.trim()) errors.push({ field: 'title', message: '비어 있지 않은 문자열이어야 합니다.' });
  else if (value.trim().length > TITLE_MAX) errors.push({ field: 'title', message: `${TITLE_MAX}자 이하여야 합니다.` });
}

export function createApp({ maxBodyBytes = 10 * 1024 } = {}) {
  const tasks = new Map();
  let nextId = 1;
  const now = () => new Date().toISOString();

  async function route(req, res, url) {
    const parts = url.pathname.split('/').filter(Boolean);

    if (url.pathname === VALIDATION_TYPE && req.method === 'GET') {
      // RFC 9457: type URI를 따라가면 사람이 읽을 설명을 주는 것이 좋다(SHOULD)
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<!doctype html><html lang="ko"><meta charset="utf-8"><title>Validation failed</title>'
        + '<h1>입력값 검증 실패</h1><p>errors 배열의 field·message를 보고 값을 고쳐 다시 보내세요.</p></html>');
      return;
    }

    if (parts[0] !== 'tasks' || parts.length > 2) throw new HttpProblem(404, `${url.pathname} 경로가 없습니다.`);

    if (parts.length === 1) {
      if (req.method === 'GET') {
        const done = url.searchParams.get('done');
        if (done !== null && done !== 'true' && done !== 'false') throw new HttpProblem(400, 'done은 true 또는 false여야 합니다.');
        const items = [...tasks.values()].filter((t) => done === null || String(t.done) === done);
        return send(res, 200, { items, total: items.length });
      }
      if (req.method === 'POST') {
        const body = await readJson(req, 'application/json', maxBodyBytes);
        const errors = [];
        if (typeof body !== 'object' || body === null || Array.isArray(body)) errors.push({ field: '', message: 'JSON 객체여야 합니다.' });
        else checkTitle(body.title, errors);
        if (errors.length) throw validationProblem(errors);
        const id = String(nextId++);
        const task = { id, title: body.title.trim(), done: false, createdAt: now(), updatedAt: now() };
        tasks.set(id, task);
        return send(res, 201, task, { Location: `/tasks/${id}` });
      }
      throw new HttpProblem(405, `${req.method} 메서드는 /tasks에서 지원하지 않습니다.`, { headers: { Allow: 'GET, POST' } });
    }

    const id = parts[1];
    if (!['GET', 'PATCH', 'DELETE'].includes(req.method)) {
      throw new HttpProblem(405, `${req.method} 메서드는 /tasks/{id}에서 지원하지 않습니다.`, { headers: { Allow: 'GET, PATCH, DELETE' } });
    }
    const task = tasks.get(id);
    if (!task) throw new HttpProblem(404, `할 일(id=${id})을 찾지 못했습니다.`);
    if (req.method === 'GET') return send(res, 200, task);
    if (req.method === 'DELETE') {
      tasks.delete(id);
      return send(res, 204);
    }
    // PATCH: JSON Merge Patch(RFC 7396). null은 '필드 제거'인데 title·done은 지울 수 없으므로 422
    const patch = await readJson(req, 'application/merge-patch+json', maxBodyBytes);
    const errors = [];
    if (typeof patch !== 'object' || patch === null || Array.isArray(patch)) errors.push({ field: '', message: 'JSON 객체여야 합니다.' });
    else {
      for (const key of Object.keys(patch)) if (!['title', 'done'].includes(key)) errors.push({ field: key, message: '바꿀 수 없는 필드입니다.' });
      if ('title' in patch) checkTitle(patch.title, errors);
      if ('done' in patch && typeof patch.done !== 'boolean') errors.push({ field: 'done', message: 'true 또는 false여야 합니다(null로 지울 수 없음).' });
    }
    if (errors.length) throw validationProblem(errors);
    if ('title' in patch) task.title = patch.title.trim();
    if ('done' in patch) task.done = patch.done;
    task.updatedAt = now();
    return send(res, 200, task);
  }

  return http.createServer(async (req, res) => {
    const url = new URL(req.url ?? '/', 'http://localhost');
    try {
      await route(req, res, url);
    } catch (err) {
      if (!(err instanceof HttpProblem)) console.error(err); // 내부 결함은 서버 로그에만, 응답에는 세부를 넣지 않는다
      sendProblem(res, err instanceof HttpProblem ? err : new HttpProblem(500, '서버 내부 오류'), url.pathname);
    }
  });
}
