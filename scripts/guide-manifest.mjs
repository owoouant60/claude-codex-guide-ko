// 관리자 화면이 보는 가이드 목록을 D1에 올리는 SQL을 만든다(목록만 통째로 바꿈 — 승인 기록은 그대로).
// 사용: node scripts/guide-manifest.mjs --out <파일.sql> [--guides <폴더>]
//   npm run deploy와 Worker E2E 서버가 쓴다. 올리기는 wrangler d1 execute DB --file <파일.sql> (--local / --remote).
import { writeFileSync } from 'node:fs';
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { manifestSql } from '../src/lib/pipeline/publish.ts';
import { DEFAULT_GUIDES, repoManifest } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
if (typeof args.out !== 'string') {
  console.error('사용: node scripts/guide-manifest.mjs --out <파일.sql> [--guides <폴더>]');
  process.exit(2);
}
const rows = repoManifest(typeof args.guides === 'string' ? args.guides : DEFAULT_GUIDES);
writeFileSync(args.out, manifestSql(rows), 'utf8');
console.log(`가이드 목록 SQL: ${rows.length}개 → ${args.out}`);
