// 검색 품질 평가(실제 콘텐츠용). 빌드된 dist를 실제 브라우저(Chromium)에서 Pagefind로 질의해 recall@5·top-1·MRR을 잰다.
// 질문 세트 파일(JSON)의 기대 문서가 아직 공개·색인되지 않았으면 그 질문은 '건너뜀'으로 센다 → 콘텐츠가 들어오는 대로 바로 돌린다.
// 사용: npm run build 후
//   node scripts/search-eval.mjs [--questions tests/search/questions.json] [--dist dist] [--guides src/content/guides]
//                                [--out reports/search-eval.json] [--min-recall 0.8] [--min-top1 0.6]
// 종료 코드 1: 질문 세트 오류, 비공개 문서가 결과에 나옴, negative 질의 실패, 기준(--min-*) 미달
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { chromium } from '@playwright/test';
import { loadBacklog, loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';
import { gateFailures, scoreCases, validateQuestionSet } from '../src/lib/pipeline/searchEval.ts';
import { readFragments } from './lib/pagefind-fragments.mjs';
import { serveDist } from './lib/static-server.mjs';

const args = parseArgs(process.argv.slice(2));
const opt = (k, d) => (typeof args[k] === 'string' ? args[k] : d);
const root = process.cwd();
const questionsFile = opt('questions', 'tests/search/questions.json');
const dist = resolve(opt('dist', process.env.OUT_DIR || 'dist'));
const guidesDir = opt('guides', process.env.GUIDES_DIR || 'src/content/guides');
const outFile = opt('out', 'reports/search-eval.json');
const min = {
  recall: args['min-recall'] !== undefined ? Number(args['min-recall']) : undefined,
  top1: args['min-top1'] !== undefined ? Number(args['min-top1']) : undefined,
};

const backlog = loadBacklog(root);
const { set, errors } = validateQuestionSet(JSON.parse(readFileSync(questionsFile, 'utf8')), new Set(backlog.map((b) => b.id)));
if (!set) {
  console.error(`질문 세트 오류(${questionsFile}):\n - ${errors.join('\n - ')}`);
  process.exit(1);
}
if (!existsSync(resolve(dist, 'pagefind', 'pagefind.js'))) {
  console.error(`${dist}에 Pagefind 인덱스가 없습니다. 먼저 npm run build 를 실행하세요.`);
  process.exit(1);
}

// 색인된 문서 ID(공개 문서) / 비공개 문서 ID(결과에 나오면 누출)
const { fragments } = readFragments(dist);
const available = new Set(fragments.map((f) => f.meta.id).filter(Boolean));
const hidden = new Set(
  loadGuides(root, guidesDir)
    .filter((d) => d.id && d.status !== 'published')
    .map((d) => d.id),
);

let results = [];
if (available.size > 0) {
  const server = await serveDist(dist);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    results = await page.evaluate(async (qs) => {
      const pf = await import('/pagefind/pagefind.js');
      await pf.init();
      const out = [];
      for (const q of qs) {
        const r = await pf.search(q);
        const top = await Promise.all(r.results.slice(0, 5).map((x) => x.data()));
        out.push({ q, total: r.results.length, top: top.map((d) => d.meta?.id ?? d.url) });
      }
      return out;
    }, set.cases.map((c) => c.q));
  } finally {
    await browser.close();
    server.close();
  }
}

const { rows, summary } = scoreCases(set.cases, results, available, hidden);
const failures = gateFailures(summary, min);
const pct = (v) => (v === null ? '-' : `${(v * 100).toFixed(1)}%`);
const report = {
  measured_at: new Date().toISOString(),
  questions: questionsFile,
  dist,
  indexed_docs: [...available].sort(),
  thresholds: min,
  summary,
  failures,
  cases: rows,
};
mkdirSync(dirname(outFile), { recursive: true });
writeFileSync(outFile, JSON.stringify(report, null, 2) + '\n', 'utf8');

const mark = { hit: 'O', miss: 'X', skipped: '-' };
for (const r of rows)
  console.log(
    `${mark[r.status]} [${r.type}] "${r.q}" → ${r.status === 'skipped' ? '건너뜀(기대 문서 미공개)' : `총 ${r.total}건, 상위: ${r.top.join(', ') || '-'}`} (기대: ${r.expect.join(', ') || '0건'})${r.leak.length ? `  ⚠ 비공개 문서 노출: ${r.leak.join(', ')}` : ''}`,
  );
console.log(
  `\n색인 문서 ${available.size}개 · 질문 ${summary.cases}개 중 평가 ${summary.evaluated}, 건너뜀 ${summary.skipped}` +
    ` · recall@5 ${pct(summary.recall_at_5)} · top-1 ${pct(summary.top1)} · MRR ${summary.mrr === null ? '-' : summary.mrr.toFixed(3)}` +
    ` · negative ${summary.negative_ok ? '통과' : '실패'} · 보고서 ${outFile}`,
);
if (available.size === 0) console.log('공개·색인된 문서가 없어 질의를 실행하지 않았습니다(모든 질문 건너뜀).');
if (failures.length) {
  console.error(`평가 실패:\n - ${failures.join('\n - ')}`);
  process.exit(1);
}
