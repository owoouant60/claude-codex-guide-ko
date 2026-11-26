// 백업 보관 기간 정리만(관리자 보안 B 검토 B-L1): npm run backup -- --prune-only는 내보내지 않고(D1·wrangler에 닿지 않음)
// 보관 기간이 지난 이 도구의 백업만 지운다. 백업을 쉬는 주에도 30일 약속을 지키는 주 1회 점검용.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { stamp } from '../../scripts/lib/backup.mjs';

describe('npm run backup -- --prune-only', () => {
  it('지난 백업(이 도구 이름)과 설명 파일만 지우고, 최근 백업·다른 파일은 둔다', () => {
    const dir = mkdtempSync(join(tmpdir(), 'cxg-prune-'));
    const old = 'd1-remote-20250101-000000.sql';
    const recent = `d1-remote-${stamp(new Date(Date.now() - 2 * 864e5))}.sql`;
    for (const f of [old, `${old}.json`, recent, `${recent}.json`, 'notes.txt']) writeFileSync(join(dir, f), 'x');
    const r = spawnSync(process.execPath, ['scripts/backup.mjs', '--prune-only', '--dir', dir], { encoding: 'utf8', env: { ...process.env, WRANGLER_SEND_METRICS: 'false' } });
    expect(r.status, r.stderr).toBe(0);
    expect(r.stdout).toContain('1개 삭제(내보내기 없음)');
    expect(r.stdout).not.toContain('내보내기(');
    expect(readdirSync(dir).sort()).toEqual([recent, `${recent}.json`, 'notes.txt'].sort());
    expect(existsSync(join(dir, old))).toBe(false);
  });
  it('--keep-days로 기간을 바꾸고, 저장소 안의 무시하지 않는 폴더는 정리도 거절', () => {
    const dir = mkdtempSync(join(tmpdir(), 'cxg-prune-'));
    const twoDays = `d1-remote-${stamp(new Date(Date.now() - 2 * 864e5))}.sql`;
    writeFileSync(join(dir, twoDays), 'x');
    const r = spawnSync(process.execPath, ['scripts/backup.mjs', '--prune-only', '--dir', dir, '--keep-days', '1'], { encoding: 'utf8' });
    expect(r.status, r.stderr).toBe(0);
    expect(readdirSync(dir)).toEqual([]);
    const inside = spawnSync(process.execPath, ['scripts/backup.mjs', '--prune-only', '--dir', './src'], { encoding: 'utf8' });
    expect(inside.status).toBe(1);
    expect(inside.stderr).toContain('.gitignore에 없습니다');
  });
});
