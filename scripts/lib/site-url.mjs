// 배포 주소(SITE_URL) 규칙(검토 M-4). 도메인이 정해지기 전에는 가짜 도메인을 넣지 않는다.
// - 로컬 확인 빌드(npm run build): SITE_URL이 없으면 astro.config의 http://localhost:4321을 쓰고, verify-build가 '배포 금지' 알림을 낸다.
// - 배포 빌드(npm run build:deploy): SITE_URL이 https 실제 주소가 아니면 빌드 전에 멈추고, 빌드 후에도 사이트맵 주소를 다시 확인한다.

export function isLocalHost(hostname) {
  const h = String(hostname).toLowerCase().replace(/^\[|\]$/g, '');
  return h === 'localhost' || h.endsWith('.localhost') || h === '::1' || h === '0.0.0.0' || /^127\./.test(h);
}

/** @returns {{ ok: true, origin: string } | { ok: false, reason: string }} */
export function checkSiteUrl(value) {
  if (!value) return { ok: false, reason: 'SITE_URL 환경 변수가 없습니다. 배포 도메인이 정해지면 https 주소를 넣으세요(가짜 도메인 금지).' };
  let u;
  try {
    u = new URL(value);
  } catch {
    return { ok: false, reason: `SITE_URL이 올바른 주소가 아닙니다: ${value}` };
  }
  if (u.protocol !== 'https:') return { ok: false, reason: `SITE_URL은 https여야 합니다: ${value}` };
  if (isLocalHost(u.hostname)) return { ok: false, reason: `SITE_URL이 로컬 주소입니다: ${value}` };
  if (u.pathname !== '/' || u.search || u.hash) return { ok: false, reason: `SITE_URL에는 경로·쿼리 없이 도메인만 적습니다: ${value}` };
  return { ok: true, origin: u.origin };
}
