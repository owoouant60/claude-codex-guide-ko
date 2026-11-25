// 남용 방지 예산(보안 검토 H-1). D1 무료 한도(일 쓰기 100,000행, 저장 500 MB)를 봇·한 계정이 다 쓰지 못하게 한다.
// - 계정별: 하루 쓰기 행 수(동기화 + 로그인). users.quota_day·quota_writes
// - 전체: 하루 가입 수·동기화 쓰기·로그인 쓰기(usage_daily, UTC 날짜 = D1 한도 초기화 기준)
// 넘으면 429와 이유 코드. 과금은 생기지 않고, 그날 서버 저장만 멈춘다(이 브라우저에는 저장됨).
import type { Config } from './config';
import type { D1Database, D1PreparedStatement } from './d1';
import { HttpError } from './http';
import type { User } from './session';

export type UsageKind = 'signup' | 'data_writes' | 'auth_writes';

export const utcDay = (t = Date.now()) => new Date(t).toISOString().slice(0, 10);

export async function usageOf(db: D1Database, kind: UsageKind): Promise<number> {
  const r = await db.prepare('SELECT n FROM usage_daily WHERE day = ? AND kind = ?').bind(utcDay(), kind).first<{ n: number }>();
  return r?.n ?? 0;
}

export const addUsage = (db: D1Database, kind: UsageKind, n: number): D1PreparedStatement =>
  db.prepare('INSERT INTO usage_daily (day, kind, n) VALUES (?, ?, ?) ON CONFLICT(day, kind) DO UPDATE SET n = n + excluded.n').bind(utcDay(), kind, n);

/** 오늘 이 계정이 쓴 행 수 */
export const userUsed = (u: Pick<User, 'quota_day' | 'quota_writes'>) => (u.quota_day === utcDay() ? u.quota_writes : 0);

/** 계정 사용량 기록(+ 동기화 판 올리기). 예산 계산에 이 문장과 사용량 문장(2행)도 넣는다 */
export const chargeUser = (db: D1Database, u: Pick<User, 'id' | 'quota_day' | 'quota_writes'>, rows: number, bumpRev: boolean): D1PreparedStatement =>
  db.prepare('UPDATE users SET quota_day = ?, quota_writes = ?, sync_rev = sync_rev + ? WHERE id = ?').bind(utcDay(), userUsed(u) + rows, bumpRev ? 1 : 0, u.id);

/** 예산 안인지 확인. rows = 이번 요청이 쓸 행 수(기록 문장 포함) */
export async function assertBudget(db: D1Database, cfg: Config, u: Pick<User, 'quota_day' | 'quota_writes'>, rows: number, kind: 'data_writes' | 'auth_writes'): Promise<void> {
  if (userUsed(u) + rows > cfg.userWritesPerDay) throw new HttpError(429, 'user-write-budget');
  const cap = kind === 'data_writes' ? cfg.dataWritesPerDay : cfg.authWritesPerDay;
  if ((await usageOf(db, kind)) + rows > cap) throw new HttpError(429, 'daily-write-budget');
}
