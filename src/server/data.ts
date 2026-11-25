// 내 정보·동기화·내보내기·계정 삭제(ADR-003 §4(a)(b)). 모든 쿼리는 세션에서 얻은 user.id로만 범위를 정한다
// (요청 본문·주소의 사용자 ID는 받지 않음 → 다른 계정의 데이터를 읽거나 바꿀 길이 없다).
// 보안 검토 반영: 계정 저장 상한(413)·쓰기 예산(429)(H-1), 바뀌었을 때만 전체를 돌려줌(sync_rev, M-2),
// items 형식 검사·프롬프트 일괄 삭제 차단(L-2), 모든 기기 로그아웃(L-3).
import { cleanFavorites, cleanProgress, cleanPrompts, cleanSync, limitError, mergeSync, type SyncData } from '../lib/syncData';
import type { Ctx } from './config';
import type { D1Database, D1PreparedStatement } from './d1';
import { BODY_LIMIT, HttpError, json, readJson } from './http';
import { withBudget } from './limits';
import { auditStmt, CLEAR_SESSION, publicUser, requireUser, type User } from './session';

type Kind = keyof SyncData;
const KINDS: Kind[] = ['favorites', 'progress', 'prompts'];
/** 한 요청으로 지울 수 있는 프롬프트 수(그 이상은 클라이언트 결함·악용으로 보고 거절, 검토 L-2) */
export const MAX_PROMPT_DELETES = 10;

export async function loadSync(db: D1Database, userId: string, kinds: Kind[] = KINDS): Promise<SyncData> {
  const out: SyncData = { favorites: [], progress: {}, prompts: [] };
  const q: Record<Kind, string> = {
    favorites: 'SELECT guide_id FROM favorites WHERE user_id = ? ORDER BY created_at, guide_id',
    progress: 'SELECT step_id FROM progress WHERE user_id = ?',
    prompts: 'SELECT id, title, tool, text, created_at FROM prompts WHERE user_id = ? ORDER BY created_at DESC',
  };
  const res = await db.batch(kinds.map((k) => db.prepare(q[k]).bind(userId)));
  kinds.forEach((k, i) => {
    const rows = res[i].results as Record<string, unknown>[];
    if (k === 'favorites') out.favorites = rows.map((r) => r.guide_id as string);
    if (k === 'progress') out.progress = Object.fromEntries(rows.map((r) => [r.step_id as string, true]));
    if (k === 'prompts')
      out.prompts = rows.map((r) => ({ id: r.id as string, title: r.title as string, tool: r.tool as string, text: r.text as string, createdAt: new Date(r.created_at as number).toISOString() }));
  });
  return out;
}

/** 저장된 값과 새 값의 차이만 쓴다(D1 일 쓰기 한도 절약). 바뀐 것이 없으면 빈 배열 → 쓰기 0행 */
function diffStatements(db: D1Database, userId: string, before: SyncData, after: SyncData, which: Kind[]): D1PreparedStatement[] {
  const now = Date.now();
  const st: D1PreparedStatement[] = [];
  if (which.includes('favorites')) {
    for (const g of before.favorites) if (!after.favorites.includes(g)) st.push(db.prepare('DELETE FROM favorites WHERE user_id = ? AND guide_id = ?').bind(userId, g));
    for (const g of after.favorites) if (!before.favorites.includes(g)) st.push(db.prepare('INSERT OR IGNORE INTO favorites (user_id, guide_id, created_at) VALUES (?, ?, ?)').bind(userId, g, now));
  }
  if (which.includes('progress')) {
    for (const s of Object.keys(before.progress)) if (!after.progress[s]) st.push(db.prepare('DELETE FROM progress WHERE user_id = ? AND step_id = ?').bind(userId, s));
    for (const s of Object.keys(after.progress)) if (!before.progress[s]) st.push(db.prepare('INSERT OR IGNORE INTO progress (user_id, step_id, done_at) VALUES (?, ?, ?)').bind(userId, s, now));
  }
  if (which.includes('prompts')) {
    const old = new Map(before.prompts.map((p) => [p.id, p]));
    const keep = new Set(after.prompts.map((p) => p.id));
    for (const p of before.prompts) if (!keep.has(p.id)) st.push(db.prepare('DELETE FROM prompts WHERE user_id = ? AND id = ?').bind(userId, p.id));
    for (const p of after.prompts) {
      const o = old.get(p.id);
      if (o && o.title === p.title && o.tool === p.tool && o.text === p.text) continue;
      st.push(
        db
          .prepare('INSERT INTO prompts (id, user_id, title, tool, text, created_at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, id) DO UPDATE SET title = excluded.title, tool = excluded.tool, text = excluded.text')
          .bind(p.id, userId, p.title, p.tool, p.text, Date.parse(p.createdAt) || now),
      );
    }
  }
  return st;
}

/**
 * 차이를 쓰고 새 판 번호를 돌려준다. 예산 = 차이 + 예약 2(계정·전체).
 * 계정·전체 예산을 한 문장 조건부 증가로 먼저 예약하고(재확인 R-1·R-3), 성공했을 때만 쓴다. 쓰기가 실패하면 예약을 돌려준다.
 */
async function writeDiff(db: D1Database, ctx: Ctx, user: User, st: D1PreparedStatement[]): Promise<number> {
  if (!st.length) return user.sync_rev;
  const rows = st.length + 2;
  await withBudget(db, ctx.cfg, async (b) => {
    await b.user(user.id, rows, true);
    await b.usage('data_writes', rows);
    await db.batch(st);
  });
  return user.sync_rev + 1;
}

const limitCheck = (d: Partial<SyncData>) => {
  const code = limitError(d);
  if (code) throw new HttpError(413, code);
};

/**
 * 페이지를 열 때마다 부른다. ?rev=판번호가 지금 판과 같으면 내용 없이 unchanged(대부분의 경우 — 읽기·직렬화 거의 없음, 검토 M-2).
 */
export async function getSync(ctx: Ctx): Promise<Response> {
  const user = await requireUser(ctx.db, ctx.request);
  const rev = new URL(ctx.request.url).searchParams.get('rev');
  const head = { user: publicUser(user), rev: user.sync_rev };
  if (rev !== null && Number(rev) === user.sync_rev) return json({ ...head, unchanged: true });
  return json({ ...head, ...(await loadSync(ctx.db, user.id)) });
}

/** 로그인 직후 한 번: 이 브라우저 기록과 서버 기록을 합친 결과를 저장하고 돌려준다 */
export async function mergeLocal(ctx: Ctx): Promise<Response> {
  const user = await requireUser(ctx.db, ctx.request);
  const local = cleanSync(await readJson(ctx.request, BODY_LIMIT.sync));
  const server = await loadSync(ctx.db, user.id);
  const merged = mergeSync(server, local);
  limitCheck(merged);
  const rev = await writeDiff(ctx.db, ctx, user, diffStatements(ctx.db, user.id, server, merged, KINDS));
  return json({ user: publicUser(user), rev, ...merged });
}

/** 한 종류를 통째로 바꾼다(이 브라우저에서 고친 결과). 차이만 기록, 바뀐 것이 없으면 쓰지 않음 */
export async function putKind(ctx: Ctx, kind: Kind): Promise<Response> {
  const user = await requireUser(ctx.db, ctx.request);
  const body = await readJson<{ items?: unknown }>(ctx.request, BODY_LIMIT.sync);
  const items = body.items;
  // 형식이 틀리면 지우지 않고 거절(검토 L-2: {}·문자열로 그 종류 전체가 지워지던 문제)
  const okShape = kind === 'progress' ? !!items && typeof items === 'object' && !Array.isArray(items) : Array.isArray(items);
  if (!okShape) throw new HttpError(400, 'bad-items');
  const after: Partial<SyncData> =
    kind === 'favorites' ? { favorites: cleanFavorites(items) } : kind === 'progress' ? { progress: cleanProgress(items) } : { prompts: cleanPrompts(items) };
  limitCheck(after);
  const before = await loadSync(ctx.db, user.id, [kind]);
  const next: SyncData = { ...before, ...after };
  if (kind === 'prompts') {
    const keep = new Set(next.prompts.map((p) => p.id));
    if (before.prompts.filter((p) => !keep.has(p.id)).length > MAX_PROMPT_DELETES) throw new HttpError(409, 'bulk-delete-blocked');
  }
  const rev = await writeDiff(ctx.db, ctx, user, diffStatements(ctx.db, user.id, before, next, [kind]));
  return json({ ok: true, prev: user.sync_rev, rev, [kind]: next[kind] });
}

export async function exportMe(ctx: Ctx): Promise<Response> {
  const user = await requireUser(ctx.db, ctx.request);
  const data = await loadSync(ctx.db, user.id);
  const creds = await ctx.db.prepare('SELECT created_at, last_used_at FROM credentials WHERE user_id = ?').bind(user.id).all<{ created_at: number; last_used_at: number | null }>();
  return json(
    {
      exported_at: new Date().toISOString(),
      scope: 'server-account',
      account: { ...publicUser(user), passkeys: creds.results.length },
      data,
    },
    200,
    { 'content-disposition': 'attachment; filename="cxg-account-export.json"' },
  );
}

/**
 * 계정 삭제: 개인 데이터·패스키·세션을 모두 지운다. 감사 기록(가입·로그인·모든 기기 로그아웃·계정 삭제의 시각과 계정 ID)은
 * 지우지 않고 보관 기간(기본 1년, AUDIT_RETENTION_DAYS) 동안 남겼다가 정기 정리(maintenance.ts)가 지운다 — /privacy/ 안내와 같다.
 */
export async function deleteMe(ctx: Ctx): Promise<Response> {
  const { db } = ctx;
  const user = await requireUser(db, ctx.request);
  await db.batch([
    db.prepare('DELETE FROM favorites WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM progress WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM prompts WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM sessions WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM credentials WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM users WHERE id = ?').bind(user.id),
    auditStmt(db, user.id, 'delete-account'),
  ]);
  return json({ ok: true }, 200, { 'set-cookie': CLEAR_SESSION });
}

/** 모든 기기에서 로그아웃(검토 L-3: 기기를 잃어버렸을 때 계정 삭제 말고 대처 수단) */
export async function logoutAll(ctx: Ctx): Promise<Response> {
  const { db } = ctx;
  const user = await requireUser(db, ctx.request);
  await db.batch([db.prepare('DELETE FROM sessions WHERE user_id = ?').bind(user.id), auditStmt(db, user.id, 'logout-all')]);
  return json({ ok: true }, 200, { 'set-cookie': CLEAR_SESSION });
}
