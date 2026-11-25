// POC: Pagefind 한국어 검색 품질 측정. 픽스처로 빌드한 dist 를 대상으로 실제 브라우저에서 질의한다.
// 사용: GUIDES_DIR=./poc/fixtures/guides 로 빌드 + pagefind 후  node scripts/poc/search-eval.mjs
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from '@playwright/test';
import { serveDist } from '../lib/static-server.mjs';

// type: particle(조사·어미가 붙은 본문), compound(띄어쓰기 없는 질의), english(원문 용어),
//       alias(관련 용어로만 연결), plain(제목 단어), negative(결과 0이어야 함)
const CASES = [
  { q: '파일 이름 변경', expect: ['AU-001'], type: 'plain' },
  { q: '드라이런', expect: ['AU-001'], type: 'particle' },
  { q: '이름변경', expect: ['AU-001'], type: 'compound' },
  { q: '중복 파일', expect: ['AU-002'], type: 'plain' },
  { q: 'PDF 병합', expect: ['AU-003'], type: 'english' },
  { q: '엑셀', expect: ['AU-004'], type: 'alias' },
  { q: 'Excel', expect: ['AU-004'], type: 'english' },
  { q: '플레이라이트', expect: ['AU-008'], type: 'alias' },
  { q: 'Playwright', expect: ['AU-008'], type: 'english' },
  { q: '회귀모델', expect: ['DA-007'], type: 'particle' },
  { q: '오차를', expect: ['DA-007'], type: 'particle' },
  { q: '시계열 예측', expect: ['DA-008'], type: 'plain' },
  { q: '임베딩', expect: ['AI-005'], type: 'particle' },
  { q: 'MCP 서버', expect: ['AI-012', 'AD-011'], type: 'english' },
  { q: '에이전트 권한', expect: ['AI-013', 'AD-007'], type: 'plain' },
  { q: '아두이노', expect: ['EN-011'], type: 'alias' },
  { q: 'Arduino', expect: ['EN-011'], type: 'english' },
  { q: '라즈베리파이', expect: ['EN-012'], type: 'alias' },
  { q: '로봇 경로', expect: ['EN-014'], type: 'particle' },
  { q: '깃 충돌', expect: ['IN-002'], type: 'alias' },
  { q: '도커', expect: ['IN-007', 'IN-008'], type: 'alias' },
  { q: 'Docker Compose', expect: ['IN-008'], type: 'english' },
  { q: 'CLAUDE.md', expect: ['AD-003'], type: 'english' },
  { q: 'AGENTS.md', expect: ['AD-004'], type: 'english' },
  { q: '훅', expect: ['AD-009'], type: 'alias' },
  { q: 'Hooks', expect: ['AD-009'], type: 'english' },
  { q: 'worktree', expect: ['AD-013'], type: 'english' },
  { q: '서브에이전트', expect: ['AD-010'], type: 'alias' },
  { q: '회의록 요약', expect: ['CR-013'], type: 'particle' },
  { q: '포트폴리오', expect: ['SW-001', 'CR-006'], type: 'plain', expectAll: true },
  { q: '분할', expect: ['AU-003'], type: 'separator' },
  { q: '포트폴리오 관리', expect: ['CR-006'], type: 'separator' },
  { q: '코드 리뷰', expect: ['SW-016', 'AD-014'], type: 'plain' },
  { q: '테스트', expect: ['SW-003', 'SW-006', 'SW-015', 'AU-008'], type: 'plain' },
  { q: '비공개노출검사토큰', expect: [], type: 'negative' },
  { q: '회귀분석은', expect: ['DA-007'], type: 'particle' },
];

const server = await serveDist(join(process.cwd(), 'dist'));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto(base + '/');

const results = await page.evaluate(async (cases) => {
  const pf = await import('/pagefind/pagefind.js');
  await pf.init();
  const out = [];
  for (const c of cases) {
    const r = await pf.search(c.q);
    const top = await Promise.all(r.results.slice(0, 5).map((x) => x.data()));
    out.push({ ...c, total: r.results.length, top: top.map((d) => d.meta.id ?? d.url) });
  }
  const filters = await pf.filters();
  // 필터만으로 조회: 분야=advanced, 난이도=beginner
  const byCat = await pf.search(null, { filters: { category: 'advanced' } });
  const byCatLevel = await pf.search(null, { filters: { category: 'advanced', level: 'beginner' } });
  return { out, filters, byCat: byCat.results.length, byCatLevel: byCatLevel.results.length };
}, CASES);

await browser.close();
server.close();

const rows = results.out.map((r) => {
  const hit =
    r.type === 'negative'
      ? r.total === 0
      : r.expectAll
        ? r.expect.every((id) => r.top.includes(id))
        : r.expect.some((id) => r.top.includes(id));
  const top1 = r.type !== 'negative' && r.expect.includes(r.top[0]);
  return { ...r, hit, top1 };
});
const summary = {};
for (const r of rows) {
  const s = (summary[r.type] ??= { n: 0, hit: 0 });
  s.n += 1;
  s.hit += r.hit ? 1 : 0;
}
const positives = rows.filter((r) => r.type !== 'negative');
const report = {
  measured_at: new Date().toISOString(),
  recall_at_5: `${positives.filter((r) => r.hit).length}/${positives.length}`,
  top1: `${positives.filter((r) => r.top1).length}/${positives.length}`,
  negative_ok: rows.filter((r) => r.type === 'negative').every((r) => r.hit),
  by_type: summary,
  filters: results.filters,
  filter_only: { 'category=advanced': results.byCat, 'category=advanced&level=beginner': results.byCatLevel },
  cases: rows.map(({ q, type, expect, total, top, hit }) => ({ q, type, expect, total, top, hit })),
};
mkdirSync('poc', { recursive: true });
writeFileSync(join('poc', 'search-eval.json'), JSON.stringify(report, null, 2), 'utf8');

for (const r of rows) console.log(`${r.hit ? 'O' : 'X'} [${r.type}] "${r.q}" → 총 ${r.total}건, 상위: ${r.top.join(', ') || '-'} (기대: ${r.expect.join(', ') || '0건'})`);
console.log('\n요약', JSON.stringify({ recall_at_5: report.recall_at_5, top1: report.top1, negative_ok: report.negative_ok, by_type: summary }));
console.log('필터 키·값 수:', Object.fromEntries(Object.entries(results.filters).map(([k, v]) => [k, Object.keys(v).length])));
console.log('필터 전용 조회:', report.filter_only);
