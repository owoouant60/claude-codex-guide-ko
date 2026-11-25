// 동기화 데이터 규칙(브라우저·서버 공용, ADR-003 §4(b)). 형식 검사·상한·합치기를 한곳에서 정한다.
// 서버는 받은 값을 이 함수로 다시 걸러서 저장한다(브라우저 검사는 편의일 뿐).
// 형식이 틀린 항목은 버리고, 상한을 넘으면 잘라 내지 않고 오류(limitError)로 알린다 — 몰래 잘리는 데이터가 없게.

/**
 * 계정당 저장 상한(보안 검토 H-1: 봇 계정으로 D1 500 MB를 채우지 못하게). 최악값 = 프롬프트 본문 60,000자 ≈ 180 KB(한글 3바이트).
 * 가입 인원 상한(서버 MAX_USERS 기본 1,000명)과 곱해도 약 180 MB.
 * 근거: 가이드 128개·로드맵 단계 19개, 프롬프트 생성기 목표 입력 최대 2,000자 + 틀.
 */
export const LIMITS = {
  favorites: 200,
  progress: 100,
  prompts: 50,
  promptText: 8_000,
  promptTotal: 60_000,
  promptTitle: 80,
  displayName: 40,
} as const;

const GUIDE_ID = /^[A-Z]{2}-\d{3}$/;
const STEP_ID = /^[a-z0-9][a-z0-9-]{0,39}$/i;
const PROMPT_ID = /^[a-z0-9][a-z0-9-]{0,39}$/i;
const TOOLS = new Set(['claude-code', 'codex']);

export interface SyncPrompt {
  id: string;
  title: string;
  tool: string;
  text: string;
  createdAt: string;
}

export interface SyncData {
  favorites: string[];
  /** 완료한 로드맵 단계 ID → true */
  progress: Record<string, boolean>;
  prompts: SyncPrompt[];
}

export const EMPTY_SYNC: SyncData = { favorites: [], progress: {}, prompts: [] };

/** 처리량 보호용 바깥 한계(본문 크기 제한 안에서도 수만 개를 돌지 않게). 실제 상한 검사는 limitError */
const SCAN_MAX = 2_000;

export function cleanFavorites(v: unknown): string[] {
  if (!Array.isArray(v)) return [];
  return [...new Set(v.slice(0, SCAN_MAX).filter((x): x is string => typeof x === 'string' && GUIDE_ID.test(x)))];
}

export function cleanProgress(v: unknown): Record<string, boolean> {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return {};
  const out: Record<string, boolean> = {};
  for (const [k, val] of Object.entries(v as Record<string, unknown>).slice(0, SCAN_MAX)) if (val === true && STEP_ID.test(k)) out[k] = true;
  return out;
}

export function cleanPrompts(v: unknown): SyncPrompt[] {
  if (!Array.isArray(v)) return [];
  const seen = new Set<string>();
  const out: SyncPrompt[] = [];
  for (const p of v.slice(0, SCAN_MAX)) {
    if (!p || typeof p !== 'object') continue;
    const r = p as Record<string, unknown>;
    if (typeof r.id !== 'string' || !PROMPT_ID.test(r.id) || seen.has(r.id)) continue;
    if (typeof r.text !== 'string' || !r.text.trim()) continue;
    seen.add(r.id);
    out.push({
      id: r.id,
      title: (typeof r.title === 'string' ? r.title : '').trim().slice(0, LIMITS.promptTitle) || '제목 없는 프롬프트',
      tool: typeof r.tool === 'string' && TOOLS.has(r.tool) ? r.tool : 'claude-code',
      text: r.text,
      createdAt: typeof r.createdAt === 'string' && !Number.isNaN(Date.parse(r.createdAt)) ? new Date(r.createdAt).toISOString() : new Date(0).toISOString(),
    });
  }
  return out;
}

export function cleanSync(v: unknown): SyncData {
  const r = (v && typeof v === 'object' ? v : {}) as Record<string, unknown>;
  return { favorites: cleanFavorites(r.favorites), progress: cleanProgress(r.progress), prompts: cleanPrompts(r.prompts) };
}

export type LimitCode = 'too-many-favorites' | 'too-many-progress' | 'too-many-prompts' | 'prompt-too-long' | 'prompts-too-large';

/** 계정 저장 상한을 넘으면 그 이유 코드(서버는 413으로 돌려준다), 아니면 null */
export function limitError(d: Partial<SyncData>): LimitCode | null {
  if (d.favorites && d.favorites.length > LIMITS.favorites) return 'too-many-favorites';
  if (d.progress && Object.keys(d.progress).length > LIMITS.progress) return 'too-many-progress';
  if (d.prompts) {
    if (d.prompts.length > LIMITS.prompts) return 'too-many-prompts';
    if (d.prompts.some((p) => p.text.length > LIMITS.promptText)) return 'prompt-too-long';
    if (d.prompts.reduce((n, p) => n + p.text.length, 0) > LIMITS.promptTotal) return 'prompts-too-large';
  }
  return null;
}

/** 사람이 읽는 상한 안내(화면·오류 메시지) */
export const LIMIT_TEXT: Record<LimitCode, string> = {
  'too-many-favorites': `즐겨찾기는 계정에 ${LIMITS.favorites}개까지 저장할 수 있습니다.`,
  'too-many-progress': `학습 기록은 계정에 ${LIMITS.progress}단계까지 저장할 수 있습니다.`,
  'too-many-prompts': `내 프롬프트는 계정에 ${LIMITS.prompts}개까지 저장할 수 있습니다.`,
  'prompt-too-long': `프롬프트 하나는 ${LIMITS.promptText.toLocaleString('ko-KR')}자까지 계정에 저장할 수 있습니다.`,
  'prompts-too-large': `내 프롬프트 본문은 계정 전체에서 합계 ${LIMITS.promptTotal.toLocaleString('ko-KR')}자까지 저장할 수 있습니다.`,
};

/**
 * 로그인할 때 한 번: 이 브라우저(로그인 전 기록)와 서버 기록을 합친다(합집합).
 * 같은 프롬프트 ID가 양쪽에 있으면 서버 것을 유지한다. 상한 검사는 호출한 쪽에서 limitError로.
 */
export function mergeSync(server: SyncData, local: SyncData): SyncData {
  const ids = new Set(server.prompts.map((p) => p.id));
  return cleanSync({
    favorites: [...server.favorites, ...local.favorites.filter((f) => !server.favorites.includes(f))],
    progress: { ...local.progress, ...server.progress },
    prompts: [...server.prompts, ...local.prompts.filter((p) => !ids.has(p.id))],
  });
}

export function cleanDisplayName(v: unknown): string {
  return (typeof v === 'string' ? v : '').replace(/\s+/g, ' ').trim().slice(0, LIMITS.displayName);
}
