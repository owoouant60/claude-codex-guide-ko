import type { APIRoute } from 'astro';
import { clearSession, DB, json, sameOrigin, sha256 } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const sid = (request.headers.get('cookie') ?? '').match(/(?:^|;\s*)sid=([^;]+)/)?.[1];
  if (sid) await DB().prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(sid)).run();
  return json({ ok: true }, 200, { 'set-cookie': clearSession });
};
