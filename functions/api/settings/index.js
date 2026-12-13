/**
 * /api/settings
 *   GET  → 全部设置
 *   POST → 按「设置键」upsert（设置键唯一，已存在则覆盖设置值与更新时间）
 */
import { json, fail, readBody } from '../_shared.js';
import { SETTING_COLUMNS, normalizeSetting, selectColumns } from '../_model.js';

export async function onRequestGet({ env }) {
  try {
    const { results } = await env.DB.prepare(
      `SELECT ${selectColumns(SETTING_COLUMNS)} FROM settings ORDER BY "设置键"`,
    ).all();
    return json({
      ok: true,
      settings: (results || []).map((row) => ({ id: row['设置键'], ...row })),
    });
  } catch (error) {
    return fail(`读取设置失败：${error.message || error}`, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const { error, row } = normalizeSetting(await readBody(request));
  if (error) return fail(error, 400);

  try {
    await env.DB.prepare(
      `INSERT INTO settings (${selectColumns(SETTING_COLUMNS)}) VALUES (?, ?, ?)
       ON CONFLICT("设置键") DO UPDATE SET "设置值" = excluded."设置值", "更新时间" = excluded."更新时间"`,
    )
      .bind(row['设置键'], row['设置值'], row['更新时间'])
      .run();
    return json({ ok: true, record: { id: row['设置键'], ...row } });
  } catch (error2) {
    return fail(`保存设置失败：${error2.message || error2}`, 500);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
