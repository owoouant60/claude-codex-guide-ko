// 계정·동기화(브라우저, ADR-003 §4(a)(b)). 모든 페이지에서 site.ts가 initAccountSync()를 부른다.
// - 서버 감지: /api/health. 정적 배포(대시보드 업로드)·개발 서버에는 서버가 없어 404 → '로컬 모드'(이 브라우저에만 저장)
// - 로그인 직후 한 번: 이 브라우저의 기록과 서버 기록을 합침(합집합). 그 뒤로는 서버가 기준: 페이지를 열 때 서버 값을 받아 이 브라우저에 씀
// - 이 브라우저에서 바꾼 즐겨찾기·진도·내 프롬프트는 서버로 보냄(종류별 전체 교체, 서버가 차이만 기록)
// 패스키 가입·로그인 함수는 accountAuth.ts(내 공간 화면에서만 불러옴)에 있다.
import { cleanSync, type SyncData } from './syncData';
import { KEYS, readJSON, readList, readPrompts, readRecord, STORAGE_EVENT, writeJSON } from './storage';

export interface ServerState {
  available: boolean;
  db: boolean;
}
export interface AccountUser {
  id: string;
  displayName: string;
  role: string;
}

export const ACCOUNT_EVENT = 'cxg:account';
const SERVER_CACHE = 'cxg:server';
/** 이 브라우저가 어느 계정과 합쳐졌는지(그 뒤로는 서버가 기준). KEYS 밖에 둬서 '이 브라우저 데이터 삭제'와 따로 관리 */
const ACCOUNT_KEY = 'cxg:account';
const SYNCED: Record<string, keyof SyncData> = { [KEYS.favorites]: 'favorites', [KEYS.roadmap]: 'progress', [KEYS.prompts]: 'prompts' };

let serverPromise: Promise<ServerState> | null = null;

/** 이 배포에 서버 기능이 있는가. 탭마다 한 번만 확인(정적 배포에서 404 요청을 반복하지 않게) */
export function serverState(): Promise<ServerState> {
  if (!serverPromise) {
    serverPromise = (async () => {
      try {
        const cached = sessionStorage.getItem(SERVER_CACHE);
        if (cached) return JSON.parse(cached) as ServerState;
      } catch {
        /* 저장소 없음 */
      }
      let state: ServerState = { available: false, db: false };
      try {
        const r = await fetch('/api/health', { headers: { accept: 'application/json' } });
        const j = r.ok && (r.headers.get('content-type') ?? '').includes('application/json') ? ((await r.json()) as { server?: boolean; db?: boolean }) : null;
        state = { available: j?.server === true, db: j?.db === true };
      } catch {
        /* 연결 실패 → 서버 없음 */
      }
      try {
        sessionStorage.setItem(SERVER_CACHE, JSON.stringify(state));
      } catch {
        /* 무시 */
      }
      return state;
    })();
  }
  return serverPromise;
}

export async function api<T = unknown>(method: string, path: string, body?: unknown): Promise<{ status: number; data: T | null }> {
  const r = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: body === undefined ? { accept: 'application/json' } : { 'content-type': 'application/json', accept: 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: r.status, data: (await r.json().catch(() => null)) as T | null };
}

export async function currentAccount(): Promise<AccountUser | null> {
  const s = await serverState();
  if (!s.available || !s.db) return null;
  const r = await api<{ user: AccountUser }>('GET', '/api/me').catch(() => null);
  return r?.status === 200 && r.data ? r.data.user : null;
}

function localData(): SyncData {
  return cleanSync({ favorites: readList(KEYS.favorites), progress: readRecord(KEYS.roadmap), prompts: readPrompts() });
}

let applying = false;
/** 서버 값을 이 브라우저에 쓴다(이때 생기는 저장 이벤트는 서버로 다시 보내지 않음) */
function applyLocal(d: SyncData) {
  applying = true;
  try {
    writeJSON(KEYS.favorites, d.favorites);
    writeJSON(KEYS.roadmap, d.progress);
    writeJSON(KEYS.prompts, d.prompts);
  } finally {
    applying = false;
  }
}

let lastDetail: AccountDetail | null = null;
/** 마지막으로 알린 계정 상태(화면이 이벤트보다 늦게 준비된 경우에 씀). 아직 확인 전이면 null */
export const accountSnapshot = () => lastDetail;
const emit = (detail: AccountDetail) => {
  lastDetail = detail;
  window.dispatchEvent(new CustomEvent<AccountDetail>(ACCOUNT_EVENT, { detail }));
};
export interface AccountDetail {
  user: AccountUser | null;
  server: ServerState;
  error?: string;
}

/** 지금 로그인한 계정(동기화 대상). 로그아웃·세션 만료 시 null */
let activeUser: AccountUser | null = null;
function forgetAccount() {
  activeUser = null;
  try {
    localStorage.removeItem(ACCOUNT_KEY);
  } catch {
    /* 무시 */
  }
}

/**
 * 로그인했으면 동기화를 맞춘다. 처음 합치는 계정이면 합집합, 이미 합친 계정이면 서버 값을 받아 쓴다.
 * 실패하면(서버 한도 초과 등) 이 브라우저 기록을 그대로 두고 오류를 알린다.
 */
export async function syncNow(): Promise<AccountUser | null> {
  const server = await serverState();
  const user = await currentAccount();
  if (!user) {
    forgetAccount();
    emit({ user: null, server });
    return null;
  }
  try {
    const mergedWith = readJSON<{ userId?: string } | null>(ACCOUNT_KEY, null)?.userId;
    const r = mergedWith === user.id ? await api<SyncData>('GET', '/api/sync') : await api<SyncData>('POST', '/api/sync/merge', localData());
    if (r.status !== 200 || !r.data) throw new Error(`sync ${r.status}`);
    applyLocal(cleanSync(r.data));
    writeJSON(ACCOUNT_KEY, { userId: user.id });
    activeUser = user;
    emit({ user, server });
  } catch {
    // 합치기 전이면 보내지 않는다(서버 기록을 이 브라우저 값으로 덮어쓰지 않게). 다음 페이지 열 때 다시 시도
    activeUser = null;
    emit({ user, server, error: '서버와 동기화하지 못했습니다. 이 브라우저의 기록은 그대로 있습니다. 잠시 뒤 새로고침하세요.' });
  }
  return user;
}

const timers = new Map<string, number>();
let listening = false;

async function push(kind: keyof SyncData) {
  const user = activeUser;
  if (!user) return;
  const items = kind === 'favorites' ? readList(KEYS.favorites) : kind === 'progress' ? readRecord(KEYS.roadmap) : readPrompts();
  const r = await api('PUT', `/api/sync/${kind}`, { items }).catch(() => null);
  if (r?.status === 200) return;
  const server = await serverState();
  if (r?.status === 401) {
    forgetAccount();
    emit({ user: null, server, error: '로그인이 만료되었습니다. 변경은 이 브라우저에만 저장되었습니다. 다시 로그인하면 합쳐집니다.' });
  } else emit({ user, server, error: '변경을 서버에 저장하지 못했습니다. 이 브라우저에는 저장되어 있습니다.' });
}

/** 모든 페이지에서 한 번: 서버가 있으면 동기화하고, 로그인한 동안 이 브라우저에서 바뀐 기록을 서버로 보낸다. */
/**
 * probe=false(일반 페이지): 이 브라우저가 로그인해 합친 적이 있을 때만 서버에 묻는다 → 비로그인 방문은 탭당 /api/health 1회만(Workers 일 요청 한도 절약).
 * probe=true(내 공간): 항상 로그인 상태를 확인한다.
 */
export async function initAccountSync(probe = false): Promise<void> {
  const server = await serverState();
  if (!server.available) {
    emit({ user: null, server });
    return;
  }
  if (!listening) {
    listening = true;
    window.addEventListener(STORAGE_EVENT, (e) => {
      const key = (e as CustomEvent<{ key?: string }>).detail?.key ?? '';
      if (applying || !activeUser) return; // 서버 값 반영 중·로그아웃 상태는 보내지 않는다
      if (key === '*') {
        // '이 브라우저의 내 데이터 삭제': 서버 기록은 지우지 않는다. 빈 목록을 보내지 않게 대기 중인 저장을 버리고 이 브라우저에서 로그아웃
        for (const t of timers.values()) window.clearTimeout(t);
        timers.clear();
        void logoutHere(false);
        return;
      }
      const kind = SYNCED[key];
      if (!kind) return;
      window.clearTimeout(timers.get(kind));
      timers.set(
        kind,
        window.setTimeout(() => {
          timers.delete(kind);
          void push(kind);
        }, 400),
      );
    });
  }
  if (!probe && !readJSON<{ userId?: string } | null>(ACCOUNT_KEY, null)?.userId) {
    emit({ user: null, server });
    return;
  }
  await syncNow();
}

/** 이 브라우저에서 로그아웃(서버 계정 데이터는 남음). wipeLocal이면 이 브라우저에 남은 기록도 지운다(공용 PC) */
export async function logoutHere(wipeLocal = false): Promise<void> {
  await flushPending();
  await api('POST', '/api/auth/logout', {}).catch(() => null);
  forgetAccount();
  if (wipeLocal) {
    for (const k of Object.keys(SYNCED)) {
      try {
        localStorage.removeItem(k);
      } catch {
        /* 무시 */
      }
    }
    window.dispatchEvent(new CustomEvent(STORAGE_EVENT, { detail: { key: '*' } }));
  }
  emit({ user: null, server: await serverState() });
}

/** 기록 저장 대기 중이면 먼저 보낸다(로그아웃 직전 등) */
export async function flushPending(): Promise<void> {
  const kinds = [...timers.keys()] as (keyof SyncData)[];
  for (const k of kinds) window.clearTimeout(timers.get(k));
  timers.clear();
  await Promise.all(kinds.map((k) => push(k)));
}
