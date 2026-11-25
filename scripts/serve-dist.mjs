// 빌드 결과를 로컬에서 띄운다(E2E·수동 확인용). 사용: node scripts/serve-dist.mjs [폴더=dist] [포트=4399]
import { resolve } from 'node:path';
import { serveDist } from './lib/static-server.mjs';

const dir = resolve(process.argv[2] ?? 'dist');
const port = Number(process.argv[3] ?? 4399);
const server = await serveDist(dir, port);
console.log(`serving ${dir} at http://127.0.0.1:${server.address().port}/`);
