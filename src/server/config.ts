// 서버 설정(wrangler 설정의 vars, 없으면 기본값). 비밀 값은 없다.
// SITE_ORIGIN: 사이트 주소(패스키 rpID·origin, 같은 출처 검사의 기준). 요청 주소에서 정하지 않는다(보안 검토 M-1).
//   배포: wrangler.jsonc vars(빌드 때 SITE_URL과 같은지 검사) · 로컬 시험: wrangler dev --var SITE_ORIGIN:http://localhost:4399
// 남용 방지 상한(보안 검토 H-1, 숫자는 docs/SECURITY_DATA_MODEL.md §2-1): 넘으면 과금이 아니라 그날 정직한 오류(429)
import type { D1Database } from './d1';

export interface ApiEnv {
  DB?: D1Database;
  SITE_ORIGIN?: string;
  MAX_USERS?: string;
  MAX_SIGNUPS_PER_DAY?: string;
  USER_WRITES_PER_DAY?: string;
  DATA_WRITES_PER_DAY?: string;
  AUTH_WRITES_PER_DAY?: string;
}

export interface Config {
  siteOrigin: string | null;
  rpID: string | null;
  /** 전체 가입 인원 상한(D1 용량 보호) */
  maxUsers: number;
  /** 하루 새 가입 상한(전체) */
  maxSignupsPerDay: number;
  /** 계정 하나가 하루에 쓸 수 있는 행 수(동기화 + 로그인) */
  userWritesPerDay: number;
  /** 하루 동기화 쓰기 행 수 상한(전체). D1 무료 일 쓰기 100,000행 중 */
  dataWritesPerDay: number;
  /** 하루 가입·로그인 쓰기 행 수 상한(전체). 동기화가 막혀도 로그인은 되도록 따로 둠 */
  authWritesPerDay: number;
}

const num = (v: string | undefined, d: number) => {
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 ? Math.floor(n) : d;
};

export function config(env: ApiEnv): Config {
  let siteOrigin: string | null;
  try {
    siteOrigin = env.SITE_ORIGIN ? new URL(env.SITE_ORIGIN).origin : null;
  } catch {
    siteOrigin = null;
  }
  return {
    siteOrigin,
    rpID: siteOrigin ? new URL(siteOrigin).hostname : null,
    maxUsers: num(env.MAX_USERS, 1_000),
    maxSignupsPerDay: num(env.MAX_SIGNUPS_PER_DAY, 30),
    userWritesPerDay: num(env.USER_WRITES_PER_DAY, 500),
    dataWritesPerDay: num(env.DATA_WRITES_PER_DAY, 40_000),
    authWritesPerDay: num(env.AUTH_WRITES_PER_DAY, 20_000),
  };
}

/** 처리기에 넘기는 요청 문맥(설정이 확인된 뒤라 siteOrigin·rpID가 있음) */
export interface Ctx {
  db: D1Database;
  request: Request;
  cfg: Config & { siteOrigin: string; rpID: string };
}
