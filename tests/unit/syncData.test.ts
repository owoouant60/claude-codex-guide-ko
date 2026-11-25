// 동기화 데이터 규칙(src/lib/syncData.ts) — 서버가 받은 값을 다시 거르는 기준이므로 경계값을 확인한다.
import { describe, expect, it } from 'vitest';
import { cleanDisplayName, cleanFavorites, cleanProgress, cleanPrompts, cleanSync, LIMITS, mergeSync } from '@/lib/syncData';

const prompt = (id: string, extra: Record<string, unknown> = {}) => ({ id, title: `제목 ${id}`, tool: 'codex', text: `본문 ${id}`, createdAt: '2026-11-20T00:00:00.000Z', ...extra });

describe('cleanFavorites', () => {
  it('가이드 ID 형식만, 중복 없이, 상한까지', () => {
    expect(cleanFavorites(['CC-001', 'cc-002', 'CC-001', 'X', 3, null, 'OD-120'])).toEqual(['CC-001', 'OD-120']);
    expect(cleanFavorites('CC-001')).toEqual([]);
    const many = Array.from({ length: LIMITS.favorites + 20 }, (_, i) => `AB-${String(i).padStart(3, '0')}`);
    expect(cleanFavorites(many)).toHaveLength(LIMITS.favorites);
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
  it('제목·본문 길이와 개수 상한', () => {
    const [p] = cleanPrompts([prompt('p-1', { title: '가'.repeat(200), text: '나'.repeat(LIMITS.promptText + 10) })]);
    expect(p.title).toHaveLength(LIMITS.promptTitle);
    expect(p.text).toHaveLength(LIMITS.promptText);
    expect(cleanPrompts(Array.from({ length: 150 }, (_, i) => prompt(`p-${i}`)))).toHaveLength(LIMITS.prompts);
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
  it('상한을 넘으면 서버 쪽을 먼저 남긴다', () => {
    const server = cleanSync({ prompts: Array.from({ length: 90 }, (_, i) => prompt(`s-${i}`)) });
    const local = cleanSync({ prompts: Array.from({ length: 30 }, (_, i) => prompt(`l-${i}`)) });
    const m = mergeSync(server, local);
    expect(m.prompts).toHaveLength(LIMITS.prompts);
    expect(m.prompts.filter((p) => p.id.startsWith('s-'))).toHaveLength(90);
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
