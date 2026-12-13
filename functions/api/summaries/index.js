/**
 * /api/summaries
 *   GET  → 全部月度总结（按月份倒序）
 *   POST → 新增；同一「月份」已存在时按月份覆盖更新（返回原有 id），避免 UNIQUE 冲突
 */
import { json, fail, readBody } from '../_shared.js';
import { SUMMARY_COLUMNS, normalizeSummary, selectColumns } from '../_model.js';

export async function onRequestGet({ env }) {
  try {
    const { results } = await env.DB.prepare(
      `SELECT ${selectColumns(SUMMARY_COLUMNS)} FROM summaries ORDER BY "月份" DESC`,
    ).all();
    return json({ ok: true, summaries: results || [] });
  } catch (error) {
    return fail(`读取月度总结失败：${error.message || error}`, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const { error, row } = normalizeSummary(await readBody(request));
  if (error) return fail(error, 400);

  try {
    const existing = await env.DB.prepare('SELECT id FROM summaries WHERE "月份" = ?').bind(row['月份']).first();
    if (existing) {
      await env.DB.prepare(
        `UPDATE summaries SET "收入" = ?, "支出" = ?, "结余" = ?, "固定支出" = ?, "弹性支出" = ?, updated_at = datetime('now')
          WHERE id = ?`,
      )
        .bind(row['收入'], row['支出'], row['结余'], row['固定支出'], row['弹性支出'], existing.id)
        .run();
      return json({ ok: true, record: { ...row, id: existing.id } });
    }

    await env.DB.prepare(
      `INSERT INTO summaries (${selectColumns(SUMMARY_COLUMNS)})
       VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))`,
    )
      .bind(row.id, row['月份'], row['收入'], row['支出'], row['结余'], row['固定支出'], row['弹性支出'])
      .run();
    return json({ ok: true, record: row }, 201);
  } catch (error2) {
    return fail(`保存月度总结失败：${error2.message || error2}`, 500);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
