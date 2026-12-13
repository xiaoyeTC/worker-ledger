/**
 * /api/todos/:id
 *   GET    → 单条
 *   PUT    → 更新（可只传「完成于」来打勾／取消，合并旧值后校验）
 *   DELETE → 删除
 */
import { json, fail, readBody } from '../_shared.js';
import { TODO_COLUMNS, normalizeTodo, selectColumns } from '../_model.js';

async function findRow(env, id) {
  return env.DB.prepare(`SELECT ${selectColumns(TODO_COLUMNS)} FROM todos WHERE id = ?`).bind(id).first();
}

export async function onRequestGet({ params, env }) {
  const row = await findRow(env, params.id);
  if (!row) return fail('待办不存在', 404);
  return json({ ok: true, record: row });
}

export async function onRequestPut({ params, request, env }) {
  const existing = await findRow(env, params.id);
  if (!existing) return fail('待办不存在', 404);

  const body = await readBody(request);
  const { error, row } = normalizeTodo({ ...existing, ...body, id: params.id });
  if (error) return fail(error, 400);

  try {
    await env.DB.prepare(
      `UPDATE todos SET "标题" = ?, "周期" = ?, "备注" = ?, "开始" = ?, "截止" = ?, "完成于" = ?, "更新时间" = ? WHERE id = ?`,
    )
      .bind(
        row['标题'], row['周期'], row['备注'], row['开始'], row['截止'],
        row['完成于'], row['更新时间'], params.id,
      )
      .run();
    return json({ ok: true, record: row });
  } catch (error2) {
    return fail(`更新待办失败：${error2.message || error2}`, 500);
  }
}

export async function onRequestDelete({ params, env }) {
  const existing = await findRow(env, params.id);
  if (!existing) return fail('待办不存在', 404);

  try {
    await env.DB.prepare('DELETE FROM todos WHERE id = ?').bind(params.id).run();
    return json({ ok: true, id: params.id });
  } catch (error) {
    return fail(`删除待办失败：${error.message || error}`, 500);
  }
}

export async function onRequest({ request, params, env }) {
  if (request.method === 'GET') return onRequestGet({ params, env });
  if (request.method === 'PUT') return onRequestPut({ params, request, env });
  if (request.method === 'DELETE') return onRequestDelete({ params, env });
  return fail('不支持的请求方法', 405);
}
