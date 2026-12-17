/**
 * /api/todos
 *   GET  → 全部待办（一次性 / 每周 / 每月 / 长期，含开始与截止日期）
 *   POST → 新增一条，返回带 id 的记录
 */
import { json, fail, readBody, dbFail } from '../_shared.js';
import { TODO_COLUMNS, normalizeTodo, selectColumns } from '../_model.js';

export async function onRequestGet({ env }) {
  try {
    const { results } = await env.DB.prepare(
      `SELECT ${selectColumns(TODO_COLUMNS)} FROM todos ORDER BY "更新时间" DESC`,
    ).all();
    return json({ ok: true, todos: results || [] });
  } catch (error) {
    return dbFail('读取待办失败', error);
  }
}

export async function onRequestPost({ request, env }) {
  const { error, row } = normalizeTodo(await readBody(request));
  if (error) return fail(error, 400);

  try {
    // 幂等写入：同一 id 重试不会生成第二条待办
    const res = await env.DB.prepare(
      `INSERT INTO todos (${selectColumns(TODO_COLUMNS)}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(id) DO NOTHING`,
    )
      .bind(
        row.id, row['标题'], row['周期'], row['备注'],
        row['开始'], row['截止'], row['完成于'], row['更新时间'],
      )
      .run();
    if (!res.meta || !res.meta.changes) {
      const existing = await env.DB.prepare(
        `SELECT ${selectColumns(TODO_COLUMNS)} FROM todos WHERE id = ?`,
      )
        .bind(row.id)
        .first();
      if (existing) return json({ ok: true, record: existing, duplicate: true }, 200);
    }
    return json({ ok: true, record: row }, 201);
  } catch (error2) {
    return dbFail('保存待办失败', error2);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
