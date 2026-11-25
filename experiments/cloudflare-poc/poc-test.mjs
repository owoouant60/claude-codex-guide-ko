// ADR-003 로컬 POC 시험: 계정·네트워크 없이 wrangler dev(로컬 workerd + D1 miniflare)로 핵심 위험을 확인한다.
//  ① Astro(Cloudflare 어댑터): 정적 페이지는 사전 렌더, /api/*만 Worker  ② D1 쓰기·읽기
//  ③ 패스키 로그인(가상 인증기) 가입·로그아웃·재로그인  ④ 일반 사용자의 관리자 API 거부, DB 역할로만 관리자 허용, 감사 로그
//  ⑤ 다른 출처의 상태 변경 요청 거부  ⑥ 내보내기·계정 삭제
// 사용: npm run build && node poc-test.mjs   (결과: poc-result.json)
import { spawn, spawnSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';
import { chromium } from '@playwright/test';

const PORT = 8799;
const BASE = `http://localhost:${PORT}`;
const WRANGLER = ['node_modules/wrangler/bin/wrangler.js'];
const env = { ...process.env, WRANGLER_SEND_METRICS: 'false', CI: '1' };
const results = [];
const check = (name, ok, detail = '') => {
  results.push({ name, ok: !!ok, detail });
  console.log(`${ok ? 'O' : 'X'} ${name}${detail ? ` — ${detail}` : ''}`);
};
const wrangler = (...args) => spawnSync(process.execPath, [...WRANGLER, ...args], { env, encoding: 'utf8' });
const sql = (q) => wrangler('d1', 'execute', 'DB', '--local', '--json', '--command', q);

rmSync('.wrangler/state', { recursive: true, force: true });
let t = Date.now();
const mig = wrangler('d1', 'migrations', 'apply', 'DB', '--local');
check('D1 마이그레이션 적용(로컬)', mig.status === 0, `${Date.now() - t}ms`);
if (mig.status !== 0) console.error(mig.stdout, mig.stderr);

t = Date.now();
const dev = spawn(process.execPath, [...WRANGLER, 'dev', '--port', String(PORT), '--ip', '127.0.0.1'], { env, stdio: ['ignore', 'pipe', 'pipe'] });
let devLog = '';
dev.stdout.on('data', (d) => (devLog += d));
dev.stderr.on('data', (d) => (devLog += d));
let ready = false;
for (let i = 0; i < 120 && !ready; i++) {
  await new Promise((r) => setTimeout(r, 500));
  ready = await fetch(`http://127.0.0.1:${PORT}/`).then((r) => r.ok, () => false);
}
const readyMs = Date.now() - t;
check('wrangler dev(로컬) 기동', ready, `${readyMs}ms`);

const browser = await chromium.launch();
try {
  // 정적 페이지와 정적 자산 헤더
  const home = await fetch(`${BASE}/`);
  check('정적 페이지 200(사전 렌더)', home.ok && (await home.text()).includes('static-marker'));
  // 다른 출처의 상태 변경 요청(CSRF) 거부
  const evil = await fetch(`${BASE}/api/favorites`, { method: 'POST', headers: { origin: 'http://evil.test', 'content-type': 'application/json' }, body: '{"guideId":"AU-001"}' });
  check('다른 출처 POST 거부', evil.status === 403, `status ${evil.status}`);

  async function userPage() {
    const ctx = await browser.newContext();
    const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page);
    await cdp.send('WebAuthn.enable');
    await cdp.send('WebAuthn.addVirtualAuthenticator', {
      options: { protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true, isUserVerified: true },
    });
    await page.goto(`${BASE}/`);
    await page.waitForFunction(() => 'poc' in window);
    const call = async (fn, ...a) => {
      const s = Date.now();
      const r = await page.evaluate(([f, args]) => window.poc[f](...args), [fn, a]);
      return { ...r, ms: Date.now() - s };
    };
    return { ctx, page, call };
  }

  const m = await userPage();
  let r = await m.call('me');
  check('로그인 전 /api/me 401', r.status === 401);
  r = await m.call('register', 'member');
  check('패스키 가입(가상 인증기) → 세션', r.status === 200 && r.body?.ok, `${r.ms}ms (옵션+검증 왕복)`);
  r = await m.call('me');
  check('가입 후 /api/me = 일반 사용자', r.status === 200 && r.body.user.role === 'user', `${r.ms}ms`);
  r = await m.call('addFav', 'AU-001');
  const r2 = await m.call('favs');
  check('D1 쓰기·읽기(즐겨찾기)', r.status === 200 && r2.body?.favorites?.includes('AU-001'), `쓰기 ${r.ms}ms, 읽기 ${r2.ms}ms`);
  r = await m.call('approve', 'AU-001');
  check('일반 사용자 → 관리자 API 거부', r.status === 403, `status ${r.status}`);
  // 브라우저에서 역할을 꾸며도 서버는 DB 역할만 본다
  await m.page.evaluate(() => {
    document.cookie = 'role=admin; path=/';
    localStorage.setItem('role', 'admin');
  });
  r = await m.call('audit');
  check('브라우저 역할 조작 후에도 거부', r.status === 403);
  r = await m.call('logout');
  const out = await m.call('me');
  check('로그아웃 → 401', r.status === 200 && out.status === 401);
  r = await m.call('login');
  const back = await m.call('me');
  check('패스키 재로그인(이름 입력 없이)', r.status === 200 && back.status === 200 && back.body.user.name === 'member', `${r.ms}ms`);
  r = await m.call('exportMe');
  check('내 데이터 내보내기', r.status === 200 && r.body.favorites?.[0]?.guide_id === 'AU-001');

  // 관리자: 별도 사용자로 가입 → 서버 측 DB에서만 역할 부여(브라우저로는 불가)
  const a = await userPage();
  await a.call('register', 'admin-user');
  const promote = sql("UPDATE users SET role = 'admin' WHERE name = 'admin-user'");
  check('관리자 역할은 DB에서만 부여(wrangler d1 execute)', promote.status === 0);
  r = await a.call('approve', 'AU-001');
  const au = await a.call('audit');
  check('관리자 승인 허용 + 감사 로그 기록', r.status === 200 && au.body?.audit?.[0]?.action === 'approve', `승인 ${r.ms}ms`);

  // 계정 삭제
  r = await m.call('deleteMe');
  const gone = await m.call('me');
  const left = JSON.parse(sql("SELECT COUNT(*) AS n FROM favorites WHERE guide_id = 'AU-001'").stdout || '[]');
  check('계정 삭제 → 401, 즐겨찾기 삭제', r.status === 200 && gone.status === 401 && left?.[0]?.results?.[0]?.n === 0);

  // 지연(로컬, 참고용): /api/me 20회
  const lat = [];
  for (let i = 0; i < 20; i++) lat.push((await a.call('me')).ms);
  lat.sort((x, y) => x - y);
  check('로컬 지연 측정(/api/me 20회)', true, `중앙값 ${lat[10]}ms, 최대 ${lat[19]}ms`);
  await m.ctx.close();
  await a.ctx.close();
} finally {
  await browser.close();
  dev.kill();
}

const failed = results.filter((x) => !x.ok).length;
writeFileSync('poc-result.json', JSON.stringify({ at: new Date().toISOString(), readyMs, results }, null, 2) + '\n');
if (failed) console.error(`\n실패 ${failed}건. wrangler dev 로그 끝부분:\n${devLog.slice(-3000)}`);
console.log(`\nPOC: ${results.length - failed}/${results.length} 통과`);
process.exit(failed ? 1 : 0);
