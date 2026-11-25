import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { parseBacklog } from '@/lib/backlog';
import { checkContent, normalizeKey } from '@/lib/pipeline/checks';
import { normalizeDate, parseGuideSource } from '@/lib/pipeline/guideDoc';
import { findSimilarPairs, jaccard, shingles, similarityText } from '@/lib/pipeline/similarity';

const backlog = parseBacklog(readFileSync('docs/CONTENT_BACKLOG.md', 'utf8'));
const TODAY = '2026-11-25';

/** 최소 frontmatter로 문서를 만든다. fm은 YAML 줄 덮어쓰기 */
function doc(file: string, fm: Record<string, string>, body = '본문') {
  const base: Record<string, string> = {
    id: 'SW-001',
    slug: file.replace(/\W+/g, '-'),
    category: 'software',
    project_title: `'제목 ${file}'`,
    summary: `'요약 ${file} 문장입니다'`,
    editorial_status: 'draft',
    source_urls: "['https://code.claude.com/docs/en/overview']",
    source_checked_at: '2026-11-20',
  };
  const yaml = Object.entries({ ...base, ...fm })
    .filter(([, v]) => v !== '')
    .map(([k, v]) => `${k}: ${v}`)
    .join('\n');
  return parseGuideSource(file, `/repo/${file}`, `---\n${yaml}\n---\n${body}`);
}
const rules = (issues: { rule: string; level: string }[], level?: string) =>
  issues.filter((i) => !level || i.level === level).map((i) => i.rule);

describe('frontmatter 해석', () => {
  it('날짜 정규화', () => {
    expect(normalizeDate('2026-11-20')).toBe('2026-11-20');
    expect(normalizeDate(new Date('2026-11-20T00:00:00Z'))).toBe('2026-11-20');
    expect(normalizeDate(null)).toBeNull();
    expect(normalizeDate('')).toBeNull();
    expect(normalizeDate('어제')).toBe('어제');
  });
  it('frontmatter가 없거나 YAML이 깨지면 parseError', () => {
    expect(parseGuideSource('a.md', '/a.md', '# 제목만').parseError).toMatch(/frontmatter/);
    expect(parseGuideSource('a.md', '/a.md', '---\nid: [깨짐\n---\n').parseError).toMatch(/YAML/);
    const ok = parseGuideSource('a.md', '/a.md', '---\r\nid: SW-001\r\n---\r\n\r\n본문');
    expect(ok.parseError).toBeNull();
    expect(ok.id).toBe('SW-001');
    expect(ok.bodyLine).toBe(4);
  });
});

describe('빌드 차단 검사: 정상', () => {
  it('서로 다른 문서 3개는 오류 0', () => {
    const issues = checkContent(
      [doc('a.mdx', { id: 'SW-001' }), doc('b.mdx', { id: 'AU-001', category: 'automation' }), doc('c.mdx', { id: 'DA-001', category: 'data' })],
      backlog,
      { today: TODAY },
    );
    expect(rules(issues, 'error')).toEqual([]);
  });
});

describe('빌드 차단 검사: 음성(일부러 틀린 입력)', () => {
  it('id·slug 중복', () => {
    const issues = checkContent([doc('a.mdx', { slug: 'same' }), doc('b.mdx', { slug: 'same' })], backlog, { today: TODAY });
    expect(rules(issues, 'error')).toEqual(expect.arrayContaining(['id-duplicate', 'slug-duplicate']));
  });

  it('제목·요약 중복은 공백·문장부호·대소문자를 무시하고 잡는다', () => {
    expect(normalizeKey('  CSV  품질 점검! ')).toBe(normalizeKey('csv 품질점검'));
    const issues = checkContent(
      [
        doc('a.mdx', { id: 'SW-001', project_title: "'CSV 품질 점검'", summary: "'같은 요약입니다.'" }),
        doc('b.mdx', { id: 'SW-002', project_title: "'csv  품질점검!'", summary: "'같은 요약입니다'" }),
      ],
      backlog,
      { today: TODAY },
    );
    expect(rules(issues, 'error')).toEqual(expect.arrayContaining(['title-duplicate', 'summary-duplicate']));
  });

  it('백로그에 없는 id·관련 문서 id, 분야 불일치', () => {
    const issues = checkContent(
      [doc('a.mdx', { id: 'SW-999' }), doc('b.mdx', { id: 'AU-001', category: 'software', related_guides: "['ZZ-001']" })],
      backlog,
      { today: TODAY },
    );
    expect(rules(issues, 'error')).toEqual(expect.arrayContaining(['id-not-in-backlog', 'category-mismatch', 'related-unknown-id']));
  });

  it('in_review 이상인데 출처·확인일 없음 → 오류, draft면 경고', () => {
    const noSrc = { source_urls: '[]', source_checked_at: '' };
    for (const st of ['in_review', 'approved', 'published']) {
      const issues = checkContent([doc('a.mdx', { ...noSrc, editorial_status: st })], backlog, { today: TODAY });
      expect(rules(issues, 'error'), st).toEqual(expect.arrayContaining(['review-needs-sources', 'review-needs-checked-date']));
    }
    const draft = checkContent([doc('a.mdx', { ...noSrc, editorial_status: 'draft' })], backlog, { today: TODAY });
    expect(rules(draft, 'error')).toEqual([]);
    expect(rules(draft, 'warning')).toEqual(expect.arrayContaining(['review-needs-sources', 'review-needs-checked-date']));
  });

  it('미래 날짜·잘못된 날짜는 상태와 상관없이 오류, 오래된 확인일은 경고', () => {
    const issues = checkContent([doc('a.mdx', { source_checked_at: '2026-11-26', content_updated_at: '2026-02-30x' })], backlog, { today: TODAY });
    expect(rules(issues, 'error')).toEqual(expect.arrayContaining(['date-in-future']));
    const bad = checkContent([doc('a.mdx', { content_updated_at: "'2026-13-01'" })], backlog, { today: TODAY });
    expect(rules(bad, 'error')).toContain('date-invalid');
    const stale = checkContent([doc('a.mdx', { editorial_status: 'in_review', source_checked_at: '2026-01-01' })], backlog, { today: TODAY });
    expect(rules(stale, 'warning')).toContain('source-check-stale');
  });

  it('frontmatter 없는 md(실습 폴더 README 등)는 오류', () => {
    const issues = checkContent([parseGuideSource('guides/AU-001/README.md', '/x', '# 안내')], backlog, { today: TODAY });
    expect(rules(issues, 'error')).toEqual(['frontmatter-invalid']);
  });
});

describe('본문 유사도', () => {
  const para =
    'CSV 파일을 읽어 열마다 평균과 중앙값, 표준편차를 계산하고 결과를 표로 저장한다. 결측값은 계산에서 빼되 개수를 기록하고, 숫자가 아닌 값은 따로 세어 보고서 끝에 적는다. 마지막으로 표의 행 수가 선택한 열 수와 같은지 확인한다.';
  const other =
    '사진 폴더의 파일을 날짜 접두어 규칙으로 바꾸기 전에 바뀔 이름 목록을 표로 출력하는 드라이런을 거친다. 충돌하는 이름이 있으면 멈추고, 원본 목록을 백업해 언제든 되돌릴 수 있게 한다. 변경 후에는 누락 파일을 검사한다.';

  it('제목 줄·문장부호·공백은 비교에서 뺀다', () => {
    expect(similarityText('## 30초 요약\n가 나, 다!')).toBe('가나다');
    expect(jaccard(shingles('가나다라마바'), shingles('가나다라마바'))).toBe(1);
  });

  it('거의 같은 본문은 오류, 다른 본문은 통과', () => {
    // 정규화 후 200자 이상이어야 판단하므로 세 번 반복한다(실제 가이드는 수천 자)
    const a = doc('a.mdx', { id: 'DA-002', category: 'data' }, `## 요약\n${para}\n## 실습\n${para}\n## 검증\n${para}`);
    const b = doc('b.mdx', { id: 'DA-003', category: 'data' }, `## 개요\n${para.replace('확인한다', '검사한다')}\n## 단계\n${para}\n## 확인\n${para}`);
    const c = doc('c.mdx', { id: 'AU-001', category: 'automation' }, `## 요약\n${other}\n## 실습\n${other}\n## 검증\n${other}`);
    const issues = checkContent([a, b, c], backlog, { today: TODAY });
    const near = issues.filter((i) => i.rule === 'body-near-duplicate');
    expect(near.map((i) => i.file).sort()).toEqual(['a.mdx', 'b.mdx']);
    expect(issues.some((i) => i.file === 'c.mdx' && i.rule.startsWith('body-'))).toBe(false);
  });

  it('짧은 본문은 판단하지 않는다(skipped)', () => {
    const { pairs, skipped } = findSimilarPairs([
      { key: 'a', body: '짧은 본문' },
      { key: 'b', body: '짧은 본문' },
    ]);
    expect(pairs).toEqual([]);
    expect(skipped).toEqual(['a', 'b']);
  });

  it('경고 기준과 오류 기준 사이는 경고', () => {
    // 절반은 같고 절반은 다른 본문 → 자카드 약 0.3
    const a = doc('a.mdx', { id: 'DA-002', category: 'data' }, para + para + para);
    const b = doc('b.mdx', { id: 'DA-003', category: 'data' }, para + other + other);
    const issues = checkContent([a, b], backlog, { today: TODAY, similarity: { warn: 0.2, error: 0.95 } });
    expect(rules(issues)).toContain('body-similar');
    expect(rules(issues)).not.toContain('body-near-duplicate');
  });
});
