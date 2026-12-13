/**
 * /api/expenses/:id
 *   GET    → 单条
 *   PUT    → 全量/部分更新（合并旧值后按 schema 校验）
 *   DELETE → 删除
 */
import { json, fail, readBody } from '../_shared.js';
import { EXPENSE_COLUMNS, normalizeExpense, selectColumns } from '../_model.js';

async function findRow(env, id) {
  return env.DB.prepare(
    `SELECT ${selectColumns(EXPENSE_COLUMNS)} FROM expenses WHERE id = ?`,
  )
    .bind(id)
    .first();
}

async function partTimeRate(env) {
  const row = await env.DB.prepare('SELECT "设置值" AS v FROM settings WHERE "设置键" = ?').bind('partTimeRate').first();
  const rate = Number(row?.v);
  return Number.isFinite(rate) && rate > 0 ? rate : 0;
}

export async function onRequestGet({ params, env }) {
  const row = await findRow(env, params.id);
  if (!row) return fail('记录不存在', 404);
  return json({ ok: true, record: row });
}

export async function onRequestPut({ params, request, env }) {
  const existing = await findRow(env, params.id);
  if (!existing) return fail('记录不存在', 404);

  const body = await readBody(request);
  const { error, row } = normalizeExpense({ ...existing, ...body, id: params.id }, await partTimeRate(env));
  if (error) return fail(error, 400);

  try {
    await env.DB.prepare(
      `UPDATE expenses SET "日期" = ?, "分类" = ?, "金额" = ?, "备注" = ?, "换算工时" = ?, "支出类型" = ?, "收支" = ?, updated_at = datetime('now')
        WHERE id = ?`,
    )
      .bind(row['日期'], row['分类'], row['金额'], row['备注'], row['换算工时'], row['支出类型'], row['收支'], params.id)
      .run();
    return json({ ok: true, record: row });
  } catch (error2) {
    return fail(`更新流水失败：${error2.message || error2}`, 500);
  }
}

export async function onRequestDelete({ params, env }) {
  const existing = await findRow(env, params.id);
  if (!existing) return fail('记录不存在', 404);

  try {
    await env.DB.prepare('DELETE FROM expenses WHERE id = ?').bind(params.id).run();
    return json({ ok: true, id: params.id });
  } catch (error) {
    return fail(`删除流水失败：${error.message || error}`, 500);
  }
}

export async function onRequest({ request, params, env }) {
  if (request.method === 'GET') return onRequestGet({ params, env });
  if (request.method === 'PUT') return onRequestPut({ params, request, env });
  if (request.method === 'DELETE') return onRequestDelete({ params, env });
  return fail('不支持的请求方法', 405);
}
