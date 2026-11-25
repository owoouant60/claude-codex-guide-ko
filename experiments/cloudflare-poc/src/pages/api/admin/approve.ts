// 관리자 전용: 서버가 DB의 역할을 확인한다(브라우저 역할 문자열을 믿지 않음). 승인 행위는 감사 로그에 남긴다.
import type { APIRoute } from 'astro';
import { DB, json, requireAdmin, sameOrigin } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const admin = await requireAdmin(request);
  if (admin instanceof Response) return admin;
  const { guideId } = (await request.json().catch(() => ({}))) as { guideId?: string };
  if (!/^[A-Z]{2}-\d{3}$/.test(String(guideId))) return json({ error: 'bad-guide-id' }, 400);
  await DB().prepare('INSERT INTO audit_log (actor_id, action, target, at) VALUES (?, ?, ?, ?)').bind(admin.id, 'approve', guideId, Date.now()).run();
  return json({ ok: true, approvedBy: admin.id });
};

export const GET: APIRoute = async ({ request }) => {
  const admin = await requireAdmin(request);
  if (admin instanceof Response) return admin;
  const r = await DB().prepare('SELECT actor_id, action, target, at FROM audit_log ORDER BY id DESC LIMIT 50').all();
  return json({ audit: r.results });
};
