// 동기화 빈틈(2026-11-26 실기기 첫 시도 '즐겨찾기가 막힘' — 그동안 서버에 PUT /api/sync/favorites 0건) 재현과 고정.
// 이 브라우저에서 바꾼 기록이 서버로 가지 못한 채 다음 페이지가 'unchanged'로 끝나면, 이 기기에서는 보이고 다른 기기에는 없는 조용한 불일치가 된다.
import { expect, test, type Page, type Request } from '@playwright/test';
import { api, newDevice, sid, signUpUi } from './helpers';

type Sync = { favorites: string[] };
const fav = (page: Page) => page.getByRole('button', { name: /즐겨찾기/ });
const serverFavs = async (token: string) => (await api<Sync>(token, 'GET', '/api/sync')).body.favorites.sort();
const localFavs = async (page: Page) => ((await page.evaluate(() => JSON.parse(localStorage.getItem('cxg:favorites') ?? '[]'))) as string[]).sort();
const isSync = (r: Request) => new URL(r.url()).pathname.startsWith('/api/sync');

/** 즐겨찾기 PUT을 한 번 '연결 끊김'으로 실패시키며 누른다(이 브라우저에만 저장된 변경을 만든다) */
async function clickOffline(page: Page, pressed: 'true' | 'false') {
  let puts = 0;
  const putFav = (u: URL) => u.pathname === '/api/sync/favorites'; // unroute는 같은 함수 참조로만 지워진다
  await page.route(putFav, (r) => {
    puts += 1;
    return r.abort('internetdisconnected');
  });
  await fav(page).click();
  await expect(fav(page)).toHaveAttribute('aria-pressed', pressed);
  await expect.poll(() => puts).toBe(1);
  await page.unroute(putFav);
}

test('(a) 가입 전에 열어 둔 다른 탭에서 누른 즐겨찾기도 서버로 간다(다시 불러오지 않아도)', async ({ browser }) => {
  const d = await newDevice(browser);
  const guideTab = await d.ctx.newPage();
  await guideTab.goto('/guides/test-csv/');
  await expect(fav(guideTab)).toBeEnabled();
  await signUpUi(d.page, '다른 탭 가입'); // 가상 인증기는 첫 탭에 달려 있다
  const token = await sid(d.ctx);
  await fav(guideTab).click();
  await expect(fav(guideTab)).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(() => serverFavs(token)).toEqual(['DA-001']);
  await d.ctx.close();
});

test('(b) 보내지 못한 변경은 다음 페이지에서 보낸다 — 서버 판이 그대로(unchanged)여도, 지운 것도', async ({ browser }) => {
  const d = await newDevice(browser);
  await signUpUi(d.page, '연결 끊김');
  const token = await sid(d.ctx);
  await d.page.goto('/guides/test-csv/');
  await expect(fav(d.page)).toBeEnabled();
  await clickOffline(d.page, 'true');
  expect(await serverFavs(token)).toEqual([]);
  await d.page.goto('/guides/test-git/');
  await expect.poll(() => serverFavs(token)).toEqual(['DA-001']);

  // 지운 것도 같은 방식(합집합이 아니라 이 브라우저 기록대로) — 서버 판이 그대로이므로
  await d.page.goto('/guides/test-csv/');
  await expect(fav(d.page)).toHaveAttribute('aria-pressed', 'true');
  await clickOffline(d.page, 'false');
  await d.page.goto('/guides/test-git/');
  await expect.poll(() => serverFavs(token)).toEqual([]);

  // 보낼 것이 없는 페이지 열기는 지금처럼 확인 한 번(unchanged)뿐 — 쓰기 요청 없음
  const seen: string[] = [];
  d.page.on('request', (r) => {
    if (isSync(r)) seen.push(`${r.method()} ${new URL(r.url()).pathname}`);
  });
  await d.page.goto('/guides/test-csv/');
  await expect(fav(d.page)).toHaveAttribute('aria-pressed', 'false');
  await expect.poll(() => seen).toEqual(['GET /api/sync']);
  await d.page.waitForTimeout(800); // 늦게 오는 PUT이 없는지
  expect(seen).toEqual(['GET /api/sync']);
  await d.ctx.close();
});

test('(c) 페이지를 연 직후, 동기화 확인이 끝나기 전에 누른 즐겨찾기도 보낸다', async ({ browser }) => {
  const d = await newDevice(browser);
  await signUpUi(d.page, '빠른 클릭');
  const token = await sid(d.ctx);
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  await d.page.route(
    (u) => u.pathname === '/api/sync',
    async (r) => {
      await gate;
      await r.continue();
    },
  );
  await d.page.goto('/guides/test-csv/');
  await expect(fav(d.page)).toBeEnabled();
  await fav(d.page).click();
  await expect(fav(d.page)).toHaveAttribute('aria-pressed', 'true');
  release();
  await expect.poll(() => serverFavs(token)).toEqual(['DA-001']);
  expect(await localFavs(d.page)).toEqual(['DA-001']);
  await d.ctx.close();
});

test('(d) 보내지 못한 변경이 있는데 다른 기기도 바꿨으면 합친다(어느 쪽도 잃지 않음)', async ({ browser }) => {
  const d = await newDevice(browser);
  await signUpUi(d.page, '양쪽 변경');
  const token = await sid(d.ctx);
  await d.page.goto('/guides/test-csv/');
  await expect(fav(d.page)).toBeEnabled();
  await clickOffline(d.page, 'true'); // 이 기기: DA-001(아직 서버에 없음)
  expect((await api(token, 'PUT', '/api/sync/favorites', { items: ['IN-002'] })).status).toBe(200); // 다른 기기: IN-002
  await d.page.goto('/guides/test-git/');
  await expect.poll(() => serverFavs(token)).toEqual(['DA-001', 'IN-002']);
  await expect.poll(() => localFavs(d.page)).toEqual(['DA-001', 'IN-002']);
  await d.ctx.close();
});

test('(e) 이전 판의 계정 힌트(지문 없음)는 한 번 다시 합친다', async ({ browser }) => {
  const d = await newDevice(browser);
  await signUpUi(d.page, '이전 힌트');
  const token = await sid(d.ctx);
  // 이전 판 클라이언트가 남긴 상태: 힌트에 지문이 없고, 이 브라우저에만 있는 즐겨찾기
  await d.page.evaluate(() => {
    const h = JSON.parse(localStorage.getItem('cxg:account') ?? '{}');
    localStorage.setItem('cxg:account', JSON.stringify({ userId: h.userId, rev: h.rev }));
    localStorage.setItem('cxg:favorites', JSON.stringify(['SW-001']));
  });
  await d.page.goto('/guides/test-csv/');
  await expect.poll(() => serverFavs(token)).toEqual(['SW-001']);
  await expect.poll(() => d.page.evaluate(() => typeof JSON.parse(localStorage.getItem('cxg:account') ?? '{}').sig)).toBe('object');
  await d.ctx.close();
});
