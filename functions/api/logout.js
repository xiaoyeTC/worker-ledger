/** POST /api/logout → 清除会话 Cookie。 */
import { json, clearedCookie } from './_shared.js';

export async function onRequestPost({ request }) {
  return json({ ok: true, authenticated: false }, 200, { 'set-cookie': clearedCookie(request) });
}

export async function onRequest({ request }) {
  return onRequestPost({ request });
}
