// 할 일 API 시연: 서버를 잠깐 띄워 요청을 차례로 보내고 응답을 보여 준다 (SW-006, MIT)
//   node demo.mjs
import { createApp } from './tasks-api.mjs';

const server = createApp();
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const base = `http://127.0.0.1:${server.address().port}`;

async function show(method, path, json, type = 'application/json') {
  const res = await fetch(base + path, {
    method,
    headers: json === undefined ? {} : { 'Content-Type': type },
    body: json === undefined ? undefined : JSON.stringify(json),
  });
  const text = await res.text();
  const pick = ['content-type', 'content-length', 'location', 'allow', 'accept-patch']
    .filter((h) => res.headers.has(h) && (h !== 'content-length' || method === 'HEAD'))
    .map((h) => `${h}: ${res.headers.get(h)}`);
  console.log(`> ${method} ${path}${json === undefined ? '' : ` (${type}) ${JSON.stringify(json)}`}`);
  console.log(`< ${res.status}${pick.length ? ' | ' + pick.join(' | ') : ''}`);
  if (text) console.log(`  ${text.replace(/"(createdAt|updatedAt)":"[^"]+"/g, '"$1":"…"')}`);
}

await show('POST', '/tasks', { title: '보고서 초안 쓰기' });
await show('POST', '/tasks', { title: '' });
await show('PATCH', '/tasks/1', { done: true }, 'application/merge-patch+json');
await show('PATCH', '/tasks/1', { done: true });
await show('GET', '/tasks?done=true');
await show('HEAD', '/tasks?done=true');
await show('PUT', '/tasks', { title: 'x' });
await show('DELETE', '/tasks/1');
await show('GET', '/tasks/1');

await new Promise((resolve) => server.close(resolve));
