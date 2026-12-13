/**
 * /api/summaries/:id
 *   GET / PUT / DELETE 单条月度总结
 */
import { json, fail, readBody } from '../_shared.js';
import { SUMMARY_COLUMNS, normalizeSummary, selectColumns } from '../_model.js';

async function findRow(env, id) {
  return env.DB.prepare(`SELECT ${selectColumns(SUMMARY_COLUMNS)} FROM summaries WHERE id = ?`).bind(id).first();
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
  const { error, row } = normalizeSummary({ ...existing, ...body, id: params.id });
  if (error) return fail(error, 400);

  try {
    await env.DB.prepare(
      `UPDATE summaries SET "月份" = ?, "收入" = ?, "支出" = ?, "结余" = ?, "固定支出" = ?, "弹性支出" = ?, updated_at = datetime('now')
        WHERE id = ?`,
    )
      .bind(row['月份'], row['收入'], row['支出'], row['结余'], row['固定支出'], row['弹性支出'], params.id)
      .run();
    return json({ ok: true, record: row });
  } catch (error2) {
    return fail(`更新月度总结失败：${error2.message || error2}`, 500);
  }
}

export async function onRequestDelete({ params, env }) {
  const existing = await findRow(env, params.id);
  if (!existing) return fail('记录不存在', 404);

  try {
    await env.DB.prepare('DELETE FROM summaries WHERE id = ?').bind(params.id).run();
    return json({ ok: true, id: params.id });
  } catch (error) {
    return fail(`删除月度总结失败：${error.message || error}`, 500);
  }
}

export async function onRequest({ request, params, env }) {
  if (request.method === 'GET') return onRequestGet({ params, env });
  if (request.method === 'PUT') return onRequestPut({ params, request, env });
  if (request.method === 'DELETE') return onRequestDelete({ params, env });
  return fail('不支持的请求方法', 405);
}
