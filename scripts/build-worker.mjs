// Worker 빌드(ADR-003 §8 단계 1): 정적 빌드와 같은 검사 순서로, 서버(/api/*)가 포함된 산출물을 만든다.
//   콘텐츠 검사 → astro build(BUILD_TARGET=worker) → 검색 색인 → 배포 파일 → 빌드 후 검사(정적 자산 + 서버 번들)
// 산출물: <out>/client(정적 자산) + <out>/server(Worker). 기본 out = dist-worker.
// 사용: node scripts/build-worker.mjs [--out dist-worker] [--guides <폴더>] [--deploy]
//   --deploy  배포용: SITE_URL 필수(https 실제 주소), 사이트맵 주소 엄격 검사. 배포 자체(wrangler deploy)는 하지 않는다.
// 정적 배포(대시보드 업로드)는 지금처럼 npm run build / build:deploy → dist 를 쓴다(이 스크립트와 무관).
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from '../src/lib/pipeline/load.ts';

const args = parseArgs(process.argv.slice(2));
const out = typeof args.out === 'string' ? args.out : 'dist-worker';
const deploy = args.deploy === true;
const ASTRO = resolve('node_modules', 'astro', 'bin', 'astro.mjs');
const base = { ...process.env, ...(typeof args.guides === 'string' ? { GUIDES_DIR: args.guides } : {}) };
const generatedConfig = () => {
  try {
    return JSON.parse(readFileSync(join(out, 'server', 'wrangler.json'), 'utf8'));
  } catch {
    return null;
  }
};
// 배포 빌드는 게이트를 거친 글 묶음만(관리자 보안 검토 M-2·L-6): 빌드 앞뒤로 게이트 통과 기록과 대조한다 — 그 사이 글이 바뀌어도 잡는다
const steps = [
  ...(deploy ? [{ args: ['scripts/check-site-url.mjs'], env: {} }, { args: ['scripts/check-publish-gate.mjs'], env: {} }] : []),
  { args: ['scripts/check-content.mjs'], env: {} },
  { args: [ASTRO, 'build'], env: { BUILD_TARGET: 'worker', OUT_DIR: out } },
  { args: ['scripts/build-search-index.mjs'], env: { OUT_DIR: join(out, 'client') } },
  // Turnstile 사이트 키가 생성 설정(vars)에 있으면 CSP에 허용(사이트 키는 공개 값)
  { args: ['scripts/write-deploy-files.mjs'], env: () => ({ OUT_DIR: join(out, 'client'), TURNSTILE_SITE_KEY: generatedConfig()?.vars?.TURNSTILE_SITE_KEY ?? '' }) },
  {
    args: ['scripts/verify-build.mjs', ...(deploy ? [] : ['--allow-local-site'])],
    env: { OUT_DIR: join(out, 'client'), SERVER_DIR: join(out, 'server') },
  },
  ...(deploy ? [{ args: ['scripts/check-publish-gate.mjs'], env: {} }] : []),
];
for (const s of steps) {
  const r = spawnSync(process.execPath, s.args, { env: { ...base, ...(typeof s.env === 'function' ? s.env() : s.env) }, stdio: 'inherit' });
  if (r.status !== 0) {
    console.error(`Worker 빌드 실패: node ${s.args.join(' ')}`);
    process.exit(r.status ?? 1);
  }
}
// 생성된 Worker 설정 검사(보안 검토 M-1): 버전·미리보기 주소 끔, 사이트 주소(SITE_ORIGIN) 있음, 배포 빌드는 SITE_URL과 같아야 함
const generated = generatedConfig() ?? {};
const problems = [];
if (generated.preview_urls !== false) problems.push('preview_urls가 false가 아님(버전 URL이 운영 D1을 씀)');
const siteOrigin = generated.vars?.SITE_ORIGIN;
if (typeof siteOrigin !== 'string' || !/^https:\/\//.test(siteOrigin)) problems.push('vars.SITE_ORIGIN(https 사이트 주소)이 없음');
if (deploy && typeof siteOrigin === 'string' && new URL(siteOrigin).origin !== new URL(process.env.SITE_URL ?? 'http://invalid').origin)
  problems.push(`vars.SITE_ORIGIN(${siteOrigin})이 SITE_URL(${process.env.SITE_URL})과 다름 — wrangler.jsonc를 고치거나 SITE_URL을 확인`);
if (!generated.triggers?.crons?.length) problems.push('정기 정리 Cron(triggers.crons)이 없음');
// 비밀 값은 vars에 두지 않는다(Workers Secret으로만): 챌린지 키·Turnstile 비밀 키(재확인 R-4)
for (const k of ['CHALLENGE_KEY', 'CHALLENGE_KEY_PREVIOUS', 'TURNSTILE_SECRET']) if (generated.vars?.[k]) problems.push(`vars.${k}가 설정 파일에 있음 — wrangler secret put ${k}로만 넣기`);
if (problems.length) {
  console.error(['Worker 설정 검사 실패:', ...problems.map((p) => `- ${p}`)].join('\n'));
  process.exit(1);
}
console.log(`Worker 설정 검사 통과: preview_urls=false, SITE_ORIGIN=${siteOrigin}, Cron ${generated.triggers.crons.join(', ')}`);

// wrangler는 마지막 빌드를 가리키는 .wrangler/deploy/config.json을 따른다. 기본 산출물이 아닌 빌드(시험용 픽스처 등)가
// 남긴 가리킴은 지워서, 나중의 wrangler 명령이 시험 빌드를 실제 배포로 착각하지 않게 한다.
const redirect = join('.wrangler', 'deploy', 'config.json');
if (out !== 'dist-worker' && existsSync(redirect)) rmSync(redirect);
console.log(`Worker 빌드 완료: ${out}/client(정적 자산) + ${out}/server(Worker)${deploy ? '' : ' — 로컬 확인용(배포 금지)'}`);
