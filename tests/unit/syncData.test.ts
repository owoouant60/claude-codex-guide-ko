// 동기화 데이터 규칙(src/lib/syncData.ts) — 서버가 받은 값을 다시 거르는 기준이므로 경계값을 확인한다.
// 형식이 틀린 항목은 버리고, 계정 상한을 넘으면 잘라 내지 않고 limitError로 알린다(보안 검토 H-1).
import { describe, expect, it } from 'vitest';
import { cleanDisplayName, cleanFavorites, cleanProgress, cleanPrompts, cleanSync, LIMIT_TEXT, limitError, LIMITS, mergeSync } from '@/lib/syncData';

const prompt = (id: string, extra: Record<string, unknown> = {}) => ({ id, title: `제목 ${id}`, tool: 'codex', text: `본문 ${id}`, createdAt: '2026-11-20T00:00:00.000Z', ...extra });

describe('cleanFavorites', () => {
  it('가이드 ID 형식만, 중복 없이(상한은 자르지 않고 limitError로)', () => {
    expect(cleanFavorites(['CC-001', 'cc-002', 'CC-001', 'X', 3, null, 'OD-120'])).toEqual(['CC-001', 'OD-120']);
    expect(cleanFavorites('CC-001')).toEqual([]);
    const many = Array.from({ length: LIMITS.favorites + 20 }, (_, i) => `AB-${String(i).padStart(3, '0')}`);
    expect(cleanFavorites(many)).toHaveLength(LIMITS.favorites + 20);
    expect(limitError({ favorites: cleanFavorites(many) })).toBe('too-many-favorites');
    expect(limitError({ favorites: cleanFavorites(many.slice(0, LIMITS.favorites)) })).toBeNull();
  });
});

describe('cleanProgress', () => {
  it('true 값과 올바른 단계 ID만 남긴다', () => {
    expect(cleanProgress({ 'beginner-1': true, 'beginner-2': false, '../x': true, ['a'.repeat(60)]: true, ok: 'true' })).toEqual({ 'beginner-1': true });
    expect(cleanProgress(['beginner-1'])).toEqual({});
    expect(cleanProgress(null)).toEqual({});
  });
});

describe('cleanPrompts', () => {
  it('ID·본문이 없거나 중복이면 빼고, 도구·제목·날짜는 보정한다', () => {
    const out = cleanPrompts([
      prompt('prompt-a1'),
      prompt('prompt-a1', { text: '중복' }),
      { id: 'prompt-b2', text: '본문', tool: 'gpt', title: '   ' },
      { id: 'bad id!', text: 'x' },
      { id: 'prompt-c3', text: '   ' },
      { id: 'prompt-d4', text: 'x', createdAt: 'not-a-date' },
      'string',
    ]);
    expect(out.map((p) => p.id)).toEqual(['prompt-a1', 'prompt-b2', 'prompt-d4']);
    expect(out[0]).toEqual(prompt('prompt-a1'));
    expect(out[1]).toMatchObject({ tool: 'claude-code', title: '제목 없는 프롬프트' });
    expect(out[2].createdAt).toBe(new Date(0).toISOString());
  });
  it('제목은 길이를 줄이고, 본문은 자르지 않는다', () => {
    const [p] = cleanPrompts([prompt('p-1', { title: '가'.repeat(200), text: '나'.repeat(LIMITS.promptText + 10) })]);
    expect(p.title).toHaveLength(LIMITS.promptTitle);
    expect(p.text).toHaveLength(LIMITS.promptText + 10);
  });
});

describe('limitError(계정 저장 상한)', () => {
  const texts = (n: number, len: number) => Array.from({ length: n }, (_, i) => cleanPrompts([prompt(`p-${i}`, { text: '가'.repeat(len) })])[0]);
  it('개수·하나의 길이·합계', () => {
    expect(limitError({ prompts: texts(LIMITS.prompts, 10) })).toBeNull();
    expect(limitError({ prompts: texts(LIMITS.prompts + 1, 10) })).toBe('too-many-prompts');
    expect(limitError({ prompts: texts(1, LIMITS.promptText) })).toBeNull();
    expect(limitError({ prompts: texts(1, LIMITS.promptText + 1) })).toBe('prompt-too-long');
    // 합계가 정확히 상한이면 통과, 한 글자 넘으면 거절
    const per = LIMITS.promptText;
    const n = Math.floor(LIMITS.promptTotal / per);
    const rest = (len: number) => cleanPrompts([prompt('rest', { text: '다'.repeat(len) })]);
    expect(limitError({ prompts: [...texts(n, per), ...rest(LIMITS.promptTotal - n * per)] })).toBeNull();
    expect(limitError({ prompts: [...texts(n, per), ...rest(LIMITS.promptTotal - n * per + 1)] })).toBe('prompts-too-large');
    expect(limitError({ progress: Object.fromEntries(Array.from({ length: LIMITS.progress + 1 }, (_, i) => [`s-${i}`, true])) })).toBe('too-many-progress');
  });
  it('최악값 저장량이 계정당 200 KB 아래(봇 계정 × 가입 상한으로 D1 500 MB를 채우지 못함)', () => {
    const worstBytes = LIMITS.promptTotal * 3 + LIMITS.prompts * LIMITS.promptTitle * 3 + LIMITS.favorites * 6 + LIMITS.progress * 40;
    expect(worstBytes).toBeLessThan(200 * 1024);
    expect((worstBytes * 1000) / 1024 / 1024).toBeLessThan(250); // 가입 상한 1,000명 기준 MB
  });
  it('모든 이유 코드에 안내 문구가 있다', () => {
    for (const code of ['too-many-favorites', 'too-many-progress', 'too-many-prompts', 'prompt-too-long', 'prompts-too-large'] as const) expect(LIMIT_TEXT[code]).toMatch(/까지/);
  });
});

describe('mergeSync(로그인 시 합치기)', () => {
  it('합집합이며 같은 프롬프트 ID는 서버 것을 유지한다', () => {
    const server = cleanSync({ favorites: ['CC-001'], progress: { s1: true }, prompts: [prompt('p-1', { text: '서버' })] });
    const local = cleanSync({ favorites: ['CC-001', 'CX-002'], progress: { s2: true }, prompts: [prompt('p-1', { text: '로컬' }), prompt('p-2')] });
    const m = mergeSync(server, local);
    expect(m.favorites).toEqual(['CC-001', 'CX-002']);
    expect(m.progress).toEqual({ s1: true, s2: true });
    expect(m.prompts.map((p) => [p.id, p.text])).toEqual([
      ['p-1', '서버'],
      ['p-2', '본문 p-2'],
    ]);
  });
  it('합친 결과가 상한을 넘으면 limitError가 알린다(서버는 413, 잘라서 저장하지 않음)', () => {
    const server = cleanSync({ prompts: Array.from({ length: 40 }, (_, i) => prompt(`s-${i}`)) });
    const local = cleanSync({ prompts: Array.from({ length: 20 }, (_, i) => prompt(`l-${i}`)) });
    const m = mergeSync(server, local);
    expect(m.prompts).toHaveLength(60);
    expect(limitError(m)).toBe('too-many-prompts');
  });
  it('잘못된 입력은 빈 값', () => {
    expect(cleanSync('x')).toEqual({ favorites: [], progress: {}, prompts: [] });
  });
});

describe('cleanDisplayName', () => {
  it('공백 정리·길이 제한', () => {
    expect(cleanDisplayName('  홍   길동 \n')).toBe('홍 길동');
    expect(cleanDisplayName('가'.repeat(100))).toHaveLength(LIMITS.displayName);
    expect(cleanDisplayName(42)).toBe('');
  });
});
