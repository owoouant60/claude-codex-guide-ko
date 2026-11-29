// 구별되는 패스키 이름과 남은 패스키 정리 신호(WebAuthn Signal API, 2026-11-29 사용자 요청).
// 가상 인증기(Chromium)로 실제 가입·로그인·계정 삭제를 하고, 브라우저의 Signal API 호출을 기록한다:
//  - 지원: 시험 스크립트가 PublicKeyCredential.signal*를 기록 함수로 바꿔 끼움(무엇을 언제 넘기는지 확인)
//  - 미지원: 세 함수를 없앤 상태에서도 흐름이 그대로 동작(조용히 넘어감)
import { expect, test, type Page } from '@playwright/test';
import { api, d1, newDevice, panel, q, sid, signInUi, signUpUi } from './helpers';

type Call = [string, Record<string, unknown>];
const handle = (userId: string) => Buffer.from(userId, 'utf8').toString('base64url');

/** 페이지마다(이동해도) Signal API를 기록 함수로(supported) 또는 없는 것으로(!supported) 바꾼다 */
async function stubSignals(page: Page, supported: boolean) {
  await page.addInitScript((on: boolean) => {
    const calls: [string, unknown][] = [];
    (window as unknown as { __signals: unknown }).__signals = calls;
    for (const n of ['signalUnknownCredential', 'signalAllAcceptedCredentials', 'signalCurrentUserDetails'])
      Object.defineProperty(PublicKeyCredential, n, {
        configurable: true,
        writable: true,
        value: on
          ? async (o: unknown) => {
              calls.push([n, o]);
            }
          : undefined,
      });
  }, supported);
}
const signals = (page: Page) => page.evaluate(() => (window as unknown as { __signals: [string, Record<string, unknown>][] }).__signals) as Promise<Call[]>;

test('구별되는 이름으로 가입되고, 로그인·삭제·지운 계정 로그인 때 알맞은 신호를 보낸다', async ({ browser }) => {
  const d = await newDevice(browser);
  await stubSignals(d.page, true);
  const optsP = d.page.waitForResponse((r) => r.url().endsWith('/api/auth/register/options'));
  await d.page.goto('/me/');
  await expect(d.page.getByTestId('passkey-name-help')).toContainText('기기나 용도를 넣어 구별하세요(예: 관리자-노트북)');
  await signUpUi(d.page, '관리자-노트북');
  const opts = (await (await optsP).json()) as { user: { id: string; name: string; displayName: string } };
  const token = await sid(d.ctx);
  const userId = (await api<{ user: { id: string } }>(token, 'GET', '/api/me')).body.user.id;
  const label = `관리자-노트북 (#${userId.slice(0, 4)})`;
  expect(opts.user).toEqual({ id: handle(userId), name: label, displayName: label });
  await expect(d.page.getByTestId('account-passkey-name')).toContainText(label);
  expect(await signals(d.page)).toEqual([]); // 가입 성공에는 신호 없음
  const credId = d1<{ id: string }>(`SELECT id FROM credentials WHERE user_id = ${q(userId)}`)[0].id;

  // 로그인 성공 → 본인 계정의 패스키 목록·이름(예전 이름의 패스키도 맞춰지게)
  await d.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await expect(panel(d.page)).toHaveAttribute('data-state', 'signed-out');
  await signInUi(d.page);
  expect(await signals(d.page)).toEqual([
    ['signalAllAcceptedCredentials', { rpId: 'localhost', userId: handle(userId), allAcceptedCredentialIds: [credId] }],
    ['signalCurrentUserDetails', { rpId: 'localhost', userId: handle(userId), name: label, displayName: label }],
  ]);

  // 계정 삭제 → 그 계정이 받아들이는 패스키 0개
  await d.page.getByRole('button', { name: '계정 삭제…' }).click();
  await d.page.getByRole('button', { name: '계정 영구 삭제' }).click();
  await expect(panel(d.page)).toHaveAttribute('data-state', 'signed-out');
  expect((await signals(d.page)).at(-1)).toEqual(['signalAllAcceptedCredentials', { rpId: 'localhost', userId: handle(userId), allAcceptedCredentialIds: [] }]);

  // 지운 계정의 패스키로 로그인 → 서버가 '등록되지 않음' → 그 패스키 정리 신호(다른 계정 정보 없음 — 이 기기가 쓴 ID만)
  await d.page.getByRole('button', { name: '패스키로 로그인' }).click();
  await expect(d.page.getByTestId('account-error')).toContainText('등록된 패스키가 아닙니다');
  expect((await signals(d.page)).at(-1)).toEqual(['signalUnknownCredential', { rpId: 'localhost', credentialId: credId }]);
  await d.ctx.close();
});

test('가입 확인이 거절되면 방금 만든 패스키 정리 신호 — 연결 끊김·이미 처리됨은 보내지 않음', async ({ browser }) => {
  const d = await newDevice(browser);
  await stubSignals(d.page, true);
  await d.page.goto('/me/');
  const tryVerify = async (reply: 'reject' | 'used' | 'abort') => {
    let sentId = '';
    await d.page.route('**/api/auth/register/verify', async (route) => {
      sentId = (route.request().postDataJSON() as { id: string }).id;
      if (reply === 'abort') return route.abort('internetdisconnected');
      return route.fulfill({ status: 400, contentType: 'application/json', body: JSON.stringify({ error: reply === 'reject' ? 'verify-failed' : 'challenge-used' }) });
    });
    const before = (await signals(d.page)).length;
    await d.page.getByLabel(/표시 이름/).fill(`실패 ${reply}`);
    await d.page.getByRole('button', { name: '패스키로 가입' }).click();
    await expect(d.page.getByTestId('account-error')).toBeVisible();
    await d.page.unroute('**/api/auth/register/verify');
    return { sentId, added: (await signals(d.page)).slice(before) };
  };
  const rejected = await tryVerify('reject');
  expect(rejected.added).toEqual([['signalUnknownCredential', { rpId: 'localhost', credentialId: rejected.sentId }]]);
  expect((await tryVerify('used')).added).toEqual([]); // 이미 처리됨 — 서버에 저장됐을 수 있음
  expect((await tryVerify('abort')).added).toEqual([]); // 응답 없음 — 저장됐을 수 있음
  await expect(panel(d.page)).toHaveAttribute('data-state', 'signed-out');
  await d.ctx.close();
});

test('Signal API가 없는 브라우저에서도 가입·로그인·삭제가 그대로 되고 오류가 없다', async ({ browser }) => {
  const d = await newDevice(browser);
  await stubSignals(d.page, false);
  const errors: string[] = [];
  d.page.on('pageerror', (e) => errors.push(e.message));
  await signUpUi(d.page, '미지원 브라우저');
  await d.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await expect(panel(d.page)).toHaveAttribute('data-state', 'signed-out');
  await signInUi(d.page);
  await d.page.getByRole('button', { name: '계정 삭제…' }).click();
  await d.page.getByRole('button', { name: '계정 영구 삭제' }).click();
  await expect(panel(d.page)).toHaveAttribute('data-state', 'signed-out');
  await d.page.getByRole('button', { name: '패스키로 로그인' }).click();
  await expect(d.page.getByTestId('account-error')).toContainText('등록된 패스키가 아닙니다');
  expect(await signals(d.page)).toEqual([]);
  expect(errors).toEqual([]);
  await d.ctx.close();
});
