// 공개 승인 파이프라인(ADR-003 §8 단계 3): 내용 해시·공개 판정·결정 규칙·배포 게이트·MDX 반영·목록 SQL.
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { parseGuideSource } from '@/lib/pipeline/guideDoc';
import { applyDecision, checkGate, guideHash, hashSource, manifestRows, manifestSql, type ManifestRow } from '@/lib/pipeline/publish';
import { ADMIN_LABEL, decisionError, guideGate, type LastDecision } from '@/lib/publishRules';

const DAY = Date.parse('2026-11-26T03:00:00Z'); // 한국 시간 2026-11-26 12:00
const mdx = (status: string, extra = '', body = '본문 한 줄') =>
  `---\nid: DA-001\nslug: test-csv\neditorial_status: '${status}'\napproved_by: null\napproved_at: null\nproject_title: 'CSV 점검'\n${extra}---\n\n${body}\n`;

function doc(raw: string, name = 'DA-001.mdx') {
  const dir = mkdtempSync(join(tmpdir(), 'pub-'));
  const p = join(dir, name);
  writeFileSync(p, raw, 'utf8');
  return { dir, path: p, doc: parseGuideSource(name, p, raw) };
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
  body: null,
  ...extra,
});
const approve = (hash = 'a'.repeat(64), at = DAY): LastDecision => ({ action: 'approve', hash, at });

describe('내용 해시', () => {
  it('작업 상태 3필드(상태·승인자·승인일)는 빼고, 줄바꿈·BOM과 무관', () => {
    const a = hashSource(mdx('in_review'));
    expect(hashSource(mdx('published').replace("approved_by: null", "approved_by: '관리자'").replace('approved_at: null', 'approved_at: 2026-11-26'))).toBe(a);
    expect(hashSource(mdx('in_review').replace(/\n/g, '\r\n'))).toBe(a);
    expect(hashSource('﻿' + mdx('in_review'))).toBe(a);
    expect(hashSource(mdx('in_review', '', '본문 두 줄'))).not.toBe(a);
    expect(hashSource(mdx('in_review', "summary: '바뀐 요약'\n"))).not.toBe(a);
  });
  it('media가 가리키는 이미지 파일의 바이트도 내용 판에 든다', () => {
    const raw = mdx('in_review', "media:\n  - src: './img/a.png'\n    kind: 'diagram'\n");
    const { dir, path, doc: d } = doc(raw);
    const before = guideHash(d, raw);
    mkdirSync(join(dir, 'img'));
    writeFileSync(join(dir, 'img', 'a.png'), Buffer.from([1, 2, 3]));
    const withImg = guideHash(d, raw);
    expect(withImg).not.toBe(before); // 'missing' → 실제 바이트
    writeFileSync(join(dir, 'img', 'a.png'), Buffer.from([1, 2, 4]));
    expect(guideHash(d, raw)).not.toBe(withImg);
    expect(path).toContain('DA-001.mdx');
  });
});

describe('공개 판정(guideGate)', () => {
  const h = 'a'.repeat(64);
  it('공개 상태: 승인 기록이 있고 같은 내용 판이어야 통과', () => {
    expect(guideGate('published', h, null).state).toBe('blocked');
    expect(guideGate('published', h, approve()).state).toBe('ok');
    expect(guideGate('approved', h, approve()).state).toBe('ok');
    expect(guideGate('published', 'b'.repeat(64), approve()).state).toBe('blocked');
    expect(guideGate('published', h, { action: 'revoke', hash: h, at: DAY }).state).toBe('blocked');
    expect(guideGate('published', h, { action: 'reject', hash: h, at: DAY }).state).toBe('blocked');
  });
  it('검토 중: 검토 대기 → 승인됨(반영 대기)·반려·내용 바뀜', () => {
    expect(guideGate('in_review', h, null).state).toBe('review');
    expect(guideGate('in_review', h, approve()).state).toBe('approved-pending');
    expect(guideGate('in_review', h, { action: 'reject', hash: h, at: DAY }).state).toBe('rejected');
    expect(guideGate('in_review', h, approve('b'.repeat(64))).state).toBe('changed');
    expect(guideGate('draft', h, null).state).toBe('not-ready');
  });
});

describe('결정 규칙(decisionError)', () => {
  const h = 'a'.repeat(64);
  it('승인: 검토 단계 글만, 같은 판을 두 번 승인하지 않음', () => {
    expect(decisionError('approve', 'in_review', h, null)).toBeNull();
    expect(decisionError('approve', 'published', h, null)).toBeNull(); // 이전 방식으로 공개된 글에 승인 기록 남기기
    expect(decisionError('approve', 'draft', h, null)).toBe('not-reviewable');
    expect(decisionError('approve', 'in_review', h, approve())).toBe('already-approved');
    expect(decisionError('approve', 'in_review', h, approve('b'.repeat(64)))).toBeNull();
  });
  it('반려는 공개 전 글만, 승인 취소는 승인된 글만', () => {
    expect(decisionError('reject', 'in_review', h, null)).toBeNull();
    expect(decisionError('reject', 'published', h, approve())).toBe('not-rejectable');
    expect(decisionError('revoke', 'published', h, approve())).toBeNull();
    expect(decisionError('revoke', 'published', h, null)).toBe('not-approved');
    expect(decisionError('revoke', 'in_review', h, { action: 'reject', hash: h, at: DAY })).toBe('not-approved');
  });
});

describe('배포 게이트(checkGate)', () => {
  it('막힘·반영 대기·통과와 복사본 차이 경고', () => {
    const rows = [
      row('published'),
      { ...row('published'), guide_id: 'AU-001' },
      { ...row('in_review'), guide_id: 'SW-001' },
      { ...row('published', 'a'.repeat(64), { approved_by: ADMIN_LABEL, approved_at: '2026-11-26' }), guide_id: 'IN-002' },
    ];
    const last = new Map([
      ['DA-001', approve()],
      ['SW-001', approve()],
      ['IN-002', approve()],
    ]);
    const g = checkGate(rows, last, 'Asia/Seoul');
    expect(g.blocked.map((b) => b.id)).toEqual(['AU-001']);
    expect(g.pending).toEqual(['SW-001']);
    expect(g.ok).toEqual(['DA-001', 'IN-002']);
    expect(g.warnings.join('\n')).toMatch(/DA-001: approved_by/);
    expect(g.warnings.join('\n')).not.toMatch(/IN-002/);
  });
});

describe('MDX 반영(publish:apply)', () => {
  it('승인 → published·관리자·승인일(한국 날짜), 내용 판은 그대로', () => {
    const raw = mdx('in_review');
    const { doc: d } = doc(raw);
    const [r] = manifestRows([d], () => raw);
    const { raw: next, change } = applyDecision(raw, r, approve(r.content_hash), 'Asia/Seoul');
    expect(change).toMatchObject({ from: 'in_review', to: 'published' });
    expect(next).toContain("editorial_status: 'published'");
    expect(next).toContain(`approved_by: '${ADMIN_LABEL}'`);
    expect(next).toContain('approved_at: 2026-11-26');
    expect(hashSource(next)).toBe(hashSource(raw));
    expect(next.replace(/^(editorial_status|approved_by|approved_at):.*$/gm, '')).toBe(raw.replace(/^(editorial_status|approved_by|approved_at):.*$/gm, ''));
  });
  it('승인 취소 → in_review로 내림, CRLF 유지, 승인 필드가 없던 파일은 상태 줄 뒤에 넣음', () => {
    const raw = mdx('published').replace('approved_by: null\napproved_at: null\n', '').replace(/\n/g, '\r\n');
    const r = row('published');
    const { raw: next, change } = applyDecision(raw, r, { action: 'revoke', hash: r.content_hash, at: DAY });
    expect(change).toMatchObject({ to: 'in_review', why: '승인 취소(D1)' });
    expect(next).toContain("editorial_status: 'in_review'\r\napproved_by: null\r\napproved_at: null\r\n");
    expect(next.split('\r\n').length).toBe(raw.split('\r\n').length + 2);
  });
  it('승인 기록과 이미 맞으면 바꾸지 않음, 다른 판 승인은 반영하지 않음', () => {
    const r = row('published', 'a'.repeat(64), { approved_by: ADMIN_LABEL, approved_at: '2026-11-26' });
    expect(applyDecision('x', r, approve(), 'Asia/Seoul').change).toBeNull();
    expect(applyDecision(mdx('in_review'), row('in_review'), approve('b'.repeat(64))).change).toBeNull();
  });
});

describe('관리자 화면 목록(manifest)', () => {
  it('검토용 원문은 공개 전 글만, SQL 따옴표 처리', () => {
    const raw = mdx('in_review', "summary: 'It''s 따옴표'\n");
    const pub = mdx('published').replace('DA-001', 'AU-001').replace('test-csv', 'test-rename');
    const a = doc(raw).doc;
    const b = doc(pub, 'AU-001.mdx').doc;
    const rows = manifestRows([a, b], (p) => (p === a.absPath ? raw : pub));
    expect(rows.map((r) => [r.guide_id, r.body !== null])).toEqual([
      ['AU-001', false],
      ['DA-001', true],
    ]);
    const sql = manifestSql(rows, 1);
    expect(sql.startsWith('DELETE FROM guide_manifest;\n')).toBe(true);
    expect(sql).toContain("It''''s"); // 원문 안의 '' → SQL에서 다시 두 배
    expect(sql.split('\n').filter((l) => l.startsWith('INSERT')).length).toBe(2);
  });
  it('큰 원문은 D1 한 문장 상한 안으로 자른다', () => {
    const raw = mdx('in_review', '', '가'.repeat(40_000)); // 약 120 KB
    const [r] = manifestRows([doc(raw).doc], () => raw);
    expect(new TextEncoder().encode(r.body ?? '').length).toBeLessThan(61_000);
    expect(r.body).toContain('미리보기는 여기까지');
  });
});
