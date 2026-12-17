/** 记录字段归一化：把任意来源的请求体收敛成严格符合 schema 的行。 */
import { pick, str, isDate, isMonth, localDate, uuid } from './_shared.js';

export const EXPENSE_COLUMNS = ['id', '日期', '分类', '金额', '备注', '换算工时', '支出类型', '收支', 'updated_at'];
export const SUMMARY_COLUMNS = ['id', '月份', '收入', '支出', '结余', '固定支出', '弹性支出', 'updated_at'];
export const SETTING_COLUMNS = ['设置键', '设置值', '更新时间'];
export const TODO_COLUMNS = ['id', '标题', '周期', '备注', '开始', '截止', '完成于', '更新时间'];

export const CATEGORIES = ['吃饭', '交通', '购物', '娱乐', '学习', '住宿', '其他'];
export const INCOME_CATEGORIES = ['生活费', '兼职', '奖学金', '红包', '报销', '其他'];
export const KINDS = ['固定', '弹性'];
export const DIRECTIONS = ['支出', '收入'];
export const CYCLES = ['一次性', '每周', '每月', '长期'];

const round2 = (n) => Math.round(n * 100) / 100;

const MAX_MONEY = 1e9; // 单笔上限十亿：够记账，也避免 1e308 * 100 溢出成 Infinity
const MAX_HOURS = 1e6;
const ID_RE = /^[A-Za-z0-9_-]{8,64}$/;

/**
 * 严格金额解析：只收 number 或纯十进制字符串。
 * 数组（[] → 0）、布尔（true → 1）、科学计数法（"1e3"）、十六进制（"0x10"）一律拒绝，
 * 并且先限幅再四舍五入，不会出现 Infinity / NaN 落库。
 */
function toMoney(raw, max = MAX_MONEY) {
  let n;
  if (typeof raw === 'number') n = raw;
  else if (typeof raw === 'string' && /^\d+(\.\d+)?$/.test(raw.trim())) n = Number(raw.trim());
  else return NaN;
  if (!Number.isFinite(n) || n < 0 || n > max) return NaN;
  return Math.round(n * 100) / 100;
}

/** 客户端可自带 id（离线生成），但必须符合格式；否则服务端生成。 */
function pickId(body) {
  const raw = str(pick(body, 'id', ''));
  if (!raw) return uuid();
  return ID_RE.test(raw) ? raw : '';
}

/** 请求体既可能是扁平对象，也可能被包一层 fields（贴合原 SDK 的写法）。 */
export function unwrap(body) {
  if (body && typeof body === 'object' && body.fields && typeof body.fields === 'object') {
    return { ...body.fields, ...Object.fromEntries(Object.entries(body).filter(([k]) => k !== 'fields')) };
  }
  return body || {};
}

export function normalizeExpense(input, rate = 0) {
  const body = unwrap(input);

  const date = str(pick(body, '日期', ''));
  if (date && !isDate(date)) return { error: '日期格式应为 YYYY-MM-DD' };

  const rawAmount = pick(body, '金额', '');
  const amount = toMoney(rawAmount);
  if (!Number.isFinite(amount)) return { error: `金额必须是 0 ~ ${MAX_MONEY} 之间的数字` };

  const direction = DIRECTIONS.includes(str(pick(body, '收支', ''))) ? str(pick(body, '收支', '')) : '支出';
  const rawCategory = str(pick(body, '分类', ''));
  const allowed = direction === '收入' ? INCOME_CATEGORIES : CATEGORIES;
  const category = allowed.includes(rawCategory) ? rawCategory : '其他';
  const kind = str(pick(body, '支出类型', '')) || '弹性';

  const rawHours = pick(body, '换算工时', '');
  let hours = toMoney(rawHours, MAX_HOURS);
  if (!Number.isFinite(hours)) {
    hours = rate > 0 ? round2(amount / rate) : 0;
  }

  const id = pickId(body);
  if (!id) return { error: 'id 格式不合法' };

  return {
    row: {
      id,
      日期: date || localDate(),
      分类: category,
      金额: amount,
      备注: str(pick(body, '备注', '')).slice(0, 500),
      换算工时: hours,
      // 收入没有「固定/弹性」之分，统一存空串；支出仍只允许 固定/弹性
      支出类型: direction === '收入' ? '' : KINDS.includes(kind) ? kind : '弹性',
      收支: direction,
    },
  };
}

export function normalizeSummary(input) {
  const body = unwrap(input);

  const month = str(pick(body, '月份', ''));
  if (!isMonth(month)) return { error: '月份格式应为 YYYY-MM' };

  const income = toMoney(pick(body, '收入', 0));
  const fixed = toMoney(pick(body, '固定支出', 0));
  const flex = toMoney(pick(body, '弹性支出', 0));
  if (![income, fixed, flex].every(Number.isFinite)) return { error: '收入与支出必须是 0 ~ 1000000000 之间的数字' };

  const id = pickId(body);
  if (!id) return { error: 'id 格式不合法' };

  const spend = round2(fixed + flex);
  return {
    row: {
      id,
      月份: month,
      收入: income,
      支出: spend,
      结余: round2(income - spend),
      固定支出: fixed,
      弹性支出: flex,
    },
  };
}

export function normalizeSetting(input) {
  const body = unwrap(input);

  const key = str(pick(body, '设置键', '') || pick(body, 'key', ''));
  if (!key) return { error: '设置键不能为空' };
  if (key.length > 64) return { error: '设置键过长' };

  return {
    row: {
      设置键: key,
      设置值: str(pick(body, '设置值', '')).slice(0, 2000),
      更新时间: str(pick(body, '更新时间', '')) || localDate(),
    },
  };
}

export function normalizeTodo(input) {
  const body = unwrap(input);

  const title = str(pick(body, '标题', ''));
  if (!title) return { error: '待办标题不能为空' };
  if (title.length > 80) return { error: '待办标题请控制在 80 字以内' };

  const cycle = str(pick(body, '周期', ''));
  const doneAt = str(pick(body, '完成于', ''));
  if (doneAt && !isDate(doneAt)) return { error: '完成日期格式应为 YYYY-MM-DD' };

  const start = str(pick(body, '开始', ''));
  const end = str(pick(body, '截止', ''));
  if (start && !isDate(start)) return { error: '开始日期格式应为 YYYY-MM-DD' };
  if (end && !isDate(end)) return { error: '截止日期格式应为 YYYY-MM-DD' };
  if (start && end && end < start) return { error: '截止日期不能早于开始日期' };

  const id = pickId(body);
  if (!id) return { error: 'id 格式不合法' };

  return {
    row: {
      id,
      标题: title.slice(0, 80),
      周期: CYCLES.includes(cycle) ? cycle : '一次性',
      备注: str(pick(body, '备注', '')).slice(0, 300),
      开始: start,
      截止: end,
      完成于: doneAt,
      更新时间: localDate(),
    },
  };
}

export function selectColumns(columns) {
  return columns.map((c) => (c === 'id' || c === 'updated_at' ? c : `"${c}"`)).join(', ');
}
