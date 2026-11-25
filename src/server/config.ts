// 서버 설정(wrangler 설정의 vars·Secret, 없으면 기본값).
// SITE_ORIGIN: 사이트 주소(패스키 rpID·origin, 같은 출처 검사의 기준). 요청 주소에서 정하지 않는다(보안 검토 M-1).
//   배포: wrangler.jsonc vars(빌드 때 SITE_URL과 같은지 검사) · 로컬 시험: wrangler dev --var SITE_ORIGIN:http://localhost:4399
// 남용 방지 상한(보안 검토 H-1·재확인 R-2, 숫자는 docs/SECURITY_DATA_MODEL.md §2-1): 넘으면 과금이 아니라 그날 정직한 오류(429)
// 비밀 값(CHALLENGE_KEY·TURNSTILE_SECRET)은 vars가 아니라 Workers Secret으로만 넣는다(사용자 작업, 저장소에 두지 않음).
import type { D1Database } from './d1';

export interface ApiEnv {
  DB?: D1Database;
  SITE_ORIGIN?: string;
  MAX_USERS?: string;
  MAX_SIGNUPS_PER_DAY?: string;
  MAX_SIGNUPS_PER_IP_PER_DAY?: string;
  USER_WRITES_PER_DAY?: string;
  DATA_WRITES_PER_DAY?: string;
  AUTH_WRITES_PER_DAY?: string;
  /** 챌린지 서명 키(Workers Secret: wrangler secret put CHALLENGE_KEY). 없으면 D1 app_config 키를 쓴다(재확인 R-4) */
  CHALLENGE_KEY?: string;
  /** 키 교체 직후 5분 동안 옛 키로 서명된 챌린지도 받기 위한 이전 키(교체 절차: docs/DEPLOY_CLOUDFLARE.md §B-7) */
  CHALLENGE_KEY_PREVIOUS?: string;
  /** Turnstile(선택, 사용자 대시보드 작업): 사이트 키는 vars, 비밀 키는 Secret. 둘 다 있을 때만 가입에 봇 확인을 요구 */
  TURNSTILE_SITE_KEY?: string;
  TURNSTILE_SECRET?: string;
}

export interface Config {
  siteOrigin: string | null;
  rpID: string | null;
  /** 전체 가입 인원 상한(D1 용량 보호) */
  maxUsers: number;
  /** 하루 새 가입 상한(전체) */
  maxSignupsPerDay: number;
  /** 같은 IP(해시)에서 하루 새 가입 상한 — 한 출처가 전체 상한을 다 쓰지 못하게(재확인 R-2) */
  maxSignupsPerIpPerDay: number;
  /** 계정 하나가 하루에 쓸 수 있는 행 수(동기화 + 로그인) */
  userWritesPerDay: number;
  /** 하루 동기화 쓰기 행 수 상한(전체). D1 무료 일 쓰기 100,000행 중 */
  dataWritesPerDay: number;
  /** 하루 가입·로그인 쓰기 행 수 상한(전체). 동기화가 막혀도 로그인은 되도록 따로 둠 */
  authWritesPerDay: number;
  /** Workers Secret 챌린지 키(현재·이전) */
  challengeKey: string | null;
  challengeKeyPrevious: string | null;
  /**
   * 서명 키 출처(재확인 2 R-4a): secret = Workers Secret, d1 = Secret이 없어 D1 app_config 키,
   * invalid = Secret이 있지만 32자 미만(또는 이전 키만 있음) — 조용히 D1로 바꾸지 않고 가입·로그인을 503으로 멈춘다
   */
  signingKey: 'secret' | 'd1' | 'invalid';
  /** Turnstile: 사이트 키와 비밀 키가 모두 있을 때만 켜짐 */
  turnstile: { siteKey: string; secret: string } | null;
}

const num = (v: string | undefined, d: number) => {
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 ? Math.floor(n) : d;
};

const key = (v: string | undefined) => (typeof v === 'string' && v.length >= 32 ? v : null);
const given = (v: string | undefined) => typeof v === 'string' && v.length > 0;
function keySource(env: ApiEnv): Config['signingKey'] {
  if (given(env.CHALLENGE_KEY) && !key(env.CHALLENGE_KEY)) return 'invalid';
  if (given(env.CHALLENGE_KEY_PREVIOUS) && (!key(env.CHALLENGE_KEY_PREVIOUS) || !given(env.CHALLENGE_KEY))) return 'invalid';
  return key(env.CHALLENGE_KEY) ? 'secret' : 'd1';
}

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
    maxSignupsPerIpPerDay: num(env.MAX_SIGNUPS_PER_IP_PER_DAY, 5),
    userWritesPerDay: num(env.USER_WRITES_PER_DAY, 500),
    dataWritesPerDay: num(env.DATA_WRITES_PER_DAY, 40_000),
    authWritesPerDay: num(env.AUTH_WRITES_PER_DAY, 20_000),
    challengeKey: key(env.CHALLENGE_KEY),
    challengeKeyPrevious: key(env.CHALLENGE_KEY_PREVIOUS),
    signingKey: keySource(env),
    turnstile: env.TURNSTILE_SITE_KEY && env.TURNSTILE_SECRET ? { siteKey: env.TURNSTILE_SITE_KEY, secret: env.TURNSTILE_SECRET } : null,
  };
}

/** 처리기에 넘기는 요청 문맥(설정이 확인된 뒤라 siteOrigin·rpID가 있음) */
export interface Ctx {
  db: D1Database;
  request: Request;
  cfg: Config & { siteOrigin: string; rpID: string };
}
