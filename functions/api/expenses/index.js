/**
 * /api/expenses
 *   GET  → 全部流水（支出与收入，按日期倒序）
 *   POST → 新增一条，返回带 id 的记录
 */
import { json, fail, readBody } from '../_shared.js';
import { EXPENSE_COLUMNS, normalizeExpense, selectColumns } from '../_model.js';

async function partTimeRate(env) {
  const row = await env.DB.prepare('SELECT "设置值" AS v FROM settings WHERE "设置键" = ?').bind('partTimeRate').first();
  const rate = Number(row?.v);
  return Number.isFinite(rate) && rate > 0 ? rate : 0;
}

export async function onRequestGet({ env }) {
  try {
    const { results } = await env.DB.prepare(
      `SELECT ${selectColumns(EXPENSE_COLUMNS)} FROM expenses ORDER BY "日期" DESC, updated_at DESC`,
    ).all();
    return json({ ok: true, expenses: results || [] });
  } catch (error) {
    return fail(`读取流水失败：${error.message || error}`, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const body = await readBody(request);
  const { error, row } = normalizeExpense(body, await partTimeRate(env));
  if (error) return fail(error, 400);

  try {
    await env.DB.prepare(
      `INSERT INTO expenses (${selectColumns(EXPENSE_COLUMNS)})
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))`,
    )
      .bind(row.id, row['日期'], row['分类'], row['金额'], row['备注'], row['换算工时'], row['支出类型'], row['收支'])
      .run();
    return json({ ok: true, record: row }, 201);
  } catch (error2) {
    return fail(`保存流水失败：${error2.message || error2}`, 500);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
