import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { parseBacklog } from '@/lib/backlog';
import { gateFailures, scoreCases, validateQuestionSet, type EvalCase } from '@/lib/pipeline/searchEval';

const ids = new Set(parseBacklog(readFileSync('docs/CONTENT_BACKLOG.md', 'utf8')).map((b) => b.id));

describe('질문 세트 검증', () => {
  it('저장소의 실제 질문 세트와 픽스처 질문 세트는 형식이 맞다', () => {
    for (const f of ['tests/search/questions.json', 'tests/fixtures/search/questions.fixture.json']) {
      const { set, errors } = validateQuestionSet(JSON.parse(readFileSync(f, 'utf8')), ids);
      expect(errors, f).toEqual([]);
      expect(set?.cases.length, f).toBeGreaterThan(0);
    }
  });

  it('실제 질문 세트는 1라운드 8개 문서를 모두 다루고 30개 이상이다(PLAN §7)', () => {
    const { set } = validateQuestionSet(JSON.parse(readFileSync('tests/search/questions.json', 'utf8')), ids);
    const covered = new Set(set!.cases.flatMap((c) => c.expect));
    for (const id of ['SW-001', 'AU-001', 'DA-001', 'AI-002', 'EN-001', 'IN-002', 'AD-003', 'CR-003']) expect(covered.has(id), id).toBe(true);
    expect(set!.cases.length).toBeGreaterThanOrEqual(30);
  });

  it('음성: 잘못된 질문 세트를 모두 잡는다', () => {
    const { set, errors } = validateQuestionSet(
      {
        version: 2,
        cases: [
          { q: '', expect: ['SW-001'], type: 'plain' },
          { q: '중복', expect: ['SW-001'], type: 'plain' },
          { q: '중복', expect: ['SW-001'], type: 'plain' },
          { q: '없는 ID', expect: ['SW-999'], type: 'plain' },
          { q: '형식', expect: ['sw-1'], type: 'plain' },
          { q: '부정인데 기대', expect: ['SW-001'], type: 'negative' },
          { q: '기대 없음', expect: [], type: 'plain' },
          { q: '종류', expect: ['SW-001'], type: 'unknown' },
        ],
      },
      ids,
    );
    expect(set).toBeNull();
    expect(errors.join('\n')).toMatch(/version/);
    for (const re of [/q\(질의\)가 없습니다/, /같은 질의/, /백로그에 없는 ID: SW-999/, /잘못된 ID 형식/, /negative 질의는 expect가 비어/, /기대 문서 ID가 없습니다/, /type은/])
      expect(errors.join('\n')).toMatch(re);
  });
});

describe('채점', () => {
  const cases: EvalCase[] = [
    { q: '드라이런', expect: ['AU-001'], type: 'particle' },
    { q: '포트폴리오', expect: ['SW-001', 'CR-006'], type: 'plain', expectAll: true },
    { q: '깃 충돌', expect: ['IN-002'], type: 'alias' },
    { q: 'CLAUDE.md', expect: ['AD-003'], type: 'english' },
    { q: '없는말', expect: [], type: 'negative' },
  ];
  const available = new Set(['AU-001', 'SW-001', 'IN-002']);

  it('기대 문서가 아직 공개·색인되지 않았으면 건너뛴다', () => {
    const { rows, summary } = scoreCases(cases, [], available);
    expect(rows.find((r) => r.q === 'CLAUDE.md')?.status).toBe('skipped');
    expect(summary.skipped).toBe(1);
  });

  it('recall@5·top-1·MRR 계산, expectAll은 공개된 기대 문서 기준', () => {
    const { rows, summary } = scoreCases(
      cases,
      [
        { q: '드라이런', total: 3, top: ['AU-001', 'SW-001', 'IN-002'] },
        { q: '포트폴리오', total: 2, top: ['IN-002', 'SW-001'] },
        { q: '깃 충돌', total: 1, top: ['AU-001'] },
        { q: '없는말', total: 0, top: [] },
      ],
      available,
    );
    expect(rows.map((r) => r.status)).toEqual(['hit', 'hit', 'miss', 'skipped', 'hit']);
    expect(summary.positives).toBe(3);
    expect(summary.recall_at_5).toBeCloseTo(2 / 3);
    expect(summary.top1).toBeCloseTo(1 / 3);
    expect(summary.mrr).toBeCloseTo((1 + 1 / 2 + 0) / 3);
    expect(summary.negative_ok).toBe(true);
    expect(gateFailures(summary)).toEqual([]);
    expect(gateFailures(summary, { recall: 0.9, top1: 0.5 })).toHaveLength(2);
  });

  it('음성: 비공개 문서가 결과에 나오거나 negative 질의에 결과가 있으면 실패', () => {
    const { summary } = scoreCases(
      cases,
      [
        { q: '드라이런', total: 2, top: ['AU-001', 'DA-001'] },
        { q: '없는말', total: 1, top: ['SW-001'] },
      ],
      available,
      new Set(['DA-001']),
    );
    expect(summary.leaks).toBe(1);
    expect(summary.negative_ok).toBe(false);
    const f = gateFailures(summary);
    expect(f.join('\n')).toMatch(/비공개 문서/);
    expect(f.join('\n')).toMatch(/negative/);
  });

  it('평가할 것이 없으면 비율은 null이고 기준 검사도 통과', () => {
    const { summary } = scoreCases(cases.slice(3, 4), [], new Set());
    expect(summary.recall_at_5).toBeNull();
    expect(gateFailures(summary, { recall: 0.8 })).toEqual([]);
  });
});
