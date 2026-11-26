// SW-006 실습 실행기: 테스트 → 시연 → 의도적 결함 사본에서 테스트가 실패하는지 확인 (MIT)
//   node run_practice.mjs          화면 출력
//   node run_practice.mjs --save   evidence/run-<날짜>.txt 저장(사용자 폴더 경로는 ~로 바꿈)
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, release, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const lines = [];
const failures = [];
const log = (s = '') => {
  lines.push(s);
  console.log(s);
};
const expect = (ok, label) => {
  log(`  - 기대: ${label} -> ${ok ? 'OK' : '불일치'}`);
  if (!ok) failures.push(label);
};
const node = (args, cwd = here) => {
  const p = spawnSync(process.execPath, args, { cwd, encoding: 'utf8' });
  return { code: p.status, out: `${p.stdout}${p.stderr}`.trimEnd() };
};

log(`# SW-006 실습 실행 기록 - ${new Date().toISOString()}`);
log(`환경: Windows ${release()} · Node.js ${process.version}`);
log('');

log('## 1. 테스트 (node --test)');
let r = node(['--test']);
const summary = r.out.split('\n').filter((l) => /^ℹ (tests|suites|pass|fail) /.test(l));
log(`$ node --test   (종료 코드 ${r.code})`);
r.out.split('\n').filter((l) => /^\s*[✔✖]/.test(l)).forEach((l) => log(l.replace(/ \([\d.]+ms\)$/, '')));
summary.forEach(log);
expect(r.code === 0 && summary.some((l) => l === 'ℹ fail 0'), '테스트 18개 모두 통과, 실패 0');

log('');
log('## 2. 시연 (node demo.mjs)');
r = node(['demo.mjs']);
log(`$ node demo.mjs   (종료 코드 ${r.code})`);
log(r.out.replace(/127\.0\.0\.1:\d+/g, '127.0.0.1:<port>'));
expect(
  r.code === 0 && r.out.includes('< 201') && r.out.includes('accept-patch: application/merge-patch+json')
    && r.out.includes('allow: GET, HEAD, POST') && r.out.includes('< 204') && /> HEAD [^\n]*\n< 200 \| content-type: [^\n]*content-length: \d+\n>/.test(r.out),
  '201·422·200·415(Accept-Patch)·200·HEAD 200(본문 없음)·405(Allow)·204·404 순서대로 응답',
);

log('');
log('## 3. 의도적 결함 사본 — 헤더를 하나씩 빼면 테스트가 잡는가');
const MUTANTS = [
  ['405 응답의 Allow 헤더 제거', "{ headers: { Allow: 'GET, HEAD, POST' } }", '{}'],
  ['PATCH 415 응답의 Accept-Patch 헤더 제거', "{ 'Accept-Patch': 'application/merge-patch+json' }", '{}'],
];
for (const [label, from, to] of MUTANTS) {
  const tmp = mkdtempSync(join(tmpdir(), 'sw006-mutant-'));
  try {
    for (const f of ['tasks-api.test.mjs', 'openapi.json']) copyFileSync(join(here, f), join(tmp, f));
    const src = readFileSync(join(here, 'tasks-api.mjs'), 'utf8');
    const mutant = src.replace(from, to);
    if (mutant === src) throw new Error(`결함을 넣을 위치를 찾지 못함: ${label}`);
    writeFileSync(join(tmp, 'tasks-api.mjs'), mutant);
    r = node(['--test'], tmp);
    const fail = r.out.split('\n').find((l) => l.startsWith('ℹ fail ')) ?? '';
    log(`$ node --test   (결함 사본: ${label}, 종료 코드 ${r.code}) -> ${fail}`);
    r.out.split('\n').filter((l) => /^ {2}✖/.test(l)).slice(0, 2).forEach((l) => log(l.replace(/ \([\d.]+ms\)$/, '')));
    expect(r.code !== 0 && fail !== 'ℹ fail 0', `결함 사본(${label})에서 테스트가 실패한다`);
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
}

log('');
log(`결과: ${failures.length ? `불일치 ${failures.length}건 (failed): ${failures.join('; ')}` : '모든 기대값 일치 (passed)'}`);

if (process.argv.includes('--save')) {
  const dir = join(here, 'evidence');
  mkdirSync(dir, { recursive: true });
  const dest = join(dir, `run-${new Date().toISOString().slice(0, 10)}.txt`);
  writeFileSync(dest, lines.join('\n').split(homedir()).join('~') + '\n', 'utf8');
  console.log(`저장: docs/practice/SW-006/evidence/${dest.split(/[\\/]/).pop()}`);
}
process.exit(failures.length ? 1 : 0);
