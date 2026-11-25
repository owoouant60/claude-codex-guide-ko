import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { parseBacklog } from '@/lib/backlog';
import { decodeEntities, parseExcerpt } from '@/lib/excerpt';
import { buildPrompt, EMPTY_INPUT, toBullets, validate, warnings } from '@/lib/promptBuilder';
import { blockers, type ReviewItem } from '@/lib/workflow';
import { toQuery } from '@/lib/askQuery';
import { CATEGORIES } from '@/lib/taxonomy';
import { COMPARE_ROWS } from '@/data/compare';
import { PROMPTS } from '@/data/prompts';
import { ROADMAP } from '@/data/roadmap';

const backlog = parseBacklog(readFileSync('docs/CONTENT_BACKLOG.md', 'utf8'));

describe('백로그', () => {
  it('128개, 분야마다 16개, ID 중복 없음', () => {
    expect(backlog).toHaveLength(128);
    for (const c of CATEGORIES) expect(backlog.filter((i) => i.category === c.key)).toHaveLength(16);
    expect(new Set(backlog.map((i) => i.id)).size).toBe(128);
  });
  it('알 수 없는 분야는 오류', () => {
    expect(() => parseBacklog('| XX-001 | 없는 분야 | 입문 | 제목 | planned |')).toThrow();
  });
});

describe('데이터 파일 무결성', () => {
  const ids = new Set(backlog.map((b) => b.id));
  it('로드맵·프롬프트가 가리키는 주제 ID가 백로그에 있다', () => {
    for (const r of ROADMAP) for (const s of r.steps) for (const id of s.related) expect(ids.has(id), `${s.id} → ${id}`).toBe(true);
    for (const p of PROMPTS) for (const id of p.related) expect(ids.has(id), `${p.id} → ${id}`).toBe(true);
  });
  it('비교표의 확인 칸에는 https 근거와 확인일이 있다', () => {
    for (const r of COMPARE_ROWS)
      for (const c of Object.values(r.cells)) {
        if (c.status === 'unverified') continue;
        expect(c.source?.url, r.id).toMatch(/^https:\/\//);
        expect(c.checked, r.id).toMatch(/^\d{4}-\d{2}-\d{2}$/);
      }
  });
  it('프롬프트는 배경·목표·제약·출력 형식·검증을 모두 갖춘다', () => {
    for (const p of PROMPTS) for (const h of ['## 배경', '## 목표', '## 제약', '## 출력 형식', '## 검증']) expect(p.body, `${p.id} ${h}`).toContain(h);
  });
});

describe('발췌문', () => {
  it('mark만 살리고 다른 태그는 버린다', () => {
    const parts = parseExcerpt('앞 <mark>드라이런</mark> 뒤 <img src=x onerror=alert(1)> &lt;b&gt;');
    expect(parts).toEqual([
      { text: '앞 ', mark: false },
      { text: '드라이런', mark: true },
      { text: ' 뒤  <b>', mark: false },
    ]);
  });
  it('엔티티 해석', () => expect(decodeEntities('&amp;&#39;&#x41;&unknown;')).toBe("&'A&unknown;"));
});

describe('프롬프트 생성기', () => {
  it('목표가 없으면 오류', () => expect(validate(EMPTY_INPUT).map((e) => e.field)).toEqual(['goal']));
  it('도구에 맞는 지침 파일 이름과 입력값을 넣는다', () => {
    const base = { ...EMPTY_INPUT, goal: 'CSV 품질 보고서 만들기', constraints: '- 원본 수정 금지\n외부 패키지 금지', verification: '' };
    const cc = buildPrompt({ ...base, tool: 'claude-code' });
    const cx = buildPrompt({ ...base, tool: 'codex' });
    expect(cc).toContain('CLAUDE.md');
    expect(cx).toContain('AGENTS.md');
    expect(cc).toContain('- 원본 수정 금지\n- 외부 패키지 금지');
    expect(cc).toContain('미실행');
    expect(warnings(base)).toHaveLength(2);
  });
  it('계획 먼저 옵션', () => {
    expect(buildPrompt({ ...EMPTY_INPUT, goal: '목표 다섯자', planFirst: false })).not.toContain('계획을 먼저');
  });
  it('목록 변환', () => expect(toBullets(' a \n\n* b\n• c')).toEqual(['- a', '- b', '- c']));
});

describe('상태 전환 규칙', () => {
  const item: ReviewItem = { id: 'D', title: 't', status: 'in_review', sourcesChecked: 1, sourcesTotal: 2, testStatus: 'not-run' };
  it('출처 확인이 끝나야 승인', () => {
    expect(blockers(item, 'approved')).toHaveLength(1);
    expect(blockers({ ...item, sourcesChecked: 2 }, 'approved')).toEqual([]);
  });
  it('실습 실패면 승인 불가', () => expect(blockers({ ...item, sourcesChecked: 2, testStatus: 'failed' }, 'approved').join()).toContain('실패'));
  it('반려에는 사유', () => {
    expect(blockers(item, 'draft')).toHaveLength(1);
    expect(blockers(item, 'draft', '출처 부족')).toEqual([]);
  });
  it('허용되지 않은 전환', () => expect(blockers({ ...item, status: 'draft' }, 'published')).toHaveLength(1));
});

describe('질문 → 검색어', () => {
  it('의문 표현을 덜어낸다', () => expect(toQuery('드라이런은 어떻게 하나요?')).toBe('드라이런은'));
  it('전부 지워지면 원문', () => expect(toQuery('어떻게?')).toBe('어떻게?'));
});
