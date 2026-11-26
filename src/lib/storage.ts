// 브라우저 로컬 저장소 래퍼. 로그인하지 않았거나 서버가 없는 배포에서는 개인 데이터가 이 브라우저에만 저장된다(로그인하면 account.ts가 동기화).
// localStorage가 막혀 있거나(사생활 보호 모드 등) 값이 깨져 있어도 화면이 멈추지 않게 모두 try/catch 한다.

export const KEYS = {
  favorites: 'cxg:favorites',
  roadmap: 'cxg:roadmap',
  prompts: 'cxg:prompts',
  adminDemo: 'cxg:admin-demo',
} as const;

/** 테마·밀도는 첫 페인트 스크립트와 공유하므로 접두어 없이 저장한다(DESIGN_SYSTEM §2). */
export const SETTING_KEYS = ['theme', 'density'] as const;

export const STORAGE_EVENT = 'cxg:storage';

export interface SavedPrompt {
  id: string;
  title: string;
  tool: string;
  text: string;
  createdAt: string;
}

export function readJSON<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return fallback;
    const v = JSON.parse(raw);
    return v ?? fallback;
  } catch {
    return fallback;
  }
}

export function writeJSON(key: string, value: unknown): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    window.dispatchEvent(new CustomEvent(STORAGE_EVENT, { detail: { key } }));
    return true;
  } catch {
    return false;
  }
}

export function storageAvailable(): boolean {
  try {
    const k = 'cxg:probe';
    localStorage.setItem(k, '1');
    localStorage.removeItem(k);
    return true;
  } catch {
    return false;
  }
}

export function readList(key: string): string[] {
  const v = readJSON<unknown>(key, []);
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [];
}

export function readRecord(key: string): Record<string, boolean> {
  const v = readJSON<unknown>(key, {});
  return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, boolean>) : {};
}

/** 저장된 프롬프트. 손상·구버전 항목은 빼거나 기본값으로 보정해 화면이 멈추지 않게 한다(검토 L-2). */
export function readPrompts(): SavedPrompt[] {
  const v = readJSON<unknown>(KEYS.prompts, []);
  if (!Array.isArray(v)) return [];
  const str = (x: unknown, d: string) => (typeof x === 'string' ? x : d);
  return v
    .filter((p): p is Record<string, unknown> => !!p && typeof p === 'object' && typeof (p as Record<string, unknown>).text === 'string')
    .map((p, i) => ({
      id: str(p.id, `restored-${i}`),
      title: str(p.title, '(제목 없음)'),
      tool: str(p.tool, 'claude-code'),
      text: p.text as string,
      createdAt: str(p.createdAt, ''),
    }));
}

/** 내 데이터 내보내기(J11). 이 사이트가 저장한 키만 모은다. */
export function exportLocalData(): Record<string, unknown> {
  const data: Record<string, unknown> = {};
  for (const k of Object.values(KEYS)) data[k] = readJSON<unknown>(k, null);
  for (const k of SETTING_KEYS) {
    try {
      data[k] = localStorage.getItem(k);
    } catch {
      data[k] = null;
    }
  }
  return { exported_at: new Date().toISOString(), scope: 'this-browser-only', data };
}

export function clearLocalData(): void {
  for (const k of [...Object.values(KEYS), ...SETTING_KEYS]) {
    try {
      localStorage.removeItem(k);
    } catch {
      /* 저장소 접근 불가 — 지울 것도 없다 */
    }
  }
  window.dispatchEvent(new CustomEvent(STORAGE_EVENT, { detail: { key: '*' } }));
}

export function newId(prefix: string): string {
  const rnd = typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID().slice(0, 8) : Math.random().toString(36).slice(2, 10);
  return `${prefix}-${rnd}`;
}
