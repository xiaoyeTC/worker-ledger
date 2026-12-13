/**
 * 访问口令登录。
 *   GET  /api/login  → { authenticated: boolean }（前端启动时探活）
 *   POST /api/login  → body { passcode } 或 { 设置值 }，成功后种 HttpOnly Cookie
 *
 * 防爆破：按 IP（哈希后存 D1）统计失败次数，15 分钟窗口内错 5 次锁 10 分钟，
 * 期间一律 429；登录成功清零。锁定只针对该 IP，不影响其他设备。
 */
import {
  json,
  fail,
  readBody,
  pick,
  str,
  envReady,
  safeEqual,
  issueToken,
  sessionCookie,
  isAuthorized,
} from './_shared.js';

const MAX_FAILS = 5;
const WINDOW_MS = 15 * 60 * 1000; // 失败计数窗口
const LOCK_MS = 10 * 60 * 1000; // 锁定时长
const FAIL_DELAY_MS = 400; // 失败时的固定延迟，拖慢脚本猜测

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** 把请求来源 IP 哈希成固定长度键，库里不落明文 IP。 */
async function guardKey(request, env) {
  const raw = request.headers.get('cf-connecting-ip') || request.headers.get('x-forwarded-for') || 'unknown';
  const ip = raw.split(',')[0].trim();
  const data = new TextEncoder().encode(`${ip}|${env.AUTH_SECRET || 'no-secret'}`);
  const buf = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(buf)]
    .slice(0, 16)
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

async function readGuard(env, key) {
  try {
    return await env.DB.prepare('SELECT 失败次数, 更新时间, 锁定到 FROM login_guard WHERE 键 = ?').bind(key).first();
  } catch {
    return null; // 守卫表不可用时不影响正常登录
  }
}

async function clearGuard(env, key) {
  try {
    await env.DB.prepare('DELETE FROM login_guard WHERE 键 = ?').bind(key).run();
  } catch {
    /* 忽略：下次成功登录会再清一次 */
  }
}

/** 记一次失败，返回 { fails, locked }；窗口过期或锁定已到期则从 1 重新计数。 */
async function bumpGuard(env, key, prev, now) {
  const lockedUntil = prev && prev.锁定到 ? Date.parse(prev.锁定到) : 0;
  const updatedAt = prev && prev.更新时间 ? Date.parse(prev.更新时间) : 0;
  const lockExpired = lockedUntil > 0 && lockedUntil <= now;
  const fresh = !prev || now - updatedAt > WINDOW_MS || lockExpired;
  const fails = fresh ? 1 : Number(prev.失败次数 || 0) + 1;
  const locked = fails >= MAX_FAILS ? new Date(now + LOCK_MS).toISOString() : null;
  try {
    await env.DB.prepare(
      `INSERT INTO login_guard (键, 失败次数, 更新时间, 锁定到) VALUES (?, ?, ?, ?)
       ON CONFLICT(键) DO UPDATE SET
         失败次数 = excluded.失败次数,
         更新时间 = excluded.更新时间,
         锁定到   = excluded.锁定到`
    )
      .bind(key, fails, new Date(now).toISOString(), locked)
      .run();
    if (fails === 1) {
      // 顺手清理一天前的旧记录，表不会无限增长
      await env.DB.prepare('DELETE FROM login_guard WHERE 更新时间 < ?')
        .bind(new Date(now - 24 * 60 * 60 * 1000).toISOString())
        .run();
    }
  } catch {
    /* 写入失败就退化成只靠固定延迟，不阻断登录 */
  }
  return { fails, locked };
}

function lockedResponse(untilMs, now) {
  const secs = Math.max(1, Math.ceil((untilMs - now) / 1000));
  const mins = Math.max(1, Math.ceil(secs / 60));
  return json(
    { ok: false, error: `尝试次数过多，请在 ${mins} 分钟后重试`, retryAfter: secs },
    429,
    { 'retry-after': String(secs) }
  );
}

export async function onRequestGet({ request, env }) {
  if (!envReady(env)) {
    return fail('服务端未配置访问口令：请设置环境变量 ACCESS_PASSCODE 与 AUTH_SECRET', 500);
  }
  return json({ ok: true, authenticated: await isAuthorized(request, env) });
}

export async function onRequestPost({ request, env }) {
  if (!envReady(env)) {
    return fail('服务端未配置访问口令：请设置环境变量 ACCESS_PASSCODE 与 AUTH_SECRET', 500);
  }

  const key = await guardKey(request, env);
  const now = Date.now();
  const row = await readGuard(env, key);
  if (row && row.锁定到) {
    const until = Date.parse(row.锁定到);
    if (Number.isFinite(until) && until > now) return lockedResponse(until, now);
  }

  const body = await readBody(request);
  const passcode = str(pick(body, 'passcode', '') || pick(body, '设置值', ''));
  if (!passcode) return fail('请输入访问口令', 400);

  if (!safeEqual(passcode, env.ACCESS_PASSCODE)) {
    const { fails, locked } = await bumpGuard(env, key, row, now);
    await sleep(FAIL_DELAY_MS);
    if (locked) return lockedResponse(Date.parse(locked), Date.now());
    const left = Math.max(0, MAX_FAILS - fails);
    return fail(left <= 2 ? `访问口令不正确，再错 ${left} 次将锁定 10 分钟` : '访问口令不正确', 401);
  }

  await clearGuard(env, key);
  const token = await issueToken(env);
  return json({ ok: true, authenticated: true }, 200, { 'set-cookie': sessionCookie(token, request) });
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ request, env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
