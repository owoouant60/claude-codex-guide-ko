import { describe, expect, it } from 'vitest';
import { addLoopGuards, GUARD_FN, guardInlineScripts } from '@/lib/loopGuard';

const G = `${GUARD_FN}();`;
const count = (s: string) => s.split(G).length - 1;

describe('addLoopGuards', () => {
  it('for·while·do 본문 첫머리에 검사를 넣는다', () => {
    const r = addLoopGuards('for (let i=0;i<3;i++) { a(); }\nwhile (x) { b(); }\ndo { c(); } while (y);');
    expect(r.guarded).toBe(3);
    expect(r.unguarded).toBe(0);
    expect(count(r.code)).toBe(3);
    expect(r.code).toContain(`do {${G} c(); } while (y);`);
  });

  it('문자열·주석·템플릿 안의 for/while은 건드리지 않는다', () => {
    const src = "const s = 'for (;;) {'; // while (true) {\n/* do { */ const t = `while (1) { ${'x'} }`;";
    const r = addLoopGuards(src);
    expect(r.guarded).toBe(0);
    expect(r.code).toBe(src);
  });

  it('식별자 일부(forEach, whileLoop, done)는 반복문으로 보지 않는다', () => {
    const r = addLoopGuards('arr.forEach(() => {}); const whileLoop = 1; done();');
    expect(r.guarded).toBe(0);
  });

  it('괄호가 중첩된 조건과 for await를 처리한다', () => {
    const r = addLoopGuards('for (let i = f(g(1)); i < h((2)); i++) { }\nasync function a(){ for await (const x of y()) { } }');
    expect(r.guarded).toBe(2);
  });

  it('중괄호 없는 반복문은 보호하지 못한 수로 센다', () => {
    const r = addLoopGuards('for (;;) x++;\nwhile (true) y++;');
    expect(r.guarded).toBe(0);
    expect(r.unguarded).toBe(2);
  });

  it('do-while 꼬리의 while은 따로 세지 않는다', () => {
    const r = addLoopGuards('do { i++ } while (i < 3)\nconsole.log(i)');
    expect(r.guarded).toBe(1);
    expect(r.unguarded).toBe(0);
  });

  it('HTML의 인라인 스크립트에도 적용한다', () => {
    const r = guardInlineScripts('<p>x</p><script>while(true){}</script><script src="a.js"></script>');
    expect(r.guarded).toBe(1);
    expect(r.code).toContain(`while(true){${G}}`);
  });

  it('변환한 코드는 여전히 올바른 JS다', () => {
    const src = 'let n = 0; for (let i = 0; i < 5; i++) { n += i; } while (n > 100) { n--; } do { n++; } while (n < 12);';
    const r = addLoopGuards(src);
    let calls = 0;
    const fn = new Function(GUARD_FN, `${r.code}; return n;`);
    expect(fn(() => (calls += 1))).toBe(12);
    expect(calls).toBeGreaterThan(0);
  });
});
