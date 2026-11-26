// 공개 승인 파이프라인(Node 전용, ADR-003 §8 단계 3): 내용 판 해시, 관리자 화면용 목록(SQL), 배포 게이트, 게이트 통과 기록, MDX 승인 필드 반영.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync, lstatSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { ADMIN_LABEL, expectedCopy, guideGate, NEEDS_APPROVAL, type Gate, type LastDecision } from '../publishRules.ts';
import { classifyTarget, evidenceTokens, extractRefs, resolveEvidencePath, resolveRefPath } from './evidence.ts';
import { isReviewOrLater, type GuideDoc } from './guideDoc.ts';

/** 승인·공개 과정에서 바뀌는 머리말 필드 — 내용 해시에서 뺀다(승인한 뒤 이 필드만 바꿔도 같은 내용 판). 대신 게이트가 승인 기록과 같은지 확인한다 */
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

export interface HashEnv {
  /** 저장소 루트(파일 목록의 상대 경로 기준, 저장소 밖 참조 거절) */
  repoRoot: string;
  /** public 폴더(공개 정적 파일, '/…' 경로의 기준) */
  publicDir: string;
  /**
   * git이 추적하는 파일(저장소 기준 슬래시 경로). 있으면 이 파일만 내용 판에 넣는다 — 실습을 돌려 생긴 __pycache__ 같은
   * 추적하지 않는 파일 때문에 판이 바뀌지 않게(관리자 보안 재확인 R-1). null이면(git 저장소가 아님) 링크를 따르지 않고 모두 넣는다.
   */
  tracked: Set<string> | null;
}

/** git ls-files -z(저장소 루트 기준). git이 없거나 저장소가 아니면 null */
export function gitTracked(repoRoot: string): Set<string> | null {
  const r = spawnSync('git', ['ls-files', '-z'], { cwd: repoRoot, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (r.status !== 0) return null;
  return new Set(r.stdout.split('\0').filter(Boolean));
}

export const defaultHashEnv = (repoRoot = '.'): HashEnv => ({ repoRoot: resolve(repoRoot), publicDir: resolve(repoRoot, 'public'), tracked: gitTracked(resolve(repoRoot)) });

export interface HashedFile {
  /** 저장소 기준 상대 경로(슬래시) */
  path: string;
  /** 파일 바이트의 sha256, 없으면 'missing'(검토 전 글만 — 검토 이상 글은 오류로 멈춤) */
  sha: string;
}

/** git이 없을 때의 폴더 훑기: 심볼릭 링크·디렉터리 연결(junction)은 따라가지 않는다(저장소 밖을 가리킬 수 있음, R-1 덧붙임) */
function walk(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((n) => {
      const p = join(dir, n);
      const st = lstatSync(p);
      if (st.isSymbolicLink()) return [];
      return st.isDirectory() ? walk(p) : st.isFile() ? [p] : [];
    });
}

/**
 * 내용 판에 드는 파일(관리자 보안 검토 M-1): 글이 공개 화면에서 쓰거나 독자가 따라 하는 저장소 파일 전부.
 *  - 본문의 로컬 이미지(마크다운·<img>, media에 없는 모식도 포함)·링크·MDX import 대상 — 상대 경로와 public('/…') 경로
 *  - frontmatter media[].src(같은 경로 해석, ?·# 꼬리 제거)
 *  - 실습 증거(hands_on_test_evidence)에 적은 파일 경로
 *  - 실습 자료 폴더 docs/practice/<글 ID>/ 아래 파일(본문이 코드 표기로만 가리켜도)
 * 경로는 콘텐츠 검사(evidence.ts)와 같은 규칙으로 푼다. 저장소 밖이면 오류, 없는 파일은 검토 이상 글이면 오류(콘텐츠 검사도 막음).
 * git이 추적하는 파일만 넣는다(R-1): 추적하지 않는 파일은 판에서 빼고 untracked로 알린다(배포는 커밋 안 한 변경이 있으면 어차피 멈춤).
 */
export function hashedFiles(
  doc: Pick<GuideDoc, 'absPath' | 'body' | 'media' | 'evidence' | 'id' | 'status'>,
  env: HashEnv,
): { files: HashedFile[]; untracked: string[] } {
  const guideDir = dirname(doc.absPath);
  const abs = new Set<string>();
  const rel = (p: string) => relative(env.repoRoot, p).split(sep).join('/');
  const add = (p: string, what: string) => {
    const r = relative(env.repoRoot, p);
    if (r === '' || r.startsWith('..') || isAbsolute(r)) throw new Error(`${doc.id}: ${what}이(가) 저장소 밖을 가리킵니다: ${p}`);
    abs.add(p);
  };
  for (const r of extractRefs(doc.body)) {
    const type = classifyTarget(r.target);
    if (type === 'skip' || type === 'site' || type === 'guide' || type === 'external') continue;
    add(resolveRefPath(r.target, type, guideDir, env.publicDir), `본문 ${r.kind}(${r.target})`);
  }
  for (const m of doc.media) {
    const type = classifyTarget(m.src);
    if (type === 'skip' || type === 'external' || type === 'site' || type === 'guide') continue;
    add(resolveRefPath(m.src, type, guideDir, env.publicDir), `media(${m.src})`);
  }
  for (const e of doc.evidence) for (const p of evidenceTokens(e).paths) add(resolveEvidencePath(p, guideDir, env.publicDir, env.repoRoot), `실습 증거(${p})`);
  const untracked = new Set<string>();
  if (doc.id) {
    const prefix = `docs/practice/${doc.id}/`;
    if (env.tracked) {
      // 추적 목록에서 고른다 — 폴더를 훑지 않으므로 캐시·연결은 애초에 들어오지 않는다
      for (const t of env.tracked) if (t.startsWith(prefix)) abs.add(join(env.repoRoot, ...t.split('/')));
      const dir = join(env.repoRoot, 'docs', 'practice', doc.id);
      if (existsSync(dir) && lstatSync(dir).isDirectory()) for (const p of walk(dir)) if (!env.tracked.has(rel(p))) untracked.add(rel(p));
    } else {
      const dir = join(env.repoRoot, 'docs', 'practice', doc.id);
      if (existsSync(dir) && lstatSync(dir).isDirectory()) for (const p of walk(dir)) abs.add(p);
    }
  }

  const strict = isReviewOrLater(doc.status);
  const files: HashedFile[] = [];
  for (const p of abs) {
    const path = rel(p);
    if (!(existsSync(p) && statSync(p).isFile())) {
      if (strict) throw new Error(`${doc.id}: 내용 판에 넣을 파일이 없습니다: ${path} — 경로를 고치거나 파일을 추가하세요(콘텐츠 검사도 막음)`);
      files.push({ path, sha: 'missing' });
      continue;
    }
    if (env.tracked && !env.tracked.has(path)) {
      untracked.add(path);
      continue;
    }
    files.push({ path, sha: sha256(readFileSync(p)) });
  }
  return {
    files: files.filter((f, i, all) => all.findIndex((x) => x.path === f.path) === i).sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0)),
    untracked: [...untracked].sort(),
  };
}

/** 글의 내용 판 해시: 원문(작업 상태 3필드 제외) + hashedFiles의 경로·바이트. 승인은 이 해시에 묶인다 */
export function contentVersion(
  doc: Parameters<typeof hashedFiles>[0],
  raw: string,
  env: HashEnv = defaultHashEnv(),
): { hash: string; files: HashedFile[]; untracked: string[] } {
  const { files, untracked } = hashedFiles(doc, env);
  return { hash: sha256([`source:${sha256(hashSource(raw))}`, ...files.map((f) => `${f.path}:${f.sha}`)].join('\n')), files, untracked };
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
  /** 내용 판에 든 파일 목록 JSON([{path, sha}]) — 관리자 상세 화면에 보임(L-2) */
  hashed_files: string;
  body: string | null;
  /** 검토용 원문으로 보이는 바이트 / 원문 전체 바이트(잘렸으면 비율이 100% 미만, L-2) */
  preview_bytes: number | null;
  source_bytes: number;
  /** 내용 판에서 뺀, git이 추적하지 않는 파일(경고용 — D1에는 올리지 않음, R-1) */
  untracked?: string[];
}

/**
 * SQL 문자열 값. wrangler는 SQL 파일에 'BEGIN TRANSACTION'이 있으면 첫 'BEGIN TRANSACTION;'·'COMMIT;'를 문자열 안에서도 지운다
 * (wrangler 4.168.0 trimSqlQuery, 관리자 보안 검토 L-1) → 그 낱말을 '…BEGIN' || ' TRANSACTION…'처럼 나눠 넣어 원문이 바뀌지 않게 한다.
 */
export function sqlStr(v: string | null): string {
  if (v === null) return 'NULL';
  const body = v
    .replace(/'/g, "''")
    .replace(/(BEGIN)(\s+TRANSACTION)/gi, "$1' || '$2")
    .replace(/(COMMIT)(\s*;)/gi, "$1' || '$2");
  return `'${body}'`;
}

/** 검토용 원문은 공개 전 글만(검토 중·승인됨). D1 SQL 한 문장 상한(100,000바이트) 안에 들게 '이스케이프한 뒤 바이트'로 자른다(L-2) */
const PREVIEW_STATUSES = new Set(['in_review', 'approved']);
export const PREVIEW_MAX_BYTES = 60_000;
const utf8 = (s: string) => new TextEncoder().encode(s).length;
export function preview(raw: string): { body: string; bytes: number } {
  if (utf8(sqlStr(raw)) <= PREVIEW_MAX_BYTES) return { body: raw, bytes: utf8(raw) };
  // 이스케이프 뒤 크기가 상한 안에 드는 가장 긴 앞부분(이분 탐색)
  let lo = 0;
  let hi = raw.length;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (utf8(sqlStr(raw.slice(0, mid))) <= PREVIEW_MAX_BYTES - 300) lo = mid;
    else hi = mid - 1;
  }
  const head = raw.slice(0, lo);
  return { body: `${head}\n\n…(미리보기는 여기까지 — 나머지는 저장소 파일에서 확인)`, bytes: utf8(head) };
}

const dateStr = (v: unknown): string | null => (v instanceof Date ? v.toISOString().slice(0, 10) : typeof v === 'string' && v ? v : null);

/** 저장소 가이드 → 관리자 화면 목록(형식 오류·ID 없는 파일은 뺌 — 그런 글은 check-content가 빌드를 막는다) */
export function manifestRows(docs: GuideDoc[], readRaw: (absPath: string) => string = (p) => readFileSync(p, 'utf8'), env: HashEnv = defaultHashEnv()): ManifestRow[] {
  return docs
    .filter((d) => !d.parseError && d.id)
    .map((d) => {
      const raw = readRaw(d.absPath);
      const v = contentVersion(d, raw, env);
      const p = PREVIEW_STATUSES.has(d.status) ? preview(raw) : null;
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
        content_hash: v.hash,
        hashed_files: JSON.stringify(v.files.map((f) => ({ path: f.path, sha: f.sha.slice(0, 12) }))),
        body: p?.body ?? null,
        preview_bytes: p?.bytes ?? null,
        source_bytes: utf8(raw),
        untracked: v.untracked,
      };
    })
    .sort((a, b) => a.guide_id.localeCompare(b.guide_id));
}

const TEXT_COLUMNS = [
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
  'hashed_files',
  'body',
] as const;

/** 목록 SQL. replace(기본): 목록을 통째로 바꿈(wrangler d1 execute --file). 승인 기록(publications)은 건드리지 않는다 */
export function manifestSql(rows: ManifestRow[], now = Date.now(), { replace = true } = {}): string {
  const lines = replace ? ['DELETE FROM guide_manifest;'] : [];
  for (const r of rows) {
    const values = [...TEXT_COLUMNS.map((c) => sqlStr(r[c])), r.preview_bytes === null ? 'NULL' : String(r.preview_bytes), String(r.source_bytes), String(now)];
    lines.push(`INSERT OR REPLACE INTO guide_manifest (${TEXT_COLUMNS.join(', ')}, preview_bytes, source_bytes, synced_at) VALUES (${values.join(', ')});`);
  }
  return lines.join('\n') + '\n';
}

/** 올린 목록을 되읽는 SQL과 비교(L-1: 원격 가져오기가 원문을 바꿨으면 멈추게) */
export const MANIFEST_READBACK_SQL = 'SELECT guide_id, content_hash, hashed_files, body FROM guide_manifest ORDER BY guide_id';
export function manifestMismatch(sent: ManifestRow[], got: { guide_id: string; content_hash: string; hashed_files: string; body: string | null }[]): string[] {
  const byId = new Map(got.map((g) => [g.guide_id, g]));
  const out: string[] = [];
  for (const r of sent) {
    const g = byId.get(r.guide_id);
    if (!g) out.push(`${r.guide_id}: 올린 목록에 없음`);
    else if (g.content_hash !== r.content_hash || g.hashed_files !== r.hashed_files || (g.body ?? null) !== (r.body ?? null)) out.push(`${r.guide_id}: 올린 값이 보낸 값과 다름`);
  }
  if (got.length !== sent.length) out.push(`행 수 ${got.length} ≠ 보낸 ${sent.length}`);
  return out;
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
  /** 공개 상태이고 승인 기록·복사본과 맞는 글 */
  ok: string[];
}

/** 배포 게이트: 저장소의 공개(승인) 상태 글마다 그 내용 판의 유효한 승인 기록이 있고, 공개 화면의 승인 표시가 그 기록과 같은가 */
export function checkGate(rows: ManifestRow[], last: Map<string, LastDecision>, timeZone?: string): GateResult {
  const res: GateResult = { blocked: [], pending: [], ok: [] };
  for (const r of rows) {
    const gate = guideGate(r.editorial_status, r.content_hash, last.get(r.guide_id) ?? null, { approvedBy: r.approved_by, approvedAt: r.approved_at }, timeZone);
    if (gate.state === 'blocked') res.blocked.push({ id: r.guide_id, status: r.editorial_status, gate });
    else if (gate.state === 'approved-pending') res.pending.push(r.guide_id);
    else if (gate.state === 'ok') res.ok.push(r.guide_id);
  }
  return res;
}

/**
 * 게이트 통과 기록(관리자 보안 검토 M-2·L-6): npm run deploy가 게이트를 통과하면 공개될 글(ID → 내용 판)을 남기고,
 * 배포 빌드(build-worker --deploy·build:deploy)의 check-publish-gate가 '지금 빌드할 공개 글'과 같은지 대조한다.
 * 그래서 게이트를 거치지 않은 배포 빌드, 다른 글 폴더(GUIDES_DIR)로 만든 빌드, 게이트 뒤 바뀐 글은 빌드가 실패한다.
 */
export interface GateRecord {
  at: number;
  target: string;
  guidesDir: string;
  guides: Record<string, string>;
}
export const GATE_RECORD_MAX_AGE_MS = 60 * 60 * 1000;
export const publicHashes = (rows: ManifestRow[]): Record<string, string> =>
  Object.fromEntries(rows.filter((r) => NEEDS_APPROVAL.has(r.editorial_status)).map((r) => [r.guide_id, r.content_hash]));

export function gateRecordProblems(record: GateRecord | null, rows: ManifestRow[], guidesDir: string, now = Date.now()): string[] {
  if (!record) return ['게이트 통과 기록이 없습니다 — 배포 빌드는 npm run deploy(또는 npm run publish:gate -- --remote --record) 뒤에만'];
  const out: string[] = [];
  if (record.target !== 'remote') out.push(`게이트 통과 기록이 운영 D1 기준이 아님(${record.target})`);
  if (now - record.at > GATE_RECORD_MAX_AGE_MS || record.at > now + 60_000) out.push(`게이트 통과 기록이 오래됨(${new Date(record.at).toISOString()}) — 게이트를 다시`);
  if (resolve(record.guidesDir) !== resolve(guidesDir)) out.push(`글 폴더가 다름: 게이트 ${record.guidesDir} ≠ 빌드 ${guidesDir}(GUIDES_DIR 확인)`);
  const now_ = publicHashes(rows);
  for (const [id, h] of Object.entries(now_)) {
    if (!(id in record.guides)) out.push(`${id}: 게이트가 보지 않은 공개 글`);
    else if (record.guides[id] !== h) out.push(`${id}: 게이트 뒤 내용이 바뀜`);
  }
  for (const id of Object.keys(record.guides)) if (!(id in now_)) out.push(`${id}: 게이트 때는 공개였는데 지금은 아님`);
  return out;
}

/** MDX 머리말의 한 필드 값을 바꾸거나(있으면) 앞 필드 뒤에 넣는다(없으면). 다른 줄은 그대로 */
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
  const status = row.editorial_status;
  if (last.action === 'approve' && last.hash === row.content_hash && (status === 'in_review' || NEEDS_APPROVAL.has(status))) {
    const want = expectedCopy(last, timeZone);
    if (status === 'published' && row.approved_by === want.approvedBy && row.approved_at === want.approvedAt) return { raw, change: null };
    let next = setField(raw, 'editorial_status', "'published'");
    next = setField(next, 'approved_by', `'${ADMIN_LABEL}'`);
    next = setField(next, 'approved_at', want.approvedAt ?? '');
    return { raw: next, change: { id: row.guide_id, from: status, to: 'published', why: '관리자 승인(D1)' } };
  }
  if (NEEDS_APPROVAL.has(status) && (last.action === 'revoke' || last.action === 'reject')) {
    let next = setField(raw, 'editorial_status', "'in_review'");
    next = setField(next, 'approved_by', 'null');
    next = setField(next, 'approved_at', 'null');
    return { raw: next, change: { id: row.guide_id, from: status, to: 'in_review', why: last.action === 'revoke' ? '승인 취소(D1)' : '반려(D1)' } };
  }
  return { raw, change: null };
}
