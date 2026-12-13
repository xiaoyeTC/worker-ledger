/**
 * GET /api/all
 * 一次返回四张表全部记录，供前端首屏加载与轮询比对。
 * 每条记录都带 id（设置表的 id 就是设置键），前端 mapExpense/mapSummary/mapTodo 直接读取。
 */
import { json, fail } from './_shared.js';
import {
  EXPENSE_COLUMNS,
  SUMMARY_COLUMNS,
  SETTING_COLUMNS,
  TODO_COLUMNS,
  selectColumns,
} from './_model.js';

export async function loadAll(env) {
  const [expenses, summaries, settings, todos] = await env.DB.batch([
    env.DB.prepare(`SELECT ${selectColumns(EXPENSE_COLUMNS)} FROM expenses ORDER BY "日期" DESC, updated_at DESC`),
    env.DB.prepare(`SELECT ${selectColumns(SUMMARY_COLUMNS)} FROM summaries ORDER BY "月份" DESC`),
    env.DB.prepare(`SELECT ${selectColumns(SETTING_COLUMNS)} FROM settings ORDER BY "设置键"`),
    env.DB.prepare(`SELECT ${selectColumns(TODO_COLUMNS)} FROM todos ORDER BY "更新时间" DESC`),
  ]);

  return {
    expenses: expenses.results || [],
    summaries: summaries.results || [],
    settings: (settings.results || []).map((row) => ({ id: row['设置键'], ...row })),
    todos: todos.results || [],
  };
}

export async function onRequestGet({ env }) {
  try {
    const data = await loadAll(env);
    return json({
      ok: true,
      ...data,
      version: `${data.expenses.length}-${data.summaries.length}-${data.settings.length}-${data.todos.length}`,
      serverTime: new Date().toISOString(),
    });
  } catch (error) {
    return fail(`读取数据失败：${error.message || error}`, 500);
  }
}

export async function onRequest({ request, env }) {
  if (request.method === 'GET') return onRequestGet({ env });
  return fail('不支持的请求方法', 405);
}
