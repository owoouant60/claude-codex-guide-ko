// 운영 장치(ADR-003 §8 단계 6): 관리자 사용량 화면(80% 경보), D1 백업 → 빈 로컬 D1 복원 확인 → 보관 기간 정리.
// 백업 시험은 운영 D1에 닿지 않는다: 임시 폴더에 설정·마이그레이션을 두고 그 폴더의 로컬 D1(--cwd)로 한다.
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { expect, test } from '@playwright/test';
import { api, d1, newDevice, q, setUsage, sid, signUpUi } from './helpers';

type Item = { key: string; value: number | null; limit: number; ratio: number | null; warn: boolean };

test('사용량: 관리자만, 상한 대비 비율과 80% 경보, 표별 행 수는 누를 때만', async ({ browser }) => {
  expect((await api(null, 'GET', '/api/admin/usage')).status).toBe(401);
  const d = await newDevice(browser);
  await signUpUi(d.page, '사용량 관리자');
  const token = await sid(d.ctx);
  expect((await api(token, 'GET', '/api/admin/usage')).status).toBe(403);
  expect((await api(token, 'GET', '/api/admin/usage/tables')).status).toBe(403);
  const id = (await api<{ user: { id: string } }>(token, 'GET', '/api/me')).body.user.id;
  d1(`UPDATE users SET role = 'admin' WHERE id = ${q(id)}`);

  const first = await api<{ items: Item[] }>(token, 'GET', '/api/admin/usage');
  expect(first.status).toBe(200);
  const keys = first.body.items.map((i) => i.key);
  expect(keys).toEqual(['signup', 'users', 'signup-ip', 'data_writes', 'auth_writes', 'd1_writes', 'd1_size']);
  const dw = first.body.items.find((i) => i.key === 'data_writes')!;
  expect(dw.limit).toBe(40000); // 시험 서버 상한(scripts/lib/e2e-worker.mjs)
  const size = first.body.items.find((i) => i.key === 'd1_size')!;
  expect(size.limit).toBe(500 * 1024 * 1024);

  try {
    setUsage('data_writes', 34_000); // 85%
    const hot = await api<{ items: Item[] }>(token, 'GET', '/api/admin/usage');
    expect(hot.body.items.find((i) => i.key === 'data_writes')).toMatchObject({ value: 34_000, warn: true });
    expect(hot.body.items.find((i) => i.key === 'users')!.warn).toBe(false);

    await d.page.goto('/admin/');
    await expect(d.page.getByTestId('admin-panel')).toHaveAttribute('data-state', 'ready');
    await expect(d.page.getByTestId('usage-warn')).toContainText('오늘 동기화 쓰기');
    await expect(d.page.locator('[data-usage="data_writes"]')).toHaveAttribute('data-warn', 'true');
    await expect(d.page.locator('[data-usage="data_writes"]')).toContainText('85%');
    await expect(d.page.getByTestId('usage-tables')).toHaveCount(0); // 누르기 전에는 세지 않음
    await d.page.getByRole('button', { name: '표별 행 수 세기' }).click();
    await expect(d.page.getByTestId('usage-tables')).toContainText('users');
    const tables = await api<{ counts: Record<string, number> }>(token, 'GET', '/api/admin/usage/tables');
    expect(tables.body.counts.users).toBeGreaterThan(0);
  } finally {
    setUsage('data_writes', null);
  }
  await d.ctx.close();
});

test('백업: 내보내기 → 빈 로컬 D1 복원 확인 → 설명 파일 → 보관 기간 지난 것만 정리, 저장소 안 폴더 거절', async () => {
  test.setTimeout(180_000);
  const run = (script: string, ...args: string[]) =>
    spawnSync(process.execPath, [script, ...args], { encoding: 'utf8', env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
  const wrangler = (...args: string[]) => {
    const r = spawnSync(process.execPath, [resolve('node_modules/wrangler/bin/wrangler.js'), ...args], { encoding: 'utf8', env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
    expect(r.status, r.stderr).toBe(0);
    return r.stdout;
  };
  // 운영과 같은 마이그레이션을 쓰는 임시 프로젝트(로컬 D1만)
  const proj = mkdtempSync(join(tmpdir(), 'cxg-backup-proj-'));
  const dir = mkdtempSync(join(tmpdir(), 'cxg-backups-'));
  try {
    cpSync('migrations', join(proj, 'migrations'), { recursive: true });
    writeFileSync(
      join(proj, 'wrangler.jsonc'),
      JSON.stringify({ name: 'backup-test', compatibility_date: '2026-11-20', d1_databases: [{ binding: 'DB', database_name: 'claude-codex-guide', database_id: '00000000-0000-4000-8000-000000000000', migrations_dir: 'migrations' }] }),
    );
    wrangler('d1', 'migrations', 'apply', 'DB', '--local', '--cwd', proj);
    wrangler(
      'd1',
      'execute',
      'DB',
      '--local',
      '--cwd',
      proj,
      '--command',
      "INSERT INTO users (id, display_name, role, created_at) VALUES ('u1', '작은따옴표''이름', 'user', 1), ('u2', '둘째', 'admin', 2); INSERT INTO favorites (user_id, guide_id, created_at) VALUES ('u1', 'DA-001', 1); INSERT INTO publications (guide_id, action, content_hash, actor_id, actor_name, reason, at) VALUES ('DA-001', 'approve', '" +
        'a'.repeat(64) +
        "', 'u2', '둘째', NULL, 3)",
    );
    // 보관 기간이 지난 옛 백업(이 도구 이름)과 다른 파일
    writeFileSync(join(dir, 'd1-remote-20250101-000000.sql'), 'old');
    writeFileSync(join(dir, 'd1-remote-20250101-000000.sql.json'), '{}');
    writeFileSync(join(dir, 'notes.txt'), 'keep');

    const r = run('scripts/backup.mjs', '--cwd', proj, '--dir', dir);
    expect(r.status, r.stderr).toBe(0);
    const files = readdirSync(dir).sort();
    const sql = files.find((f) => /^d1-local-\d{8}-\d{6}\.sql$/.test(f))!;
    expect(files).toEqual([sql, `${sql}.json`, 'notes.txt'].sort());
    const info = JSON.parse(readFileSync(join(dir, `${sql}.json`), 'utf8'));
    expect(info).toMatchObject({ target: 'local', verified: true });
    expect(info.tables).toMatchObject({ users: 2, favorites: 1, publications: 1, d1_migrations: readdirSync('migrations').length });
    expect(readFileSync(join(dir, sql), 'utf8')).toContain("작은따옴표''이름");

    // 따로 복원 확인
    const v = run('scripts/backup-verify.mjs', '--cwd', proj, '--file', join(dir, sql));
    expect(v.status, v.stderr).toBe(0);
    expect(v.stdout).toContain('복원 확인 통과');
    // 깨진 백업(사용자 표 없음)은 실패
    writeFileSync(join(dir, 'broken.sql'), 'CREATE TABLE x (a INTEGER);');
    const bad = run('scripts/backup-verify.mjs', '--cwd', proj, '--file', join(dir, 'broken.sql'));
    expect(bad.status).toBe(1);
    expect(bad.stderr).toContain('없는 표');

    // 저장소 안에서 .gitignore에 없는 폴더는 거절(개인 데이터가 커밋되지 않게)
    const inside = run('scripts/backup.mjs', '--cwd', proj, '--dir', './src');
    expect(inside.status).toBe(1);
    expect(inside.stderr).toContain('.gitignore에 없습니다');
    expect(existsSync('src/d1-local')).toBe(false);
  } finally {
    rmSync(proj, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
    rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  }
});
