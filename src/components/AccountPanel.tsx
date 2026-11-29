// 내 공간의 '계정' 칸(ADR-003 §4). 배포에 서버가 있는지 먼저 확인한다.
// - 서버 없음(정적 배포·개발 서버): '로그인 (준비 중)' 비활성 + 로컬 모드 안내(정직하게: 이 배포에는 서버 기능이 없음)
// - 서버 있음, 로그아웃 상태: 패스키로 가입·로그인(이메일·비밀번호 없음)
// - 로그인 상태: 동기화 안내, 로그아웃, 계정 데이터 내보내기, 계정 삭제(확인 후)
// 패스키 코드(@simplewebauthn/browser)는 버튼을 누를 때만 불러온다. 이 칸의 버튼·입력은 서버 확인(수화 후) 뒤에만 그려지므로 수화 전 조작이 사라지지 않는다.
import { useEffect, useRef, useState } from 'react';
import { announce } from '@/lib/announce';
import { ACCOUNT_EVENT, accountSnapshot, syncNow, type AccountDetail } from '@/lib/account';
import { passkeyName } from '@/lib/passkeyName';
import { LIMITS } from '@/lib/syncData';

const auth = () => import('@/lib/accountAuth');

// Turnstile(선택, 서버가 사이트 키를 알려 줄 때만): 공식 스크립트를 명시적 렌더 모드로 한 번만 불러온다.
// CSP는 빌드가 사이트 키를 알 때만 challenges.cloudflare.com을 허용한다(scripts/lib/deploy-files.mjs).
interface TurnstileApi {
  render(el: HTMLElement, o: { sitekey: string; callback: (t: string) => void; 'expired-callback': () => void; 'error-callback': () => void }): string;
  reset(id?: string): void;
}
let turnstileScript: Promise<TurnstileApi | null> | null = null;
function loadTurnstile(): Promise<TurnstileApi | null> {
  turnstileScript ??= new Promise((resolve) => {
    const w = window as unknown as { turnstile?: TurnstileApi };
    if (w.turnstile) return resolve(w.turnstile);
    const s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    s.async = true;
    s.onload = () => resolve(w.turnstile ?? null);
    s.onerror = () => resolve(null);
    document.head.appendChild(s);
  });
  return turnstileScript;
}

export default function AccountPanel({ storageOk }: { storageOk: boolean }) {
  const [detail, setDetail] = useState<AccountDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  /** 로그아웃 직후 눈에 보이는 안내(사용자 결정 2026-11-26 '남기고 안내 표시'). 화면 읽기 프로그램에는 announce로 한 번 알린다 */
  const [notice, setNotice] = useState('');
  const [name, setName] = useState('');
  const [wipeOnLogout, setWipeOnLogout] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [botToken, setBotToken] = useState('');
  const [botError, setBotError] = useState(false);
  const botBox = useRef<HTMLDivElement>(null);
  const botWidget = useRef<{ api: TurnstileApi; id: string } | null>(null);

  useEffect(() => {
    const on = (e: Event) => setDetail((e as CustomEvent<AccountDetail>).detail);
    window.addEventListener(ACCOUNT_EVENT, on);
    const snap = accountSnapshot();
    if (snap) setDetail(snap);
    return () => window.removeEventListener(ACCOUNT_EVENT, on);
  }, []);

  const user = detail?.user ?? null;
  const server = detail?.server;
  const siteKey = !user && server?.login ? server.turnstile : null;
  useEffect(() => {
    if (!siteKey || !botBox.current || botWidget.current) return;
    let alive = true;
    void loadTurnstile().then((api) => {
      if (!alive || !botBox.current) return;
      if (!api) return setBotError(true);
      const id = api.render(botBox.current, {
        sitekey: siteKey,
        callback: (t) => setBotToken(t),
        'expired-callback': () => setBotToken(''),
        'error-callback': () => setBotToken(''),
      });
      botWidget.current = { api, id };
    });
    return () => {
      alive = false;
    };
  }, [siteKey]);
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  const signUp = () =>
    run(async () => {
      const r = await (await auth()).signUp(name, siteKey ? botToken : undefined);
      // 봇 확인 토큰은 한 번만 쓸 수 있다 → 결과와 상관없이 새로 받게
      if (botWidget.current) {
        botWidget.current.api.reset(botWidget.current.id);
        setBotToken('');
      }
      if (r.ok) announce('패스키로 가입하고 로그인했습니다. 이 브라우저의 기록을 계정에 합쳤습니다.');
      else setError(r.error ?? '가입하지 못했습니다.');
    });
  const signIn = () =>
    run(async () => {
      const r = await (await auth()).signIn();
      if (r.ok) announce('로그인했습니다. 계정 기록과 이 브라우저의 기록을 합쳤습니다.');
      else setError(r.error ?? '로그인하지 못했습니다.');
    });
  const signOut = (everywhere = false) =>
    run(async () => {
      await (await auth()).signOut(wipeOnLogout, everywhere);
      // 기본(지우지 않음)은 그대로 — 로그아웃해도 기록이 남는 것이 고장으로 보이지 않게 계정 칸에 보이도록 알린다
      const msg = `${everywhere ? '모든 기기에서 로그아웃했습니다.' : '로그아웃했습니다.'} ${
        wipeOnLogout
          ? '이 브라우저의 기록도 지웠습니다(계정의 기록은 그대로).'
          : "즐겨찾기·학습 기록·내 프롬프트는 이 브라우저에 남아 있습니다(계정의 기록은 그대로). 공용 PC라면 아래 '이 브라우저의 내 데이터 삭제'로 지우세요."
      }`;
      setNotice(msg);
      announce(msg);
    });
  const resync = () =>
    run(async () => {
      await syncNow();
      announce('다시 동기화를 시도했습니다.');
    });
  const exportAccount = () =>
    run(async () => {
      const ok = await (await auth()).downloadAccountExport();
      if (ok) announce('계정 데이터를 JSON 파일로 내보냈습니다.');
      else setError('계정 데이터를 내보내지 못했습니다.');
    });
  const remove = () =>
    run(async () => {
      const r = await (await auth()).deleteAccount();
      setConfirmDelete(false);
      if (r.ok) announce('계정을 삭제했습니다. 서버에 저장된 기록과 패스키를 모두 지웠습니다.');
      else setError(r.error ?? '계정을 삭제하지 못했습니다.');
    });

  const status = !detail ? 'checking' : !server?.available ? 'no-server' : !server.db ? 'no-db' : !server.login ? 'no-login' : user ? 'signed-in' : 'signed-out';

  return (
    <section aria-labelledby="me-account" className="card" data-testid="account-panel" data-state={status}>
      <h2 id="me-account" className="font-semibold text-lg flex flex-wrap items-center gap-2">
        계정 <span className="demo-badge">{user ? '로그인됨 · 동기화' : '로컬 모드'}</span>
      </h2>

      {!user && notice && (
        <p className="notice mt-3 text-sm" data-testid="account-notice">
          {notice}
        </p>
      )}

      {!user && (
        <p className="mt-2 text-sm">
          로그인하지 않아도 모든 공개 문서를 읽고 검색할 수 있습니다. 아래 기록은 <strong>이 브라우저에만</strong> 저장됩니다.
        </p>
      )}

      {(status === 'checking' || status === 'no-server' || status === 'no-db' || status === 'no-login') && (
        <>
          <p className="mt-2 text-sm text-muted" data-testid="account-why">
            {status === 'checking' && '로그인과 기기 간 동기화는 서버 기능이 있는 배포에서만 쓸 수 있습니다. 확인 중…'}
            {status === 'no-server' && '이 배포에는 서버 기능이 없어(정적 사이트) 로그인과 기기 간 동기화를 쓸 수 없습니다. 기록은 서버로 전송되지 않습니다.'}
            {status === 'no-db' && '서버의 데이터베이스에 연결하지 못해 지금은 로그인할 수 없습니다. 기록은 이 브라우저에 그대로 저장됩니다.'}
            {status === 'no-login' && '이 주소에서는 로그인할 수 없습니다(사이트의 공식 주소가 아니거나 서버 설정이 끝나지 않음). 기록은 이 브라우저에 그대로 저장됩니다.'}
          </p>
          <button type="button" className="btn mt-3" disabled aria-describedby="login-why">
            로그인 (준비 중)
          </button>
          <p id="login-why" className="sr-only">
            이 배포에서는 로그인 기능을 쓸 수 없습니다.
          </p>
        </>
      )}

      {status === 'signed-out' && (
        <div className="mt-3 space-y-3">
          <p className="text-sm">
            패스키로 로그인하면 즐겨찾기·학습 기록·내 프롬프트가 계정에 저장되어 다른 기기에서도 이어집니다. 처음 로그인할 때 이 브라우저의 기록과
            합칩니다. 이메일·비밀번호는 받지 않습니다.
          </p>
          <button type="button" className="btn btn-primary" onClick={signIn} disabled={busy}>
            패스키로 로그인
          </button>
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              void signUp();
            }}
          >
            <label className="text-sm">
              <span className="block">처음이면: 표시 이름(다른 사람에게 보이지 않음, 40자까지)</span>
              <input
                className="field mt-1"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={40}
                autoComplete="nickname"
                required
                aria-describedby="passkey-name-help"
              />
              <span id="passkey-name-help" className="block text-xs text-muted mt-1" data-testid="passkey-name-help">
                패스키 목록(기기의 &lsquo;암호 키 선택&rsquo; 창)에 이 이름이 &lsquo;이름 (#계정 표시)&rsquo;로 보입니다. 기기나 용도를 넣어 구별하세요(예: 관리자-노트북).
              </span>
            </label>
            {siteKey && <div ref={botBox} data-testid="turnstile-box" />}
            <button type="submit" className="btn" disabled={busy || !name.trim() || (!!siteKey && !botToken)}>
              패스키로 가입
            </button>
          </form>
          {siteKey && botError && <p className="text-xs text-muted">봇 확인 상자를 불러오지 못해 지금은 가입할 수 없습니다. 로그인은 그대로 됩니다.</p>}
          <p className="text-xs text-muted">패스키를 잃으면 계정에 다시 들어갈 수 없습니다. 기기 두 대 이상에 패스키를 두거나, 가끔 계정 데이터를 내보내 두세요.</p>
        </div>
      )}

      {status === 'signed-in' && user && (
        <div className="mt-3 space-y-3">
          <p className="text-sm" data-testid="account-user">
            <strong>{user.displayName}</strong>(으)로 로그인했습니다{user.role === 'admin' ? ' (관리자)' : ''}. 즐겨찾기·학습 기록·내 프롬프트가 계정과 동기화됩니다.
          </p>
          <p className="text-xs text-muted" data-testid="account-passkey-name">
            이 계정의 패스키는 기기의 패스키 목록에 <strong className="text-fg">{passkeyName(user.displayName, user.id)}</strong>(으)로 보입니다. 이 형식 전에 만든 패스키는 지원하는 브라우저·패스키 저장소에서 로그인할 때 이름이 맞춰질 수 있습니다(Google 비밀번호 관리자·Windows Hello 등은 반영하지 않을 수 있음 — 그때는 기기의 패스키 설정에서 직접 지우세요). 같은 이름인데 계정 표시(#…)가 다른 패스키는 지운 계정이나 가입 도중 남은 것입니다.
          </p>
          <p className="text-xs text-muted">
            계정 저장 한도: 즐겨찾기 {LIMITS.favorites}개 · 학습 기록 {LIMITS.progress}단계 · 내 프롬프트 {LIMITS.prompts}개(하나 {LIMITS.promptText.toLocaleString('ko-KR')}자, 합계{' '}
            {LIMITS.promptTotal.toLocaleString('ko-KR')}자). 넘는 기록은 이 브라우저에만 저장됩니다.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className="btn" onClick={() => signOut()} disabled={busy} aria-describedby="logout-help">
              로그아웃
            </button>
            <button type="button" className="btn" onClick={() => signOut(true)} disabled={busy} aria-describedby="logout-help">
              모든 기기에서 로그아웃
            </button>
            <label className="text-sm flex items-center gap-1">
              <input type="checkbox" checked={wipeOnLogout} onChange={(e) => setWipeOnLogout(e.target.checked)} disabled={busy} />이 브라우저의 기록도 지우기(공용 PC)
            </label>
          </div>
          <p id="logout-help" className="text-xs text-muted">
            로그아웃해도 즐겨찾기·학습 기록·내 프롬프트는 이 브라우저에 남습니다(다시 로그인하면 계정과 합쳐짐). 공용 PC라면 &lsquo;이 브라우저의 기록도 지우기&rsquo;를
            체크한 뒤 로그아웃하세요.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className="btn" onClick={exportAccount} disabled={busy}>
              계정 데이터 내보내기
            </button>
            {!confirmDelete ? (
              <button type="button" className="btn btn-danger" onClick={() => setConfirmDelete(true)} disabled={busy}>
                계정 삭제…
              </button>
            ) : (
              <div role="group" aria-label="계정 삭제 확인" className="flex flex-wrap items-center gap-2">
                <span className="text-sm">서버의 계정·패스키·동기화 기록을 모두 지웁니다. 되돌릴 수 없습니다. 이 브라우저의 기록은 남습니다.</span>
                <button type="button" className="btn btn-danger" onClick={remove} disabled={busy}>
                  계정 영구 삭제
                </button>
                <button type="button" className="btn" onClick={() => setConfirmDelete(false)} disabled={busy}>
                  취소
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {(error || detail?.error) && (
        <div className="notice notice-warning mt-3 text-sm" role="alert" data-testid="account-error">
          <p>{error || detail?.error}</p>
          {user && detail?.error && (
            <button type="button" className="btn btn-sm mt-2" onClick={resync} disabled={busy}>
              다시 동기화
            </button>
          )}
        </div>
      )}
      {!storageOk && (
        <p className="notice notice-warning mt-3 text-sm" role="alert">
          이 브라우저에서는 저장소를 쓸 수 없습니다(사생활 보호 모드 등). 기록이 저장되지 않습니다.
        </p>
      )}
    </section>
  );
}
