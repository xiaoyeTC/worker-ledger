/**
 * /api/* 共用工具：JSON 响应、字段归一化、口令签名与校验。
 * 部署在 Cloudflare Pages Functions（Workers 运行时，Web Crypto 可用）。
 */

export const SESSION_COOKIE = 'ledger_session';
export const SESSION_TTL = 60 * 60 * 24 * 30; // 30 天

export function json(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store, no-cache, must-revalidate',
      ...extraHeaders,
    },
  });
}

export function fail(message, status = 400) {
  return json({ ok: false, error: message }, status);
}

/** 读 JSON 请求体；空体或非法 JSON 返回 {}。 */
export async function readBody(request) {
  try {
    const text = await request.text();
    if (!text) return {};
    const data = JSON.parse(text);
    return data && typeof data === 'object' ? data : {};
  } catch {
    return {};
  }
}

/**
 * 兼容两种入参写法：扁平值 {金额: 12.5} 与资料库 SDK 的 {金额: {text: "12.5"}}。
 */
export function pick(body, key, fallback = '') {
  if (!body || !(key in body)) return fallback;
  const v = body[key];
  if (v === null || v === undefined) return fallback;
  if (typeof v === 'object' && 'text' in v) {
    return v.text === null || v.text === undefined ? fallback : v.text;
  }
  return v;
}

export function str(value, fallback = '') {
  if (value === null || value === undefined) return fallback;
  return String(value).trim();
}

export function num(value, fallback = 0) {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

export function uuid() {
  return crypto.randomUUID();
}

/** 本地日期 YYYY-MM-DD（按 UTC+8 的账本习惯，避免服务器时区差异导致跨天）。 */
export function localDate(d = new Date()) {
  const t = new Date(d.getTime() + 8 * 3600 * 1000);
  const p = (n) => String(n).padStart(2, '0');
  return `${t.getUTCFullYear()}-${p(t.getUTCMonth() + 1)}-${p(t.getUTCDate())}`;
}

export function isDate(value) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value);
}

export function isMonth(value) {
  return /^\d{4}-\d{2}$/.test(value);
}

/** 定长比较，避免通过响应时间猜口令。 */
export function safeEqual(a, b) {
  const x = new TextEncoder().encode(String(a ?? ''));
  const y = new TextEncoder().encode(String(b ?? ''));
  let diff = x.length ^ y.length;
  const len = Math.max(x.length, y.length);
  for (let i = 0; i < len; i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

function b64url(bytes) {
  let s = '';
  for (const b of new Uint8Array(bytes)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

async function sign(secret, payload) {
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  const sig = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(payload));
  return b64url(sig);
}

export function envReady(env) {
  return Boolean(env && env.ACCESS_PASSCODE && env.AUTH_SECRET);
}

/** 生成会话 token：v1.<过期秒>.<HMAC> */
export async function issueToken(env, ttl = SESSION_TTL) {
  const exp = Math.floor(Date.now() / 1000) + ttl;
  const payload = `v1.${exp}`;
  return `${payload}.${await sign(env.AUTH_SECRET, payload)}`;
}

export async function verifyToken(env, token) {
  const parts = String(token || '').split('.');
  if (parts.length !== 3 || parts[0] !== 'v1') return false;
  const exp = Number(parts[1]);
  if (!Number.isFinite(exp) || exp * 1000 < Date.now()) return false;
  const expected = await sign(env.AUTH_SECRET, `v1.${exp}`);
  return safeEqual(expected, parts[2]);
}

export function parseCookies(header) {
  const out = {};
  for (const chunk of String(header || '').split(';')) {
    const i = chunk.indexOf('=');
    if (i < 0) continue;
    const k = chunk.slice(0, i).trim();
    if (!k) continue;
    out[k] = decodeURIComponent(chunk.slice(i + 1).trim());
  }
  return out;
}

export function sessionCookie(token, request, maxAge = SESSION_TTL) {
  const secure = new URL(request.url).protocol === 'https:' ? '; Secure' : '';
  return `${SESSION_COOKIE}=${encodeURIComponent(token)}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAge}${secure}`;
}

export function clearedCookie(request) {
  return sessionCookie('', request, 0);
}

/**
 * 三种凭证都接受：
 *  1. Cookie ledger_session（浏览器默认）
 *  2. Header X-Ledger-Token: <访问口令>
 *  3. Header Authorization: Bearer <访问口令>
 */
export async function isAuthorized(request, env) {
  const cookies = parseCookies(request.headers.get('cookie'));
  if (cookies[SESSION_COOKIE] && (await verifyToken(env, cookies[SESSION_COOKIE]))) return true;

  const headerToken = request.headers.get('x-ledger-token');
  if (headerToken && safeEqual(headerToken, env.ACCESS_PASSCODE)) return true;

  const auth = request.headers.get('authorization') || '';
  if (/^Bearer\s+/i.test(auth) && safeEqual(auth.replace(/^Bearer\s+/i, ''), env.ACCESS_PASSCODE)) {
    return true;
  }
  return false;
}
