// 내 정보·동기화·내보내기·계정 삭제(ADR-003 §4(a)(b)). 모든 쿼리는 세션에서 얻은 user.id로만 범위를 정한다
// (요청 본문·주소의 사용자 ID는 받지 않음 → 다른 계정의 데이터를 읽거나 바꿀 길이 없다).
import { cleanFavorites, cleanProgress, cleanPrompts, cleanSync, mergeSync, type SyncData, type SyncPrompt } from '../lib/syncData';
import type { D1Database, D1PreparedStatement } from './d1';
import { json, readJson } from './http';
import { audit, CLEAR_SESSION, type User } from './session';

export async function loadSync(db: D1Database, userId: string): Promise<SyncData> {
  const [f, p, q] = await db.batch([
    db.prepare('SELECT guide_id FROM favorites WHERE user_id = ? ORDER BY created_at, guide_id').bind(userId),
    db.prepare('SELECT step_id FROM progress WHERE user_id = ?').bind(userId),
    db.prepare('SELECT id, title, tool, text, created_at FROM prompts WHERE user_id = ? ORDER BY created_at DESC').bind(userId),
  ]);
  return {
    favorites: (f.results as { guide_id: string }[]).map((r) => r.guide_id),
    progress: Object.fromEntries((p.results as { step_id: string }[]).map((r) => [r.step_id, true])),
    prompts: (q.results as { id: string; title: string; tool: string; text: string; created_at: number }[]).map((r) => ({
      id: r.id,
      title: r.title,
      tool: r.tool,
      text: r.text,
      createdAt: new Date(r.created_at).toISOString(),
    })),
  };
}

/** 저장된 값과 새 값의 차이만 쓴다(D1 일 쓰기 한도 절약). */
function replaceStatements(db: D1Database, userId: string, before: SyncData, after: SyncData, which: (keyof SyncData)[]): D1PreparedStatement[] {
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

export async function getSync(db: D1Database, user: User): Promise<Response> {
  return json(await loadSync(db, user.id));
}

/** 로그인 직후 한 번: 이 브라우저 기록과 서버 기록을 합친 결과를 저장하고 돌려준다 */
export async function mergeLocal(db: D1Database, user: User, request: Request): Promise<Response> {
  const local = cleanSync(await readJson(request));
  const server = await loadSync(db, user.id);
  const merged = mergeSync(server, local);
  const st = replaceStatements(db, user.id, server, merged, ['favorites', 'progress', 'prompts']);
  if (st.length) await db.batch(st);
  return json(merged);
}

/** 한 종류를 통째로 바꾼다(이 브라우저에서 고친 결과). 차이만 기록 */
export async function putKind(db: D1Database, user: User, request: Request, kind: keyof SyncData): Promise<Response> {
  const body = await readJson<{ items?: unknown }>(request);
  const before = await loadSync(db, user.id);
  const after: SyncData = { ...before };
  if (kind === 'favorites') after.favorites = cleanFavorites(body.items);
  if (kind === 'progress') after.progress = cleanProgress(body.items);
  if (kind === 'prompts') after.prompts = cleanPrompts(body.items) as SyncPrompt[];
  const st = replaceStatements(db, user.id, before, after, [kind]);
  if (st.length) await db.batch(st);
  return json({ ok: true, [kind]: after[kind] });
}

export async function exportMe(db: D1Database, user: User): Promise<Response> {
  const data = await loadSync(db, user.id);
  const creds = await db.prepare('SELECT created_at, last_used_at FROM credentials WHERE user_id = ?').bind(user.id).all<{ created_at: number; last_used_at: number | null }>();
  return json(
    {
      exported_at: new Date().toISOString(),
      scope: 'server-account',
      account: { id: user.id, displayName: user.display_name, role: user.role, passkeys: creds.results.length },
      data,
    },
    200,
    { 'content-disposition': 'attachment; filename="cxg-account-export.json"' },
  );
}

/** 계정 삭제: 개인 데이터·패스키·세션을 모두 지운다. 감사 로그에는 사용자 ID와 '삭제'만 남는다 */
export async function deleteMe(db: D1Database, user: User): Promise<Response> {
  await db.batch([
    db.prepare('DELETE FROM favorites WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM progress WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM prompts WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM sessions WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM credentials WHERE user_id = ?').bind(user.id),
    db.prepare('DELETE FROM users WHERE id = ?').bind(user.id),
  ]);
  await audit(db, user.id, 'delete-account');
  return json({ ok: true }, 200, { 'set-cookie': CLEAR_SESSION });
}
