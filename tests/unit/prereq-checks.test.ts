// 선행 지식과 본문 '전제'의 맞춤 검사(콘텐츠 개발 요청 10): 가이드 ID·용어 사전 표기만 보는 약한 규칙, 경고만(빌드를 막지 않음).
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterAll, describe, expect, it } from 'vitest';
import type { GlossaryTerm } from '@/lib/glossaryMatch';
import { parseGuideSource } from '@/lib/pipeline/guideDoc';
import { checkPrerequisites, findPremise } from '@/lib/pipeline/prereqChecks';

// 콘텐츠 용어 사전(content/round-02)과 같은 표기
const TERMS: GlossaryTerm[] = [
  { id: 'python', term: 'Python', aliases: ['파이썬'], plain: '프로그래밍 언어' },
  { id: 'hash', term: '해시', aliases: ['hash', '해시값', 'SHA-256'], plain: '지문' },
  { id: 'git', term: 'Git', aliases: ['깃', 'Git for Windows'], plain: '버전 관리' },
  { id: 'markdown', term: '마크다운', aliases: ['Markdown', 'CommonMark'], plain: '글 형식' },
  { id: 'http', term: 'HTTP', aliases: ['HTTPS', 'HTTP 요청', 'HTTP 응답'], plain: '웹 약속' },
  { id: 'http-status-code', term: 'HTTP 상태 코드', aliases: ['상태 코드', 'status code'], plain: '결과 번호' },
  { id: 'header', term: '헤더', aliases: ['header', '머리글', 'HTTP 헤더'], plain: '붙는 정보' },
  { id: 'json', term: 'JSON', aliases: ['JSON 파일'], plain: '글자 형식' },
  { id: 'log', term: '로그', aliases: ['log'], plain: '기록', exclude: ['로그 할인'] },
];

/** 30초 요약의 '전제' 줄과 선행 지식으로 문서를 만든다 */
function guide(id: string, prerequisites: string[], premise: string | null, { status = 'in_review', title = `제목 ${id}`, slug = id.toLowerCase(), extra = '' } = {}) {
  const fm = [
    '---',
    `id: ${id}`,
    `slug: ${slug}`,
    `project_title: '${title}'`,
    `editorial_status: '${status}'`,
    `prerequisites: [${prerequisites.map((p) => `'${p}'`).join(', ')}]`,
    '---',
  ];
  const body = ['', '## 30초 요약', '', '- **한 줄로:** 쉬운 말.', ...(premise === null ? [] : [`- **전제:** ${premise}`]), '- **비용:** 무료.', extra, ''];
  return parseGuideSource(`src/content/guides/${id}.mdx`, `/repo/${id}.mdx`, [...fm, ...body].join('\n'));
}
const check = (docs: ReturnType<typeof guide>[], terms = TERMS) => checkPrerequisites(docs, { terms });

describe("'전제' 줄 찾기", () => {
  it('30초 요약의 - **전제:** 항목(이어지는 줄·하위 항목 포함), 코드 블록 안은 건너뜀', () => {
    const body = ['```md', '- **전제:** 코드 속 예시', '```', '', '- **한 줄로:** 쉬운 말', '- **전제:** Python 3.11 이상,', '  Git도 필요합니다.', '  - 하위: 마크다운', '- **비용:** 무료'].join('\n');
    const p = findPremise(body)!;
    expect(p.text).toBe('Python 3.11 이상, Git도 필요합니다. - 하위: 마크다운');
    expect(body.slice(p.index).startsWith('- **전제:** Python')).toBe(true);
  });
  it("'**전제**:' 꼴, '*' 목록, CRLF도 읽는다. 없으면 null", () => {
    expect(findPremise('* **전제**: 웹 브라우저\r\n* **비용:** 무료')!.text).toBe('웹 브라우저');
    expect(findPremise('- **한 줄로:** 쉬운 말\n\n전제: 목록이 아님')).toBeNull();
  });
});

describe('선행 지식과 전제 맞춤 검사', () => {
  it('검토가 지적한 네 글(고치기 전 전제)을 잡고, 고친 뒤 전제는 통과', () => {
    // content/round-02 검토 반영 전후(05a3702·8ab3ab0·2b87a40·ed7f4fe)의 실제 frontmatter·'전제'
    const before = [
      guide('EN-005', ['Python(함수·dict·예외)', 'CAD 프로그램에서 STEP이나 DXF로 내보내 본 경험(있으면 좋음)', 'STL 메시 유효성 검사(EN-007, 있으면 좋음)'], 'Python의 함수·dict·예외를 읽을 수 있으면 됩니다. CAD 프로그램에서 STEP이나 DXF로 내보내 본 적이 있으면 이해가 빠릅니다.'),
      guide('IN-015', ['HTTP', 'HTTP 상태 코드', '헤더', 'Python(클래스·dict·예외)', '해시'], 'HTTP 요청·응답과 헤더, 상태 코드(200·304·404)를 알고, Python 클래스를 읽을 수 있으면 됩니다.'),
      guide('AD-008', ['마크다운', 'CLAUDE.md 프로젝트 지침 설계(AD-003, 있으면 좋음)', '권한·샌드박스·승인 정책(AD-007, 있으면 좋음)', 'Python(함수·dict·예외)'], '마크다운을 읽고 쓸 수 있으면 됩니다. CLAUDE.md 프로젝트 지침 설계(AD-003)와 권한·샌드박스·승인 정책(AD-007)을 읽었으면 더 좋습니다.'),
      guide('CR-010', ['마크다운', 'JSON', 'Python(함수·dict·datetime)', '성능·캐시 최적화(IN-015, 예시 문제의 주제 — 있으면 좋음)'], '마크다운과 JSON(이름과 값을 괄호로 묶어 적는 글자 형식)을 읽을 수 있고, Python 함수를 읽을 수 있으면 됩니다.'),
    ];
    const issues = check(before);
    expect(issues.map((i) => [i.id, i.rule, i.level])).toEqual([
      ['EN-005', 'prereq-not-in-premise', 'warning'],
      ['IN-015', 'prereq-not-in-premise', 'warning'],
      ['AD-008', 'prereq-not-in-premise', 'warning'],
      ['CR-010', 'prereq-not-in-premise', 'warning'],
    ]);
    expect(issues[0].message).toContain("'STL 메시 유효성 검사(EN-007, 있으면 좋음)'(EN-007)");
    expect(issues[1].message).toContain("선행 지식 1개가 30초 요약 '전제'에 나오지 않습니다: '해시'(해시)");
    expect(issues[2].message).toContain("'Python(함수·dict·예외)'(Python)");
    expect(issues[3].message).toContain("'성능·캐시 최적화(IN-015, 예시 문제의 주제 — 있으면 좋음)'(IN-015)");
    expect(issues[0].line).toBe(12); // '전제' 줄(frontmatter 7줄 + 빈 줄·제목·빈 줄·한 줄로)

    const after = [
      guide('EN-005', ['Python(함수·dict·예외)', 'STL 메시 유효성 검사(EN-007, 있으면 좋음)'], 'Python의 함수·dict·예외를 읽을 수 있으면 됩니다. STL 메시 유효성 검사(EN-007)를 읽었으면 더 좋습니다.'),
      guide('IN-015', ['HTTP', 'HTTP 상태 코드', '헤더', 'Python(클래스·dict·예외)', '해시'], 'HTTP 요청·응답과 헤더, 상태 코드(200·304·404)를 알고, 해시(내용이 같은지 확인하는 짧은 값)라는 말을 들어 봤으며, Python의 클래스·dict·예외를 읽을 수 있으면 됩니다.'),
    ];
    expect(check(after)).toEqual([]);
  });

  it("풀어 쓴 전제는 핵심어만 있으면 통과('Git 기본' ↔ 'Git으로 커밋해 본 적'), 괄호 안 범위는 보지 않음", () => {
    expect(check([guide('IN-006', ['Git 기본(커밋·스테이징)', 'Python(함수·dict·예외)'], 'Git으로 커밋해 본 적이 있고, 파이썬 코드를 읽을 수 있으면 됩니다.')])).toEqual([]);
    // 괄호 안의 '예외'·'dict'가 전제에 있어도 핵심어 Python이 없으면 경고
    const [w] = check([guide('SW-003', ['Python(함수·dict·예외)'], '함수·dict·예외를 읽을 수 있으면 됩니다.')]);
    expect(w.message).toContain("'Python(함수·dict·예외)'(Python)");
  });

  it('가이드는 ID, 그 가이드 제목, 그 가이드로 가는 링크 중 하나면 통과', () => {
    const target = guide('AU-001', [], '없음', { title: '폴더 파일 일괄 이름 변경과 드라이런', slug: 'bulk-rename' });
    const item = ['폴더 파일 일괄 이름 변경과 드라이런(AU-001, 있으면 좋음)'];
    expect(check([target, guide('AU-002', item, '먼저 AU-001을 읽으면 좋습니다.')])).toEqual([]);
    expect(check([target, guide('AU-002', item, '폴더 파일 일괄 이름 변경과 드라이런을 읽으면 좋습니다.')])).toEqual([]);
    expect(check([target, guide('AU-002', item, '[이 글](/guides/bulk-rename/)을 먼저 읽으세요.')])).toEqual([]);
    // ID 없이 가이드 제목만 적은 선행 지식도 그 가이드를 찾는다
    expect(check([target, guide('AU-002', ['폴더 파일 일괄 이름 변경과 드라이런'], 'Python 3.11 이상.')])[0].message).toContain('(AU-001)');
    // 'AU-0011'·'XAU-001' 같은 다른 글자 속 ID는 나온 것으로 보지 않음
    expect(check([target, guide('AU-002', item, 'AU-0011과 XAU-001.')])).toHaveLength(1);
  });

  it("가이드 ID·용어 사전 표기가 없는 항목('웹 브라우저')은 보지 않는다 — 용어 사전이 비어 있으면 가이드 ID만", () => {
    expect(check([guide('SW-001', ['웹 브라우저', 'Claude Code를 한 번 써 본 경험'], 'Python 3.')])).toEqual([]);
    expect(check([guide('IN-006', ['Git 기본(커밋·스테이징, IN-002)', 'Python 기초'], 'Git, Python 3.11 이상.')], [])).toHaveLength(1);
    expect(check([guide('IN-006', ['Git 기본(커밋·스테이징, IN-002)', 'Python 기초'], 'Git, Python 3.11 이상.')])).toEqual([]); // 사전에 Git이 있으면 Git으로 통과
  });

  it("용어는 그 항목 하나로 찾는다('HTTP 상태 코드'에 든 HTTP도 나온 것) — 한글 어절 규칙·exclude는 그대로", () => {
    expect(check([guide('SW-006', ['HTTP'], 'HTTP 상태 코드를 알면 됩니다.')])).toEqual([]);
    expect(check([guide('EN-004', ['로그'], '프로그램을 돌려 본 적.')])).toHaveLength(1); // '프로그램' 속 '로그'는 아님
    expect(check([guide('EN-004', ['로그'], '로그 할인 계산.')])).toHaveLength(1); // exclude
    expect(check([guide('EN-004', ['로그'], '로그를 읽어 본 적.')])).toEqual([]);
  });

  it('글마다 경고 한 건(빠진 항목을 모음), 자기 ID는 보지 않음, 선행 지식이 없으면 검사하지 않음', () => {
    const [w, ...rest] = check([guide('DA-010', ['CSV 데이터 점검(DA-001)', '마크다운 문법', 'Python 기초', '이 글(DA-010)'], 'Python 3.12 이상.')]);
    expect(rest).toEqual([]);
    expect(w.message).toBe("선행 지식 2개가 30초 요약 '전제'에 나오지 않습니다: 'CSV 데이터 점검(DA-001)'(DA-001), '마크다운 문법'(마크다운). 괄호 안은 찾아본 표기입니다.");
    expect(check([guide('DA-011', [], 'Python 3.')])).toEqual([]);
  });

  it("'전제' 줄이 없으면 premise-missing 경고, 승인된 글은 '다음 수정 때' 안내", () => {
    const [m] = check([guide('AI-001', ['Python'], null)]);
    expect([m.rule, m.level]).toEqual(['premise-missing', 'warning']);
    const [pub] = check([guide('AD-003', ['마크다운 문법'], 'Git 저장소 하나, Python 3.', { status: 'published' })]);
    expect(pub.hint).toContain('다시 승인받아야');
    const [rev] = check([guide('AD-003', ['마크다운 문법'], 'Git 저장소 하나, Python 3.')]);
    expect(rev.hint).not.toContain('다시 승인받아야');
  });
});

describe('check-content CLI: 전제 맞춤은 경고만', () => {
  const dir = mkdtempSync(join(tmpdir(), 'prereq-cli-'));
  afterAll(() => rmSync(dir, { recursive: true, force: true }));
  it('경고가 있어도 exit 0, --strict면 exit 1, 용어 사전 폴더의 표기를 쓴다', () => {
    const guides = join(dir, 'guides');
    const glossary = join(dir, 'glossary');
    mkdirSync(guides, { recursive: true });
    mkdirSync(glossary, { recursive: true });
    writeFileSync(
      join(glossary, 'python.md'),
      ['---', 'id: python', "term: 'Python'", "aliases: ['파이썬']", "plain: '사람이 읽기 쉬운 프로그래밍 언어입니다. 자동화 도구를 만들 때 많이 씁니다.'", "category: 'common'", 'updated_at: 2026-11-29', '---', ''].join('\n'),
    );
    writeFileSync(
      join(guides, 'IN-003.mdx'),
      [
        '---',
        'id: IN-003',
        'slug: prereq-cli',
        'category: infra',
        "project_title: '전제 맞춤 시험'",
        "summary: '전제 맞춤 경고를 보는 픽스처입니다'",
        "source_urls: ['https://code.claude.com/docs/en/overview']",
        'source_checked_at: 2026-11-20',
        "editorial_status: 'draft'",
        "prerequisites: ['Python(함수)', 'Git 기본(IN-002)']",
        '---',
        '- **전제:** 파이썬 함수를 읽을 수 있으면 됩니다.',
        '',
      ].join('\n'),
    );
    const run = (...extra: string[]) =>
      spawnSync(process.execPath, ['scripts/check-content.mjs', '--guides', guides, '--glossary', glossary, '--today', '2026-11-29', ...extra], { encoding: 'utf8', env: { ...process.env, GUIDES_DIR: '' } });
    const r = run('--json');
    const out = JSON.parse(r.stdout) as { errors: number; issues: { rule: string; level: string; message: string }[] };
    expect(r.status).toBe(0);
    expect(out.errors).toBe(0);
    const w = out.issues.filter((i) => i.rule === 'prereq-not-in-premise');
    expect(w).toHaveLength(1);
    expect(w[0].message).toContain("'Git 기본(IN-002)'(IN-002)"); // Python은 별칭 '파이썬'으로 통과
    expect(w[0].message).not.toContain('Python(함수)');
    expect(run('--strict').status).toBe(1);
  });
});
