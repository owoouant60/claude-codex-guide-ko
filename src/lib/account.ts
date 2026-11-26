// 계정·동기화(브라우저, ADR-003 §4(a)(b)). 모든 페이지에서 site.ts가 initAccountSync()를 부른다.
// - 서버 감지: /api/health. 정적 배포(대시보드 업로드)·개발 서버에는 서버가 없어 404 → '로컬 모드'(이 브라우저에만 저장)
// - 로그인 직후 한 번: 이 브라우저의 기록과 서버 기록을 합침(합집합). 그 뒤로는 서버가 기준
// - 페이지를 열 때: GET /api/sync?rev=판번호 한 번. 서버 판이 같으면 내용 없이 'unchanged'(보안 검토 M-2), 다르면 전체를 받아 이 브라우저에 씀
// - 이 브라우저에서 바꾼 즐겨찾기·진도·내 프롬프트는 서버로 보냄(종류별 교체, 서버가 차이만 기록). 계정 상한을 넘으면 보내지 않고 안내
// - 보내지 못한 변경(다른 탭에서 로그인하기 전·동기화 확인 전·연결 끊김)은 지문으로 알아채 다음 확인 때 보낸다(2026-11-26 실기기 보고, dev.md (12)):
//   계정 힌트에 '서버에 있다고 확인한 기록'의 종류별 지문을 두고, 이 브라우저 기록의 지문과 다르면 아직 안 보낸 변경이다.
//   서버 판이 그대로면 그 종류를 보내고(이 브라우저 기록대로 — 지운 것도), 서버도 바뀌었으면 그 종류만 합친다(합집합, 어느 쪽도 잃지 않음).
// 패스키 가입·로그인 함수는 accountAuth.ts(내 공간 화면에서만 불러옴)에 있다.
import { cleanSync, EMPTY_SYNC, LIMIT_TEXT, limitError, mergeSync, type LimitCode, type SyncData } from './syncData';
import { KEYS, readJSON, readList, readPrompts, readRecord, STORAGE_EVENT, writeJSON } from './storage';

export interface ServerState {
  available: boolean;
  db: boolean;
  /** 이 주소에서 로그인할 수 있는가(사이트 주소로 열렸고 서버 설정이 됨) */
  login: boolean;
  /** 가입에 봇 확인(Turnstile)이 필요하면 공개 사이트 키, 아니면 null */
  turnstile: string | null;
}
export interface AccountUser {
  id: string;
  displayName: string;
  role: string;
}

export const ACCOUNT_EVENT = 'cxg:account';
const SERVER_CACHE = 'cxg:server';
/** 이 브라우저가 어느 계정과 합쳐졌는지와 마지막으로 받은 서버 판. KEYS 밖에 둬서 '이 브라우저 데이터 삭제'와 따로 관리 */
const ACCOUNT_KEY = 'cxg:account';
type Kind = keyof SyncData;
const KINDS: Kind[] = ['favorites', 'progress', 'prompts'];
const SYNCED: Record<string, Kind> = { [KEYS.favorites]: 'favorites', [KEYS.roadmap]: 'progress', [KEYS.prompts]: 'prompts' };

interface Hint {
  userId?: string;
  rev?: number;
  /** 서버에 있다고 확인한 마지막 기록의 종류별 지문. 이 브라우저 기록의 지문과 다르면 아직 서버로 가지 않은 변경 */
  sig?: Partial<Record<Kind, string>>;
}
const readHint = () => readJSON<Hint | null>(ACCOUNT_KEY, null) ?? {};
const writeHint = (h: Hint) => writeJSON(ACCOUNT_KEY, h);

/** 기록 한 종류의 지문(순서와 무관). 비밀 값이 아니라 '같은 내용인가'만 보는 용도라 짧은 해시로 충분 */
function fingerprint(kind: Kind, d: SyncData): string {
  const canon =
    kind === 'favorites'
      ? [...d.favorites].sort()
      : kind === 'progress'
        ? Object.keys(d.progress).sort()
        : [...d.prompts].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0)).map((p) => [p.id, p.title, p.tool, p.text, p.createdAt]);
  // cyrb53(공개 도메인) — 53비트, 우연히 겹칠 확률은 무시할 만함
  const s = JSON.stringify(canon);
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}
const sigOf = (d: SyncData): Record<Kind, string> => ({ favorites: fingerprint('favorites', d), progress: fingerprint('progress', d), prompts: fingerprint('prompts', d) });
/** 고른 종류만 남긴 기록(나머지는 비움) — 합치기에 보내면 나머지 종류는 서버 기록 그대로 */
const only = (d: SyncData, kinds: Kind[]): SyncData => ({ ...EMPTY_SYNC, ...Object.fromEntries(kinds.map((k) => [k, d[k]])) });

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
      let state: ServerState = { available: false, db: false, login: false, turnstile: null };
      try {
        const r = await fetch('/api/health', { headers: { accept: 'application/json' } });
        const j =
          r.ok && (r.headers.get('content-type') ?? '').includes('application/json')
            ? ((await r.json()) as { server?: boolean; db?: boolean; login?: boolean; turnstile?: unknown })
            : null;
        state = { available: j?.server === true, db: j?.db === true, login: j?.login === true, turnstile: typeof j?.turnstile === 'string' ? j.turnstile : null };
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

/** 서버 오류 코드 → 사람이 읽는 안내(이 브라우저 기록이 남아 있다는 사실을 함께) */
export function errorText(code: string | undefined, where: 'save' | 'merge'): string {
  const kept = where === 'save' ? ' 이 브라우저에는 저장되어 있습니다.' : ' 이 브라우저의 기록은 그대로 있고, 계정과는 아직 합치지 않았습니다.';
  if (code && code in LIMIT_TEXT) return `${LIMIT_TEXT[code as LimitCode]}${kept} 줄인 뒤 '다시 동기화'를 누르세요.`;
  if (code === 'user-write-budget') return `오늘 이 계정이 서버에 저장할 수 있는 양을 다 썼습니다(한국 시간 오전 9시에 초기화).${kept}`;
  if (code === 'daily-write-budget') return `오늘 사이트 전체의 서버 저장 한도에 도달했습니다(한국 시간 오전 9시에 초기화).${kept}`;
  if (code === 'bulk-delete-blocked') return `한 번에 많은 프롬프트를 지우는 요청은 막혀 있습니다. 하나씩 지우세요.${kept}`;
  return `서버와 동기화하지 못했습니다.${kept} 잠시 뒤 '다시 동기화'를 누르세요.`;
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

export interface AccountDetail {
  user: AccountUser | null;
  server: ServerState;
  error?: string;
}
let lastDetail: AccountDetail | null = null;
/** 마지막으로 알린 계정 상태(화면이 이벤트보다 늦게 준비된 경우에 씀). 아직 확인 전이면 null */
export const accountSnapshot = () => lastDetail;
const emit = (detail: AccountDetail) => {
  lastDetail = detail;
  window.dispatchEvent(new CustomEvent<AccountDetail>(ACCOUNT_EVENT, { detail }));
};

/** 지금 로그인해 동기화 중인 계정. 로그아웃·세션 만료·합치기 전이면 null(그동안의 변경은 지문으로 남아 다음 확인 때 보냄) */
let activeUser: AccountUser | null = null;
function forgetAccount() {
  activeUser = null;
  try {
    localStorage.removeItem(ACCOUNT_KEY);
  } catch {
    /* 무시 */
  }
}

type SyncReply = Partial<SyncData> & { user?: AccountUser; rev?: number; unchanged?: boolean; error?: string };

/**
 * 서버 기록을 받아들인다. before: 요청을 보낼 때의 이 브라우저 기록 — 요청하는 동안 이 브라우저에서 바뀐 종류(예: 즐겨찾기를 누름)는
 * 덮어쓰지 않고 합친 뒤 보낸다. 지문은 서버 기록 기준으로 남겨 보낸 뒤에 맞춰진다.
 */
async function adopt(user: AccountUser, server: ServerState, rev: number | undefined, data: SyncData, before: SyncData | null): Promise<AccountUser> {
  const now = localData();
  const during = before ? KINDS.filter((k) => fingerprint(k, now) !== fingerprint(k, before)) : [];
  const result = during.length ? mergeSync(data, only(now, during)) : data;
  applyLocal(result);
  writeHint({ userId: user.id, rev, sig: sigOf(data) });
  activeUser = user;
  emit({ user, server });
  for (const k of during) if (fingerprint(k, result) !== fingerprint(k, data)) await push(k);
  return user;
}

/** 이 브라우저 기록(sent)을 계정과 합친다(로그인 직후, 또는 양쪽 다 바뀌었을 때 그 종류만) */
async function mergeInto(user: AccountUser, server: ServerState, sent: SyncData): Promise<AccountUser> {
  activeUser = null;
  const over = limitError(sent);
  if (over) {
    emit({ user, server, error: errorText(over, 'merge') });
    return user;
  }
  const before = localData();
  const r = await api<SyncReply>('POST', '/api/sync/merge', sent).catch(() => null);
  if (r?.status !== 200 || !r.data) {
    emit({ user, server, error: errorText(r?.data?.error, 'merge') });
    return user;
  }
  return adopt(user, server, r.data.rev, cleanSync(r.data), before);
}

/**
 * 로그인했으면 동기화를 맞춘다.
 * - 이미 합친 계정: GET /api/sync?rev=… 한 번(대부분 unchanged). 보내지 못한 변경이 있으면 보내거나(서버 그대로) 합친다(서버도 바뀜)
 * - 처음(또는 다른 계정, 지문이 없는 이전 판 힌트): 이 브라우저 기록이 계정 상한 안이면 합치기, 넘으면 합치지 않고 안내
 * 실패하면(한도 초과 등) 이 브라우저 기록을 그대로 두고 오류를 알린다. 한 탭에서 동시에 두 번 돌지 않게 차례로 실행한다.
 */
async function syncOnce(): Promise<AccountUser | null> {
  const server = await serverState();
  if (!server.login) {
    emit({ user: null, server });
    return null;
  }
  const hint = readHint();
  if (hint.userId && hint.sig) {
    const r = await api<SyncReply>('GET', `/api/sync?rev=${hint.rev ?? -1}`).catch(() => null);
    if (r?.status === 401) {
      forgetAccount();
      emit({ user: null, server });
      return null;
    }
    if (r?.status === 200 && r.data?.user && r.data.user.id === hint.userId) {
      const user = r.data.user;
      // 확인을 기다리는 동안 누른 것까지 포함해, 지금 이 브라우저 기록 중 서버로 가지 않은 종류
      const local = localData();
      const sig = readHint().sig ?? hint.sig;
      const dirty = KINDS.filter((k) => fingerprint(k, local) !== sig[k]);
      if (r.data.unchanged) {
        writeHint({ userId: user.id, rev: r.data.rev, sig });
        activeUser = user;
        emit({ user, server });
        for (const k of dirty) await push(k); // 서버는 그대로 → 이 브라우저 기록대로 보낸다(지운 것도)
        return user;
      }
      if (!dirty.length) return adopt(user, server, r.data.rev, cleanSync(r.data), null);
      return mergeInto(user, server, only(local, dirty)); // 서버도 바뀌었다 → 그 종류만 합친다
    }
    if (r?.status !== 200) {
      activeUser = null;
      emit({ user: null, server, error: errorText(r?.data?.error, 'save') });
      return null;
    }
    // 다른 계정으로 로그인됨 → 아래에서 새로 합친다
  }
  const me = await api<{ user: AccountUser }>('GET', '/api/me').catch(() => null);
  const user = me?.status === 200 && me.data ? me.data.user : null;
  if (!user) {
    forgetAccount();
    emit({ user: null, server });
    return null;
  }
  return mergeInto(user, server, localData());
}

let queue: Promise<unknown> = Promise.resolve();
export function syncNow(): Promise<AccountUser | null> {
  const run = queue.then(syncOnce, syncOnce);
  queue = run.catch(() => null);
  return run;
}

const timers = new Map<string, number>();
let listening = false;

async function push(kind: Kind) {
  const user = activeUser;
  if (!user) return;
  const items = kind === 'favorites' ? readList(KEYS.favorites) : kind === 'progress' ? readRecord(KEYS.roadmap) : readPrompts();
  const server = await serverState();
  const sent = cleanSync({ [kind]: items });
  const over = limitError(only(sent, [kind]));
  if (over) {
    emit({ user, server, error: errorText(over, 'save') });
    return;
  }
  const r = await api<{ prev?: number; rev?: number; error?: string }>('PUT', `/api/sync/${kind}`, { items }).catch(() => null);
  if (r?.status === 200) {
    // 서버에 이 내용이 있음 → 그 종류의 지문을 맞춘다. 그 사이 다른 기기가 바꾸지 않았으면(prev = 내가 아는 판) 새 판도 기억 → 다음 페이지에서 unchanged
    const hint = readHint();
    if (hint.userId === user.id) {
      const sig = { ...hint.sig };
      sig[kind] = fingerprint(kind, sent);
      writeHint({ userId: user.id, rev: r.data?.prev === hint.rev ? r.data?.rev : hint.rev, sig });
    }
    if (lastDetail?.error) emit({ user, server });
    return;
  }
  if (r?.status === 401) {
    forgetAccount();
    emit({ user: null, server, error: '로그인이 만료되었습니다. 변경은 이 브라우저에만 저장되었습니다. 다시 로그인하면 합쳐집니다.' });
  } else emit({ user, server, error: errorText(r?.data?.error, 'save') });
}

/**
 * 모든 페이지에서 한 번: 서버가 있으면 동기화하고, 로그인한 동안 이 브라우저에서 바뀐 기록을 서버로 보낸다.
 * probe=false(일반 페이지): 이 브라우저가 로그인해 합친 적이 있을 때만 서버에 묻는다 → 비로그인 방문은 탭당 /api/health 1회만(Workers 일 요청 한도 절약).
 * probe=true(내 공간): 항상 로그인 상태를 확인한다.
 * 다른 탭에서 로그인·로그아웃하면(계정 힌트가 바뀜) 이 탭도 따라간다 — 가입 전에 열어 둔 탭에서 누른 즐겨찾기도 서버로 가게.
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
      if (applying || !activeUser) return; // 서버 값 반영 중·로그아웃 상태는 보내지 않는다(그동안의 변경은 지문으로 다음 확인 때)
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
    // 다른 탭의 계정 힌트 변경(브라우저 storage 이벤트는 바꾼 탭이 아닌 다른 탭에만 온다). 같은 계정의 판·지문 갱신은 무시
    window.addEventListener('storage', (e) => {
      if (e.key !== ACCOUNT_KEY && e.key !== null) return;
      const next = readHint().userId;
      if (next && next !== activeUser?.id) void syncNow();
      else if (!next && activeUser) {
        activeUser = null;
        emit({ user: null, server });
      }
    });
  }
  if (!probe && !readHint().userId) {
    emit({ user: null, server });
    return;
  }
  await syncNow();
}

/** 이 브라우저에서 로그아웃(서버 계정 데이터는 남음). wipeLocal이면 이 브라우저에 남은 기록도 지운다(공용 PC) */
export async function logoutHere(wipeLocal = false, everywhere = false): Promise<void> {
  await flushPending();
  await api('POST', everywhere ? '/api/auth/logout-all' : '/api/auth/logout', {}).catch(() => null);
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
  const kinds = [...timers.keys()] as Kind[];
  for (const k of kinds) window.clearTimeout(timers.get(k));
  timers.clear();
  await Promise.all(kinds.map((k) => push(k)));
}
