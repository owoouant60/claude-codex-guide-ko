// 용어 사전 항목 형식(docs/CONTENT_STANDARD.md 부록 A, src/lib/glossary.ts).
import { describe, expect, it } from 'vitest';
import { GLOSSARY_LIMITS, glossarySchema, normTerm } from '@/lib/glossary';

const ok = {
  id: 'environment-variable',
  term: '환경 변수',
  aliases: ['environment variable', 'env'],
  plain: '프로그램이 실행될 때 바깥에서 건네받는 설정값입니다. 비밀번호 같은 값을 코드에 적지 않고 따로 둘 때 씁니다.',
  example: 'API 키를 환경 변수 OPENAI_API_KEY에 넣어 둔다.',
  related_guides: ['IN-002'],
  sources: ['https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_environment_variables'],
  updated_at: '2026-11-29',
};
const issues = (v: unknown) => {
  const r = glossarySchema.safeParse(v);
  return r.success ? [] : r.error.issues.map((i) => `${i.path.join('.')}: ${i.message}`);
};

describe('용어 사전 항목 형식', () => {
  it('바른 항목: 선택 필드 기본값(분야 공통·별칭·관련 가이드·출처 없음·예 없음)', () => {
    expect(issues(ok)).toEqual([]);
    const min = glossarySchema.parse({ id: 'commit', term: '커밋', plain: '바뀐 내용을 한 덩어리로 기록해 두는 일입니다.', updated_at: '2026-11-29' });
    expect(min).toMatchObject({ aliases: [], related_guides: [], sources: [], example: null, category: 'common' });
  });
  it('쉬운 설명(plain)은 필수, 10~250자', () => {
    expect(issues({ ...ok, plain: undefined }).join()).toMatch(/plain/);
    expect(issues({ ...ok, plain: '짧음' }).join()).toMatch(/plain/);
    expect(issues({ ...ok, plain: '가'.repeat(GLOSSARY_LIMITS.plain + 1) }).join()).toMatch(/plain/);
  });
  it('id는 영문 소문자·하이픈, 관련 가이드는 가이드 ID 형식, 출처는 https', () => {
    expect(issues({ ...ok, id: 'Env_Var' }).join()).toMatch(/^id/);
    expect(issues({ ...ok, related_guides: ['in-002'] }).join()).toMatch(/related_guides/);
    expect(issues({ ...ok, sources: ['http://example.com'] }).join()).toMatch(/sources/);
  });
  it('한 항목 안의 표기 중복(공백 무시, 대소문자 변형은 허용 — 일치가 대소문자 구별)·별칭 개수 상한', () => {
    expect(issues({ ...ok, aliases: ['env', 'env'] }).join()).toMatch(/같은 표기가 두 번/);
    expect(issues({ ...ok, aliases: ['ENV', 'env'] })).toEqual([]);
    expect(issues({ ...ok, aliases: ['환경  변수'] }).join()).toMatch(/같은 표기가 두 번/);
    expect(issues({ ...ok, aliases: Array.from({ length: 11 }, (_, i) => `a${i}`) }).join()).toMatch(/aliases/);
    expect(normTerm('  Environment   Variable ')).toBe('environment variable');
  });
});
