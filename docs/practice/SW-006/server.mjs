// 할 일 API 서버 실행 (SW-006). 내 PC에서만 접속되게 127.0.0.1에 연다.
//   node server.mjs            -> http://127.0.0.1:3000
//   $env:PORT=3100; node server.mjs
import { createApp } from './tasks-api.mjs';

const port = Number(process.env.PORT ?? 3000);
const server = createApp();
server.listen(port, '127.0.0.1', () => {
  console.log(`할 일 API: http://127.0.0.1:${server.address().port}/tasks  (Ctrl+C로 종료)`);
});
