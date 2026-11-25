// 동기화 데이터 규칙(브라우저·서버 공용, ADR-003 §4(b)). 형식 검사·상한·합치기를 한곳에서 정한다.
// 서버는 받은 값을 이 함수로 다시 걸러서 저장한다(브라우저 검사는 편의일 뿐).

export const LIMITS = { favorites: 500, progress: 500, prompts: 100, promptText: 20_000, promptTitle: 80, displayName: 40 } as const;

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

export function cleanFavorites(v: unknown): string[] {
  if (!Array.isArray(v)) return [];
  return [...new Set(v.filter((x): x is string => typeof x === 'string' && GUIDE_ID.test(x)))].slice(0, LIMITS.favorites);
}

export function cleanProgress(v: unknown): Record<string, boolean> {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return {};
  const out: Record<string, boolean> = {};
  for (const [k, val] of Object.entries(v as Record<string, unknown>)) {
    if (val === true && STEP_ID.test(k)) out[k] = true;
    if (Object.keys(out).length >= LIMITS.progress) break;
  }
  return out;
}

export function cleanPrompts(v: unknown): SyncPrompt[] {
  if (!Array.isArray(v)) return [];
  const seen = new Set<string>();
  const out: SyncPrompt[] = [];
  for (const p of v) {
    if (!p || typeof p !== 'object') continue;
    const r = p as Record<string, unknown>;
    if (typeof r.id !== 'string' || !PROMPT_ID.test(r.id) || seen.has(r.id)) continue;
    if (typeof r.text !== 'string' || !r.text.trim()) continue;
    seen.add(r.id);
    out.push({
      id: r.id,
      title: (typeof r.title === 'string' ? r.title : '').trim().slice(0, LIMITS.promptTitle) || '제목 없는 프롬프트',
      tool: typeof r.tool === 'string' && TOOLS.has(r.tool) ? r.tool : 'claude-code',
      text: r.text.slice(0, LIMITS.promptText),
      createdAt: typeof r.createdAt === 'string' && !Number.isNaN(Date.parse(r.createdAt)) ? new Date(r.createdAt).toISOString() : new Date(0).toISOString(),
    });
    if (out.length >= LIMITS.prompts) break;
  }
  return out;
}

export function cleanSync(v: unknown): SyncData {
  const r = (v && typeof v === 'object' ? v : {}) as Record<string, unknown>;
  return { favorites: cleanFavorites(r.favorites), progress: cleanProgress(r.progress), prompts: cleanPrompts(r.prompts) };
}

/**
 * 로그인할 때 한 번: 이 브라우저(로그인 전 기록)와 서버 기록을 합친다(합집합).
 * 같은 프롬프트 ID가 양쪽에 있으면 서버 것을 유지한다. 상한을 넘으면 서버 쪽을 먼저 남긴다.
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
