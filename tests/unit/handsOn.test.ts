import { describe, expect, it } from 'vitest';
import { handsOnView } from '@/lib/handsOn';

const TOOLS = ['claude-code', 'codex'];

describe('실습 상태 표시(공통 실습 / 도구별)', () => {
  it('hands_on_by_tool이 없으면 공통 실습 배지 하나와 "공통 실습" 문구', () => {
    const v = handsOnView('passed', undefined, TOOLS);
    expect(v.perTool).toBe(false);
    expect(v.badges).toEqual([{ scope: 'common', label: '공통 실습', value: 'passed', recorded: true }]);
    expect(v.text).toBe('공통 실습 통과');
    // '실습 통과'만 단독으로 쓰지 않는다(도구 실행으로 오해 방지)
    expect(v.text).not.toMatch(/^실습 통과/);
  });

  it('도구별 결과가 있으면 공통 + 문서의 도구마다 배지, 적지 않은 도구는 미실행', () => {
    const v = handsOnView('passed', { common: 'passed', codex: 'blocked' }, TOOLS);
    expect(v.perTool).toBe(true);
    expect(v.badges.map((b) => [b.scope, b.label, b.value, b.recorded])).toEqual([
      ['common', '공통 실습', 'passed', true],
      ['claude-code', 'Claude Code 절차', 'not-run', false],
      ['codex', 'Codex 절차', 'blocked', true],
    ]);
    expect(v.text).toBe('실습: 공통 통과 · Claude Code 미실행 · Codex 차단');
  });

  it('common을 생략하면 hands_on_test_status를 공통 실습으로 쓴다', () => {
    expect(handsOnView('failed', { 'claude-code': 'passed' }, ['claude-code']).badges[0]).toMatchObject({ scope: 'common', value: 'failed' });
  });
});
