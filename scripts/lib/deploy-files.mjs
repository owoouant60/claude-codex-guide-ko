// 배포용 파일(_headers, robots.txt) 생성 규칙. Cloudflare Pages/Workers 정적 자산이 dist의 _headers를 읽는다.
// 근거(2026-11-25 확인): https://developers.cloudflare.com/pages/configuration/headers/ ,
//   https://developers.cloudflare.com/workers/static-assets/headers/ — 규칙 최대 100개, 한 줄 2,000자.
//
// 색인 정책: 기본은 '공개 전'(모든 페이지 X-Robots-Tag: noindex, robots.txt에 사이트맵 없음).
// SITE_URL이 실제 https 주소이고 SITE_INDEXING=on일 때만 색인을 허용한다(사용자가 정식 공개를 정한 뒤).

/**
 * 사이트 CSP. 'unsafe-inline' 스크립트를 허용하는 이유:
 *  ① 코드 실습 iframe(srcdoc)은 부모 문서의 CSP를 물려받으므로, 사용자 코드(인라인 스크립트)를 실행하려면 부모도 허용해야 한다
 *  ② Astro가 섬 수화·작은 스크립트를 인라인으로 넣는다
 * 해시 기반 CSP로 좁히는 것은 후속 과제(검토 L-5, docs/status/dev.md). 'wasm-unsafe-eval'은 Pagefind 검색(wasm)용.
 */
/** Turnstile(선택, Worker 배포에서 사이트 키를 설정했을 때만) 공식 CSP 요구: script-src·frame-src https://challenges.cloudflare.com */
const TURNSTILE_ORIGIN = 'https://challenges.cloudflare.com';

const SITE_CSP_REST = [
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "media-src 'self' data: blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  // upgrade-insecure-requests는 넣지 않는다: 사이트에 http 자원이 없고, 넣으면 로컬 http 검사 서버에서 모든 자원이 https로 바뀌어 깨진다
];

/** @param {{ turnstile?: boolean }} [o] */
export function siteCsp({ turnstile = false } = {}) {
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'${turnstile ? ` ${TURNSTILE_ORIGIN}` : ''}`,
    ...(turnstile ? [`frame-src 'self' ${TURNSTILE_ORIGIN}`] : []),
    ...SITE_CSP_REST,
  ].join('; ');
}

export const SITE_CSP = siteCsp();

export const SECURITY_HEADERS = {
  'Content-Security-Policy': SITE_CSP,
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=(), bluetooth=(), serial=(), hid=()',
  'X-Frame-Options': 'DENY',
  'Cross-Origin-Opener-Policy': 'same-origin',
  // HTTPS 강제(첫 http 요청 보호). 하위 도메인 포함은 사용자 도메인 연결 때 검토(품질 검토 L-6)
  'Strict-Transport-Security': 'max-age=31536000',
};

/**
 * @param {{ indexing: boolean, siteHost?: string | null, turnstile?: boolean }} o
 *   siteHost: 배포 주소 호스트. 사용자 도메인이면 *.pages.dev 주소는 색인하지 않는다(중복 방지).
 *   turnstile: Worker 배포에 Turnstile 사이트 키가 있으면 CSP에 challenges.cloudflare.com 허용
 */
export function buildHeaders({ indexing, siteHost = null, turnstile = false }) {
  const lines = ['# 자동 생성(scripts/write-deploy-files.mjs) — 직접 고치지 말 것', '/*'];
  for (const [k, v] of Object.entries({ ...SECURITY_HEADERS, 'Content-Security-Policy': siteCsp({ turnstile }) })) lines.push(`  ${k}: ${v}`);
  if (!indexing) lines.push('  X-Robots-Tag: noindex');
  // 해시가 붙은 빌드 자산은 오래 캐시
  lines.push('/_astro/*', '  Cache-Control: public, max-age=31536000, immutable');
  if (indexing && siteHost && !siteHost.endsWith('.pages.dev'))
    lines.push('https://:project.pages.dev/*', '  X-Robots-Tag: noindex');
  return lines.join('\n') + '\n';
}

/** @param {{ indexing: boolean, siteUrl?: string | null }} o */
export function buildRobots({ indexing, siteUrl = null }) {
  if (indexing && siteUrl)
    return `# 자동 생성(scripts/write-deploy-files.mjs)\nUser-agent: *\nAllow: /\n\nSitemap: ${new URL('/sitemap-index.xml', siteUrl).href}\n`;
  // 공개 전: 크롤링은 막지 않고(그래야 noindex 헤더를 읽음) 사이트맵을 알리지 않는다
  return '# 자동 생성 — 공개 전 빌드: 모든 페이지가 X-Robots-Tag: noindex 를 보냅니다.\nUser-agent: *\nAllow: /\n';
}

/**
 * _headers 해석(테스트 서버·검사용 최소 구현): 경로 규칙(/* 스플랫, 정확한 경로)만 다룬다. 호스트가 붙은 규칙은 건너뛴다.
 * @returns {{ pattern: string, set: [string, string][], detach: string[] }[]}
 */
export function parseHeaders(text) {
  const rules = [];
  let cur = null;
  for (const raw of text.split(/\r?\n/)) {
    if (!raw.trim() || raw.trim().startsWith('#')) continue;
    if (!/^\s/.test(raw)) {
      cur = { pattern: raw.trim(), set: [], detach: [] };
      rules.push(cur);
      continue;
    }
    if (!cur) continue;
    const l = raw.trim();
    if (l.startsWith('!')) cur.detach.push(l.slice(1).trim());
    else {
      const i = l.indexOf(':');
      if (i > 0) cur.set.push([l.slice(0, i).trim(), l.slice(i + 1).trim()]);
    }
  }
  return rules;
}

export function headersFor(rules, pathname) {
  const out = new Map();
  for (const r of rules) {
    if (!r.pattern.startsWith('/')) continue;
    const re = new RegExp('^' + r.pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$');
    if (!re.test(pathname)) continue;
    for (const d of r.detach) out.delete(d.toLowerCase());
    for (const [k, v] of r.set) out.set(k.toLowerCase(), out.has(k.toLowerCase()) ? `${out.get(k.toLowerCase())}, ${v}` : v);
  }
  return out;
}
