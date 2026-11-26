// 관리자 워크플로(ADR-003 §8 단계 3): 서버 역할 확인·같은 출처·감사 기록, 승인/반려/승인 취소, 관리자 화면, 배포 게이트(로컬 D1).
// 가이드 목록은 서버 시작 때 시험 픽스처로 로컬 D1에 올라와 있다(scripts/e2e-worker-server.mjs — 배포 때 npm run deploy가 하는 일과 같음).
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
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

/** 검토 중인 글 하나를 목록에 넣는다(콘텐츠 담당이 올리고 운영자가 목록을 올린 상황) */
function addReviewGuide(id: string, body: string): string {
  const hash = id.toLowerCase().replace(/[^0-9a-f]/g, 'e').padEnd(64, '7').slice(0, 64);
  d1(
    `INSERT OR REPLACE INTO guide_manifest (guide_id, slug, title, category, editorial_status, hands_on_test_status, source_checked_at, content_updated_at, approved_by, approved_at, content_hash, body, synced_at) VALUES (${q(id)}, 'test-review-${id.toLowerCase()}', '검토용 글 ${id}', 'creative', 'in_review', 'passed', '2026-11-26', '2026-11-26', NULL, NULL, ${q(hash)}, ${q(body)}, ${Date.now()})`,
  );
  return hash;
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
  addReviewGuide('CR-092', '화면에서 보는 검토용 원문 CR-092');
  await a.page.goto('/admin/');
  const panel = a.page.getByTestId('admin-panel');
  await expect(panel).toHaveAttribute('data-state', 'ready');
  await expect(a.page.getByTestId('admin-summary')).toContainText('배포 막힘');
  const card = a.page.locator('[data-guide="CR-092"]');
  await expect(card.getByTestId('gate-CR-092')).toHaveAttribute('data-gate', 'review');
  await card.getByText('검토용 원문·결정 이력').click();
  await expect(card.getByTestId('preview-CR-092')).toHaveText('화면에서 보는 검토용 원문 CR-092');

  await card.getByRole('button', { name: '반려…' }).click();
  await expect(card.getByRole('button', { name: '반려 확정' })).toBeDisabled(); // 사유 없으면 못 누름
  await card.getByLabel(/반려 사유/).fill('실습 증거 경로가 없음');
  await card.getByRole('button', { name: '반려 확정' }).click();
  await expect(card.getByTestId('gate-CR-092')).toHaveAttribute('data-gate', 'rejected');
  await expect(card.getByTestId('last-CR-092')).toContainText('실습 증거 경로가 없음');

  await card.getByRole('button', { name: '승인…' }).click();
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

test('배포 게이트(로컬 D1): 승인 기록 없는 공개 글은 막고, 승인하면 통과, 승인 취소하면 다시 막는다', async ({ browser }) => {
  test.setTimeout(120_000); // wrangler d1 execute를 다섯 번 띄운다(각 수 초)
  const gate = (...extra: string[]) =>
    spawnSync(
      process.execPath,
      ['scripts/publish-gate.mjs', '--local', '--config', `${E2E_WORKER.out}/server/wrangler.json`, '--persist-to', E2E_WORKER.state, '--guides', './tests/fixtures/guides', ...extra],
      { encoding: 'utf8', env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } },
    );
  const before = gate();
  expect(before.status).toBe(1);
  expect(before.stderr).toContain('AU-001 (published): 공개 상태인데 승인 기록이 없음');

  const a = await admin(browser, '관리자 C');
  for (const g of await list(a.token)) {
    if (g.status === 'published' && g.gate.state !== 'ok') expect((await decide(a.token, { guideId: g.id, action: 'approve', hash: g.hash })).status, g.id).toBe(200);
  }
  const ok = gate();
  expect(ok.status, ok.stderr).toBe(0);
  expect(ok.stdout).toContain('공개 게이트 통과(local D1)');

  const au = await guide(a.token, 'AU-001');
  expect((await decide(a.token, { guideId: 'AU-001', action: 'revoke', hash: au.hash, reason: '시험: 공개 내리기' })).status).toBe(200);
  const blocked = gate();
  expect(blocked.status).toBe(1);
  expect(blocked.stderr).toContain('AU-001 (published): 승인 취소됨');

  // publish:apply --dry-run: 내릴 글을 알려 주고 파일은 바꾸지 않는다
  const file = 'tests/fixtures/guides/AU-001.mdx';
  const original = readFileSync(file, 'utf8');
  const apply = spawnSync(
    process.execPath,
    ['scripts/publish-apply.mjs', '--local', '--config', `${E2E_WORKER.out}/server/wrangler.json`, '--persist-to', E2E_WORKER.state, '--guides', './tests/fixtures/guides', '--dry-run'],
    { encoding: 'utf8', env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } },
  );
  expect(apply.status, apply.stderr).toBe(0);
  expect(apply.stdout).toContain('AU-001: published → in_review — 승인 취소(D1)');
  expect(readFileSync(file, 'utf8')).toBe(original);

  expect((await decide(a.token, { guideId: 'AU-001', action: 'approve', hash: au.hash })).status).toBe(200);
  expect(gate().status).toBe(0);
  expect(BASE).toContain('localhost');
  await a.ctx.close();
});
