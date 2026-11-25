// 패스키 가입·로그인·계정 삭제(브라우저). 내 공간 화면(AccountPanel)에서만 불러온다 — 모든 페이지 번들에 넣지 않으려고 분리.
import { startAuthentication, startRegistration } from '@simplewebauthn/browser';
import { api, flushPending, logoutHere, syncNow, type AccountUser } from './account';

export interface AuthResult {
  ok: boolean;
  user?: AccountUser | null;
  error?: string;
}

const why = (e: unknown) => {
  const n = (e as Error)?.name;
  if (n === 'NotAllowedError') return '패스키 요청이 취소되었거나 시간이 지났습니다.';
  if (n === 'InvalidStateError') return '이 기기에는 이미 이 사이트의 패스키가 있습니다. "패스키로 로그인"을 쓰세요.';
  return '패스키를 처리하지 못했습니다. 이 브라우저가 패스키를 지원하는지 확인하세요.';
};

export async function signUp(displayName: string): Promise<AuthResult> {
  const o = await api<Record<string, unknown>>('POST', '/api/auth/register/options', { displayName });
  if (o.status !== 200 || !o.data) return { ok: false, error: o.status === 400 ? '이름을 입력하세요.' : '서버에 연결하지 못했습니다.' };
  let att;
  try {
    att = await startRegistration({ optionsJSON: o.data as never });
  } catch (e) {
    return { ok: false, error: why(e) };
  }
  const v = await api('POST', '/api/auth/register/verify', att);
  if (v.status !== 200) return { ok: false, error: '패스키를 확인하지 못했습니다. 다시 시도하세요.' };
  return { ok: true, user: await syncNow() };
}

export async function signIn(): Promise<AuthResult> {
  const o = await api<Record<string, unknown>>('POST', '/api/auth/login/options', {});
  if (o.status !== 200 || !o.data) return { ok: false, error: '서버에 연결하지 못했습니다.' };
  let a;
  try {
    a = await startAuthentication({ optionsJSON: o.data as never });
  } catch (e) {
    return { ok: false, error: why(e) };
  }
  const v = await api<{ error?: string }>('POST', '/api/auth/login/verify', a);
  if (v.status !== 200)
    return {
      ok: false,
      error:
        v.data?.error === 'unknown-credential'
          ? '이 사이트에 등록된 패스키가 아닙니다(계정을 삭제했거나 가입 전). 먼저 가입하세요.'
          : '패스키를 확인하지 못했습니다. 다시 시도하세요. 계속되면 다른 기기의 패스키로 로그인하세요.',
    };
  return { ok: true, user: await syncNow() };
}

export async function signOut(wipeLocal: boolean): Promise<void> {
  await logoutHere(wipeLocal);
}

/** 서버의 계정·패스키·동기화 기록을 지운다. 이 브라우저의 기록은 남긴다(로컬 모드로 계속 쓰기) */
export async function deleteAccount(): Promise<AuthResult> {
  await flushPending();
  const r = await api('DELETE', '/api/me', {});
  if (r.status !== 200) return { ok: false, error: r.status === 401 ? '로그인이 만료되었습니다. 다시 로그인한 뒤 삭제하세요.' : '계정을 삭제하지 못했습니다.' };
  await logoutHere();
  return { ok: true, user: null };
}

export async function downloadAccountExport(): Promise<boolean> {
  const r = await api<unknown>('GET', '/api/me/export');
  if (r.status !== 200 || !r.data) return false;
  const url = URL.createObjectURL(new Blob([JSON.stringify(r.data, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'cxg-account-export.json';
  document.body.appendChild(a);
  a.click();
  a.remove();
  // 바로 해제하면 내려받기가 취소되는 브라우저가 있다(MyArea의 로컬 내보내기와 같은 처리)
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}
