/**
 * /api/expenses
 *   GET  → 全部流水（支出与收入，按日期倒序）
 *   POST → 新增一条，返回带 id 的记录
 */
import { json, fail, readBody, dbFail } from '../_shared.js';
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
    return dbFail('读取流水失败', error);
  }
}

export async function onRequestPost({ request, env }) {
  const body = await readBody(request);
  const { error, row } = normalizeExpense(body, await partTimeRate(env));
  if (error) return fail(error, 400);

  try {
    // 幂等写入：客户端为每条新流水生成稳定 id，网络抖动后用同一 id 重试时不会重复入账
    const res = await env.DB.prepare(
      `INSERT INTO expenses (${selectColumns(EXPENSE_COLUMNS)})
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
       ON CONFLICT(id) DO NOTHING`,
    )
      .bind(row.id, row['日期'], row['分类'], row['金额'], row['备注'], row['换算工时'], row['支出类型'], row['收支'])
      .run();
    if (!res.meta || !res.meta.changes) {
      const existing = await env.DB.prepare(
        `SELECT ${selectColumns(EXPENSE_COLUMNS)} FROM expenses WHERE id = ?`,
      )
        .bind(row.id)
        .first();
      if (existing) return json({ ok: true, record: existing, duplicate: true }, 200);
    }
    return json({ ok: true, record: row }, 201);
  } catch (error2) {
    return dbFail('保存流水失败', error2);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
