// 새 격리의 첫 API 요청 CPU 측정(로컬 전용, 2026-11-26 첫 서버 배포 CPU 초과 조사).
// 빌드된 Worker를 wrangler dev(로컬 workerd + 빈 로컬 D1)로 경로마다 새로 띄우고, DevTools 프로파일러(CDP)로 요청 중 CPU 표본을 모은다.
// workerd는 처리기 밖 최상위 코드(시작)를 요청 전에 이미 실행하므로, 측정값은 "시작 뒤 첫 요청" — 운영의 첫 요청 CPU와 같은 구간.
// Cloudflare 계정·원격 자원을 쓰지 않는다(--local, --remote 금지는 e2e-worker.mjs와 같은 규칙).
// 사용: node scripts/profile-api-cpu.mjs [--out dist-worker] [--runs 3]   (먼저 node scripts/build-worker.mjs --out <out>)
// 결과는 로컬 PC 기준 — 운영 서버의 절대값과 다르다. 바꾸기 전후 비교와 무엇에 쓰이는지 보는 용도.
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { parseArgs } from "../src/lib/pipeline/load.ts";

const WS = createRequire(resolve("node_modules", "wrangler", "package.json"))(
  "ws",
);

const args = parseArgs(process.argv.slice(2));
const out = typeof args.out === "string" ? args.out : "dist-worker";
const runs = Number(args.runs ?? 3);
const WRANGLER = resolve("node_modules", "wrangler", "bin", "wrangler.js");
const PORT = 4411;
const INSPECTOR = 9339;
const origin = `http://localhost:${PORT}`;
const json = (body) => ({
  method: "POST",
  headers: { origin, "content-type": "application/json" },
  body: JSON.stringify(body),
});

/** 측정할 요청: 이름, 경로, fetch 옵션 */
const CASES = [
  ["GET /api/health", "/api/health", {}],
  ["GET /api/me (비로그인 401)", "/api/me", {}],
  ["POST /api/auth/login/options", "/api/auth/login/options", json({})],
  [
    "POST /api/auth/register/options",
    "/api/auth/register/options",
    json({ displayName: "측정" }),
  ],
];

const wrangler = (...a) => {
  if (a.some((x) => /^--(remote|experimental-remote)(=|$)/.test(x)))
    throw new Error("로컬 전용");
  return [WRANGLER, ...a, "--config", join(out, "server", "wrangler.json")];
};
const env = { ...process.env, WRANGLER_SEND_METRICS: "false" };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitFor(url, ms = 60_000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      const r = await fetch(url);
      if (r.ok) return r;
    } catch {
      /* 아직 안 뜸 */
    }
    await sleep(200);
  }
  throw new Error(`시간 초과: ${url}`);
}

/**
 * CDP 연결. wrangler의 디버거 중계는 Node 내장 WebSocket의 연결(Origin 헤더)을 거절하므로 wrangler·miniflare가 쓰는 ws 패키지를 쓴다
 * (이미 설치된 하위 의존성 — 새 의존성 아님)
 */
async function inspector() {
  const list = await (
    await waitFor(`http://127.0.0.1:${INSPECTOR}/json`)
  ).json();
  const ws = new WS(list[0].webSocketDebuggerUrl);
  await new Promise((r, j) => (ws.once("open", r), ws.once("error", j)));
  let id = 0;
  const pending = new Map();
  ws.on("message", (data) => {
    const m = JSON.parse(String(data));
    if (m.id && pending.has(m.id)) {
      pending.get(m.id)(m);
      pending.delete(m.id);
    }
  });
  const send = (method, params = {}) =>
    new Promise((r) => {
      pending.set(++id, r);
      ws.send(JSON.stringify({ id, method, params }));
    });
  return { send, close: () => ws.close() };
}

/** 프로파일 → CPU ms(유휴 제외)와 자기 시간 상위 출처 */
function summarize(profile) {
  const byId = new Map(profile.nodes.map((n) => [n.id, n]));
  let busy = 0;
  const byUrl = new Map();
  profile.samples.forEach((sid, i) => {
    const node = byId.get(sid);
    const dt = (profile.timeDeltas[i] ?? 0) / 1000;
    const fn = node.callFrame.functionName;
    if (fn === "(idle)") return;
    busy += dt;
    const url = node.callFrame.url || fn || "(native)";
    const key = url
      .replace(/^.*\/(server|chunks)\//, "$1/")
      .replace(/_[A-Za-z0-9-]{8}\.mjs/, ".mjs");
    byUrl.set(key, (byUrl.get(key) ?? 0) + dt);
  });
  const top = [...byUrl]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([k, v]) => `${k} ${v.toFixed(1)}`);
  // --detail: 함수별 총 시간(자기 + 하위). 첫 요청에서 무엇이 시간을 쓰는지 보는 용도
  if (args.detail) {
    const parent = new Map();
    for (const n of profile.nodes)
      for (const c of n.children ?? []) parent.set(c, n.id);
    const total = new Map();
    profile.samples.forEach((sid, i) => {
      const dt = (profile.timeDeltas[i] ?? 0) / 1000;
      if (byId.get(sid).callFrame.functionName === "(idle)") return;
      const seen = new Set();
      for (let id = sid; id !== undefined; id = parent.get(id)) {
        const f = byId.get(id).callFrame;
        const k = `${f.functionName || "(anon)"} ${f.url.replace(/^.*\/(server|chunks)\//, "$1/")}:${f.lineNumber + 1}`;
        if (seen.has(k)) continue;
        seen.add(k);
        total.set(k, (total.get(k) ?? 0) + dt);
      }
    });
    console.log(
      [...total]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 40)
        .map(([k, v]) => `    ${v.toFixed(1).padStart(6)}  ${k}`)
        .join("\n"),
    );
  }
  return { busy, top };
}

async function measure(cdp, path, init) {
  await cdp.send("Profiler.enable");
  await cdp.send("Profiler.setSamplingInterval", { interval: 50 });
  await cdp.send("Profiler.start");
  const t = performance.now();
  const r = await fetch(origin + path, init);
  await r.arrayBuffer();
  const wall = performance.now() - t;
  const { result } = await cdp.send("Profiler.stop");
  return { status: r.status, wall, ...summarize(result.profile) };
}

async function fresh(fn) {
  const state = mkdtempSync(join(tmpdir(), "api-cpu-"));
  const r = spawnSync(
    process.execPath,
    [
      ...wrangler("d1", "migrations", "apply", "DB", "--local"),
      "--persist-to",
      state,
    ],
    { env, encoding: "utf8" },
  );
  if (r.status !== 0)
    throw new Error(`마이그레이션 실패: ${r.stderr || r.stdout}`);
  const vars = {
    SITE_ORIGIN: origin,
    CHALLENGE_KEY: "profile-only-challenge-key-not-a-secret-0123",
  };
  const dev = spawn(
    process.execPath,
    [
      ...wrangler(
        "dev",
        "--port",
        String(PORT),
        "--ip",
        "127.0.0.1",
        "--inspector-port",
        String(INSPECTOR),
        "--show-interactive-dev-session=false",
      ),
      "--persist-to",
      state,
      ...Object.entries(vars).flatMap(([k, v]) => ["--var", `${k}:${v}`]),
    ],
    { env, stdio: ["ignore", "pipe", "pipe"] },
  );
  let log = "";
  dev.stdout.on("data", (d) => (log += d));
  dev.stderr.on("data", (d) => (log += d));
  try {
    // 정적 자산은 Worker를 거치지 않으므로 준비 확인에 써도 Worker 격리를 데우지 않는다
    await waitFor(`${origin}/robots.txt`);
    if (!/D1 Database\s+local/.test(log))
      throw new Error(`D1이 로컬 모드가 아님:\n${log}`);
    const cdp = await inspector();
    try {
      return await fn(cdp);
    } finally {
      cdp.close();
    }
  } finally {
    // Windows에서는 wrangler가 띄운 workerd까지 함께 끈다(포트·파일 잠금이 남지 않게)
    if (process.platform === "win32")
      spawnSync("taskkill", ["/pid", String(dev.pid), "/T", "/F"], {
        stdio: "ignore",
      });
    else dev.kill();
    if (dev.exitCode === null) await new Promise((r) => dev.once("exit", r));
    try {
      rmSync(state, {
        recursive: true,
        force: true,
        maxRetries: 10,
        retryDelay: 200,
      });
    } catch {
      /* 임시 폴더 정리 실패는 측정과 무관 */
    }
  }
}

/**
 * --startup: 시작 단계(최상위 코드 평가) CPU. wrangler check startup과 같은 방식 — 로컬 Miniflare에 빌드된 모듈을 그대로 올리고,
 * 처리기 안에서 entry.mjs를 import하는 감싼 모듈로 그 평가만 프로파일한다(check startup은 이 프로젝트의 Astro 가상 모듈을 다시 묶지 못해 직접 함).
 */
async function startup() {
  const req = createRequire(
    resolve("node_modules", "wrangler", "package.json"),
  );
  // miniflare 5는 v4 형식 옵션을 convertV4MiniflareOptions로 바꿔 받는다(wrangler check startup과 같은 호출)
  const { Miniflare, convertV4MiniflareOptions } = req("miniflare");
  const server = resolve(out, "server");
  const cfg = JSON.parse(readFileSync(join(server, "wrangler.json"), "utf8"));
  const files = readdirSync(server, { recursive: true }).filter((f) =>
    String(f).endsWith(".mjs"),
  );
  const samples = [];
  for (let i = 0; i < runs; i++) {
    const mf = new Miniflare(
      convertV4MiniflareOptions({
        name: "startup",
        compatibilityDate: cfg.compatibility_date,
        compatibilityFlags: cfg.compatibility_flags,
        modulesRoot: server,
        modules: [
          {
            type: "ESModule",
            path: join(server, "__startup__.mjs"),
            contents: `export default { async fetch() { await import(${JSON.stringify("./" + cfg.main)}); return new Response('ok'); } };`,
          },
          ...files.map((f) => ({
            type: "ESModule",
            path: join(server, String(f)),
            contents: readFileSync(join(server, String(f)), "utf8"),
          })),
        ],
        d1Databases: ["DB"],
        inspectorPort: 0,
      }),
    );
    try {
      await mf.ready;
      const url = await mf.getInspectorURL();
      const ws = new WS(new URL("/core:user:startup", url.href));
      await new Promise((r, j) => (ws.once("open", r), ws.once("error", j)));
      let id = 0;
      const pending = new Map();
      ws.on("message", (data) => {
        const m = JSON.parse(String(data));
        if (m.id && pending.has(m.id)) pending.get(m.id)(m);
      });
      const send = (method, params = {}) =>
        new Promise(
          (r) => (
            pending.set(++id, r),
            ws.send(JSON.stringify({ id, method, params }))
          ),
        );
      await send("Profiler.enable");
      await send("Profiler.setSamplingInterval", { interval: 50 });
      await send("Profiler.start");
      const res = await mf.dispatchFetch("https://example.com/");
      if ((await res.text()) !== "ok")
        throw new Error(`시작 평가 실패: ${res.status}`);
      const { result } = await send("Profiler.stop");
      samples.push(summarize(result.profile));
      ws.close();
    } finally {
      await mf.dispose();
    }
  }
  const med = [...samples].sort((a, b) => a.busy - b.busy)[
    Math.floor(samples.length / 2)
  ];
  console.log(
    `시작(최상위 코드 평가) CPU 중앙값 ${med.busy.toFixed(1)} ms (각 ${samples.map((s) => s.busy.toFixed(1)).join(" / ")})`,
  );
  console.log(`  주요 출처(ms): ${med.top.join(" · ")}`);
}

if (args.startup) {
  console.log(`산출물: ${out}/server, ${runs}번\n`);
  await startup();
  process.exit(0);
}

console.log(`산출물: ${out}/server, 경로마다 ${runs}번(매번 새 격리)\n`);
// --case N: N번째 경로만(0부터). --detail과 함께 쓰면 그 경로의 함수별 시간
const only =
  args.case !== undefined
    ? [CASES[Number(args.case)]]
    : args.detail
      ? CASES.slice(0, 1)
      : CASES;
for (const [name, path, init] of only) {
  const firsts = [];
  const seconds = [];
  for (let i = 0; i < runs; i++) {
    await fresh(async (cdp) => {
      firsts.push(await measure(cdp, path, init));
      seconds.push(await measure(cdp, path, init));
    });
  }
  const med = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
  const f = firsts[Math.floor(firsts.length / 2)];
  console.log(`${name}  [${firsts.map((x) => x.status).join(",")}]`);
  console.log(
    `  첫 요청 CPU 중앙값 ${med(firsts.map((x) => x.busy)).toFixed(1)} ms (각 ${firsts.map((x) => x.busy.toFixed(1)).join(" / ")}), 두 번째 ${med(seconds.map((x) => x.busy)).toFixed(1)} ms`,
  );
  console.log(`  첫 요청 주요 출처(ms): ${f.top.join(" · ")}`);
}
