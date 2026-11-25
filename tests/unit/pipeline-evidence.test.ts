import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { checkEvidence, classifyTarget, evidenceTokens, extractRefs, maskCode } from '@/lib/pipeline/evidence';
import { imageKindOf } from '@/lib/pipeline/imageKind';
import { loadGuides } from '@/lib/pipeline/load';

const root = process.cwd();
const env = { repoRoot: root, exists: existsSync, today: '2026-11-25' };
const run = (dir: string) => checkEvidence(loadGuides(root, `tests/fixtures/pipeline/${dir}`), env);
const has = (issues: { rule: string; level: string; file?: string }[], rule: string, level = 'error', file?: string) =>
  issues.some((i) => i.rule === rule && i.level === level && (!file || i.file?.endsWith(file)));

describe('본문 참조 추출', () => {
  it('마크다운·HTML·JSX 이미지와 링크, MDX import를 찾는다', () => {
    const refs = extractRefs(
      [
        "import Demo from './demo.tsx';",
        '![스크린샷: 결과](./img/a.png "제목")',
        '[실습 파일](<./files/이름 있는 파일.zip>)',
        '<img src="/practice/b.png" alt="모식도: 흐름" />',
        "<img alt='x' src={'./c.png'} />",
        '<a href="/guides/other/">다른 글</a>',
      ].join('\n'),
    );
    expect(refs.map((r) => [r.kind, r.target])).toEqual([
      ['import', './demo.tsx'],
      ['image', './img/a.png'],
      ['link', './files/이름 있는 파일.zip'],
      ['image', '/practice/b.png'],
      ['image', './c.png'],
      ['link', '/guides/other/'],
    ]);
    expect(refs[1].alt).toBe('스크린샷: 결과');
    expect(refs[3].alt).toBe('모식도: 흐름');
  });

  it('코드 블록·인라인 코드 안의 예시 문법은 무시하고 줄 위치는 유지한다', () => {
    const body = '앞\n```md\n![x](./없음.png)\n```\n`![y](./없음2.png)` 뒤 ![스크린샷: z](./z.png)';
    expect(maskCode(body).length).toBe(body.length);
    expect(extractRefs(body).map((r) => r.target)).toEqual(['./z.png']);
  });

  it('대상 분류', () => {
    expect(classifyTarget('#제목')).toBe('skip');
    expect(classifyTarget('mailto:a@b.c')).toBe('skip');
    expect(classifyTarget('https://x.dev/a')).toBe('external');
    expect(classifyTarget('/guides/portfolio/')).toBe('guide');
    expect(classifyTarget('/roadmap/')).toBe('site');
    expect(classifyTarget('/practice/a.zip')).toBe('public-file');
    expect(classifyTarget('img/a.png')).toBe('relative');
  });

  it('증거 문장에서 경로·URL을 뽑는다(윈도 경로 포함)', () => {
    expect(evidenceTokens('2026-11-25 실행, 로그 docs/evidence/AU-001/run.log 참고')).toEqual({ urls: [], paths: ['docs/evidence/AU-001/run.log'] });
    expect(evidenceTokens('docs\\evidence\\a.txt').paths).toEqual(['docs/evidence/a.txt']);
    expect(evidenceTokens('결과 https://github.com/o/r/actions/runs/1.').urls).toEqual(['https://github.com/o/r/actions/runs/1']);
    expect(evidenceTokens('설명만 있음')).toEqual({ urls: [], paths: [] });
    // 스킴 없는 주소는 로컬 경로로 보지 않는다
    expect(evidenceTokens('github.com/o/r/blob/main/a.md 참고').paths).toEqual([]);
    expect(evidenceTokens('./logs/run.log, ../shared/a.txt').paths).toEqual(['./logs/run.log', '../shared/a.txt']);
  });

  it('이미지 종류 접두어', () => {
    expect(imageKindOf('스크린샷: 화면')).toBe('screenshot');
    expect(imageKindOf(' 모식도:흐름')).toBe('diagram');
    expect(imageKindOf('화면 스크린샷')).toBeNull();
  });
});

describe('실습 증거 점검: 정상 픽스처', () => {
  it('good/ 은 오류 0 (초안의 이미지·증거 규칙은 적용 대상 아님)', () => {
    const issues = run('good');
    expect(issues.filter((i) => i.level === 'error')).toEqual([]);
  });
});

describe('실습 증거 점검: 음성 픽스처 bad-evidence/', () => {
  const issues = run('bad-evidence');
  it('없는 이미지·증거 파일', () => {
    expect(has(issues, 'ref-missing-file', 'error', 'CR-003.mdx')).toBe(true);
    expect(issues.some((i) => i.rule === 'ref-missing-file' && i.message.includes('docs/evidence/없는-폴더/run.log'))).toBe(true);
  });
  it('검토 중 문서의 이미지 종류 표시 누락은 오류, 초안은 경고', () => {
    expect(has(issues, 'image-kind-missing', 'error', 'CR-003.mdx')).toBe(true);
    expect(has(issues, 'image-kind-missing', 'warning', 'CR-005.mdx')).toBe(true);
    expect(has(issues, 'image-kind-missing', 'error', 'CR-005.mdx')).toBe(false);
  });
  it('스크린샷 캡처 기록 없음, media 종류 불일치', () => {
    expect(has(issues, 'screenshot-needs-capture-record', 'error', 'CR-003.mdx')).toBe(true);
    expect(has(issues, 'media-kind-mismatch', 'error', 'CR-003.mdx')).toBe(true);
  });
  it('passed인데 확인 가능한 증거 없음', () => {
    expect(has(issues, 'evidence-not-verifiable', 'error', 'CR-003.mdx')).toBe(true);
  });
  it('없는 가이드 링크, 공개 문서 → 비공개 문서 링크, 저장소 밖 경로', () => {
    expect(has(issues, 'guide-link-missing', 'error', 'CR-003.mdx')).toBe(true);
    expect(has(issues, 'guide-link-unpublished', 'error', 'CR-004.mdx')).toBe(true);
    expect(has(issues, 'ref-outside-repo', 'error', 'CR-003.mdx')).toBe(true);
  });
  it('초안이 public/ 파일을 쓰면 공개 전 노출 경고', () => {
    expect(has(issues, 'public-asset-before-publish', 'warning', 'CR-005.mdx')).toBe(true);
  });
  it('오류 위치(줄 번호)를 알려준다', () => {
    const miss = issues.find((i) => i.rule === 'guide-link-missing');
    expect(miss?.line).toBe(30);
  });
});

describe('실습 증거 점검: Git이 무시하는 참조 파일', () => {
  const docs = loadGuides(root, 'tests/fixtures/pipeline/good');
  it('있는 파일이라도 .gitignore 대상이면 ref-git-ignored 오류(위치 포함)', () => {
    const asked: string[] = [];
    const issues = checkEvidence(docs, {
      ...env,
      isIgnored: (paths) => {
        asked.push(...paths);
        return new Set(paths.filter((p) => p.endsWith('.log')));
      },
    });
    const hits = issues.filter((i) => i.rule === 'ref-git-ignored');
    expect(hits.map((i) => i.file).sort()).toEqual(['tests/fixtures/pipeline/good/AU-001.md', 'tests/fixtures/pipeline/good/SW-001.mdx']);
    expect(hits.every((i) => i.level === 'error')).toBe(true);
    // 이미지 등 있는 참조 파일만 물어보고(없는 파일은 묻지 않음), 같은 파일은 한 번만
    expect(new Set(asked).size).toBe(asked.length);
    expect(asked.some((p) => p.endsWith('home.png'))).toBe(true);
  });
  it('무시되는 파일이 없으면 오류 없음, isIgnored를 주지 않으면 검사 생략', () => {
    expect(checkEvidence(docs, { ...env, isIgnored: () => new Set() }).some((i) => i.rule === 'ref-git-ignored')).toBe(false);
    expect(checkEvidence(docs, env).some((i) => i.rule === 'ref-git-ignored')).toBe(false);
  });
});

describe('실습 증거 점검: 캡처일 미래', () => {
  it('media.captured_at이 기준일보다 미래면 오류', () => {
    const docs = loadGuides(root, 'tests/fixtures/pipeline/good');
    const issues = checkEvidence(docs, { ...env, today: '2026-11-01' });
    expect(issues.some((i) => i.rule === 'date-in-future' && i.file?.endsWith('SW-001.mdx'))).toBe(true);
  });
  it('경로는 가이드 파일 기준으로 푼다', () => {
    // AU-001.md의 증거 './evidence/AU-001-dry-run.log'는 가이드 폴더 기준 경로다
    expect(existsSync(resolve(root, 'tests/fixtures/pipeline/good/evidence/AU-001-dry-run.log'))).toBe(true);
    const docs = loadGuides(root, 'tests/fixtures/pipeline/good');
    const issues = checkEvidence(docs, env).filter((i) => i.file?.endsWith('AU-001.md'));
    expect(issues).toEqual([]);
    // 같은 증거를 다른 위치 기준으로 풀면 없는 파일이 된다(음성)
    const moved = docs.filter((x) => x.id === 'AU-001').map((x) => ({ ...x, absPath: resolve(root, 'AU-001.md') }));
    expect(checkEvidence(moved, env).some((i) => i.rule === 'ref-missing-file')).toBe(true);
  });
});
