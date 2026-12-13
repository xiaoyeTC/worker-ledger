/**
 * /api/* 统一鉴权闸门。
 * 放行：/api/login（登录/会话查询）、/api/logout（退出）、/api/meta（站点名称）。
 * 其余接口未授权一律 401 JSON，前端据此弹出「输入访问口令」。
 */
import { fail, envReady, isAuthorized } from './_shared.js';

const OPEN_PATHS = new Set(['/api/login', '/api/logout', '/api/meta']);

export async function onRequest(context) {
  const { request, env, next } = context;
  const path = new URL(request.url).pathname.replace(/\/+$/, '') || '/';

  if (!path.startsWith('/api/')) return next();
  if (OPEN_PATHS.has(path)) return next();

  if (!envReady(env)) {
    return fail('服务端未配置访问口令：请设置环境变量 ACCESS_PASSCODE 与 AUTH_SECRET', 500);
  }
  if (!(await isAuthorized(request, env))) {
    return fail('未授权：请先输入访问口令', 401);
  }
  return next();
}
