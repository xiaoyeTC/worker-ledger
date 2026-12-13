/**
 * GET /api/meta —— 公开接口，返回站点名称等展示信息。
 * 名字来自环境变量 APP_NAME（面板「变量和密钥」里改，重新部署后生效），
 * 没配就回落到默认的「打工人小账本」。
 */
import { json } from './_shared.js';

const DEFAULT_APP_NAME = '打工人小账本';

export function onRequestGet(context) {
  const raw = (context.env && context.env.APP_NAME) || '';
  const appName = String(raw).trim() || DEFAULT_APP_NAME;
  return json({ ok: true, appName }, 200, { 'cache-control': 'no-store' });
}
