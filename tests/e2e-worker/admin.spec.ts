// 관리자 워크플로(ADR-003 §8 단계 3): 서버 역할 확인·같은 출처·감사 기록, 승인/반려/승인 취소, 관리자 화면, 배포 게이트(로컬 D1).
// 가이드 목록은 서버 시작 때 시험 픽스처로 로컬 D1에 올라와 있다(scripts/e2e-worker-server.mjs — 배포 때 npm run deploy가 하는 일과 같음).
import { spawnSync } from 'node:child_process';
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, test, type Browser } from '@playwright/test';
import { E2E_WORKER } from '../../scripts/lib/e2e-worker.mjs';
import { api, BASE, d1, newDevice, q, sid, signUpUi } from './helpers';

type Guide = { id: string; status: string; hash: string; gate: { state: string; label: string }; last: { action: string; by: string; reason: string | null } | null };
type List = { guides: Guide[] };

async function admin(browser: Browser, name: string) {
  const d = await newDevice(browser);
  await signUpUi(d.page, name);
  const token = await sid(d.ctx);
  const id = (await api<{ user: { id: string } }>(token, 'GET', '/api/me')).body.user.id;
  d1(`UPDATE users SET role = 'admin' WHERE id = ${q(id)}`); // 운영자가 DB에서만 지정(docs/DEPLOY_CLOUDFLARE.md §B-4)
  return { ...d, token, id };
}

/** 검토 중인 글 하나를 목록에 넣는다(콘텐츠 담당이 올리고 운영자가 목록을 올린 상황). 미리보기 비율·내용 판 파일 목록도 */
function addReviewGuide(id: string, body: string, { previewBytes = null as number | null, sourceBytes = 0, files = '[]' } = {}): string {
  const hash = id.toLowerCase().replace(/[^0-9a-f]/g, 'e').padEnd(64, '7').slice(0, 64);
  d1(
    `INSERT OR REPLACE INTO guide_manifest (guide_id, slug, title, category, editorial_status, hands_on_test_status, source_checked_at, content_updated_at, approved_by, approved_at, content_hash, hashed_files, body, preview_bytes, source_bytes, synced_at) VALUES (${q(id)}, 'test-review-${id.toLowerCase()}', '검토용 글 ${id}', 'creative', 'in_review', 'passed', '2026-11-26', '2026-11-26', NULL, NULL, ${q(hash)}, ${q(files)}, ${q(body)}, ${previewBytes ?? 'NULL'}, ${sourceBytes}, ${Date.now()})`,
  );
  return hash;
}

/** 배포와 같은 방법(manifestSql → wrangler d1 execute --file)으로 목록 한 행을 올린다 — 통째로 바꾸지 않고 한 행만 */
function uploadManifestRow(row: Record<string, unknown>) {
  const dir = mkdtempSync(join(tmpdir(), 'manifest-row-'));
  try {
    const rowFile = join(dir, 'row.json');
    const sqlFile = join(dir, 'row.sql');
    writeFileSync(rowFile, JSON.stringify(row));
    const gen = spawnSync(
      process.execPath,
      [
        '--input-type=module',
        '-e',
        `import { readFileSync, writeFileSync } from 'node:fs'; import { manifestSql } from './src/lib/pipeline/publish.ts'; writeFileSync(${JSON.stringify(sqlFile)}, manifestSql([JSON.parse(readFileSync(${JSON.stringify(rowFile)}, 'utf8'))], Date.now(), { replace: false }));`,
      ],
      { encoding: 'utf8' },
    );
    expect(gen.status, gen.stderr).toBe(0);
    const up = spawnSync(process.execPath, E2E_WORKER.wranglerArgs('d1', 'execute', 'DB', '--local', '--file', sqlFile, '--yes'), {
      encoding: 'utf8',
      env: { ...process.env, WRANGLER_SEND_METRICS: 'false' },
    });
    expect(up.status, up.stderr).toBe(0);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const decide = (token: string, body: Record<string, unknown>, headers: Record<string, string> = {}) => api<{ error?: string; gate?: { state: string } }>(token, 'POST', '/api/admin/guides/decision', body, headers);
const list = async (token: string) => (await api<List>(token, 'GET', '/api/admin/guides')).body.guides;
const guide = async (token: string, id: string) => (await list(token)).find((g) => g.id === id)!;

test('관리자 API: 서버 역할 확인·같은 출처·입력 검사·결정 규칙·감사 기록', async ({ browser }) => {
  const u = await newDevice(browser);
  await signUpUi(u.page, '일반 사용자');
  const userToken = await sid(u.ctx);
  for (const p of ['/api/admin/guides', '/api/admin/guides/detail?id=DA-001', '/api/admin/audit']) {
    expect((await api(null, 'GET', p)).status, `비로그인 ${p}`).toBe(401);
    expect((await api(userToken, 'GET', p)).status, `일반 사용자 ${p}`).toBe(403);
  }
  expect((await decide(userToken, { guideId: 'DA-001', action: 'approve', hash: 'a'.repeat(64) })).status).toBe(403);
  // 브라우저 쪽 값으로는 권한을 얻을 수 없다
  await u.page.evaluate(() => localStorage.setItem('role', 'admin'));
  expect((await api(userToken, 'GET', '/api/admin/guides', undefined, { cookie: `__Host-sid=${userToken}; role=admin` })).status).toBe(403);

  const a = await admin(browser, '관리자 A');
  const all = await list(a.token);
  expect(all.map((g) => g.id)).toEqual(['AI-002', 'AU-001', 'DA-001', 'EN-011', 'IN-002', 'SW-001']);
  expect(all.find((g) => g.id === 'AU-001')!.gate.state).toBe('blocked'); // 공개 상태인데 승인 기록 없음
  expect(all.find((g) => g.id === 'AI-002')!.gate.state).toBe('not-ready');
  const pubDetail = await api<{ body: string | null }>(a.token, 'GET', '/api/admin/guides/detail?id=DA-001');
  expect(pubDetail.body.body).toBeNull(); // 공개 글은 검토용 원문을 두지 않음

  const hash = addReviewGuide('CR-091', '검토용 원문 CR-091 본문');
  const detail = await api<{ body: string; history: unknown[] }>(a.token, 'GET', '/api/admin/guides/detail?id=CR-091');
  expect(detail.body).toMatchObject({ body: '검토용 원문 CR-091 본문', history: [] });
  expect((await api(a.token, 'GET', '/api/admin/guides/detail?id=../x')).status).toBe(400);
  expect((await api(a.token, 'GET', '/api/admin/guides/detail?id=CR-999')).status).toBe(404);

  // wrangler가 SQL 파일의 'BEGIN TRANSACTION;'·'COMMIT;'를 문자열 안에서도 지우던 문제(검토 L-1): 배포와 같은 경로로 올려 되읽으면 원문 그대로
  const tricky = "트랜잭션 예제\nBEGIN TRANSACTION;\nUPDATE t SET a = 1;\nCOMMIT;\n다시 BEGIN TRANSACTION; END;\n'; DROP TABLE users; --";
  uploadManifestRow({
    guide_id: 'DA-091',
    slug: 'test-sql-tx',
    title: 'SQL 트랜잭션',
    category: 'data',
    editorial_status: 'in_review',
    hands_on_test_status: 'passed',
    source_checked_at: '2026-11-26',
    content_updated_at: '2026-11-26',
    approved_by: null,
    approved_at: null,
    content_hash: 'd'.repeat(64),
    hashed_files: '[]',
    body: tricky,
    preview_bytes: 10,
    source_bytes: 10,
  });
  expect((await api<{ body: string }>(a.token, 'GET', '/api/admin/guides/detail?id=DA-091')).body.body).toBe(tricky);
  expect(d1<{ n: number }>('SELECT COUNT(*) AS n FROM users')[0].n).toBeGreaterThan(0);

  // 결정 API: JSON 객체가 아닌 본문(null·배열)은 400(검토 L-4 — 전에는 null이 500)
  for (const body of ['null', '[]', '"x"']) expect((await api(a.token, 'POST', '/api/admin/guides/decision', body)).status, body).toBe(400);
  // 관리자 결정도 계정 하루 쓰기 예산에 든다(검토 L-5)
  const quotaBefore = d1<{ w: number }>(`SELECT quota_writes AS w FROM users WHERE id = ${q(a.id)}`)[0].w;

  // 같은 출처 + JSON만
  expect((await decide(a.token, { guideId: 'CR-091', action: 'approve', hash }, { origin: 'https://evil.example' })).status).toBe(403);
  expect((await decide(a.token, { guideId: 'CR-091', action: 'approve', hash }, { 'content-type': 'text/plain' })).status).toBe(415);
  // 입력·결정 규칙
  expect((await decide(a.token, { guideId: 'CR-091', action: 'publish', hash })).status).toBe(400);
  expect(await decide(a.token, { guideId: 'CR-091', action: 'approve', hash: 'f'.repeat(64) })).toMatchObject({ status: 409, body: { error: 'stale-content' } });
  const draft = all.find((g) => g.id === 'AI-002')!;
  expect(await decide(a.token, { guideId: 'AI-002', action: 'approve', hash: draft.hash })).toMatchObject({ status: 409, body: { error: 'not-reviewable' } });
  expect(await decide(a.token, { guideId: 'CR-091', action: 'reject', hash })).toMatchObject({ status: 400, body: { error: 'reason-required' } });
  expect(await decide(a.token, { guideId: 'CR-091', action: 'reject', hash, reason: 'x'.repeat(501) })).toMatchObject({ status: 400, body: { error: 'reason-too-long' } });
  expect(await decide(a.token, { guideId: 'CR-091', action: 'revoke', hash, reason: '이유' })).toMatchObject({ status: 409, body: { error: 'not-approved' } });

  // 반려 → 승인 → 같은 판 다시 승인 거절 → 승인 취소
  expect((await decide(a.token, { guideId: 'CR-091', action: 'reject', hash, reason: '출처 2개가 확인되지 않음' })).body.gate).toMatchObject({ state: 'rejected' });
  expect((await decide(a.token, { guideId: 'CR-091', action: 'approve', hash })).body.gate).toMatchObject({ state: 'approved-pending' });
  expect(await decide(a.token, { guideId: 'CR-091', action: 'approve', hash })).toMatchObject({ status: 409, body: { error: 'already-approved' } });
  expect((await decide(a.token, { guideId: 'CR-091', action: 'revoke', hash, reason: '공개 보류' })).status).toBe(200);
  expect((await guide(a.token, 'CR-091')).last).toMatchObject({ action: 'revoke', by: '관리자 A', reason: '공개 보류' });
  expect(d1<{ w: number }>(`SELECT quota_writes AS w FROM users WHERE id = ${q(a.id)}`)[0].w).toBe(quotaBefore + 6); // 결정 3번 × 2행

  // 기록: publications(누가·어느 판) + 감사 로그(대상 글), 고치거나 지우는 API 없음
  const pubs = d1<{ action: string; actor_id: string; content_hash: string }>(`SELECT action, actor_id, content_hash FROM publications WHERE guide_id = 'CR-091' ORDER BY id`);
  expect(pubs.map((p) => p.action)).toEqual(['reject', 'approve', 'revoke']);
  expect(pubs.every((p) => p.actor_id === a.id && p.content_hash === hash)).toBe(true);
  const audit = await api<{ audit: { action: string; target: string; actor_id: string }[] }>(a.token, 'GET', '/api/admin/audit');
  expect(audit.body.audit.filter((x) => x.target === 'CR-091').map((x) => x.action)).toEqual(['guide-revoke', 'guide-approve', 'guide-reject']);
  for (const m of ['PUT', 'PATCH', 'DELETE']) expect((await api(a.token, m, '/api/admin/guides/decision', {})).status, m).toBe(404);
  await u.ctx.close();
  await a.ctx.close();
});

test('관리자 화면: 검토용 원문을 보고 반려·승인, 권한 없는 계정은 막힘', async ({ browser }) => {
  const a = await admin(browser, '관리자 B');
  addReviewGuide('CR-092', '화면에서 보는 검토용 원문 CR-092', {
    previewBytes: 600,
    sourceBytes: 1000,
    files: JSON.stringify([{ path: 'docs/practice/CR-092/run.py', sha: 'abc123def456' }]),
  });
  await a.page.goto('/admin/');
  const panel = a.page.getByTestId('admin-panel');
  await expect(panel).toHaveAttribute('data-state', 'ready');
  await expect(a.page.getByTestId('admin-summary')).toContainText('배포 막힘');
  const card = a.page.locator('[data-guide="CR-092"]');
  await expect(card.getByTestId('gate-CR-092')).toHaveAttribute('data-gate', 'review');
  await card.getByText('검토용 원문·결정 이력').click();
  await expect(card.getByTestId('preview-CR-092')).toHaveText('화면에서 보는 검토용 원문 CR-092');
  // 미리보기가 잘렸다는 표시와 내용 판에 든 파일 목록(검토 L-2)
  await expect(card.getByTestId('preview-percent-CR-092')).toContainText('미리보기 60% — 나머지는 저장소 파일에서 확인');
  await expect(card.getByTestId('files-CR-092')).toContainText('docs/practice/CR-092/run.py');

  await card.getByRole('button', { name: '반려…' }).click();
  await expect(card.getByRole('button', { name: '반려 확정' })).toBeDisabled(); // 사유 없으면 못 누름
  await card.getByLabel(/반려 사유/).fill('실습 증거 경로가 없음');
  await card.getByRole('button', { name: '반려 확정' }).click();
  await expect(card.getByTestId('gate-CR-092')).toHaveAttribute('data-gate', 'rejected');
  await expect(card.getByTestId('last-CR-092')).toContainText('실습 증거 경로가 없음');

  await card.getByRole('button', { name: '승인…' }).click();
  await expect(card.getByTestId('approve-truncated-CR-092')).toContainText('원문의 60%뿐입니다');
  await card.getByRole('button', { name: '승인 확정' }).click();
  await expect(card.getByTestId('gate-CR-092')).toHaveAttribute('data-gate', 'approved-pending');
  await expect(card.getByTestId('last-CR-092')).toContainText('관리자 B');
  await expect(a.page.getByTestId('admin-audit')).toContainText('guide-approve');
  expect(await a.page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true);

  // 일반 사용자·로그아웃 상태
  const u = await newDevice(browser);
  await signUpUi(u.page, '권한 없음');
  await u.page.goto('/admin/');
  await expect(u.page.getByTestId('admin-panel')).toHaveAttribute('data-state', 'forbidden');
  await u.page.getByRole('link', { name: '내 공간' }).first().click();
  await u.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await u.page.goto('/admin/');
  await expect(u.page.getByTestId('admin-panel')).toHaveAttribute('data-state', 'signed-out');
  await a.ctx.close();
  await u.ctx.close();
});

test('배포 게이트(로컬 D1): 승인 기록 없음 → 승인 → 승인 표시 다름 → publish:apply → 통과, 승인 취소 → 다시 막힘', async ({ browser }) => {
  test.setTimeout(180_000); // wrangler d1 execute를 여러 번 띄운다(각 수 초)
  // 픽스처를 저장소 안의 무시 폴더에 복사해 그 사본으로 목록·게이트·publish:apply를 돌린다(추적되는 픽스처 파일은 건드리지 않음)
  const copy = '.wrangler/e2e-gate-guides';
  rmSync(copy, { recursive: true, force: true });
  cpSync('tests/fixtures/guides', copy, { recursive: true });
  const env = { ...process.env, WRANGLER_SEND_METRICS: 'false' };
  const local = ['--local', '--config', `${E2E_WORKER.out}/server/wrangler.json`, '--persist-to', E2E_WORKER.state, '--guides', copy];
  const gate = () => spawnSync(process.execPath, ['scripts/publish-gate.mjs', ...local], { encoding: 'utf8', env });
  const apply = (...extra: string[]) => spawnSync(process.execPath, ['scripts/publish-apply.mjs', ...local, ...extra], { encoding: 'utf8', env });
  try {
    // 배포의 목록 올리기와 같은 방법으로 사본 목록을 올린다
    const sql = join(E2E_WORKER.state, 'gate-copy.sql');
    const gen = spawnSync(process.execPath, ['scripts/guide-manifest.mjs', '--guides', copy, '--out', sql], { encoding: 'utf8', env });
    expect(gen.status, gen.stderr).toBe(0);
    const up = spawnSync(process.execPath, E2E_WORKER.wranglerArgs('d1', 'execute', 'DB', '--local', '--file', sql, '--yes'), { encoding: 'utf8', env });
    expect(up.status, up.stderr).toBe(0);

    const before = gate();
    expect(before.status).toBe(1);
    expect(before.stderr).toContain('AU-001 (published): 공개 상태인데 승인 기록이 없음');

    const a = await admin(browser, '관리자 C');
    for (const g of await list(a.token)) {
      if (g.status === 'published' && g.last?.action !== 'approve') expect((await decide(a.token, { guideId: g.id, action: 'approve', hash: g.hash })).status, g.id).toBe(200);
    }
    // 승인했어도 공개 화면의 승인 표시(픽스처: TEST-FIXTURE·옛 날짜)가 승인 기록과 다르면 막힘(검토 L-3)
    const copyDiff = gate();
    expect(copyDiff.status).toBe(1);
    expect(copyDiff.stderr).toMatch(/AU-001 \(published\): 공개 화면의 승인 표시\(TEST-FIXTURE, [0-9-]+\)가 승인 기록\(관리자, /);
    // publish:apply가 사본의 승인 표시만 맞춘다(내용 판 그대로) → 통과
    const applied = apply();
    expect(applied.status, applied.stderr).toBe(0);
    expect(applied.stdout).toContain('AU-001: published → published — 관리자 승인(D1)');
    expect(readFileSync(`${copy}/AU-001.mdx`, 'utf8')).toContain("approved_by: '관리자'");
    const ok = gate();
    expect(ok.status, ok.stderr).toBe(0);
    expect(ok.stdout).toContain('공개 게이트 통과(local D1)');

    const au = await guide(a.token, 'AU-001');
    expect((await decide(a.token, { guideId: 'AU-001', action: 'revoke', hash: au.hash, reason: '시험: 공개 내리기' })).status).toBe(200);
    const blocked = gate();
    expect(blocked.status).toBe(1);
    expect(blocked.stderr).toContain('AU-001 (published): 승인 취소됨');

    // publish:apply --dry-run: 내릴 글을 알려 주고 파일은 바꾸지 않는다
    const original = readFileSync(`${copy}/AU-001.mdx`, 'utf8');
    const dry = apply('--dry-run');
    expect(dry.status, dry.stderr).toBe(0);
    expect(dry.stdout).toContain('AU-001: published → in_review — 승인 취소(D1)');
    expect(readFileSync(`${copy}/AU-001.mdx`, 'utf8')).toBe(original);

    expect((await decide(a.token, { guideId: 'AU-001', action: 'approve', hash: au.hash })).status).toBe(200);
    expect(gate().status).toBe(0); // 오늘 다시 승인 → 사본의 승인일(오늘)과 같음
    expect(BASE).toContain('localhost');
    await a.ctx.close();
  } finally {
    rmSync(copy, { recursive: true, force: true });
  }
});
