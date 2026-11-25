// 프로젝트 시간대(Asia/Seoul) 날짜 판정 — UTC 15:00~23:59 = 한국 다음 날 00:00~08:59 경계 고정(콘텐츠 요청 7)
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { parseBacklog } from '@/lib/backlog';
import { daysBetween } from '@/lib/guideFilter';
import { checkContent } from '@/lib/pipeline/checks';
import { checkEvidence } from '@/lib/pipeline/evidence';
import { normalizeDate, parseGuideSource } from '@/lib/pipeline/guideDoc';
import { projectDate, projectDateTime } from '@/lib/projectDate';
import { readFileSync } from 'node:fs';

const backlog = parseBacklog(readFileSync('docs/CONTENT_BACKLOG.md', 'utf8'));

describe('projectDate (Asia/Seoul)', () => {
  it.each([
    ['2026-11-25T14:59:59Z', '2026-11-25'], // 한국 23:59:59
    ['2026-11-25T15:00:00Z', '2026-11-26'], // 한국 다음 날 00:00
    ['2026-11-25T16:00:00Z', '2026-11-26'], // 한국 01:00 (보고된 실패 시각)
    ['2026-11-25T23:59:59Z', '2026-11-26'], // 한국 08:59:59
    ['2026-11-26T00:00:00Z', '2026-11-26'], // 한국 09:00
  ])('%s → %s', (utc, kst) => expect(projectDate(utc)).toBe(kst));

  it('시각 표시도 한국 시간', () => expect(projectDateTime('2026-11-25T16:00:00Z')).toBe('2026-11-26 01:00:00'));
  it('시간대를 바꿀 수 있고, 잘못된 이름은 오류', () => {
    expect(projectDate('2026-11-25T16:00:00Z', 'UTC')).toBe('2026-11-25');
    expect(() => projectDate(new Date(), 'Not/AZone')).toThrow(RangeError);
  });
  it('frontmatter의 시각 포함 값은 한국 날짜로, 날짜만 적은 값은 그대로', () => {
    expect(normalizeDate(new Date('2026-11-26T00:30:00+09:00'))).toBe('2026-11-26');
    expect(normalizeDate(new Date('2026-11-26'))).toBe('2026-11-26');
    expect(normalizeDate('2026-11-26')).toBe('2026-11-26');
  });
});

const doc = (fm: string) =>
  parseGuideSource(
    'g/AU-001.mdx',
    '/repo/g/AU-001.mdx',
    `---\nid: AU-001\nslug: kst\ncategory: automation\nproject_title: '폴더 파일 일괄 이름 변경과 드라이런'\nsummary: '한국 시간 경계 시험 문서입니다'\neditorial_status: in_review\nsource_urls: ['https://code.claude.com/docs/en/overview']\n${fm}\n---\n본문`,
  );
const futureRules = (now: string, fm: string) =>
  checkContent([doc(fm)], backlog, { now: new Date(now) })
    .filter((i) => i.rule === 'date-in-future')
    .map((i) => i.message);

describe('미래 날짜 판정은 한국 날짜 기준(빌드 차단)', () => {
  const fm = 'source_checked_at: 2026-11-26\ncontent_updated_at: 2026-11-26';
  it.each(['2026-11-25T15:00:00Z', '2026-11-25T16:00:00Z', '2026-11-25T23:59:59Z'])('UTC %s(한국 11-26 새벽)에 11-26 날짜는 미래가 아니다', (now) =>
    expect(futureRules(now, fm)).toEqual([]),
  );
  it('UTC 2026-11-25T14:59:59Z(한국 11-25 23:59)에는 11-26이 미래', () => expect(futureRules('2026-11-25T14:59:59Z', fm)).toHaveLength(2));
  it('다음 날(한국 11-27) 날짜는 여전히 미래', () => expect(futureRules('2026-11-25T23:59:59Z', 'source_checked_at: 2026-11-27')).toHaveLength(1));
  it('스크린샷 캡처일도 같은 기준', () => {
    const d = parseGuideSource(
      'g/x.mdx',
      process.cwd() + '/tests/fixtures/pipeline/good/x.mdx',
      "---\nid: SW-001\nslug: s\neditorial_status: in_review\nmedia:\n  - src: './img/home.png'\n    kind: screenshot\n    captured_at: 2026-11-26\n    captured_from: 'x'\n    rights: 'y'\n---\n![스크린샷: 홈](./img/home.png)",
    );
    const at = (now: string) => checkEvidence([d], { repoRoot: process.cwd(), exists: () => true, now: new Date(now) }).filter((i) => i.rule === 'date-in-future');
    expect(at('2026-11-25T16:00:00Z')).toEqual([]);
    expect(at('2026-11-25T14:00:00Z')).toHaveLength(1);
  });
});

describe('가이드 목록 "최근 N일 안에 확인" 필터도 한국 날짜 기준', () => {
  it('한국 11-26 01시에 11-26 확인 문서는 0일 전(음수 아님), 10-27은 30일 전', () => {
    const now = new Date('2026-11-25T16:00:00Z');
    expect(daysBetween('2026-11-26', now)).toBe(0);
    expect(daysBetween('2026-10-27', now)).toBe(30);
  });
});

describe('check-content CLI: --now 로 한국 새벽 시각 재현', () => {
  let dir = '';
  afterEach(() => dir && rmSync(dir, { recursive: true, force: true }));
  const SRC = [
    '---',
    'id: AU-001',
    'slug: kst',
    'category: automation',
    "project_title: '폴더 파일 일괄 이름 변경과 드라이런'",
    "summary: '한국 시간 경계 시험 문서입니다'",
    'editorial_status: in_review',
    "source_urls: ['https://code.claude.com/docs/en/overview']",
    'source_checked_at: 2026-11-26',
    'content_updated_at: 2026-11-26',
    '---',
    '본문',
    '',
  ].join('\n');
  const run = (now: string) => {
    dir = mkdtempSync(join(tmpdir(), 'kst-'));
    writeFileSync(join(dir, 'AU-001.mdx'), SRC);
    return spawnSync(process.execPath, ['scripts/check-content.mjs', '--guides', dir, '--now', now, '--json'], { encoding: 'utf8', env: { ...process.env, PROJECT_TIME_ZONE: '' } });
  };
  it('한국 01시(UTC 16:00): 오늘 날짜 문서 통과, 기준일 2026-11-26', () => {
    const r = run('2026-11-25T16:00:00Z');
    const j = JSON.parse(r.stdout);
    expect(j.today).toBe('2026-11-26');
    expect(j.timeZone).toBe('Asia/Seoul');
    expect(j.issues.filter((i: { rule: string }) => i.rule === 'date-in-future')).toEqual([]);
  });
  it('한국 전날 23시(UTC 14:00): 다음 날 날짜는 미래로 차단', () => {
    const r = run('2026-11-25T14:00:00Z');
    expect(r.status).toBe(1);
    expect(r.stdout).toContain('date-in-future');
  });
});
