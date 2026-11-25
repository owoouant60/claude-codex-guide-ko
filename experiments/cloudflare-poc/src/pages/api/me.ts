// 내 정보 조회·내보내기(GET ?export=1)·계정 삭제(DELETE) — 동기화 기능의 개인정보 요구(삭제·내보내기)
import type { APIRoute } from 'astro';
import { clearSession, DB, json, requireUser, sameOrigin } from '../../lib/server';

export const prerender = false;

export const GET: APIRoute = async ({ request, url }) => {
  const u = await requireUser(request);
  if (u instanceof Response) return u;
  if (url.searchParams.get('export') !== '1') return json({ user: u });
  const favs = await DB().prepare('SELECT guide_id, created_at FROM favorites WHERE user_id = ? ORDER BY created_at').bind(u.id).all();
  return json({ exported_at: new Date().toISOString(), user: u, favorites: favs.results });
};

export const DELETE: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const u = await requireUser(request);
  if (u instanceof Response) return u;
  const db = DB();
  await db.batch([
    db.prepare('DELETE FROM favorites WHERE user_id = ?').bind(u.id),
    db.prepare('DELETE FROM sessions WHERE user_id = ?').bind(u.id),
    db.prepare('DELETE FROM credentials WHERE user_id = ?').bind(u.id),
    db.prepare('DELETE FROM users WHERE id = ?').bind(u.id),
  ]);
  return json({ ok: true, deleted: u.id }, 200, { 'set-cookie': clearSession });
};
