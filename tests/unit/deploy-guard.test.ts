// 배포 경로 방어(관리자 보안 검토 M-2·L-6): npm run deploy는 원격에 닿기 전에 글 폴더를 바꾸는 환경 변수를 거절하고,
// 배포 빌드는 게이트 통과 기록과 '지금 빌드할 공개 글'이 같을 때만 진행한다. 모두 원격 명령 없이 끝나는 앞 단계만 시험한다.
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { publicHashes } from '@/lib/pipeline/publish';
import { repoManifest } from '../../scripts/lib/publish.mjs';

const node = (args: string[], env: Record<string, string | undefined> = {}) => {
  const e: Record<string, string | undefined> = { ...process.env, WRANGLER_SEND_METRICS: 'false', ...env };
  for (const k of Object.keys(e)) if (e[k] === undefined) delete e[k];
  return spawnSync(process.execPath, args, { encoding: 'utf8', env: e as NodeJS.ProcessEnv });
};

describe('npm run deploy: 원격 전에 멈추는 환경', () => {
  it('GUIDES_DIR·OUT_DIR이 있으면 1단계에서 멈춘다(게이트와 빌드가 다른 글을 보지 않게)', () => {
    for (const [k, v] of [
      ['GUIDES_DIR', './tests/fixtures/guides'],
      ['OUT_DIR', './dist-other'],
    ]) {
      const r = node(['scripts/deploy.mjs', '--check-only'], { [k]: v, SITE_URL: 'https://example.invalid' });
      expect(r.status, k).toBe(1);
      expect(r.stderr).toContain(`환경 변수 ${k}가 있습니다`);
      expect(r.stdout).not.toContain('[2]'); // 마이그레이션 확인(원격)까지 가지 않음
    }
  });
  it('SITE_URL이 없으면 멈춘다', () => {
    const r = node(['scripts/deploy.mjs', '--check-only'], { GUIDES_DIR: undefined, OUT_DIR: undefined, SITE_URL: undefined });
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('SITE_URL이 없습니다');
  });
});

describe('배포 빌드의 게이트 통과 기록 대조(check-publish-gate)', () => {
  const dir = mkdtempSync(join(tmpdir(), 'gate-rec-'));
  const recPath = join(dir, 'publish-gate.json');
  const run = (env: Record<string, string | undefined> = {}) => node(['scripts/check-publish-gate.mjs'], { CXG_GATE_RECORD: recPath, GUIDES_DIR: undefined, ...env });
  const rows = repoManifest();
  const write = (over: Record<string, unknown> = {}) =>
    writeFileSync(recPath, JSON.stringify({ at: Date.now(), target: 'remote', guidesDir: resolve('src/content/guides'), guides: publicHashes(rows), ...over }));

  it('기록이 없으면 실패(게이트를 거치지 않은 build:worker:deploy·build:deploy)', () => {
    const r = run();
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('게이트 통과 기록이 없습니다');
  });
  it('저장소 공개 글과 같은 기록이면 통과', () => {
    write();
    const r = run();
    expect(r.status, r.stderr).toBe(0);
    expect(r.stdout).toContain('공개 게이트 대조 통과');
  });
  it('다른 글 폴더(GUIDES_DIR)로 빌드하면 실패', () => {
    write();
    const r = run({ GUIDES_DIR: './tests/fixtures/guides' });
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('글 폴더가 다름');
  });
  it('게이트 뒤 내용 판이 바뀐 것처럼 다르면 실패', () => {
    const first = Object.keys(publicHashes(rows))[0];
    write({ guides: { ...publicHashes(rows), [first]: '0'.repeat(64) } });
    const r = run();
    expect(r.status).toBe(1);
    expect(r.stderr).toContain(`${first}: 게이트 뒤 내용이 바뀜`);
  });
  it('publish:gate --record는 --remote와만', () => {
    const r = node(['scripts/publish-gate.mjs', '--local', '--record'], { CXG_GATE_RECORD: recPath });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('--record는 --remote와만');
  });
});
