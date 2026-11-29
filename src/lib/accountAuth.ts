// 패스키 가입·로그인·계정 삭제(브라우저). 내 공간 화면(AccountPanel)에서만 불러온다 — 모든 페이지 번들에 넣지 않으려고 분리.
import { startAuthentication, startRegistration } from '@simplewebauthn/browser';
import { accountSnapshot, api, flushPending, logoutHere, syncNow, type AccountUser } from './account';
import { passkeyUserHandle } from './passkeyName';

/**
 * WebAuthn Signal API(W3C WebAuthn Level 3 §5.1.10, Chrome·Edge 132+): 기기·비밀번호 관리자에 남은 패스키를 정리하거나 이름을 맞추게 알린다.
 * 지원하지 않는 브라우저(Firefox 등)·비밀번호 관리자에서는 아무 일도 하지 않는다 — 기능 감지 후 부르고, 실패는 조용히 넘긴다.
 * 사이트로는 아무 결과도 돌아오지 않는다(존재 여부가 드러나지 않음). 부르는 때(2026-11-29 사용자 요청, 공식 안내):
 *  - signalUnknownCredential: 서버가 '등록되지 않은 패스키'라고 확정했을 때만(로그인 unknown-credential, 가입 확인이 거절돼 저장 안 됨)
 *  - signalAllAcceptedCredentials·signalCurrentUserDetails: 로그인한 본인 계정에 대해서만(로그인 성공 뒤, 계정 삭제 직후)
 */
type SignalName = 'signalUnknownCredential' | 'signalAllAcceptedCredentials' | 'signalCurrentUserDetails';
async function signal(name: SignalName, options: Record<string, unknown>): Promise<boolean> {
  const pkc = typeof PublicKeyCredential === 'undefined' ? undefined : (PublicKeyCredential as unknown as Partial<Record<SignalName, (o: unknown) => Promise<void>>>);
  const fn = pkc?.[name];
  if (typeof fn !== 'function') return false;
  try {
    await fn.call(pkc, options);
    return true;
  } catch {
    return false; // 형식·도메인 오류 등 — 로그인 흐름에는 영향 없음
  }
}
const rpIdOf = (o: unknown, path: 'rpId' | 'rp') =>
  (path === 'rpId' ? (o as { rpId?: string })?.rpId : (o as { rp?: { id?: string } })?.rp?.id) || location.hostname;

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

/** 가입·로그인 상한에 걸렸을 때의 안내(보안 검토 H-1: 봇 가입·쓰기 한도 소진 방지) */
const limitWhy = (code: string | undefined): string | null => {
  if (code === 'signup-limit') return '오늘 새 가입이 상한에 도달했습니다(한국 시간 오전 9시에 초기화). 내일 다시 시도하세요. 로그인 없이도 이 브라우저에 기록이 저장됩니다.';
  if (code === 'signup-closed') return '가입 인원이 다 찼습니다. 로그인 없이도 이 브라우저에 기록이 저장됩니다.';
  if (code === 'signup-ip-limit') return '이 네트워크에서 오늘 가입이 많아 잠시 막혔습니다(한국 시간 오전 9시에 초기화). 다른 네트워크에서 가입하거나 내일 다시 시도하세요.';
  if (code === 'turnstile-required' || code === 'turnstile-failed') return '봇 확인을 통과하지 못했습니다. 확인 상자를 다시 완료한 뒤 가입하세요.';
  if (code === 'turnstile-unavailable') return '봇 확인 서버에 연결하지 못했습니다. 잠시 뒤 다시 시도하세요.';
  if (code === 'user-write-budget') return '오늘 이 계정의 로그인·저장 횟수가 상한에 도달했습니다(한국 시간 오전 9시에 초기화).';
  if (code === 'daily-write-budget') return '오늘 사이트 전체의 로그인 처리 한도에 도달했습니다(한국 시간 오전 9시에 초기화).';
  if (code === 'challenge-used' || code === 'challenge-expired') return '패스키 요청이 만료되었거나 이미 처리되었습니다. 다시 시도하세요.';
  return null;
};

/** turnstileToken: 서버가 봇 확인을 요구할 때(Turnstile 위젯이 준 일회용 토큰) */
export async function signUp(displayName: string, turnstileToken?: string): Promise<AuthResult> {
  const o = await api<Record<string, unknown> & { error?: string }>('POST', '/api/auth/register/options', { displayName, ...(turnstileToken ? { turnstileToken } : {}) });
  if (o.status !== 200 || !o.data)
    return { ok: false, error: limitWhy(o.data?.error) ?? (o.status === 400 ? '이름을 입력하세요.' : '서버에 연결하지 못했습니다.') };
  let att;
  try {
    att = await startRegistration({ optionsJSON: o.data as never });
  } catch (e) {
    return { ok: false, error: why(e) };
  }
  const v = await api<{ error?: string }>('POST', '/api/auth/register/verify', att).catch(() => null);
  if (v?.status !== 200) {
    // 서버가 확인을 거절해 저장하지 않은 패스키는 기기 목록에 남지 않게 알린다. 응답을 못 받았거나(연결 끊김)·5xx·이미 처리됨(challenge-used)은
    // 서버에 저장됐을 수 있어 알리지 않는다
    if (v && [400, 403, 429].includes(v.status) && v.data?.error !== 'challenge-used')
      await signal('signalUnknownCredential', { rpId: rpIdOf(o.data, 'rp'), credentialId: att.id });
    return { ok: false, error: limitWhy(v?.data?.error) ?? '패스키를 확인하지 못했습니다. 다시 시도하세요.' };
  }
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
  const v = await api<{ error?: string; passkeys?: { userId: string; name: string; ids: string[] } }>('POST', '/api/auth/login/verify', a);
  const rpId = rpIdOf(o.data, 'rpId');
  // 지운 계정·가입 도중 실패로 기기에만 남은 패스키: 서버가 모른다고 확정했으니 기기 목록에서 정리하게 알린다
  if (v.status === 400 && v.data?.error === 'unknown-credential') await signal('signalUnknownCredential', { rpId, credentialId: a.id });
  if (v.status !== 200)
    return {
      ok: false,
      error:
        v.data?.error === 'unknown-credential'
          ? '이 사이트에 등록된 패스키가 아닙니다(계정을 삭제했거나 가입 전). 먼저 가입하세요.'
          : (limitWhy(v.data?.error) ?? '패스키를 확인하지 못했습니다. 다시 시도하세요. 계속되면 다른 기기의 패스키로 로그인하세요.'),
    };
  // 로그인한 본인 계정: 기기에 이 계정의 실제 패스키만 남기고(다른 것은 숨김), 이름을 구별되는 형식으로 맞춘다(예전 이름의 패스키도)
  const p = v.data?.passkeys;
  if (p) {
    const userId = passkeyUserHandle(p.userId);
    await signal('signalAllAcceptedCredentials', { rpId, userId, allAcceptedCredentialIds: p.ids });
    await signal('signalCurrentUserDetails', { rpId, userId, name: p.name, displayName: p.name });
  }
  return { ok: true, user: await syncNow() };
}

/** everywhere: 이 계정의 모든 기기 세션을 끝낸다(기기를 잃어버렸을 때) */
export async function signOut(wipeLocal: boolean, everywhere = false): Promise<void> {
  await logoutHere(wipeLocal, everywhere);
}

/** 서버의 계정·패스키·동기화 기록을 지운다. 이 브라우저의 기록은 남긴다(로컬 모드로 계속 쓰기) */
export async function deleteAccount(): Promise<AuthResult> {
  await flushPending();
  const userId = accountSnapshot()?.user?.id;
  const r = await api('DELETE', '/api/me', {});
  if (r.status !== 200) return { ok: false, error: r.status === 401 ? '로그인이 만료되었습니다. 다시 로그인한 뒤 삭제하세요.' : '계정을 삭제하지 못했습니다.' };
  // 방금 지운 본인 계정의 패스키가 기기 목록에 남지 않게: 받아들이는 패스키 0개를 알린다
  if (userId) await signal('signalAllAcceptedCredentials', { rpId: location.hostname, userId: passkeyUserHandle(userId), allAcceptedCredentialIds: [] });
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
