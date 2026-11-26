// 공개 승인 파이프라인(Node 전용, ADR-003 §8 단계 3): 내용 해시, 관리자 화면용 목록(SQL), 배포 게이트, MDX 승인 필드 반영.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { projectDate } from '../projectDate.ts';
import { ADMIN_LABEL, guideGate, NEEDS_APPROVAL, type Gate, type LastDecision } from '../publishRules.ts';
import type { GuideDoc } from './guideDoc.ts';

/** 승인·공개 과정에서 바뀌는 머리말 필드 — 내용 해시에서 뺀다(승인한 뒤 이 필드만 바꿔도 같은 내용 판) */
export const WORKFLOW_KEYS = ['editorial_status', 'approved_by', 'approved_at'] as const;
const WORKFLOW_LINE = new RegExp(`^(${WORKFLOW_KEYS.join('|')}):.*$`);
const BOM = String.fromCharCode(0xfeff);
const FRONTMATTER = /^---\n([\s\S]*?)\n---(?:\n|$)/;

/** 해시 대상 원문: BOM 제거, 줄바꿈 LF, 머리말의 작업 상태 3필드 줄 제거 */
export function hashSource(raw: string): string {
  const text = (raw.startsWith(BOM) ? raw.slice(1) : raw).replace(/\r\n?/g, '\n');
  const m = text.match(FRONTMATTER);
  if (!m) return text;
  const fm = m[1]
    .split('\n')
    .filter((l) => !WORKFLOW_LINE.test(l))
    .join('\n');
  return `---\n${fm}\n---\n${text.slice(m[0].length)}`;
}

const sha256 = (data: string | Buffer) => createHash('sha256').update(data).digest('hex');

/**
 * 글의 내용 판 해시: 원문(작업 상태 필드 제외) + media[].src가 가리키는 이미지 파일의 바이트.
 * 승인은 이 해시에 묶인다 — 승인한 뒤 본문·출처·이미지가 바뀌면 다시 승인해야 공개된다.
 */
export function guideHash(doc: Pick<GuideDoc, 'absPath' | 'media'>, raw: string): string {
  const parts = [sha256(hashSource(raw))];
  for (const m of doc.media) {
    const p = resolve(dirname(doc.absPath), m.src);
    parts.push(`${m.src}:${existsSync(p) ? sha256(readFileSync(p)) : 'missing'}`);
  }
  return sha256(parts.join('\n'));
}

export interface ManifestRow {
  guide_id: string;
  slug: string;
  title: string;
  category: string;
  editorial_status: string;
  hands_on_test_status: string;
  source_checked_at: string | null;
  content_updated_at: string | null;
  approved_by: string | null;
  approved_at: string | null;
  content_hash: string;
  body: string | null;
}

/** 검토용 원문은 공개 전 글만(검토 중·승인됨). D1 SQL 한 문장 상한(100,000바이트) 안에 들게 자른다 */
const PREVIEW_STATUSES = new Set(['in_review', 'approved']);
const PREVIEW_MAX_BYTES = 60_000;
function preview(raw: string): string {
  const enc = new TextEncoder();
  if (enc.encode(raw).length <= PREVIEW_MAX_BYTES) return raw;
  let s = raw.slice(0, PREVIEW_MAX_BYTES / 3);
  while (enc.encode(s).length > PREVIEW_MAX_BYTES - 200) s = s.slice(0, -1000);
  return `${s}\n\n…(미리보기는 여기까지 — 전체는 저장소 파일)`;
}

const dateStr = (v: unknown): string | null => (v instanceof Date ? v.toISOString().slice(0, 10) : typeof v === 'string' && v ? v : null);

/** 저장소 가이드 → 관리자 화면 목록(형식 오류·ID 없는 파일은 뺌 — 그런 글은 check-content가 빌드를 막는다) */
export function manifestRows(docs: GuideDoc[], readRaw: (absPath: string) => string = (p) => readFileSync(p, 'utf8')): ManifestRow[] {
  return docs
    .filter((d) => !d.parseError && d.id)
    .map((d) => {
      const raw = readRaw(d.absPath);
      return {
        guide_id: d.id,
        slug: d.slug,
        title: d.title,
        category: d.category,
        editorial_status: d.status,
        hands_on_test_status: d.testStatus,
        source_checked_at: d.sourceCheckedAt,
        content_updated_at: d.contentUpdatedAt,
        approved_by: typeof d.data.approved_by === 'string' ? d.data.approved_by : null,
        approved_at: dateStr(d.data.approved_at),
        content_hash: guideHash(d, raw),
        body: PREVIEW_STATUSES.has(d.status) ? preview(raw) : null,
      };
    })
    .sort((a, b) => a.guide_id.localeCompare(b.guide_id));
}

const sqlStr = (v: string | null) => (v === null ? 'NULL' : `'${v.replace(/'/g, "''")}'`);
const COLUMNS: (keyof ManifestRow)[] = [
  'guide_id',
  'slug',
  'title',
  'category',
  'editorial_status',
  'hands_on_test_status',
  'source_checked_at',
  'content_updated_at',
  'approved_by',
  'approved_at',
  'content_hash',
  'body',
];

/** 목록을 통째로 바꾸는 SQL(wrangler d1 execute --file). 승인 기록(publications)은 건드리지 않는다 */
export function manifestSql(rows: ManifestRow[], now = Date.now()): string {
  const lines = ['DELETE FROM guide_manifest;'];
  for (const r of rows)
    lines.push(`INSERT INTO guide_manifest (${COLUMNS.join(', ')}, synced_at) VALUES (${COLUMNS.map((c) => sqlStr(r[c])).join(', ')}, ${now});`);
  return lines.join('\n') + '\n';
}

/** D1에서 글별 마지막 결정을 읽는 SQL(게이트·publish:apply가 wrangler d1 execute --json으로 부름) */
export const LAST_DECISIONS_SQL =
  'SELECT p.guide_id, p.action, p.content_hash, p.at FROM publications p JOIN (SELECT guide_id, MAX(id) AS id FROM publications GROUP BY guide_id) l ON p.id = l.id';

export interface DecisionRow {
  guide_id: string;
  action: string;
  content_hash: string;
  at: number;
}
export const lastByGuide = (rows: DecisionRow[]): Map<string, LastDecision> =>
  new Map(rows.map((r) => [r.guide_id, { action: r.action as LastDecision['action'], hash: r.content_hash, at: Number(r.at) }]));

export interface GateResult {
  /** 빌드를 막는 글 */
  blocked: { id: string; status: string; gate: Gate }[];
  /** 승인됐지만 MDX가 아직 공개 상태가 아닌 글(publish:apply 대상) */
  pending: string[];
  /** 막지는 않지만 MDX 복사본이 D1과 다른 곳(publish:apply가 맞춤) */
  warnings: string[];
  /** 공개 상태이고 승인 기록과 맞는 글 */
  ok: string[];
}

/** 배포 게이트: 저장소의 공개(승인) 상태 글마다 그 내용 판의 유효한 승인 기록이 D1에 있는가 */
export function checkGate(rows: ManifestRow[], last: Map<string, LastDecision>, timeZone?: string): GateResult {
  const res: GateResult = { blocked: [], pending: [], warnings: [], ok: [] };
  for (const r of rows) {
    const l = last.get(r.guide_id) ?? null;
    const gate = guideGate(r.editorial_status, r.content_hash, l);
    if (gate.state === 'blocked') res.blocked.push({ id: r.guide_id, status: r.editorial_status, gate });
    else if (gate.state === 'approved-pending') res.pending.push(r.guide_id);
    else if (gate.state === 'ok' && l) {
      res.ok.push(r.guide_id);
      const day = projectDate(l.at, timeZone);
      if (r.approved_by !== ADMIN_LABEL) res.warnings.push(`${r.guide_id}: approved_by가 '${r.approved_by ?? ''}' — '${ADMIN_LABEL}'(역할 이름)로`);
      if (r.approved_at !== day) res.warnings.push(`${r.guide_id}: approved_at ${r.approved_at ?? '(없음)'} ≠ 승인 기록 ${day}`);
    }
  }
  return res;
}

/** MDX 머리말의 한 필드 값을 바꾸거나(있으면) editorial_status 다음 줄에 넣는다(없으면). 다른 줄은 그대로 */
function setField(raw: string, key: string, value: string): string {
  const eol = raw.includes('\r\n') ? '\r\n' : '\n';
  const lines = raw.split(/\r?\n/);
  const end = lines.indexOf('---', 1);
  if (lines[0].replace(BOM, '') !== '---' || end < 0) throw new Error('머리말(---)을 찾지 못함');
  const find = (k: string) => lines.findIndex((l, i) => i > 0 && i < end && l.startsWith(`${k}:`));
  const at = find(key);
  const line = `${key}: ${value}`;
  if (at >= 0) lines[at] = line;
  else {
    // 없으면 앞 필드(상태 → 승인자 → 승인일) 바로 뒤에 넣어 순서를 지킨다
    const before = WORKFLOW_KEYS.slice(0, WORKFLOW_KEYS.indexOf(key as (typeof WORKFLOW_KEYS)[number])).reverse();
    const anchor = before.map(find).find((i) => i >= 0) ?? -1;
    lines.splice(anchor >= 0 ? anchor + 1 : end, 0, line);
  }
  return lines.join(eol);
}

export interface ApplyChange {
  id: string;
  from: string;
  to: string;
  why: string;
}

/**
 * D1 결정을 MDX 복사본에 반영한다(publish:apply). 승인(내용 판 일치) → published·관리자·승인일, 승인 취소·반려(공개 중) → in_review로 내림.
 * 내용 해시에 들지 않는 필드만 바꾸므로 반영 뒤에도 같은 내용 판이다.
 */
export function applyDecision(raw: string, row: ManifestRow, last: LastDecision | null, timeZone?: string): { raw: string; change: ApplyChange | null } {
  if (!last) return { raw, change: null };
  const gate = guideGate(row.editorial_status, row.content_hash, last);
  const copyDiffers = row.editorial_status !== 'published' || row.approved_by !== ADMIN_LABEL || row.approved_at !== projectDate(last.at, timeZone);
  if (gate.state === 'approved-pending' || (gate.state === 'ok' && copyDiffers)) {
    let next = setField(raw, 'editorial_status', "'published'");
    next = setField(next, 'approved_by', `'${ADMIN_LABEL}'`);
    next = setField(next, 'approved_at', projectDate(last.at, timeZone));
    return { raw: next, change: { id: row.guide_id, from: row.editorial_status, to: 'published', why: '관리자 승인(D1)' } };
  }
  if (NEEDS_APPROVAL.has(row.editorial_status) && (last.action === 'revoke' || last.action === 'reject')) {
    let next = setField(raw, 'editorial_status', "'in_review'");
    next = setField(next, 'approved_by', 'null');
    next = setField(next, 'approved_at', 'null');
    return { raw: next, change: { id: row.guide_id, from: row.editorial_status, to: 'in_review', why: last.action === 'revoke' ? '승인 취소(D1)' : '반려(D1)' } };
  }
  return { raw, change: null };
}
