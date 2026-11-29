// 용어 사전 빌드 처리(비전공자 지원 ③④⑤): 표기 찾기 규칙, 본문 첫 등장 자동 설명(Astro 실제 Sätteri 처리기로 렌더),
// 선행 지식 연결, check:content 용어 사전 검사, 그리고 자동 설명이 가이드 원문·승인 내용 판(해시)을 바꾸지 않는다는 것.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createSatteriMarkdownProcessor } from '@astrojs/markdown-satteri';
import { afterAll, describe, expect, it } from 'vitest';
import { buildMatcher, formPattern, linkPrerequisite, type GlossaryTerm } from '@/lib/glossaryMatch';
import { glossaryPlugin } from '@/lib/glossaryPlugin';
import { checkGlossary } from '@/lib/pipeline/glossaryChecks';
import { glossaryTerms, loadGlossaryFiles, type GlossaryFile } from '@/lib/pipeline/glossaryLoad';
import { parseGuideSource } from '@/lib/pipeline/guideDoc';
import { contentVersion } from '@/lib/pipeline/publish';

const T = (id: string, term: string, aliases: string[] = [], exclude: string[] = []): GlossaryTerm => ({ id, term, aliases, plain: `${term}의 쉬운 설명입니다.`, exclude });
const TERMS = [
  T('environment-variable', '환경 변수', ['environment variable', 'env']),
  T('env-file', '환경 변수 파일', ['.env 파일']),
  T('variable', '변수'),
  T('csv', 'CSV', ['쉼표로 구분한 값']),
  T('log', '로그', ['log'], ['로그인', 'login']),
];

describe('표기 찾기 규칙(CONTENT_STANDARD 부록 A)', () => {
  const m = buildMatcher(TERMS);
  const hit = (s: string) => m.find(s)?.text ?? null;
  it('영문 표기는 낱말 경계로만, 표기 안 공백 개수 무시', () => {
    expect(hit('the environment is ready')).toBeNull(); // 'env'가 'environment' 속에서 잡히지 않음
    expect(hit('set env first')).toBe('env');
    expect(hit('an environment   variable here')).toBe('environment   variable');
    expect(hit('CSVs')).toBeNull();
    expect(hit('파일은 CSV로')).toBe('CSV'); // 한글 조사가 붙어도
  });
  it('한글 표기는 어절 첫머리에서만, 뒤는 조사·하다꼴만', () => {
    expect(hit('환경변수를 읽는다')).toBeNull(); // '변수'가 '환경변수' 속에서 잡히지 않음('환경 변수'도 띄어쓰기 없음)
    expect(hit('변수를 바꾼다')).toBe('변수');
    expect(hit('(변수)')).toBe('변수');
    expect(hit('x변수')).toBeNull(); // 영문 바로 뒤도 어절 첫머리가 아님
    expect(hit('변수명을 바꾼다')).toBeNull(); // 뒤가 조사가 아님
    expect(hit('변수들을 모은다')).toBe('변수');
  });
  it('겹치면 더 긴 표기가 먼저', () => {
    expect(m.find('환경 변수 파일을 만든다')?.term.id).toBe('env-file');
    expect(m.find('환경 변수를 읽는다')?.term.id).toBe('environment-variable');
  });
  it('뺄 낱말(exclude)은 통째로 건너뛴다: 로그 항목이 로그인 속에서 잡히지 않음', () => {
    expect(hit('로그인 화면')).toBeNull();
    expect(hit('login page')).toBeNull();
    expect(m.find('로그인한 뒤 로그를 본다')).toMatchObject({ text: '로그', index: 7, term: { id: 'log' } });
    expect(hit('log file')).toBe('log');
  });
  it('정규식 특수 문자는 글자 그대로', () => {
    expect(formPattern('.env 파일')).toContain('\\.env');
    expect(hit('xenv 파일')).toBeNull();
    expect(hit('.env 파일을 만든다')).toBe('.env 파일');
  });
});

// 용어 사전 검토(docs/reviews/2026-11-29-glossary-01.md §3·§5)가 재현한 오탐과 조건 4개
describe('검토 §5 조건: 재현된 오탐이 걸리지 않는다', () => {
  const R = [
    T('log', '로그', ['log'], ['로그 할인']),
    T('merge', '병합', ['머지', 'merge']),
    T('localhost', 'localhost', ['포트']),
    T('library', '라이브러리', ['모듈']),
    T('exception', '예외', ['exception'], ['큰 글자 예외']),
    T('hook', '훅', ['hook'], ['훅의 법칙']),
    T('shell', '셸', ['shell']),
    T('powershell', 'PowerShell', ['파워셸']),
    T('package', '패키지', ['package']),
    T('package-manager', '패키지 관리자', ['package manager']),
    T('repository', '저장소', ['repository']),
    T('remote', '원격 저장소', ['remote']),
    T('api', 'API'),
    T('api-key', 'API 키', ['API key']),
    T('sql', 'SQL'),
    T('database', '데이터베이스', ['DB', 'SQLite']),
    T('environment-variable', '환경 변수', ['PATH']),
    T('cli', '명령줄', ['CLI']),
    T('commit', '커밋', ['commit']),
  ];
  const m = buildMatcher(R);
  const at = (s: string) => {
    const x = m.find(s);
    return x ? `${x.term.id}:${x.text}` : null;
  };
  it('조건 1: 한글은 어절 첫머리, 뒤는 조사·하다꼴만 — 프로그램·나머지·포트폴리오·서브모듈·로그인', () => {
    expect(at('프로그램을 만든다')).toBeNull();
    expect(at('나머지는 그대로 둔다')).toBeNull();
    expect(at('포트폴리오 사이트')).toBeNull();
    expect(at('서브모듈을 받는다')).toBeNull();
    expect(at('로그인한 뒤')).toBeNull();
    expect(at('로그아웃')).toBeNull();
    expect(at('로그를 남긴다')).toBe('log:로그');
    expect(at('포트를 연다')).toBe('localhost:포트');
    expect(at('모듈을 불러온다')).toBe('library:모듈');
    expect(at('머지했다')).toBe('merge:머지');
    for (const s of ['커밋했다', '커밋하고', '커밋한 내용', '커밋하기를', '커밋들을', '커밋에서는', '커밋으로만', '커밋입니다']) expect(at(s), s).toBe(`commit:${s.match(/^커밋/)![0]}`);
    expect(at('커밋메시지')).toBeNull();
  });
  it('조건 2: 가장 긴 일치 먼저 — 이미 쓴 긴 표기 안의 짧은 표기도 따로 잡지 않음', () => {
    expect(at('파워셸에서 실행')).toBe('powershell:파워셸');
    expect(at('셸에서 실행')).toBe('shell:셸');
    expect(at('패키지 관리자로 설치')).toBe('package-manager:패키지 관리자');
    expect(at('원격 저장소에 올린다')).toBe('remote:원격 저장소');
    expect(at('API 키를 넣는다')).toBe('api-key:API 키');
    expect(at('SQLite 파일')).toBe('database:SQLite');
    expect(at('SQL 문')).toBe('sql:SQL');
    const usedRemote = (id: string) => id === 'remote';
    expect(m.find('원격 저장소와 원격 저장소', usedRemote)).toBeNull(); // 두 번째 '원격 저장소' 안의 '저장소'를 잡지 않음
    expect(m.find('원격 저장소와 저장소를', usedRemote)).toMatchObject({ index: 8, text: '저장소', term: { id: 'repository' } });
    const usedKey = (id: string) => id === 'api-key';
    expect(m.find('API 키와 API', usedKey)).toMatchObject({ index: 7, text: 'API', term: { id: 'api' } });
  });
  it('조건 3: 대소문자를 구별 — PATH·CLI·DB는 대문자 그대로만', () => {
    expect(at('os.path.join을 쓴다')).toBeNull();
    expect(at('Path 객체')).toBeNull();
    expect(at('PATH에 더한다')).toBe('environment-variable:PATH');
    expect(at('cli 옵션')).toBeNull();
    expect(at('CLI로 실행')).toBe('cli:CLI');
    expect(at('db 파일')).toBeNull();
    expect(at('DB를 연다')).toBe('database:DB');
    expect(at('Console 계정')).toBeNull();
  });
  it('영문 낱말 경계: 하이픈도 낱말의 일부(User-Agent·merge-tree·SQL-92를 따로 잡지 않음)', () => {
    expect(at('git merge-tree --write-tree')).toBeNull();
    expect(at('SQL-92 문법')).toBeNull();
    expect(at('pre-commit hook으로')).toBe('hook:hook');
    expect(at('then merge it')).toBe('merge:merge');
  });
  it('조건 4: 항목별 제외 표기 — 로그 할인·훅의 법칙·큰 글자 예외', () => {
    expect(at('로그 할인을 쓴다')).toBeNull();
    expect(at('훅의 법칙에 따라')).toBeNull();
    expect(at('큰 글자 예외는 3:1')).toBeNull();
    expect(at('로그 할인과 달리 로그를 본다')).toBe('log:로그');
    expect(m.find('로그 할인과 달리 로그를 본다')?.index).toBe(10);
    expect(at('훅을 건다')).toBe('hook:훅');
    expect(at('예외를 던진다')).toBe('exception:예외');
  });
});

const GUIDES = join(tmpdir(), 'gl-guides');
async function render(md: string, file = join(GUIDES, 'DA-001.mdx'), terms = TERMS) {
  const p = await createSatteriMarkdownProcessor({ hastPlugins: [glossaryPlugin({ terms, guidesDir: GUIDES })] });
  return (await p.render(md, { fileURL: pathToFileURL(file), frontmatter: {} })).code;
}
const marks = (html: string) => [...html.matchAll(/<a href="\/glossary\/#([a-z0-9-]+)" class="gl-term"/g)].map((x) => x[1]);

describe('본문 첫 등장 자동 설명(Sätteri hast 플러그인, Astro 실제 처리기)', () => {
  it('용어마다 처음 한 번만, 쉬운 설명·접근성 속성·JS 없이 갈 링크', async () => {
    const html = await render('CSV를 엽니다. 다시 CSV를 봅니다.\n\n세 번째 CSV.\n');
    expect(marks(html)).toEqual(['csv']);
    expect(html).toContain('<span class="gl"><a href="/glossary/#csv" class="gl-term" data-gl="csv" aria-describedby="gl-desc-csv">CSV</a>');
    expect(html).toMatch(/<span id="gl-pop-csv" class="gl-pop" hidden data-pagefind-ignore(="")?><strong>CSV<\/strong> <span id="gl-desc-csv">CSV의 쉬운 설명입니다\.<\/span> <a href="\/glossary\/#csv">용어 사전에서 더 보기<\/a><\/span>/);
    expect(html.match(/CSV/g)!.length).toBeGreaterThan(3); // 나머지 등장은 글자 그대로
  });
  it('제목·인라인 코드·코드 블록·링크·표 머리는 건너뛰고, 표 칸·목록·강조 안은 붙인다', async () => {
    const md = [
      '# CSV 제목',
      '',
      '`CSV` 코드와 [CSV 링크](https://example.com).',
      '',
      '```sh',
      'echo CSV 변수',
      '```',
      '',
      '| CSV | 변수 |',
      '|---|---|',
      '| 칸의 CSV | x |',
      '',
      '- 목록의 **변수**',
    ].join('\n');
    const html = await render(md);
    expect(marks(html)).toEqual(['csv', 'variable']);
    expect(html).toMatch(/<h1[^>]*>CSV 제목<\/h1>/);
    expect(html).toContain('<code>CSV</code>');
    expect(html).toMatch(/<th>CSV<\/th>/);
    expect(html).toMatch(/<td>칸의 <span class="gl"><a href="\/glossary\/#csv"/);
    expect(html).toMatch(/<strong><span class="gl"><a href="\/glossary\/#variable"/);
    expect(html).not.toMatch(/<pre[\s\S]*class="gl[\s\S]*<\/pre>/);
  });
  it('글자 조각 하나에 여러 용어, 같은 조각에서 두 번째 등장은 그대로, 뺄 낱말 속은 건너뜀', async () => {
    const html = await render('CSV와 변수, 그리고 또 CSV와 변수.\n\n로그인한 뒤 로그를 봅니다.\n');
    expect(marks(html)).toEqual(['csv', 'variable', 'log']);
    expect(html).toContain('<p>로그인한 뒤 <span class="gl"><a href="/glossary/#log"');
  });
  it('가이드 폴더 밖 문서·용어가 없을 때는 그대로', async () => {
    expect(marks(await render('CSV 파일.\n', join(tmpdir(), 'elsewhere', 'x.md')))).toEqual([]);
    expect(marks(await render('CSV 파일.\n', join(GUIDES, 'DA-001.mdx'), []))).toEqual([]);
  });
});

describe('선행 지식 연결', () => {
  const m = buildMatcher(TERMS);
  const guides = [
    { id: 'IN-006', slug: 'env-secrets', title: '환경 변수와 비밀정보 관리' },
    { id: 'IN-002', slug: 'git-basics', title: 'Git 기본과 충돌 해결' },
  ];
  const link = (s: string) => linkPrerequisite(s, m, guides);
  it('가이드 ID(괄호) → 그 가이드, 제목 포함 → 그 가이드', () => {
    expect(link('비밀 관리 글(IN-006, 있으면 좋음)')).toMatchObject({ href: '/guides/env-secrets/', kind: 'guide' });
    expect(link('Git 기본과 충돌 해결')).toMatchObject({ href: '/guides/git-basics/', kind: 'guide' });
    expect(link('Git 기본과 충돌 해결(있으면 좋음)').href).toBe('/guides/git-basics/');
  });
  it('용어 사전 표기 → 사전 앵커와 쉬운 설명, 없으면 글자 그대로(원문 문자열은 그대로)', () => {
    expect(link('CSV 파일 열기')).toEqual({ text: 'CSV 파일 열기', href: '/glossary/#csv', plain: 'CSV의 쉬운 설명입니다.', kind: 'glossary' });
    expect(link('공개 안 된 글(SW-999)')).toEqual({ text: '공개 안 된 글(SW-999)', href: null, plain: null, kind: null });
  });
});

describe('check:content 용어 사전 검사', () => {
  const base = { id: 'csv', term: 'CSV', plain: '쉼표로 칸을 나눈 글자 파일입니다.', updated_at: '2026-11-29' };
  const f = (name: string, data: Record<string, unknown> | null, parseError: string | null = null): GlossaryFile => ({ file: `g/${name}.md`, name, data, parseError });
  const rules = (files: GlossaryFile[]) => checkGlossary(files, { guideIds: new Set(['DA-001']) }).map((i) => `${i.rule}|${i.message}`);
  it('바른 항목은 통과', () => {
    expect(rules([f('csv', { ...base, related_guides: ['DA-001'] })])).toEqual([]);
  });
  it('쉬운 설명 필수·길이 상한, frontmatter 오류', () => {
    const { plain: _omit, ...noPlain } = base;
    expect(rules([f('csv', noPlain)])).toEqual(['glossary-schema|쉬운 설명(plain): 꼭 있어야 합니다.']);
    expect(rules([f('csv', { ...base, plain: '가'.repeat(251) })])).toEqual(['glossary-schema|쉬운 설명(plain): 250자까지입니다(지금 251자).']);
    expect(rules([f('csv', { ...base, term: 'C'.repeat(41) })])).toEqual(['glossary-schema|대표 표기(term): 40자까지입니다(지금 41자).']);
    expect(rules([f('csv', { ...base, aliases: ['가'.repeat(61)] })])).toEqual(['glossary-schema|다른 표기(aliases) 1번째: 60자까지입니다(지금 61자).']);
    expect(rules([f('csv', null, 'frontmatter(--- 로 감싼 머리말)가 없습니다.')])[0]).toMatch(/^glossary-frontmatter\|/);
  });
  it('id = 파일 이름, 항목 사이 표기 중복(대소문자·공백 무시), 관련 가이드 실재', () => {
    expect(rules([f('comma', base)])[0]).toMatch(/^glossary-id-filename\|/);
    expect(rules([f('csv', base), f('csv2', { ...base, id: 'csv2', term: '쉼표 파일', aliases: ['csv'] })])).toEqual([
      "glossary-duplicate-term|표기 'csv'가 다른 항목 csv(g/csv.md)의 'CSV'와 겹칩니다.",
    ]);
    expect(rules([f('csv', { ...base, related_guides: ['DA-001', 'SW-123'] })])).toEqual(['glossary-related-missing|관련 가이드 SW-123가 가이드 폴더에 없습니다.']);
  });
  it('뺄 낱말: 표기를 품은 더 긴 말만, 다른 항목의 표기와 겹치면 오류', () => {
    const log = { id: 'log', term: '로그', plain: '프로그램이 한 일을 차례로 적어 둔 기록입니다.', updated_at: '2026-11-29' };
    expect(rules([f('log', { ...log, exclude: ['로그인'] })])).toEqual([]);
    expect(rules([f('log', { ...log, exclude: ['기록'] })])).toEqual(["glossary-schema|뺄 낱말(exclude): '기록'는 이 항목의 표기를 품은 더 긴 말이 아닙니다."]);
    expect(rules([f('log', { ...log, exclude: ['로그인'] }), f('login', { id: 'login', term: '로그인', plain: '내 계정임을 확인받고 들어가는 일입니다.', updated_at: '2026-11-29' })])).toEqual([
      "glossary-exclude-conflict|뺄 낱말 '로그인'가 다른 항목 login(g/login.md)의 표기입니다.",
    ]);
  });
  it('시험 픽스처(tests/fixtures/glossary)는 통과하고 자동 설명용 표기를 낸다', () => {
    const files = loadGlossaryFiles('.', 'tests/fixtures/glossary');
    expect(files.map((x) => x.name)).toEqual(['csv', 'missing-value', 'powershell', 'terminal']);
    expect(checkGlossary(files, { guideIds: new Set(['DA-001', 'IN-002', 'AI-002']) })).toEqual([]);
    expect(glossaryTerms(files).find((t) => t.id === 'csv')).toMatchObject({ term: 'CSV', aliases: ['쉼표로 구분한 값'] });
  });
});

describe('승인 내용 판(해시) 불변 — 자동 설명은 빌드 때 HTML에만', () => {
  const root = mkdtempSync(join(tmpdir(), 'gl-hash-'));
  afterAll(() => rmSync(root, { recursive: true, force: true }));
  const put = (rel: string, data: string) => {
    mkdirSync(join(root, rel, '..'), { recursive: true });
    writeFileSync(join(root, rel), data);
  };
  it('용어 사전을 더하고 본문을 렌더해도 원문 바이트와 contentVersion이 그대로', async () => {
    const raw = readFileSync('tests/fixtures/guides/DA-001.mdx', 'utf8');
    put('src/content/guides/DA-001.mdx', raw);
    const abs = join(root, 'src', 'content', 'guides', 'DA-001.mdx');
    const env = { repoRoot: root, publicDir: join(root, 'public'), tracked: null };
    const version = () => contentVersion(parseGuideSource('src/content/guides/DA-001.mdx', abs, readFileSync(abs, 'utf8')), readFileSync(abs, 'utf8'), env);
    const before = version();

    // 용어 사전 항목을 저장소에 더한다(가이드와 따로 관리 — 내용 판에 들지 않음)
    for (const name of ['csv', 'missing-value', 'powershell', 'terminal']) put(`src/content/glossary/${name}.md`, readFileSync(`tests/fixtures/glossary/${name}.md`, 'utf8'));
    const terms = glossaryTerms(loadGlossaryFiles(root, 'src/content/glossary'));
    expect(terms.length).toBe(4);
    const afterGlossary = version();
    expect(afterGlossary.hash).toBe(before.hash);
    expect(afterGlossary.files.some((x) => x.path.includes('glossary'))).toBe(false);

    // 실제 처리기로 본문을 렌더: 설명이 붙었는지 확인(시험이 헛돌지 않게)
    const p = await createSatteriMarkdownProcessor({ hastPlugins: [glossaryPlugin({ terms, guidesDir: join(root, 'src', 'content', 'guides') })] });
    const body = parseGuideSource('src/content/guides/DA-001.mdx', abs, raw).body;
    const html = (await p.render(body, { fileURL: pathToFileURL(abs), frontmatter: {} })).code;
    expect(marks(html)).toContain('csv');

    expect(readFileSync(abs, 'utf8')).toBe(raw);
    expect(version().hash).toBe(before.hash);
  });
});
