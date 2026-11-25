// 초안 렌더 검사(콘텐츠 담당 요청 §6-3): 운영 빌드는 published만 렌더하므로 draft·in_review 글의 MDX 오류·스키마 오류가
// 빌드에서 드러나지 않는다. 이 스크립트는 모든 상태의 가이드를 '렌더만' 해 보고 산출물은 지운다.
// - 산출물·콘텐츠 캐시는 OS 임시 폴더에 따로 만든다 → 운영 dist와 node_modules/.astro 캐시를 건드리지 않음('같은 slug 중복' 경고 방지)
// - GUIDES_DIR에 Windows 절대 경로를 줘도 된다(content.config.ts가 file:// URL로 바꿈)
// 사용: node scripts/check-render.mjs [--guides <폴더>] [--keep]
//   --keep  임시 산출물을 지우지 않고 경로를 알려 준다(눈으로 확인용, 배포 금지)
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';

const args = parseArgs(process.argv.slice(2));
const root = process.cwd();
const guidesDir = resolve(root, typeof args.guides === 'string' ? args.guides : process.env.GUIDES_DIR || 'src/content/guides');
const ASTRO = resolve(root, 'node_modules', 'astro', 'bin', 'astro.mjs');

const docs = loadGuides(root, guidesDir).filter((d) => !d.parseError && d.slug);
if (docs.length === 0) {
  console.log(`렌더 검사: ${guidesDir} — 가이드가 없어 건너뜀`);
  process.exit(0);
}
const byStatus = docs.reduce((a, d) => ((a[d.status] = (a[d.status] ?? 0) + 1), a), {});
console.log(`렌더 검사: ${docs.length}개 ${JSON.stringify(byStatus)} — 모든 상태를 임시 폴더에 렌더`);

const tmp = mkdtempSync(join(tmpdir(), 'guide-render-'));
let failed;
try {
  const r = spawnSync(process.execPath, [ASTRO, 'build'], {
    cwd: root,
    encoding: 'utf8',
    env: { ...process.env, RENDER_ALL_GUIDES: '1', GUIDES_DIR: guidesDir, OUT_DIR: join(tmp, 'dist'), ASTRO_CACHE_DIR: join(tmp, 'cache') },
  });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  // eslint-disable-next-line no-control-regex
  const lines = out.replace(/\x1b\[[0-9;]*m/g, '').split(/\r?\n/);
  const warns = lines.filter((l) => /\[(WARN|ERROR)\]|error/i.test(l) && !/does not exist/.test(l));
  if (r.status !== 0) {
    failed = true;
    console.error('렌더 실패 — astro build 출력(끝부분):');
    console.error(lines.filter(Boolean).slice(-40).join('\n'));
  } else {
    const missing = docs.filter((d) => !existsSync(join(tmp, 'dist', 'guides', d.slug, 'index.html')));
    for (const d of missing) console.error(`페이지가 만들어지지 않음: ${d.id} (${d.status}) /guides/${d.slug}/ — ${d.file}`);
    // 같은 id·slug가 둘이면 Astro는 경고만 내고 하나를 버린다 → 실패로 본다
    const dup = warns.filter((l) => /duplicate/i.test(l));
    for (const l of dup) console.error(`중복 경고: ${l.trim()}`);
    failed = missing.length > 0 || dup.length > 0;
    for (const l of warns.filter((x) => !/duplicate/i.test(x))) console.warn(`빌드 경고: ${l.trim()}`);
  }
} finally {
  if (args.keep === true) console.log(`임시 산출물(배포 금지): ${tmp}`);
  else rmSync(tmp, { recursive: true, force: true });
}
console.log(failed ? '렌더 검사 실패' : `렌더 검사 통과: ${docs.length}개 모두 렌더됨(임시 산출물 삭제)`);
process.exit(failed ? 1 : 0);
