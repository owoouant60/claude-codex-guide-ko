// D1 백업·복원 확인 공용(ADR-003 §8 단계 6, docs/RUNBOOK.md §6).
// 백업 파일에는 개인 데이터(표시 이름·패스키 공개키·즐겨찾기·내 프롬프트·감사 기록)가 들어 있다 → 저장소 밖에 두고, 보관 기간이 지나면 지운다.
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join, relative, resolve, sep } from 'node:path';
import { d1Query, runWrangler } from './d1.mjs';

/** 기본 보관 폴더: 저장소 밖(사용자 폴더). CXG_BACKUP_DIR 또는 --dir로 바꿀 수 있다 */
export const DEFAULT_BACKUP_DIR = join(homedir(), 'claude-codex-guide-backups');
/** 보관 일수(2026-11-26 사용자 확정, docs/SECURITY_DATA_MODEL.md §6) */
export const DEFAULT_KEEP_DAYS = 30;
/** 복원 확인 때 반드시 있어야 하는 표 */
export const REQUIRED_TABLES = ['d1_migrations', 'users', 'credentials', 'sessions', 'favorites', 'progress', 'prompts', 'audit_log', 'usage_daily', 'publications', 'guide_manifest'];
export const BACKUP_NAME = /^d1-(remote|local)-(\d{8})-(\d{6})\.sql$/;

/** 백업 폴더가 저장소 안이면 git이 무시하는 폴더여야 한다(개인 데이터가 커밋되지 않게) */
export function checkBackupDir(dir, repoRoot = resolve('.')) {
  const rel = relative(repoRoot, dir);
  const inside = rel === '' || (!rel.startsWith('..') && !rel.startsWith(sep) && !/^[A-Za-z]:/.test(rel));
  if (!inside) return null;
  const r = spawnSync('git', ['check-ignore', '-q', dir], { cwd: repoRoot });
  return r.status === 0 ? null : `백업 폴더가 저장소 안인데 .gitignore에 없습니다: ${dir} — 저장소 밖 폴더(기본 ${DEFAULT_BACKUP_DIR})를 쓰세요`;
}

/** 한국 시간 기준 'YYYYMMDD-HHmmss' */
export function stamp(at = new Date()) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' })
      .formatToParts(at)
      .map((x) => [x.type, x.value]),
  );
  return `${p.year}${p.month}${p.day}-${p.hour}${p.minute}${p.second}`;
}

/** 파일 이름의 시각(한국 시간) → 밀리초 */
export function stampTime(name) {
  const m = name.match(BACKUP_NAME);
  if (!m) return null;
  const [d, t] = [m[2], m[3]];
  return Date.parse(`${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}T${t.slice(0, 2)}:${t.slice(2, 4)}:${t.slice(4, 6)}+09:00`);
}

/** 보관 기간이 지난 백업(이 도구가 만든 이름만)과 그 설명 파일을 지운다 */
export function pruneBackups(dir, keepDays, now = Date.now()) {
  if (!existsSync(dir)) return [];
  const removed = [];
  for (const f of readdirSync(dir)) {
    const t = stampTime(f);
    if (t === null || now - t <= keepDays * 864e5) continue;
    rmSync(join(dir, f), { force: true });
    rmSync(join(dir, `${f}.json`), { force: true });
    removed.push(f);
  }
  return removed;
}

export const sha256File = (file) => createHash('sha256').update(readFileSync(file)).digest('hex');

/**
 * 복원 확인: 빈 임시 로컬 D1에 백업을 넣어 보고 표별 행 수를 센다(운영 D1은 건드리지 않음).
 * t: 설정 파일을 고르는 대상(config·cwd) — 복원은 항상 로컬 임시 폴더로.
 */
export function verifyBackup(file, t = {}) {
  const tmp = mkdtempSync(join(tmpdir(), 'd1-restore-'));
  const local = { target: 'local', config: t.config, cwd: t.cwd, persistTo: tmp };
  try {
    runWrangler(local, ['d1', 'execute', 'DB', '--file', resolve(file), '--yes']);
    const tables = d1Query(local, "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' ORDER BY name").map((r) => r.name);
    const missing = REQUIRED_TABLES.filter((n) => !tables.includes(n));
    const counts = tables.length ? d1Query(local, `SELECT ${tables.map((n) => `(SELECT COUNT(*) FROM "${n}") AS "${n}"`).join(', ')}`)[0] : {};
    return { ok: missing.length === 0, missing, counts };
  } finally {
    rmSync(tmp, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  }
}

export const fileSize = (file) => statSync(file).size;
