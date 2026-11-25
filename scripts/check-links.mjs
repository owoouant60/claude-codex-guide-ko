// 출처 링크 점검(네트워크 사용). 기본 빌드에 넣지 않는다 — 외부 사이트 상태에 따라 결과가 바뀌기 때문.
// 가이드의 source_urls·본문 외부 링크·실습 증거 URL마다 응답 코드, 리다이렉트 단계(예: 308 → learn.chatgpt.com),
// 최종 주소, 확인 시각을 보고서(JSON + Markdown)로 남긴다.
// 사용: node scripts/check-links.mjs [--guides <폴더>] [--url <URL>]... [--from-file <파일>]...
//        [--out-dir reports] [--no-body] [--concurrency 4] [--timeout 15000] [--fail-on-redirect] [--no-fail]
// 종료 코드: 깨짐·오류가 있으면 1(--no-fail이면 0). 리다이렉트는 --fail-on-redirect일 때만 1.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildReport, checkLinks, collectLinks, DEFAULT_USER_AGENT, reportToMarkdown } from '../src/lib/pipeline/links.ts';
import { loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';

const args = parseArgs(process.argv.slice(2));
const list = (v) => (v === undefined || v === true ? [] : [].concat(v));
const root = process.cwd();
const guidesDir = typeof args.guides === 'string' ? args.guides : (process.env.GUIDES_DIR || 'src/content/guides');
const outDir = typeof args['out-dir'] === 'string' ? args['out-dir'] : 'reports';

const docs = loadGuides(root, guidesDir);
const links = collectLinks(docs, { includeBody: args['no-body'] !== true });
for (const u of list(args.url)) links.set(u, [...(links.get(u) ?? []), { file: '(명령줄)', id: '', field: 'extra' }]);
for (const f of list(args['from-file']))
  for (const m of readFileSync(f, 'utf8').matchAll(/https:\/\/[^\s)'"<>`|\]]+/g)) {
    const u = m[0].replace(/[.,;:]+$/, '');
    links.set(u, [...(links.get(u) ?? []), { file: f, id: '', field: 'extra' }]);
  }

console.log(`링크 점검: ${links.size}개 URL (가이드 ${docs.length}개${list(args['from-file']).length ? ` + 파일 ${list(args['from-file']).join(', ')}` : ''})`);
const results = await checkLinks(links, {
  concurrency: Number(args.concurrency ?? 4),
  timeoutMs: Number(args.timeout ?? 15000),
  onResult: (r) => {
    const chain = r.hops.map((h) => h.status).join('→') || '-';
    const mark = { ok: 'O', redirect: 'R', broken: 'X', error: 'E' }[r.outcome];
    console.log(`${mark} ${chain.padEnd(9)} ${r.url}${r.finalUrl && r.finalUrl !== r.url ? `  ⇒ ${r.finalUrl}` : ''}${r.error ? `  (${r.error})` : ''}`);
  },
});
const report = buildReport(results, new Date().toISOString(), DEFAULT_USER_AGENT);
mkdirSync(outDir, { recursive: true });
writeFileSync(join(outDir, 'link-check.json'), JSON.stringify(report, null, 2) + '\n', 'utf8');
writeFileSync(join(outDir, 'link-check.md'), reportToMarkdown(report), 'utf8');

const t = report.totals;
console.log(`\n결과: 정상 ${t.ok}, 리다이렉트 ${t.redirect}, 깨짐 ${t.broken}, 오류 ${t.error} → 보고서 ${join(outDir, 'link-check.md')}`);
const bad = t.broken + t.error + (args['fail-on-redirect'] === true ? t.redirect : 0);
process.exit(bad > 0 && args['no-fail'] !== true ? 1 : 0);
