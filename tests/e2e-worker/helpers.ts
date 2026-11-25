// Worker E2E 도우미: 가상 인증기를 단 '기기'(브라우저 컨텍스트), 세션 쿠키로 직접 부르는 API, 로컬 D1 SQL.
import { spawnSync } from 'node:child_process';
import { expect, request as pwRequest, type Browser, type BrowserContext, type CDPSession, type Page } from '@playwright/test';
import { E2E_WORKER } from '../../scripts/lib/e2e-worker.mjs';

export const BASE = `http://localhost:${E2E_WORKER.port}`;

export interface Device {
  ctx: BrowserContext;
  page: Page;
  cdp: CDPSession;
  authenticatorId: string;
}

/** 패스키를 저장하는 가상 인증기(지문·PIN 확인 자동 통과)가 달린 새 브라우저 */
export async function newDevice(browser: Browser): Promise<Device> {
  const ctx = await browser.newContext({ baseURL: BASE, locale: 'ko-KR', acceptDownloads: true });
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('WebAuthn.enable');
  const { authenticatorId } = await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: { protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true },
  });
  return { ctx, page, cdp, authenticatorId };
}

/** 같은 사람이 다른 기기에 패스키를 옮겨 둔 상황(패스키 동기화)을 흉내 낸다 */
export async function copyPasskeys(from: Device, to: Device): Promise<void> {
  const { credentials } = await from.cdp.send('WebAuthn.getCredentials', { authenticatorId: from.authenticatorId });
  expect(credentials.length).toBeGreaterThan(0);
  for (const credential of credentials) await to.cdp.send('WebAuthn.addCredential', { authenticatorId: to.authenticatorId, credential });
}

export const panel = (page: Page) => page.getByTestId('account-panel');

export async function signUpUi(page: Page, name: string): Promise<void> {
  await page.goto('/me/');
  await expect(panel(page)).toHaveAttribute('data-state', 'signed-out');
  await page.getByLabel(/표시 이름/).fill(name);
  await page.getByRole('button', { name: '패스키로 가입' }).click();
  await expect(panel(page)).toHaveAttribute('data-state', 'signed-in');
  await expect(page.getByTestId('account-user')).toContainText(name);
}

export async function signInUi(page: Page): Promise<void> {
  await page.goto('/me/');
  await expect(panel(page)).toHaveAttribute('data-state', 'signed-out');
  await page.getByRole('button', { name: '패스키로 로그인' }).click();
  await expect(panel(page)).toHaveAttribute('data-state', 'signed-in');
}

export async function sid(ctx: BrowserContext): Promise<string> {
  const c = (await ctx.cookies(BASE)).find((x) => x.name === 'sid');
  expect(c, '세션 쿠키').toBeTruthy();
  expect(c!.httpOnly && c!.secure && c!.sameSite === 'Lax', 'HttpOnly·Secure·SameSite=Lax').toBe(true);
  return c!.value;
}

export interface ApiResult<T = Record<string, unknown>> {
  status: number;
  body: T;
}

/**
 * 브라우저 밖에서 API를 직접 부른다(공격자가 요청을 마음대로 만드는 경우). 쿠키 저장소 없이 매번 새로 만든다.
 * 기본은 같은 출처 + JSON. headers로 덮어쓸 수 있다.
 */
export async function api<T = Record<string, unknown>>(token: string | null, method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<ApiResult<T>> {
  const rc = await pwRequest.newContext({ baseURL: BASE });
  try {
    const h: Record<string, string> = { origin: BASE, 'content-type': 'application/json', ...(token ? { cookie: `sid=${token}` } : {}), ...headers };
    for (const k of Object.keys(h)) if (h[k] === '') delete h[k];
    const r = await rc.fetch(path, { method, headers: h, data: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body), failOnStatusCode: false });
    const text = await r.text();
    let parsed: unknown = null;
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = text;
    }
    return { status: r.status(), body: parsed as T };
  } finally {
    await rc.dispose();
  }
}

/** 로컬 D1에 SQL 실행(관리자 지정·세션 만료 등 '운영자만 할 수 있는 일'). 결과 행을 돌려준다 */
export function d1<T = Record<string, unknown>>(sql: string): T[] {
  const r = spawnSync(process.execPath, E2E_WORKER.wranglerArgs('d1', 'execute', 'DB', '--local', '--json', '--command', sql), {
    env: { ...process.env, WRANGLER_SEND_METRICS: 'false' },
    encoding: 'utf8',
  });
  if (r.status !== 0) throw new Error(`wrangler d1 execute 실패: ${r.stderr || r.stdout}`);
  const out = JSON.parse(r.stdout.slice(r.stdout.indexOf('['))) as { results: T[] }[];
  return out.flatMap((x) => x.results);
}

export const q = (s: string) => `'${s.replace(/'/g, "''")}'`;
