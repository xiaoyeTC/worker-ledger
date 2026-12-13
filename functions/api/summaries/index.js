/**
 * /api/summaries
 *   GET  → 全部月度总结（按月份倒序）
 *   POST → 新增；同一「月份」已存在时按月份覆盖更新（返回原有 id），避免 UNIQUE 冲突
 */
import { json, fail, readBody, dbFail } from '../_shared.js';
import { SUMMARY_COLUMNS, normalizeSummary, selectColumns } from '../_model.js';

export async function onRequestGet({ env }) {
  try {
    const { results } = await env.DB.prepare(
      `SELECT ${selectColumns(SUMMARY_COLUMNS)} FROM summaries ORDER BY "月份" DESC`,
    ).all();
    return json({ ok: true, summaries: results || [] });
  } catch (error) {
    return dbFail('读取月度总结失败', error);
  }
}

export async function onRequestPost({ request, env }) {
  const { error, row } = normalizeSummary(await readBody(request));
  if (error) return fail(error, 400);

  try {
    // 单语句 upsert：并发写同一个月也不会撞 UNIQUE
    const saved = await env.DB.prepare(
      `INSERT INTO summaries (${selectColumns(SUMMARY_COLUMNS)})
       VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
       ON CONFLICT("月份") DO UPDATE SET
         "收入" = excluded."收入", "支出" = excluded."支出", "结余" = excluded."结余",
         "固定支出" = excluded."固定支出", "弹性支出" = excluded."弹性支出",
         updated_at = datetime('now')
       RETURNING id`,
    )
      .bind(row.id, row['月份'], row['收入'], row['支出'], row['结余'], row['固定支出'], row['弹性支出'])
      .first();
    return json({ ok: true, record: { ...row, id: (saved && saved.id) || row.id } });
  } catch (error2) {
    return dbFail('保存月度总结失败', error2);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  if (request.method === 'POST') return onRequestPost({ request, env });
  return fail('不支持的请求方法', 405);
}
