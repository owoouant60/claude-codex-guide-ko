// 즐겨찾기 동기화(로그인 사용자): D1 쓰기·읽기
import type { APIRoute } from 'astro';
import { DB, json, requireUser, sameOrigin } from '../../lib/server';

export const prerender = false;

export const GET: APIRoute = async ({ request }) => {
  const u = await requireUser(request);
  if (u instanceof Response) return u;
  const r = await DB().prepare('SELECT guide_id FROM favorites WHERE user_id = ? ORDER BY created_at').bind(u.id).all();
  return json({ favorites: r.results.map((x: { guide_id: string }) => x.guide_id) });
};

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const u = await requireUser(request);
  if (u instanceof Response) return u;
  const { guideId } = (await request.json().catch(() => ({}))) as { guideId?: string };
  if (!/^[A-Z]{2}-\d{3}$/.test(String(guideId))) return json({ error: 'bad-guide-id' }, 400);
  await DB().prepare('INSERT OR IGNORE INTO favorites (user_id, guide_id, created_at) VALUES (?, ?, ?)').bind(u.id, guideId, Date.now()).run();
  return json({ ok: true });
};
