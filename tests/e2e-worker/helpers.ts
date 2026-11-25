// Worker E2E 도우미: 가상 인증기를 단 '기기'(브라우저 컨텍스트), 세션 쿠키로 직접 부르는 API, 로컬 D1 SQL.
import { spawnSync } from 'node:child_process';
import { request as httpRequest } from 'node:http';
import { expect, request as pwRequest, type Browser, type BrowserContext, type CDPSession, type Page } from '@playwright/test';
import { E2E_WORKER } from '../../scripts/lib/e2e-worker.mjs';

export const BASE = `http://localhost:${E2E_WORKER.port}`;
/** 같은 서버를 사이트 주소가 아닌 호스트로 부를 때(버전 URL·다른 도메인 흉내) */
export const OTHER_HOST = `http://127.0.0.1:${E2E_WORKER.port}`;
/** 세션 쿠키 이름(__Host- 접두어: Secure·Path=/·Domain 없음만 허용, 검토 L-3) */
export const SESSION_COOKIE = '__Host-sid';

export interface Device {
  ctx: BrowserContext;
  page: Page;
  cdp: CDPSession;
  authenticatorId: string;
}

let ipSeq = 0;
/**
 * 기기마다 다른 클라이언트 IP(문서용 주소 198.51.100.0/24·203.0.113.0/24). 로컬 Miniflare는 요청에 CF-Connecting-IP가 없을 때만
 * 접속 IP로 채우므로 시험이 값을 정할 수 있다(운영에서는 Cloudflare가 붙인다). IP별 가입 상한(재확인 R-2) 시험용
 */
export const nextIp = () => {
  ipSeq += 1;
  return ipSeq <= 250 ? `198.51.100.${ipSeq}` : `203.0.113.${ipSeq - 250}`;
};

/** 패스키를 저장하는 가상 인증기(지문·PIN 확인 자동 통과)가 달린 새 브라우저. ip: 이 기기의 클라이언트 IP */
export async function newDevice(browser: Browser, ip: string = nextIp()): Promise<Device> {
  const ctx = await browser.newContext({ baseURL: BASE, locale: 'ko-KR', acceptDownloads: true, extraHTTPHeaders: { 'cf-connecting-ip': ip } });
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
  const c = (await ctx.cookies(BASE)).find((x) => x.name === SESSION_COOKIE);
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
    const h: Record<string, string> = { origin: BASE, 'content-type': 'application/json', ...(token ? { cookie: `${SESSION_COOKIE}=${token}` } : {}), ...headers };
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

/** 표별 행 수(쓰기가 생겼는지 비교용) */
export function tableCounts(): Record<string, number> {
  const tables = ['users', 'credentials', 'sessions', 'used_challenges', 'audit_log', 'usage_daily', 'app_config', 'favorites', 'progress', 'prompts'];
  const row = d1<Record<string, number>>(`SELECT ${tables.map((t) => `(SELECT COUNT(*) FROM ${t}) AS ${t}`).join(', ')}`)[0];
  return row;
}

/** 오늘(UTC) 사용량 값 */
export function usageNow(kind: string): number {
  const day = new Date().toISOString().slice(0, 10);
  return d1<{ n: number }>(`SELECT n FROM usage_daily WHERE day = ${q(day)} AND kind = ${q(kind)}`)[0]?.n ?? 0;
}

/** 오늘(UTC) 사용량 행을 정한 값으로(상한 시험용). n = null이면 지움 */
export function setUsage(kind: 'signup' | 'data_writes' | 'auth_writes', n: number | null): void {
  const day = new Date().toISOString().slice(0, 10);
  d1(
    n === null
      ? `DELETE FROM usage_daily WHERE day = ${q(day)} AND kind = ${q(kind)}`
      : `INSERT INTO usage_daily (day, kind, n) VALUES (${q(day)}, ${q(kind)}, ${n}) ON CONFLICT(day, kind) DO UPDATE SET n = ${n}`,
  );
}

/** 정기 정리(Cron) 실행 — wrangler dev --test-scheduled (wrangler 4의 경로는 /cdn-cgi/handler/scheduled) */
export async function runScheduled(): Promise<number> {
  const r = await fetch(`http://127.0.0.1:${E2E_WORKER.port}/cdn-cgi/handler/scheduled?cron=${encodeURIComponent('17 18 * * *')}`);
  return r.status;
}

/**
 * 본문을 보내는 도중에 서버가 먼저 거절해도 그 응답을 읽는 원시 POST(본문 상한 시험용).
 * 서버는 상한을 넘으면 다 받기 전에 413을 보내고 연결을 끊는다 — 일반 클라이언트는 이때 '연결 끊김' 오류만 보여 준다.
 */
export function rawPost(path: string, headers: Record<string, string>, chunks: Buffer[], method = 'POST'): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    let answered = false;
    const req = httpRequest(
      { host: '127.0.0.1', port: E2E_WORKER.port, path, method, headers: { host: `localhost:${E2E_WORKER.port}`, origin: BASE, 'content-type': 'application/json', ...headers } },
      (res) => {
        answered = true;
        let body = '';
        res.setEncoding('utf8');
        res.on('data', (d) => (body += d));
        res.on('end', () => {
          resolve({ status: res.statusCode ?? 0, body });
          req.destroy();
        });
      },
    );
    req.on('error', (e) => {
      if (!answered) reject(e);
    });
    // 끝을 알리지 않고(end 없이) 조각만 보낸다 → 서버가 상한에서 멈추지 않으면 응답이 오지 않아 시험이 시간 초과로 실패
    for (const c of chunks) req.write(c);
  });
}

/** 페이지 안에서 브라우저 WebAuthn API로 직접 가입(시험 5·남용 시험용). 상태 코드와 응답 */
export async function registerInPage(page: Page, displayName: string, extra: Record<string, unknown> = {}): Promise<{ status: number; body: Record<string, unknown> }> {
  return page.evaluate(
    async ([name, more]) => {
      const post = (p: string, body: unknown) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const o = await post('/api/auth/register/options', { displayName: name, ...more });
      if (o.status !== 200) return { status: o.status, body: await o.json() };
      const PKC = PublicKeyCredential as unknown as { parseCreationOptionsFromJSON(o: unknown): PublicKeyCredentialCreationOptions };
      const cred = (await navigator.credentials.create({ publicKey: PKC.parseCreationOptionsFromJSON(await o.json()) })) as PublicKeyCredential & { toJSON(): Record<string, unknown> };
      const v = await post('/api/auth/register/verify', { ...cred.toJSON(), ...more });
      return { status: v.status, body: await v.json() };
    },
    [displayName, extra] as const,
  );
}
