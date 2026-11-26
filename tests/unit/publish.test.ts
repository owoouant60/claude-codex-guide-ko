// 공개 승인 파이프라인(ADR-003 §8 단계 3 + 관리자 보안 검토 M-1·L-1·L-2·L-3·M-2): 내용 판 해시가 덮는 파일, 공개 판정, 결정 규칙,
// 배포 게이트, 게이트 통과 기록 대조, MDX 반영, 목록 SQL(wrangler 트랜잭션 낱말·D1 한 문장 상한).
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, symlinkSync, writeFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { parseGuideSource } from '@/lib/pipeline/guideDoc';
import {
  applyDecision,
  checkGate,
  contentVersion,
  gateRecordProblems,
  gitTracked,
  hashedFiles,
  hashSource,
  manifestMismatch,
  manifestRows,
  manifestSql,
  preview,
  PREVIEW_MAX_BYTES,
  publicHashes,
  sqlStr,
  type ManifestRow,
} from '@/lib/pipeline/publish';
import { ADMIN_LABEL, decisionError, guideGate, type LastDecision } from '@/lib/publishRules';

const DAY = Date.parse('2026-11-26T03:00:00Z'); // 한국 시간 2026-11-26 12:00
const mdx = (status: string, extra = '', body = '본문 한 줄') =>
  `---\nid: DA-001\nslug: test-csv\neditorial_status: '${status}'\napproved_by: null\napproved_at: null\nproject_title: 'CSV 점검'\n${extra}---\n\n${body}\n`;
const utf8 = (s: string) => new TextEncoder().encode(s).length;

/** 임시 저장소: src/content/guides/<ID>.mdx + public/ + docs/practice/ */
function repo(raw: string, files: Record<string, string | Buffer> = {}) {
  const root = mkdtempSync(join(tmpdir(), 'pub-repo-'));
  const put = (rel: string, data: string | Buffer) => {
    const p = join(root, rel);
    mkdirSync(join(p, '..'), { recursive: true });
    writeFileSync(p, data);
  };
  for (const [rel, data] of Object.entries(files)) put(rel, data);
  const file = join(root, 'src', 'content', 'guides', 'DA-001.mdx');
  put('src/content/guides/DA-001.mdx', raw);
  const env = { repoRoot: root, publicDir: join(root, 'public'), tracked: null };
  const doc = () => parseGuideSource('src/content/guides/DA-001.mdx', file, raw);
  return { root, env, doc, put, hash: () => contentVersion(doc(), raw, env).hash };
}
const row = (status: string, hash = 'a'.repeat(64), extra: Partial<ManifestRow> = {}): ManifestRow => ({
  guide_id: 'DA-001',
  slug: 'test-csv',
  title: 't',
  category: 'data',
  editorial_status: status,
  hands_on_test_status: 'passed',
  source_checked_at: null,
  content_updated_at: null,
  approved_by: null,
  approved_at: null,
  content_hash: hash,
  hashed_files: '[]',
  body: null,
  preview_bytes: null,
  source_bytes: 10,
  ...extra,
});
const approve = (hash = 'a'.repeat(64), at = DAY): LastDecision => ({ action: 'approve', hash, at });

describe('내용 판 해시가 덮는 것(검토 M-1)', () => {
  const body = [
    '![모식도: 흐름](./img/flow.png?v=2)', // media에 없는 본문 모식도, ?·# 꼬리
    '<img src="/images/pub.png" alt="스크린샷: 공개 폴더" />', // public 경로
    '[실습 파일](../../../docs/practice/DA-001/run.py)', // 링크한 실습 파일
    "import Box from './Box.mjs';", // MDX import 대상
    '```md\n![코드 안 예시](./img/not-a-ref.png)\n```', // 코드 블록 안은 참조가 아님
  ].join('\n\n');
  const extra = [
    'media:',
    "  - src: '/images/media.png'",
    "    kind: 'diagram'",
    'hands_on_test_evidence:',
    "  - '[passed] 기록: docs/practice/DA-001/evidence/run.txt'",
    '',
  ].join('\n');
  const files = {
    'src/content/guides/img/flow.png': Buffer.from([1]),
    'public/images/pub.png': Buffer.from([2]),
    'public/images/media.png': Buffer.from([3]),
    'docs/practice/DA-001/run.py': 'print(1)',
    'docs/practice/DA-001/data/input.csv': 'a,b',
    'docs/practice/DA-001/evidence/run.txt': 'ok',
    'src/content/guides/Box.mjs': 'export default 1',
  };

  it('본문 이미지·public 경로·링크·import·media·실습 증거·docs/practice/<ID>/ 전부, 정렬된 저장소 경로로', () => {
    const r = repo(mdx('in_review', extra, body), files);
    expect(hashedFiles(r.doc(), r.env).files.map((f) => f.path)).toEqual([
      'docs/practice/DA-001/data/input.csv',
      'docs/practice/DA-001/evidence/run.txt',
      'docs/practice/DA-001/run.py',
      'public/images/media.png',
      'public/images/pub.png',
      'src/content/guides/Box.mjs',
      'src/content/guides/img/flow.png',
    ]);
  });
  it('그중 어느 파일을 바꿔도 내용 판이 바뀐다(승인 뒤 바꾸면 다시 승인)', () => {
    const r = repo(mdx('in_review', extra, body), files);
    const seen = new Set([r.hash()]);
    for (const rel of Object.keys(files)) {
      r.put(rel, `changed ${rel}`);
      const h = r.hash();
      expect(seen.has(h), rel).toBe(false);
      seen.add(h);
    }
    // 링크하지 않은 실습 자료 새 파일도
    r.put('docs/practice/DA-001/new.txt', 'x');
    expect(seen.has(r.hash())).toBe(false);
  });
  it('검토 이상 글: 없는 파일·저장소 밖 경로는 오류로 멈춤. 초안은 missing으로 기록(승인할 수 없는 상태)', () => {
    const missing = repo(mdx('in_review', '', '![모식도: x](./img/none.png)'));
    expect(() => missing.hash()).toThrow(/내용 판에 넣을 파일이 없습니다: src\/content\/guides\/img\/none\.png/);
    const outside = repo(mdx('in_review', '', '[밖](../../../../outside.txt)'));
    expect(() => outside.hash()).toThrow(/저장소 밖/);
    const draft = repo(mdx('draft', '', '![모식도: x](./img/none.png)'));
    expect(hashedFiles(draft.doc(), draft.env).files).toEqual([{ path: 'src/content/guides/img/none.png', sha: 'missing' }]);
  });
  it('작업 상태 3필드만 바꾸면 같은 판, 줄바꿈·BOM과 무관, 본문·요약이 바뀌면 다른 판', () => {
    const a = hashSource(mdx('in_review'));
    expect(hashSource(mdx('published').replace('approved_by: null', "approved_by: '관리자'").replace('approved_at: null', 'approved_at: 2026-11-26'))).toBe(a);
    expect(hashSource(mdx('in_review').replace(/\n/g, '\r\n'))).toBe(a);
    expect(hashSource('﻿' + mdx('in_review'))).toBe(a);
    expect(hashSource(mdx('in_review', '', '본문 두 줄'))).not.toBe(a);
    expect(hashSource(mdx('in_review', "summary: '바뀐 요약'\n"))).not.toBe(a);
  });
});

describe('git이 추적하는 파일만(관리자 보안 재확인 R-1)', () => {
  const git = (cwd: string, ...a: string[]) => {
    const r = spawnSync('git', a, { cwd, encoding: 'utf8' });
    expect(r.status, r.stderr).toBe(0);
    return r.stdout;
  };
  function gitRepo() {
    const raw = mdx('in_review', '', '![모식도: 흐름](./img/flow.png)');
    const r = repo(raw, {
      'src/content/guides/img/flow.png': Buffer.from([1]),
      'docs/practice/DA-001/calc.py': 'x = 1',
      'docs/practice/DA-001/test_calc.py': 'assert True',
      '.gitignore': '__pycache__/\n',
    });
    git(r.root, 'init', '-q');
    git(r.root, 'add', '-A');
    git(r.root, '-c', 'user.email=test@example.invalid', '-c', 'user.name=test', 'commit', '-q', '-m', 'init');
    const env = { ...r.env, tracked: gitTracked(r.root) };
    return { ...r, env, hash: () => contentVersion(r.doc(), raw, env) };
  }

  it('실습을 돌려 생긴 __pycache__(무시 파일)·추적 안 한 새 파일은 판을 바꾸지 않고 경고로만 알린다', () => {
    const r = gitRepo();
    const before = r.hash();
    expect(before.files.map((f) => f.path)).toEqual(['docs/practice/DA-001/calc.py', 'docs/practice/DA-001/test_calc.py', 'src/content/guides/img/flow.png']);
    r.put('docs/practice/DA-001/__pycache__/calc.cpython-314.pyc', Buffer.from([0xcb, 0x0d]));
    r.put('docs/practice/DA-001/scratch.txt', 'local only');
    const after = r.hash();
    expect(after.hash).toBe(before.hash);
    expect(after.untracked).toEqual(['docs/practice/DA-001/__pycache__/calc.cpython-314.pyc', 'docs/practice/DA-001/scratch.txt']);
  });
  it('추적 파일(실습 코드·본문 이미지)을 바꾸면 판이 달라진다', () => {
    const r = gitRepo();
    const h0 = r.hash().hash;
    r.put('docs/practice/DA-001/calc.py', 'x = 2');
    const h1 = r.hash().hash;
    expect(h1).not.toBe(h0);
    r.put('src/content/guides/img/flow.png', Buffer.from([9]));
    expect(r.hash().hash).not.toBe(h1);
  });
  it('git이 없을 때 실습 폴더를 훑어도 심볼릭 링크·디렉터리 연결은 따라가지 않는다', () => {
    const r = repo(mdx('in_review'), { 'docs/practice/DA-001/a.txt': 'a' });
    const outside = mkdtempSync(join(tmpdir(), 'pub-outside-'));
    writeFileSync(join(outside, 'secret.txt'), 's');
    symlinkSync(outside, join(r.root, 'docs', 'practice', 'DA-001', 'link'), 'junction');
    expect(hashedFiles(r.doc(), r.env).files.map((f) => f.path)).toEqual(['docs/practice/DA-001/a.txt']);
  });
});

describe('공개 판정(guideGate)·결정 규칙', () => {
  const h = 'a'.repeat(64);
  it('공개 상태: 승인 기록·같은 판이어야 통과, 승인 표시 복사본이 다르면 막힘(검토 L-3)', () => {
    expect(guideGate('published', h, null).state).toBe('blocked');
    expect(guideGate('published', h, approve()).state).toBe('ok');
    expect(guideGate('published', 'b'.repeat(64), approve()).state).toBe('blocked');
    expect(guideGate('published', h, { action: 'revoke', hash: h, at: DAY }).state).toBe('blocked');
    const ok = { approvedBy: ADMIN_LABEL, approvedAt: '2026-11-26' };
    expect(guideGate('published', h, approve(), ok, 'Asia/Seoul').state).toBe('ok');
    expect(guideGate('published', h, approve(), { ...ok, approvedBy: '홍길동 (공식 검수 완료)' }, 'Asia/Seoul')).toMatchObject({ state: 'blocked' });
    expect(guideGate('published', h, approve(), { ...ok, approvedAt: '2026-01-01' }, 'Asia/Seoul').label).toMatch(/승인 표시.*승인 기록/);
  });
  it('검토 중: 검토 대기 → 승인됨(반영 대기)·반려·내용 바뀜', () => {
    expect(guideGate('in_review', h, null).state).toBe('review');
    expect(guideGate('in_review', h, approve()).state).toBe('approved-pending');
    expect(guideGate('in_review', h, { action: 'reject', hash: h, at: DAY }).state).toBe('rejected');
    expect(guideGate('in_review', h, approve('b'.repeat(64))).state).toBe('changed');
    expect(guideGate('draft', h, null).state).toBe('not-ready');
  });
  it('결정 규칙', () => {
    expect(decisionError('approve', 'in_review', h, null)).toBeNull();
    expect(decisionError('approve', 'published', h, null)).toBeNull();
    expect(decisionError('approve', 'draft', h, null)).toBe('not-reviewable');
    expect(decisionError('approve', 'in_review', h, approve())).toBe('already-approved');
    expect(decisionError('reject', 'published', h, approve())).toBe('not-rejectable');
    expect(decisionError('revoke', 'published', h, null)).toBe('not-approved');
  });
});

describe('배포 게이트(checkGate)', () => {
  it('막힘(기록 없음·복사본 다름)·반영 대기·통과', () => {
    const copy = { approved_by: ADMIN_LABEL, approved_at: '2026-11-26' };
    const rows = [
      row('published', 'a'.repeat(64), copy),
      { ...row('published'), guide_id: 'AU-001' },
      { ...row('in_review'), guide_id: 'SW-001' },
      { ...row('published', 'a'.repeat(64), { approved_by: ADMIN_LABEL, approved_at: '2026-11-25' }), guide_id: 'IN-002' },
    ];
    const last = new Map([
      ['DA-001', approve()],
      ['SW-001', approve()],
      ['IN-002', approve()],
    ]);
    const g = checkGate(rows, last, 'Asia/Seoul');
    expect(g.blocked.map((b) => b.id)).toEqual(['AU-001', 'IN-002']);
    expect(g.pending).toEqual(['SW-001']);
    expect(g.ok).toEqual(['DA-001']);
  });
});

describe('게이트 통과 기록 대조(검토 M-2·L-6)', () => {
  const rows = [row('published', 'a'.repeat(64)), { ...row('published', 'b'.repeat(64)), guide_id: 'AU-001' }, { ...row('in_review', 'c'.repeat(64)), guide_id: 'SW-001' }];
  const dir = resolve('src/content/guides');
  const rec = { at: DAY, target: 'remote', guidesDir: dir, guides: publicHashes(rows) };
  it('공개 글 ID·판이 같고, 운영 기준·1시간 안·같은 글 폴더면 통과', () => {
    expect(publicHashes(rows)).toEqual({ 'DA-001': 'a'.repeat(64), 'AU-001': 'b'.repeat(64) });
    expect(gateRecordProblems(rec, rows, dir, DAY + 1000)).toEqual([]);
  });
  it('기록 없음·로컬 기준·오래됨·다른 폴더·게이트 뒤 바뀜·게이트가 안 본 공개 글은 실패', () => {
    expect(gateRecordProblems(null, rows, dir, DAY)[0]).toMatch(/게이트 통과 기록이 없습니다/);
    expect(gateRecordProblems({ ...rec, target: 'local' }, rows, dir, DAY).join()).toMatch(/운영 D1 기준이 아님/);
    expect(gateRecordProblems(rec, rows, dir, DAY + 61 * 60_000).join()).toMatch(/오래됨/);
    expect(gateRecordProblems(rec, rows, resolve('tests/fixtures/guides'), DAY).join()).toMatch(/글 폴더가 다름/);
    const changed = rows.map((r) => (r.guide_id === 'AU-001' ? { ...r, content_hash: 'd'.repeat(64) } : r));
    expect(gateRecordProblems(rec, changed, dir, DAY)).toEqual(['AU-001: 게이트 뒤 내용이 바뀜']);
    const extra = [...rows, { ...row('published', 'e'.repeat(64)), guide_id: 'CR-001' }];
    expect(gateRecordProblems(rec, extra, dir, DAY)).toEqual(['CR-001: 게이트가 보지 않은 공개 글']);
  });
});

describe('MDX 반영(publish:apply)', () => {
  it('승인 → published·관리자·승인일(한국 날짜), 내용 판은 그대로', () => {
    const raw = mdx('in_review');
    const r = repo(raw);
    const [m] = manifestRows([r.doc()], () => raw, r.env);
    const { raw: next, change } = applyDecision(raw, m, approve(m.content_hash), 'Asia/Seoul');
    expect(change).toMatchObject({ from: 'in_review', to: 'published' });
    expect(next).toContain("editorial_status: 'published'");
    expect(next).toContain(`approved_by: '${ADMIN_LABEL}'`);
    expect(next).toContain('approved_at: 2026-11-26');
    expect(hashSource(next)).toBe(hashSource(raw));
  });
  it('승인 표시만 다른 공개 글도 맞춘다(L-3), 이미 맞으면 그대로', () => {
    const drift = row('published', 'a'.repeat(64), { approved_by: '홍길동', approved_at: '2026-11-26' });
    expect(applyDecision(mdx('published'), drift, approve(), 'Asia/Seoul').change).toMatchObject({ to: 'published' });
    const same = row('published', 'a'.repeat(64), { approved_by: ADMIN_LABEL, approved_at: '2026-11-26' });
    expect(applyDecision('x', same, approve(), 'Asia/Seoul').change).toBeNull();
    expect(applyDecision(mdx('in_review'), row('in_review'), approve('b'.repeat(64))).change).toBeNull();
  });
  it('승인 취소 → in_review로 내림, CRLF 유지, 승인 필드가 없던 파일은 상태 줄 뒤에 순서대로', () => {
    const raw = mdx('published').replace('approved_by: null\napproved_at: null\n', '').replace(/\n/g, '\r\n');
    const r = row('published');
    const { raw: next, change } = applyDecision(raw, r, { action: 'revoke', hash: r.content_hash, at: DAY });
    expect(change).toMatchObject({ to: 'in_review', why: '승인 취소(D1)' });
    expect(next).toContain("editorial_status: 'in_review'\r\napproved_by: null\r\napproved_at: null\r\n");
  });
});

describe('목록 SQL(검토 L-1·L-2)', () => {
  const tricky = "BEGIN TRANSACTION;\nINSERT INTO t VALUES (1);\nCOMMIT;\nbegin transaction; commit ;\n'; DROP TABLE users; --\n/* x */ 한글 \\ 끝";
  it("wrangler가 지우는 'BEGIN TRANSACTION'·'COMMIT;'이 SQL 파일에 그대로 나오지 않고, SQLite에서 원문 그대로 읽힌다", () => {
    const s = sqlStr(tricky);
    expect(s).not.toMatch(/BEGIN\s+TRANSACTION/i);
    expect(s).not.toMatch(/COMMIT\s*;/i);
    const db = new DatabaseSync(':memory:');
    expect((db.prepare(`SELECT ${s} AS v`).get() as { v: string }).v).toBe(tricky);
    expect(sqlStr(null)).toBe('NULL');
  });
  it('검토용 원문은 공개 전 글만, 큰 원문은 이스케이프한 뒤 바이트로 잘라 한 문장이 100 KB 안', () => {
    const quotes = "'".repeat(59_000);
    const q = preview(quotes);
    expect(utf8(sqlStr(q.body))).toBeLessThanOrEqual(PREVIEW_MAX_BYTES);
    expect(q.bytes).toBeLessThan(utf8(quotes));
    const english = 'x'.repeat(61_000);
    const e = preview(english);
    expect(e.bytes / utf8(english)).toBeGreaterThan(0.95); // 글자 수가 아니라 바이트 기준(전에는 33%)
    expect(e.body).toContain('미리보기는 여기까지');
    const r = repo(mdx('in_review', '', quotes));
    const [m] = manifestRows([r.doc()], (p) => readFileSync(p, 'utf8'), r.env);
    expect(m.preview_bytes).toBeLessThan(m.source_bytes);
    for (const line of manifestSql([m], 1).split('\n')) expect(utf8(line)).toBeLessThan(100_000);
  });
  it('통째로 바꾸기(기본)·한 행 넣기, 되읽은 값과 비교', () => {
    const rows = [row('in_review', 'a'.repeat(64), { body: tricky })];
    expect(manifestSql(rows, 1).startsWith('DELETE FROM guide_manifest;\n')).toBe(true);
    expect(manifestSql(rows, 1, { replace: false })).not.toContain('DELETE');
    const got = [{ guide_id: 'DA-001', content_hash: 'a'.repeat(64), hashed_files: '[]', body: tricky.replace('BEGIN TRANSACTION;', '') }];
    expect(manifestMismatch(rows, got)).toEqual(['DA-001: 올린 값이 보낸 값과 다름']);
    expect(manifestMismatch(rows, [{ ...got[0], body: tricky }])).toEqual([]);
  });
});
