// 명령줄 스크립트 음성 테스트: 일부러 틀린 픽스처 폴더에서 실제로 exit 1(빌드 차단)이 나는지, 정상 폴더는 통과하는지.
import { execFile, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

const node = (args: string[]) => spawnSync(process.execPath, args, { encoding: 'utf8', env: { ...process.env, GUIDES_DIR: '' } });
const nodeAsync = (args: string[]) =>
  new Promise<{ status: number; stdout: string; stderr: string }>((resolve) =>
    execFile(process.execPath, args, { encoding: 'utf8' }, (err, stdout, stderr) =>
      resolve({ status: err ? Number((err as { code?: number }).code ?? 1) : 0, stdout, stderr }),
    ),
  );
const FIX = 'tests/fixtures/pipeline';

function checkJson(dir: string) {
  const r = node(['scripts/check-content.mjs', '--guides', `${FIX}/${dir}`, '--today', '2026-11-25', '--json']);
  return { status: r.status, out: JSON.parse(r.stdout) as { errors: number; issues: { rule: string; level: string }[] } };
}

describe('check-content (빌드 차단)', () => {
  it('정상 픽스처는 exit 0', () => {
    const { status, out } = checkJson('good');
    expect(out.errors).toBe(0);
    expect(status).toBe(0);
  });

  it.each([
    ['bad-duplicates', ['id-duplicate', 'slug-duplicate', 'title-duplicate', 'summary-duplicate', 'id-not-in-backlog', 'related-unknown-id']],
    ['bad-review', ['review-needs-sources', 'review-needs-checked-date', 'date-in-future', 'date-invalid']],
    ['bad-similar', ['body-near-duplicate']],
    [
      'bad-evidence',
      ['ref-missing-file', 'image-kind-missing', 'screenshot-needs-capture-record', 'media-kind-mismatch', 'evidence-not-verifiable', 'guide-link-missing', 'guide-link-unpublished', 'ref-outside-repo'],
    ],
    ['bad-frontmatter', ['frontmatter-invalid']],
  ])('음성: %s → exit 1, 원인 규칙을 모두 보고', (dir, expected) => {
    const { status, out } = checkJson(dir);
    expect(status).toBe(1);
    const errs = new Set(out.issues.filter((i) => i.level === 'error').map((i) => i.rule));
    for (const rule of expected) expect(errs.has(rule), `${dir}: ${rule}`).toBe(true);
  });

  it('사람이 읽는 출력에 파일 위치와 고치는 방법이 있다', () => {
    const r = node(['scripts/check-content.mjs', '--guides', `${FIX}/bad-review`, '--today', '2026-11-25']);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('tests/fixtures/pipeline/bad-review/AU-002.mdx');
    expect(r.stderr).toContain('→ ');
    expect(r.stdout).toContain('빌드 차단');
  });

  it('--strict는 경고도 실패로 본다', () => {
    expect(node(['scripts/check-content.mjs', '--guides', `${FIX}/good`, '--today', '2026-11-25']).status).toBe(0);
    expect(node(['scripts/check-content.mjs', '--guides', `${FIX}/good`, '--today', '2026-11-25', '--strict']).status).toBe(1);
  });

  it('가이드 폴더가 없으면(실제 콘텐츠 0개) 통과', () => {
    expect(node(['scripts/check-content.mjs', '--guides', `${FIX}/없는-폴더`]).status).toBe(0);
  });

  it('음성: 참조 파일이 있어도 .gitignore에 걸려 커밋되지 않으면 exit 1 (ref-git-ignored)', () => {
    // reports/ 는 .gitignore 대상 → 그 안의 증거 로그는 이 폴더에만 있고 커밋되지 않는 파일이다
    const dir = join('reports', `ignored-fixture-${process.pid}`);
    mkdirSync(dir, { recursive: true });
    try {
      writeFileSync(join(dir, 'run.log'), '가짜 실습 로그');
      writeFileSync(
        join(dir, 'IN-003.mdx'),
        [
          '---',
          'id: IN-003',
          'slug: pipe-ignored-evidence',
          'category: infra',
          "project_title: '무시되는 증거 시험'",
          "summary: '증거 파일이 gitignore에 걸린 음성 픽스처입니다'",
          "source_urls: ['https://code.claude.com/docs/en/overview']",
          'source_checked_at: 2026-11-20',
          "hands_on_test_status: 'passed'",
          `hands_on_test_evidence: ['${dir.split('\\').join('/')}/run.log']`,
          "editorial_status: 'draft'",
          '---',
          '본문',
        ].join('\n'),
      );
      const r = node(['scripts/check-content.mjs', '--guides', dir, '--today', '2026-11-25', '--json']);
      const out = JSON.parse(r.stdout) as { issues: { rule: string; level: string; message: string }[] };
      expect(r.status).toBe(1);
      const hit = out.issues.find((i) => i.rule === 'ref-git-ignored');
      expect(hit?.level).toBe('error');
      expect(hit?.message).toContain('run.log');
      // 같은 로그를 무시되지 않는 픽스처 위치(tests/fixtures/**/*.log 예외)에 두면 이 오류는 없다
      expect(checkJson('good').out.issues.some((i) => i.rule === 'ref-git-ignored')).toBe(false);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe('content-status (현황 집계)', () => {
  it('정상 픽스처: 분야별 상태 수와 공개 수(published만)', () => {
    const r = node(['scripts/content-status.mjs', '--guides', `${FIX}/good`, '--json']);
    expect(r.status).toBe(0);
    const j = JSON.parse(r.stdout);
    expect(j.byCategory.software.published).toBe(1);
    expect(j.byCategory.automation.in_review).toBe(1);
    expect(j.byCategory.data.draft).toBe(1);
    expect(j.publicTotal).toBe(1);
    expect(j.totals.planned).toBe(125);
    // 숫자만: 제목·요약이 들어가지 않는다
    expect(r.stdout).not.toContain('파이프라인 픽스처');
    expect(r.stdout).not.toContain('포트폴리오');
  });

  it('중복·백로그 밖 ID는 집계에서 빼고 문제 수로 알린다', () => {
    const j = JSON.parse(node(['scripts/content-status.mjs', '--guides', `${FIX}/bad-duplicates`, '--json']).stdout);
    expect(j.problems).toEqual({ unknownIds: 1, duplicateIds: 1, invalidStatus: 0 });
    expect(j.totals.draft).toBe(1);
  });
});

describe('check-links (네트워크, 로컬 서버로 재현)', () => {
  let server: Server;
  let base = '';
  let out = '';
  beforeAll(async () => {
    server = createServer((req, res) => {
      if (req.url === '/moved') res.writeHead(308, { location: '/ok' }).end();
      else res.writeHead(req.url === '/ok' ? 200 : 404).end();
    });
    await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    out = mkdtempSync(join(tmpdir(), 'linkcheck-'));
  });
  afterAll(() => {
    server.close();
    rmSync(out, { recursive: true, force: true });
  });
  const run = (...extra: string[]) => nodeAsync(['scripts/check-links.mjs', '--guides', `${FIX}/없는-폴더`, '--out-dir', out, ...extra]);

  it('깨진 링크가 있으면 exit 1, 보고서에 단계별 응답과 확인 시각', async () => {
    const r = await run('--url', `${base}/gone`, '--url', `${base}/moved`);
    expect(r.status).toBe(1);
    const rep = JSON.parse(readFileSync(join(out, 'link-check.json'), 'utf8'));
    expect(rep.totals).toMatchObject({ all: 2, broken: 1, redirect: 1 });
    const moved = rep.results.find((x: { url: string }) => x.url.endsWith('/moved'));
    expect(moved.hops.map((h: { status: number }) => h.status)).toEqual([308, 200]);
    expect(moved.checkedAt).toMatch(/^\d{4}-/);
    expect(readFileSync(join(out, 'link-check.md'), 'utf8')).toContain('리다이렉트(갱신 권장)');
  });

  it('리다이렉트만 있으면 exit 0, --fail-on-redirect면 exit 1', async () => {
    expect((await run('--url', `${base}/moved`)).status).toBe(0);
    expect((await run('--url', `${base}/moved`, '--fail-on-redirect')).status).toBe(1);
  });

  it('--from-file 로 문서 안의 https URL을 모은다(점검 없이 개수만 확인: 깨짐 무시)', async () => {
    const f = join(out, 'list.md');
    writeFileSync(f, `- https://127.0.0.1:1/a\n- 텍스트 https://127.0.0.1:1/b.\n- http://무시됨/`);
    const r = await run('--from-file', f, '--timeout', '1000', '--no-fail');
    expect(r.status).toBe(0);
    expect(r.stdout).toContain('2개 URL');
  });
});

describe('search-eval (질문 세트 검증 단계)', () => {
  it('음성: 잘못된 질문 세트는 브라우저를 띄우기 전에 exit 1', () => {
    const dir = mkdtempSync(join(tmpdir(), 'qset-'));
    const f = join(dir, 'q.json');
    writeFileSync(f, JSON.stringify({ version: 1, cases: [{ q: '가', expect: ['SW-999'], type: 'plain' }] }));
    const r = node(['scripts/search-eval.mjs', '--questions', f]);
    rmSync(dir, { recursive: true, force: true });
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('백로그에 없는 ID: SW-999');
  });

  it('음성: 빌드 결과(Pagefind)가 없으면 exit 1', () => {
    const r = node(['scripts/search-eval.mjs', '--dist', `${FIX}/없는-dist`]);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('npm run build');
  });
});
