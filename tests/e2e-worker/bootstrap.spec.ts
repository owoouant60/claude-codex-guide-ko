// 처음 한 번만 쓰는 승인 이관(npm run publish:bootstrap) — 새 빈 로컬 D1(임시 폴더)로만 시험한다(시험 서버의 D1·운영 D1은 건드리지 않음).
// 조건: 0003 적용·publications 비어 있음·관리자 계정·공개 글의 승인 표시가 '관리자'·승인일. in_review는 넣지 않음. 넣은 뒤 게이트 통과·publish:apply 변경 없음.
import { spawnSync } from 'node:child_process';
import { cpSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { expect, test } from '@playwright/test';

const env = { ...process.env, WRANGLER_SEND_METRICS: 'false' };
const node = (...a: string[]) => spawnSync(process.execPath, a, { encoding: 'utf8', env });
const wrangler = (...a: string[]) => {
  const r = node(resolve('node_modules/wrangler/bin/wrangler.js'), ...a);
  expect(r.status, r.stderr).toBe(0);
  return r.stdout;
};

test('publish:bootstrap: 조건을 모두 갖췄을 때 한 번만, 공개 글만 옮기고 게이트가 통과한다', async () => {
  test.setTimeout(300_000); // wrangler를 스무 번 가까이 띄운다
  const state = mkdtempSync(join(tmpdir(), 'cxg-bootstrap-d1-'));
  const guides = '.wrangler/e2e-bootstrap-guides'; // 저장소 안 무시 폴더(내용 판 경로가 저장소 기준이어야 함)
  const local = ['--local', '--persist-to', state];
  const boot = (...a: string[]) => node('scripts/publish-bootstrap.mjs', ...local, '--guides', guides, ...a);
  const count = () => JSON.parse(wrangler('d1', 'execute', 'DB', ...local, '--json', '--command', 'SELECT COUNT(*) AS n FROM publications').replace(/^[^[]*/, ''))[0].results[0].n;
  try {
    // 시험 사본: 공개 글의 승인 표시를 운영 글처럼 '관리자'로, DA-001은 검토 중으로(넣지 않아야 함)
    rmSync(guides, { recursive: true, force: true });
    cpSync('tests/fixtures/guides', guides, { recursive: true });
    for (const f of readdirSync(guides).filter((n) => n.endsWith('.mdx'))) {
      const p = join(guides, f);
      let s = readFileSync(p, 'utf8').replace(/^approved_by: .*$/m, "approved_by: '관리자'");
      if (f === 'DA-001.mdx') s = s.replace(/^editorial_status: .*$/m, "editorial_status: 'in_review'");
      writeFileSync(p, s);
    }

    // 0003 없음(빈 D1) → 거절
    const noTables = boot('--admin', 'admin-0001-boot');
    expect(noTables.status).toBe(1);
    expect(noTables.stderr).toContain('마이그레이션 0003이 적용되지 않았습니다');

    wrangler('d1', 'migrations', 'apply', 'DB', ...local);
    wrangler('d1', 'execute', 'DB', ...local, '--command', "INSERT INTO users (id, display_name, role, created_at) VALUES ('admin-0001-boot', '운영 관리자', 'admin', 1), ('user-0001-boot', '일반', 'user', 1)");

    // 관리자가 아님 → 거절
    const notAdmin = boot('--admin', 'user-0001-boot', '--yes');
    expect(notAdmin.status).toBe(1);
    expect(notAdmin.stderr).toContain("역할이 'user'");
    // 승인 표시가 '관리자'가 아닌 공개 글(원래 픽스처: TEST-FIXTURE) → 거절(옮긴 뒤 publish:apply가 MDX를 바꾸게 되므로)
    const badCopy = node('scripts/publish-bootstrap.mjs', ...local, '--guides', './tests/fixtures/guides', '--admin', 'admin-0001-boot', '--yes');
    expect(badCopy.status).toBe(1);
    expect(badCopy.stderr).toContain("공개 화면 승인 표시가 '관리자'·승인일이 아닌 글");

    // --yes 없이: 목록만, 쓰지 않음. 검토 중(DA-001)은 넣지 않는다고 알림
    const preview = boot('--admin', 'admin-0001-boot');
    expect(preview.status, preview.stderr).toBe(0);
    expect(preview.stdout).toContain('공개 글 4개');
    expect(preview.stdout).toMatch(/AU-001 +내용 판 [0-9a-f]{12} +승인일 2026-11-2\d/);
    expect(preview.stdout).toContain('넣지 않음(검토 중·승인됨 — /admin/에서 승인): DA-001(in_review)');
    expect(preview.stdout).toContain('--yes를 붙여');
    expect(count()).toBe(0);

    // --yes: 넣고 되읽어 대조, 게이트 통과, publish:apply 변경 없음
    const run = boot('--admin', 'admin-0001-boot', '--yes');
    expect(run.status, run.stderr).toBe(0);
    expect(run.stdout).toContain('넣음: publications 4행 + audit_log 4행(guide-approve-bootstrap), 되읽어 일치');
    expect(run.stdout).toContain('공개 게이트 통과(공개 4개), publish:apply가 바꿀 글 없음');
    const rows = JSON.parse(
      wrangler('d1', 'execute', 'DB', ...local, '--json', '--command', "SELECT p.guide_id, p.actor_name, p.reason, (SELECT COUNT(*) FROM audit_log a WHERE a.target = p.guide_id AND a.action = 'guide-approve-bootstrap') AS audits FROM publications p ORDER BY p.guide_id").replace(/^[^[]*/, ''),
    )[0].results as { guide_id: string; actor_name: string; reason: string; audits: number }[];
    expect(rows.map((r) => r.guide_id)).toEqual(['AU-001', 'EN-011', 'IN-002', 'SW-001']);
    expect(rows.every((r) => r.actor_name === '운영 관리자' && r.reason.includes('docs/STATUS.md') && r.audits === 1)).toBe(true);

    // 두 번째는 거절(그 뒤 승인은 /admin/에서만)
    const again = boot('--admin', 'admin-0001-boot', '--yes');
    expect(again.status).toBe(1);
    expect(again.stderr).toContain('이미 4행');

    // 일반 게이트·publish:apply도 같은 결론
    const gate = node('scripts/publish-gate.mjs', ...local, '--guides', guides);
    expect(gate.status, gate.stderr).toBe(0);
    const apply = node('scripts/publish-apply.mjs', ...local, '--guides', guides, '--dry-run');
    expect(apply.status, apply.stderr).toBe(0);
    expect(apply.stdout).toContain('바꿀 글 없음');
  } finally {
    rmSync(guides, { recursive: true, force: true });
    rmSync(state, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  }
});
