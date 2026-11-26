// 정기 정리(Cron Trigger, 하루 1번 — wrangler.jsonc triggers.crons). 무료 플랜: 계정당 Cron 5개 중 1개, 실행당 CPU 10 ms
// (DB 대기는 CPU 시간이 아님). 보관 기간(2026-11-26 사용자 확정, docs/SECURITY_DATA_MODEL.md §6):
//   만료 세션 즉시 · 사용한 챌린지 해시 10분 · 일별 사용량 7일 · 감사 기록 1년(AUDIT_RETENTION_DAYS)
import type { D1Database } from './d1';
import { utcDay } from './limits';

export interface MaintenanceEnv {
  DB?: D1Database;
  AUDIT_RETENTION_DAYS?: string;
}

export async function runMaintenance(env: MaintenanceEnv, now = Date.now()): Promise<Record<string, number>> {
  const db = env.DB;
  if (!db) return {};
  const days = Number(env.AUDIT_RETENTION_DAYS);
  const auditDays = Number.isFinite(days) && days >= 30 ? days : 365;
  const res = await db.batch([
    db.prepare('DELETE FROM sessions WHERE expires_at <= ?').bind(now),
    db.prepare('DELETE FROM used_challenges WHERE used_at < ?').bind(now - 10 * 60e3),
    db.prepare('DELETE FROM usage_daily WHERE day < ?').bind(utcDay(now - 7 * 864e5)),
    db.prepare('DELETE FROM audit_log WHERE at < ?').bind(now - auditDays * 864e5),
  ]);
  const n = (i: number) => Number(res[i].meta?.changes ?? 0);
  const out = { sessions: n(0), usedChallenges: n(1), usage: n(2), audit: n(3) };
  console.log('maintenance', JSON.stringify(out));
  return out;
}
