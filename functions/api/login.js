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
  // 只信 Cloudflare 注入的 cf-connecting-ip；X-Forwarded-For 客户端可伪造，不能作为计数依据
  let ip = (request.headers.get('cf-connecting-ip') || '').trim() || 'unknown';
  // IPv6 归并到 /64：同一网段换地址不该换出一个新桶
  if (ip.includes(':')) ip = ip.split(':').slice(0, 4).join(':') + '::/64';
  const data = new TextEncoder().encode(`${ip}|${env.AUTH_SECRET || 'no-secret'}`);
  const buf = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(buf)]
    .slice(0, 16)
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

/** 守卫表不可用时不放行（fail-closed），避免数据库故障等于关闭防爆破。 */
async function readGuard(env, key) {
  return env.DB.prepare('SELECT 失败次数, 更新时间, 锁定到 FROM login_guard WHERE 键 = ?').bind(key).first();
}

async function clearGuard(env, key) {
  try {
    await env.DB.prepare('DELETE FROM login_guard WHERE 键 = ?').bind(key).run();
  } catch (error) {
    console.error('[login] 清空失败计数失败', error);
  }
}

/**
 * 记一次失败：在 SQL 里原子自增，并发请求也不会互相覆盖计数。
 * 窗口过期（或锁定已到期）时从 1 重新计数。返回累计失败次数。
 */
async function bumpGuard(env, key, now) {
  const nowIso = new Date(now).toISOString();
  const windowStart = new Date(now - WINDOW_MS).toISOString();
  const row = await env.DB.prepare(
    `INSERT INTO login_guard (键, 失败次数, 更新时间, 锁定到) VALUES (?1, 1, ?2, NULL)
     ON CONFLICT(键) DO UPDATE SET
       失败次数 = CASE
         WHEN login_guard.更新时间 < ?3 THEN 1
         WHEN login_guard.锁定到 IS NOT NULL AND login_guard.锁定到 <= ?2 THEN 1
         ELSE login_guard.失败次数 + 1 END,
       更新时间 = ?2,
       锁定到 = CASE
         WHEN login_guard.更新时间 < ?3 THEN NULL
         WHEN login_guard.锁定到 IS NOT NULL AND login_guard.锁定到 <= ?2 THEN NULL
         ELSE login_guard.锁定到 END
     RETURNING 失败次数`
  )
    .bind(key, nowIso, windowStart)
    .first();
  const fails = Number(row && row['失败次数']) || 1;
  if (fails >= MAX_FAILS) {
    await env.DB.prepare('UPDATE login_guard SET 锁定到 = ? WHERE 键 = ?')
      .bind(new Date(now + LOCK_MS).toISOString(), key)
      .run();
  }
  if (fails === 1) {
    // 顺手清理一天前的旧记录，表不会无限增长
    await env.DB.prepare('DELETE FROM login_guard WHERE 更新时间 < ?')
      .bind(new Date(now - 24 * 60 * 60 * 1000).toISOString())
      .run();
  }
  return fails;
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
  let row;
  try {
    row = await readGuard(env, key);
  } catch (error) {
    console.error('[login] 读取失败计数失败', error);
    return fail('登录服务暂时不可用，请稍后重试', 503);
  }
  if (row && row.锁定到) {
    const until = Date.parse(row.锁定到);
    if (Number.isFinite(until) && until > now) return lockedResponse(until, now);
  }

  const body = await readBody(request);
  const passcode = str(pick(body, 'passcode', '') || pick(body, '设置值', ''));
  if (!passcode) return fail('请输入访问口令', 400);

  if (!safeEqual(passcode, env.ACCESS_PASSCODE)) {
    let fails;
    try {
      fails = await bumpGuard(env, key, now);
    } catch (error) {
      // 守卫表不可用时拒绝登录，而不是退化成无限次尝试
      console.error('[login] 记录失败次数失败', error);
      await sleep(FAIL_DELAY_MS);
      return fail('登录服务暂时不可用，请稍后重试', 503);
    }
    await sleep(FAIL_DELAY_MS);
    if (fails >= MAX_FAILS) return lockedResponse(now + LOCK_MS, Date.now());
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
