// 남용 방지 예산(보안 검토 H-1·재확인 R-1·R-2·R-3). D1 무료 한도(일 쓰기 100,000행, 저장 500 MB)를 봇·한 계정이 다 쓰지 못하게 한다.
// - 계정별: 하루 쓰기 행 수(동기화 + 로그인). users.quota_day·quota_writes
// - 전체: 하루 가입 수·동기화 쓰기·로그인 쓰기, IP(해시)별 하루 가입 수(usage_daily, UTC 날짜 = D1 한도 초기화 기준)
// 예약 방식(R-1·R-3): '읽고 나서 덮어쓰기'가 아니라 **한 문장 조건부 원자 증가**로 먼저 예약하고, 바뀐 행이 0이면 거절한다.
//   동시에 여러 요청이 와도 SQLite(D1)는 문장을 하나씩 실행하므로 예약 합계가 상한을 넘을 수 없다.
//   예약에 성공한 뒤에만 데이터를 쓰고, 뒤 단계가 실패하면 예약을 돌려준다(Budget.refund).
// 넘으면 429와 이유 코드. 과금은 생기지 않고, 그날 서버 저장만 멈춘다(이 브라우저에는 저장됨).
import type { Config } from './config';
import type { D1Database, D1PreparedStatement } from './d1';
import { HttpError } from './http';

export type UsageKind = 'signup' | 'data_writes' | 'auth_writes';

export const utcDay = (t = Date.now()) => new Date(t).toISOString().slice(0, 10);

/** 오늘 사용량(빠른 실패용 읽기 — 최종 판단은 reserve가 한다) */
export async function usageOf(db: D1Database, kind: string): Promise<number> {
  const r = await db.prepare('SELECT n FROM usage_daily WHERE day = ? AND kind = ?').bind(utcDay(), kind).first<{ n: number }>();
  return r?.n ?? 0;
}

/** 오늘 이 계정이 쓴 행 수(표시·시험용) */
export const userUsed = (u: { quota_day: string; quota_writes: number }) => (u.quota_day === utcDay() ? u.quota_writes : 0);

/**
 * 계정 예산 예약: 한 문장 조건부 원자 증가(재확인 R-1 권고 SQL). 날짜가 바뀌었으면 0부터 센다.
 * bumpRev면 동기화 판(sync_rev)도 같은 문장에서 올린다.
 */
async function reserveUser(db: D1Database, userId: string, rows: number, cap: number, bumpRev: boolean): Promise<D1PreparedStatement> {
  const day = utcDay();
  const r = await db
    .prepare(
      `UPDATE users
          SET quota_writes = (CASE WHEN quota_day = ?1 THEN quota_writes ELSE 0 END) + ?2,
              quota_day = ?1,
              sync_rev = sync_rev + ?5
        WHERE id = ?3 AND (CASE WHEN quota_day = ?1 THEN quota_writes ELSE 0 END) + ?2 <= ?4`,
    )
    .bind(day, rows, userId, cap, bumpRev ? 1 : 0)
    .run();
  if (!r.meta?.changes) throw new HttpError(429, 'user-write-budget');
  return db.prepare('UPDATE users SET quota_writes = MAX(0, quota_writes - ?1) WHERE id = ?2 AND quota_day = ?3').bind(rows, userId, day);
}

/** 전체(또는 IP별) 하루 사용량 예약: 없으면 만들고, 있으면 상한 안일 때만 더한다(R-3). 한 문장 */
async function reserveUsage(db: D1Database, kind: string, n: number, cap: number, code: string): Promise<D1PreparedStatement> {
  const day = utcDay();
  const r = await db
    .prepare(
      `INSERT INTO usage_daily (day, kind, n) SELECT ?1, ?2, ?3 WHERE ?3 <= ?4
       ON CONFLICT(day, kind) DO UPDATE SET n = n + excluded.n WHERE n + excluded.n <= ?4`,
    )
    .bind(day, kind, n, cap)
    .run();
  if (!r.meta?.changes) throw new HttpError(429, code);
  return db.prepare('UPDATE usage_daily SET n = MAX(0, n - ?1) WHERE day = ?2 AND kind = ?3').bind(n, day, kind);
}

/**
 * 한 요청의 예약 묶음. 예약은 순서대로 하고, 하나라도 실패하거나 뒤의 쓰기가 실패하면 앞의 예약을 돌려준다.
 * 사용: await withBudget(db, async (b) => { await b.user(...); await b.usage(...); await db.batch(쓰기) })
 */
export class Budget {
  private refunds: D1PreparedStatement[] = [];
  constructor(
    private readonly db: D1Database,
    private readonly cfg: Config,
  ) {}
  async user(userId: string, rows: number, bumpRev = false): Promise<void> {
    this.refunds.push(await reserveUser(this.db, userId, rows, this.cfg.userWritesPerDay, bumpRev));
  }
  async usage(kind: UsageKind, n: number): Promise<void> {
    const cap = kind === 'signup' ? this.cfg.maxSignupsPerDay : kind === 'data_writes' ? this.cfg.dataWritesPerDay : this.cfg.authWritesPerDay;
    const code = kind === 'signup' ? 'signup-limit' : 'daily-write-budget';
    this.refunds.push(await reserveUsage(this.db, kind, n, cap, code));
  }
  /** IP(해시)별 하루 가입 수 */
  async signupFromIp(ipKey: string): Promise<void> {
    this.refunds.push(await reserveUsage(this.db, ipKey, 1, this.cfg.maxSignupsPerIpPerDay, 'signup-ip-limit'));
  }
  async refund(): Promise<void> {
    const st = this.refunds.splice(0);
    if (st.length) await this.db.batch(st).catch((e) => console.error('budget-refund-failed', e));
  }
}

export async function withBudget<T>(db: D1Database, cfg: Config, fn: (b: Budget) => Promise<T>): Promise<T> {
  const b = new Budget(db, cfg);
  try {
    return await fn(b);
  } catch (e) {
    await b.refund();
    throw e;
  }
}
