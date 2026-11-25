import { describe, expect, it } from 'vitest';
import { buildSrcdoc, SANDBOX_CSP } from '@/lib/sandboxDoc';

describe('buildSrcdoc', () => {
  const b = buildSrcdoc({
    html: '<p>hi</p>',
    css: 'p{color:red}</style><script>alert(1)</script>',
    js: 'console.log("</script><b>x</b>")',
    runId: 'r1',
  });

  it('CSP 메타 태그가 사용자 코드보다 먼저 온다', () => {
    const csp = b.srcdoc.indexOf('Content-Security-Policy');
    expect(csp).toBeGreaterThan(0);
    expect(csp).toBeLessThan(b.srcdoc.indexOf('<p>hi</p>'));
  });

  it('외부 연결을 막는 정책을 쓴다', () => {
    expect(SANDBOX_CSP).toContain("default-src 'none'");
    expect(SANDBOX_CSP).not.toMatch(/connect-src/);
    expect(SANDBOX_CSP).not.toMatch(/https?:/);
  });

  it('JS·CSS 안의 닫는 태그가 문서 구조를 깨지 못한다', () => {
    expect(b.srcdoc).toContain('<\\/script><b>x</b>');
    expect(b.srcdoc).toContain('<\\/style>');
  });

  it('실행 번호를 메시지에 넣는다', () => {
    expect(b.srcdoc).toContain('var RUN="r1"');
  });
});
