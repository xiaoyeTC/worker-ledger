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
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [y, m, d] = value.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

export function isMonth(value) {
  if (!/^\d{4}-\d{2}$/.test(value)) return false;
  const [y, m] = value.split('-').map(Number);
  return y >= 2000 && y <= 2100 && m >= 1 && m <= 12;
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
    const raw = chunk.slice(i + 1).trim();
    // 畸形百分号编码（如 %）会让 decodeURIComponent 抛 URIError，退化成原文即可
    try {
      out[k] = decodeURIComponent(raw);
    } catch {
      out[k] = raw;
    }
  }
  return out;
}

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]']);

export function sessionCookie(token, request, maxAge = SESSION_TTL) {
  // 线上恒为 https，固定加 Secure；只有本地 wrangler dev（http://127.0.0.1）不加，否则浏览器不存
  const host = new URL(request.url).hostname;
  const secure = LOCAL_HOSTS.has(host) ? '' : '; Secure';
  return `${SESSION_COOKIE}=${encodeURIComponent(token)}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAge}${secure}`;
}

export function clearedCookie(request) {
  return sessionCookie('', request, 0);
}

/**
 * 只认签名会话：Cookie ledger_session 或 Authorization: Bearer <会话 token>。
 * 不再接受「口令原文」作为头凭证——那条路径不经过 login_guard 限速，等于给爆破留后门。
 */
export async function isAuthorized(request, env) {
  const cookies = parseCookies(request.headers.get('cookie'));
  const cookieToken = cookies[SESSION_COOKIE];
  if (cookieToken && (await verifyToken(env, cookieToken))) return true;

  const auth = request.headers.get('authorization') || '';
  const bearer = /^Bearer\s+/i.test(auth) ? auth.replace(/^Bearer\s+/i, '').trim() : '';
  if (bearer && (await verifyToken(env, bearer))) return true;
  return false;
}

/**
 * D1 异常统一出口：日志留在服务端（wrangler tail 可见），
 * 客户端只拿到可读文案与合适的状态码，不泄露 SQL / 表结构。
 */
export function dbFail(prefix, error, status = 500) {
  console.error(`[d1] ${prefix}`, (error && (error.stack || error.message)) || error);
  const msg = String((error && error.message) || error || '');
  if (/UNIQUE constraint failed/i.test(msg)) return fail(`${prefix}：记录已存在，请刷新后重试`, 409);
  if (/NOT NULL constraint failed/i.test(msg)) return fail(`${prefix}：缺少必填字段`, 400);
  if (/FOREIGN KEY constraint failed/i.test(msg)) return fail(`${prefix}：关联记录不存在`, 400);
  return fail(`${prefix}，请稍后重试`, status);
}
