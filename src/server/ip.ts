// IP별 가입 상한의 묶음 단위(재확인 2 R-2a). IPv4는 주소 그대로, IPv6는 앞 64비트(/64)로 묶는다 —
// 서버 한 대가 흔히 /64 대역을 통째로 받으므로, 주소 전체로 세면 대역 안에서 주소를 바꿔 상한을 피할 수 있다.
// IPv4가 들어 있는 IPv6(::ffff:1.2.3.4)는 IPv4로 본다. 형식이 틀리면 'invalid' 한 묶음(더 엄격해짐).

const V4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;

/** IPv6 문자열 → 16비트 8칸(숫자). 틀리면 null */
function v6Groups(ip: string): number[] | null {
  const addr = ip.split('%')[0].toLowerCase();
  const halves = addr.split('::');
  if (halves.length > 2) return null;
  const part = (s: string) => (s ? s.split(':') : []);
  let head = part(halves[0]);
  let tail = halves.length === 2 ? part(halves[1]) : [];
  // 끝에 IPv4가 붙은 형태(::ffff:1.2.3.4 등) → 16비트 두 칸
  const last = (tail.length ? tail : head).at(-1);
  if (last && last.includes('.')) {
    if (!V4.test(last)) return null;
    const [a, b, c, d] = last.split('.').map(Number);
    const extra = [((a << 8) | b).toString(16), ((c << 8) | d).toString(16)];
    if (tail.length) tail = [...tail.slice(0, -1), ...extra];
    else head = [...head.slice(0, -1), ...extra];
  }
  const fill = halves.length === 2 ? 8 - head.length - tail.length : 0;
  if (fill < 0 || (halves.length === 1 && head.length !== 8) || (halves.length === 2 && fill < 1)) return null;
  const all = [...head, ...Array<string>(fill).fill('0'), ...tail];
  if (all.length !== 8 || !all.every((g) => /^[0-9a-f]{1,4}$/.test(g))) return null;
  return all.map((g) => parseInt(g, 16));
}

/** 가입 상한을 셀 묶음 이름. 예: '203.0.113.9' → '203.0.113.9', '2001:db8:1:2::abcd' → '2001:db8:1:2::/64' */
export function ipBucket(raw: string | null | undefined): string {
  const ip = (raw ?? '').trim();
  if (!ip) return 'unknown';
  if (V4.test(ip)) return ip;
  const g = ip.includes(':') ? v6Groups(ip) : null;
  if (!g) return 'invalid';
  // IPv4 대응 주소(::ffff:a.b.c.d)는 IPv4로
  if (g.slice(0, 5).every((x) => x === 0) && g[5] === 0xffff) return [g[6] >> 8, g[6] & 255, g[7] >> 8, g[7] & 255].join('.');
  return `${g
    .slice(0, 4)
    .map((x) => x.toString(16))
    .join(':')}::/64`;
}
