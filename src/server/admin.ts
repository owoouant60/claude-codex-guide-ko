// 관리자 워크플로(ADR-003 §8 단계 3): 가이드 목록·검토용 원문·승인/반려/승인 취소, 감사 로그.
// 모든 경로는 서버가 세션 → users.role = 'admin'을 확인한다(브라우저 값 무시). 상태 변경은 api.ts가 같은 출처 + JSON만 받는다.
// 결정은 publications(추가만)와 audit_log에 한 묶음으로 기록한다. 공개 반영은 운영자 PC의 npm run deploy(게이트가 이 기록과 저장소 MDX를 대조).
import { decisionError, DECISIONS, guideGate, REASON_MAX, type Decision, type LastDecision } from '../lib/publishRules';
import type { Ctx } from './config';
import { BODY_LIMIT, HttpError, json, readJson } from './http';
import { utcDay, withBudget } from './limits';
import { auditStmt, requireAdmin } from './session';

const GUIDE_ID = /^(SW|AU|DA|AI|EN|IN|AD|CR)-\d{3}$/;
const HASH = /^[0-9a-f]{64}$/;

interface ManifestRow {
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
  has_preview: number;
  preview_bytes: number | null;
  source_bytes: number;
  synced_at: number;
}
interface PublicationRow {
  guide_id: string;
  action: Decision;
  content_hash: string;
  actor_name: string;
  reason: string | null;
  at: number;
}

const decisionOut = (p: PublicationRow) => ({ action: p.action, hash: p.content_hash, by: p.actor_name, reason: p.reason, at: p.at });
const lastOf = (p: PublicationRow | undefined): LastDecision | null => (p ? { action: p.action, hash: p.content_hash, at: p.at } : null);

const LAST_SQL =
  'SELECT p.guide_id, p.action, p.content_hash, p.actor_name, p.reason, p.at FROM publications p JOIN (SELECT guide_id, MAX(id) AS id FROM publications GROUP BY guide_id) l ON p.id = l.id';

function guideOut(m: ManifestRow, last: PublicationRow | undefined) {
  return {
    id: m.guide_id,
    slug: m.slug,
    title: m.title,
    category: m.category,
    status: m.editorial_status,
    handsOn: m.hands_on_test_status,
    sourceCheckedAt: m.source_checked_at,
    contentUpdatedAt: m.content_updated_at,
    approvedBy: m.approved_by,
    approvedAt: m.approved_at,
    hash: m.content_hash,
    hasPreview: m.has_preview === 1,
    // 미리보기가 원문의 몇 %인지(잘렸으면 100 미만 — 승인 확인 화면에 알림, 관리자 보안 검토 L-2)
    previewPercent: m.preview_bytes === null || !m.source_bytes ? null : Math.min(100, Math.floor((m.preview_bytes / m.source_bytes) * 100)),
    last: last ? decisionOut(last) : null,
    gate: guideGate(m.editorial_status, m.content_hash, lastOf(last), { approvedBy: m.approved_by, approvedAt: m.approved_at }),
  };
}

const MANIFEST_COLS =
  'guide_id, slug, title, category, editorial_status, hands_on_test_status, source_checked_at, content_updated_at, approved_by, approved_at, content_hash, body IS NOT NULL AS has_preview, preview_bytes, source_bytes, synced_at';

/** GET /api/admin/guides — 저장소 가이드 목록(마지막 배포 때 올린 것) + 글별 마지막 결정 + 공개 판정 */
export async function listGuides({ db, request }: Ctx): Promise<Response> {
  await requireAdmin(db, request);
  const [m, p] = await db.batch([db.prepare(`SELECT ${MANIFEST_COLS} FROM guide_manifest ORDER BY guide_id`), db.prepare(LAST_SQL)]);
  const last = new Map((p.results as unknown as PublicationRow[]).map((r) => [r.guide_id, r]));
  const rows = m.results as unknown as ManifestRow[];
  return json({ syncedAt: rows.reduce((t, r) => Math.max(t, r.synced_at), 0) || null, guides: rows.map((r) => guideOut(r, last.get(r.guide_id))) });
}

/** GET /api/admin/guides/detail?id= — 검토용 원문(공개 전 글만), 내용 판에 든 파일 목록, 결정 이력 */
export async function guideDetail({ db, request }: Ctx): Promise<Response> {
  await requireAdmin(db, request);
  const id = new URL(request.url).searchParams.get('id') ?? '';
  if (!GUIDE_ID.test(id)) throw new HttpError(400, 'bad-guide-id');
  const [m, h] = await db.batch([
    db.prepare(`SELECT ${MANIFEST_COLS}, body, hashed_files FROM guide_manifest WHERE guide_id = ?`).bind(id),
    db.prepare('SELECT guide_id, action, content_hash, actor_name, reason, at FROM publications WHERE guide_id = ? ORDER BY id DESC LIMIT 50').bind(id),
  ]);
  const row = m.results[0] as unknown as (ManifestRow & { body: string | null; hashed_files: string }) | undefined;
  if (!row) throw new HttpError(404, 'unknown-guide');
  const history = h.results as unknown as PublicationRow[];
  let files: { path: string; sha: string }[];
  try {
    files = JSON.parse(row.hashed_files);
  } catch {
    files = [];
  }
  return json({ guide: guideOut(row, history[0]), body: row.body, files, history: history.map(decisionOut) });
}

/**
 * POST /api/admin/guides/decision {guideId, action: approve|reject|revoke, hash, reason?}
 * hash는 관리자가 본 내용 판 — 그 사이 목록이 바뀌었으면(새 배포) 409로 다시 보게 한다. 반려·승인 취소는 사유 필수.
 */
export async function decide(ctx: Ctx): Promise<Response> {
  const { db, request, cfg } = ctx;
  const admin = await requireAdmin(db, request);
  const body = await readJson<{ guideId?: unknown; action?: unknown; hash?: unknown; reason?: unknown }>(request, BODY_LIMIT.auth);
  const guideId = typeof body.guideId === 'string' ? body.guideId : '';
  const action = DECISIONS.find((a) => a === body.action);
  const hash = typeof body.hash === 'string' ? body.hash : '';
  if (!GUIDE_ID.test(guideId) || !action || !HASH.test(hash)) throw new HttpError(400, 'bad-request');
  const reason = typeof body.reason === 'string' ? body.reason.replace(/\s+/g, ' ').trim() : '';
  if (action !== 'approve' && !reason) throw new HttpError(400, 'reason-required');
  if (reason.length > REASON_MAX) throw new HttpError(400, 'reason-too-long');

  const [m, p] = await db.batch([
    db.prepare('SELECT editorial_status, content_hash, approved_by, approved_at FROM guide_manifest WHERE guide_id = ?').bind(guideId),
    db.prepare('SELECT guide_id, action, content_hash, actor_name, reason, at FROM publications WHERE guide_id = ? ORDER BY id DESC LIMIT 1').bind(guideId),
  ]);
  const row = m.results[0] as { editorial_status: string; content_hash: string; approved_by: string | null; approved_at: string | null } | undefined;
  if (!row) throw new HttpError(404, 'unknown-guide');
  if (row.content_hash !== hash) throw new HttpError(409, 'stale-content');
  const prev = p.results[0] as unknown as PublicationRow | undefined;
  const err = decisionError(action, row.editorial_status, hash, lastOf(prev));
  if (err) throw new HttpError(409, err);

  const at = Date.now();
  await withBudget(db, cfg, async (b) => {
    // 계정 하루 쓰기 예산과 사이트 전체 예산을 둘 다(다른 쓰기와 같은 규칙, 관리자 보안 검토 L-5)
    await b.user(admin.id, 2);
    await b.usage('data_writes', 2);
    await db.batch([
      db
        .prepare('INSERT INTO publications (guide_id, action, content_hash, actor_id, actor_name, reason, at) VALUES (?, ?, ?, ?, ?, ?, ?)')
        .bind(guideId, action, hash, admin.id, admin.display_name, action === 'approve' ? null : reason, at),
      auditStmt(db, admin.id, `guide-${action}`, guideId),
    ]);
  });
  const last: PublicationRow = { guide_id: guideId, action, content_hash: hash, actor_name: admin.display_name, reason: action === 'approve' ? null : reason, at };
  return json({ ok: true, last: decisionOut(last), gate: guideGate(row.editorial_status, hash, lastOf(last), { approvedBy: row.approved_by, approvedAt: row.approved_at }) });
}

/**
 * Cloudflare 무료 한도(D1, 확인일 2026-11-26 — https://developers.cloudflare.com/d1/platform/limits/ 11-20 수정본):
 * DB당 500 MB, 하루 쓰기 10만 행·읽기 500만 행(UTC 0시 초기화). 넘으면 그날 쿼리 오류(과금 없음, 결제 수단 미등록).
 */
const D1_FREE = { bytes: 500 * 1024 * 1024, writesPerDay: 100_000 } as const;
const WARN_AT = 0.8;
const item = (key: string, label: string, value: number | null, limit: number) => {
  const ratio = value === null || limit <= 0 ? null : value / limit;
  return { key, label, value, limit, ratio, warn: ratio !== null && ratio >= WARN_AT };
};

/**
 * GET /api/admin/usage — 오늘 사용량과 상한 대비 비율(80% 경보). 싼 쿼리만(일별 합계·계정 수) — 표별 행 수는 /usage/tables(따로, 읽기 많음).
 * 앱이 센 값이다: D1의 실제 쓰기 행(색인·정리 작업 포함)과 Workers 요청 수는 Cloudflare 대시보드에서만 보인다.
 */
export async function usage({ db, request, cfg }: Ctx): Promise<Response> {
  await requireAdmin(db, request);
  const today = utcDay();
  const since = utcDay(Date.now() - 6 * 864e5);
  const [u, d, ip] = await db.batch([
    db.prepare('SELECT COUNT(*) AS n FROM users'),
    db.prepare("SELECT day, kind, n FROM usage_daily WHERE day >= ? AND kind IN ('signup', 'data_writes', 'auth_writes') ORDER BY day DESC").bind(since),
    db.prepare("SELECT COUNT(*) AS places, COALESCE(MAX(n), 0) AS top FROM usage_daily WHERE day = ? AND kind LIKE 'signup-ip:%'").bind(today),
  ]);
  const rows = d.results as { day: string; kind: string; n: number }[];
  const on = (kind: string) => rows.find((r) => r.day === today && r.kind === kind)?.n ?? 0;
  const ipRow = ip.results[0] as { places: number; top: number };
  const users = (u.results[0] as { n: number }).n;
  const size = u.meta?.size_after ?? null;
  const days = [...new Set(rows.map((r) => r.day))];
  return json({
    day: today,
    items: [
      item('signup', '오늘 새 가입', on('signup'), cfg.maxSignupsPerDay),
      item('users', '전체 계정', users, cfg.maxUsers),
      item('signup-ip', `오늘 한 곳(IP)에서 가장 많은 가입 (${ipRow.places}곳)`, ipRow.top, cfg.maxSignupsPerIpPerDay),
      item('data_writes', '오늘 동기화 쓰기(행)', on('data_writes'), cfg.dataWritesPerDay),
      item('auth_writes', '오늘 가입·로그인 쓰기(행)', on('auth_writes'), cfg.authWritesPerDay),
      item('d1_writes', '오늘 앱이 센 D1 쓰기 합계 / 무료 하루 한도', on('data_writes') + on('auth_writes'), D1_FREE.writesPerDay),
      item('d1_size', 'D1 크기(바이트) / 무료 DB당 한도', size, D1_FREE.bytes),
    ],
    history: days.map((day) => ({ day, ...Object.fromEntries(['signup', 'data_writes', 'auth_writes'].map((k) => [k, rows.find((r) => r.day === day && r.kind === k)?.n ?? 0])) })),
    warnAt: WARN_AT,
  });
}

const COUNT_TABLES = ['users', 'credentials', 'sessions', 'favorites', 'progress', 'prompts', 'audit_log', 'usage_daily', 'used_challenges', 'publications', 'guide_manifest'];

/** GET /api/admin/usage/tables — 표별 행 수(누를 때만: 행 수만큼 D1 읽기 한도를 쓴다 — 읽은 행 수를 함께 알림) */
export async function usageTables({ db, request }: Ctx): Promise<Response> {
  await requireAdmin(db, request);
  const r = await db.prepare(`SELECT ${COUNT_TABLES.map((t) => `(SELECT COUNT(*) FROM ${t}) AS ${t}`).join(', ')}`).all();
  return json({ counts: r.results[0], rowsRead: r.meta?.rows_read ?? null, sizeBytes: r.meta?.size_after ?? null });
}

/** GET /api/admin/audit — 최근 감사 기록 100건(고치거나 지우는 API 없음) */
export async function auditLog({ db, request }: Ctx): Promise<Response> {
  await requireAdmin(db, request);
  const r = await db.prepare('SELECT id, actor_id, action, target, at FROM audit_log ORDER BY id DESC LIMIT 100').all();
  return json({ audit: r.results });
}
