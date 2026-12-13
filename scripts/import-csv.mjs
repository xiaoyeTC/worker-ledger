#!/usr/bin/env node
/**
 * 把资料库导出的 CSV 转成可执行的 D1 种子 SQL（CSV_DIR 指向 CSV 目录）。
 *
 *   node scripts/import-csv.mjs            # 生成 seed.sql
 *   node scripts/import-csv.mjs --stdout   # 打印到终端
 *
 * 三张表的 CSV 文件名就是资料库表 id，这里用固定映射对应到 D1 表名。
 */
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
// 原始 CSV 不随仓库分发，用 CSV_DIR 指到你的副本
const dataDir = path.resolve(process.env.CSV_DIR || path.resolve(here, '../../cloudflare-handoff/data'));

const TABLES = [
  {
    file: 'o5UZeXmVP9URDHjOZcvtfD.csv',
    table: 'expenses',
    columns: ['日期', '分类', '金额', '备注', '换算工时', '支出类型'],
    numeric: ['金额', '换算工时'],
  },
  {
    file: 'T7Cf3gBy3nfW52OpvM4JFL.csv',
    table: 'summaries',
    columns: ['月份', '收入', '支出', '结余', '固定支出', '弹性支出'],
    numeric: ['收入', '支出', '结余', '固定支出', '弹性支出'],
  },
  {
    file: 'OFtsJf4uNYo5e6YBZkeNuO.csv',
    table: 'settings',
    columns: ['设置键', '设置值', '更新时间'],
    numeric: [],
  },
];

/** 最小 CSV 解析：支持双引号包裹、字段内逗号、"" 转义、CRLF。 */
function parseCsv(text) {
  const src = text.replace(/^\uFEFF/, '');
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (quoted) {
      if (ch === '"') {
        if (src[i + 1] === '"') { field += '"'; i++; } else { quoted = false; }
      } else { field += ch; }
      continue;
    }
    if (ch === '"') { quoted = true; continue; }
    if (ch === ',') { row.push(field); field = ''; continue; }
    if (ch === '\r') continue;
    if (ch === '\n') { row.push(field); rows.push(row); row = []; field = ''; continue; }
    field += ch;
  }
  if (field.length || row.length) { row.push(field); rows.push(row); }
  return rows.filter((r) => r.some((c) => c !== ''));
}

const q = (v) => `'${String(v).replace(/'/g, "''")}'`;
const sqlId = () => `lower(hex(randomblob(16)))`;

const out = [
  '-- 打工人小账本 · 初始数据（由 scripts/import-csv.mjs 从 cloudflare-handoff/data/*.csv 生成）',
  '-- 用法：npx wrangler d1 execute worker-ledger-db --remote --file=./seed.sql',
  '',
];

for (const t of TABLES) {
  let rows = [];
  try {
    rows = parseCsv(await readFile(path.join(dataDir, t.file), 'utf8'));
  } catch (e) {
    console.warn(`[skip] ${t.file}: ${e.message}`);
    continue;
  }
  const [header, ...body] = rows;
  if (!header) continue;
  const idx = t.columns.map((c) => header.indexOf(c));
  const missing = t.columns.filter((_, i) => idx[i] < 0);
  if (missing.length) throw new Error(`${t.file} 缺少字段：${missing.join(', ')}`);

  out.push(`-- ${t.table}：${body.length} 行`);
  for (const r of body) {
    const values = t.columns.map((c, i) => {
      const raw = (r[idx[i]] ?? '').trim();
      if (!raw) return t.numeric.includes(c) ? '0' : "''";
      return t.numeric.includes(c) ? String(Number(raw) || 0) : q(raw);
    });
    if (t.table === 'expenses') {
      out.push(
        `INSERT OR REPLACE INTO expenses (id, ${t.columns.map((c) => `"${c}"`).join(', ')}, updated_at) VALUES (${sqlId()}, ${values.join(', ')}, datetime('now'));`,
      );
    } else if (t.table === 'summaries') {
      out.push(
        `INSERT OR REPLACE INTO summaries (id, ${t.columns.map((c) => `"${c}"`).join(', ')}, updated_at) VALUES (${sqlId()}, ${values.join(', ')}, datetime('now'));`,
      );
    } else {
      out.push(
        `INSERT OR REPLACE INTO settings (${t.columns.map((c) => `"${c}"`).join(', ')}) VALUES (${values.join(', ')});`,
      );
    }
  }
  out.push('');
}

// 首次部署时给「校园预算」一组能直接用的初始值，打开页面就有数可看。
// 注意：这是示例值，页面里改过之后不要再重跑 seed.sql，否则会被重置回这里。
const DEFAULT_SETTINGS = [
  ['monthlyIncome', '1200'],
  ['monthlyFixed', '100'],
  ['flexBudget', '200'],
  ['weeklyClassHours', '4'],
  ['weeklyStudyHours', '15'],
];
out.push('-- 校园预算初始值（示例，可在页面「校园预算 / 自由基金」里改）');
for (const [k, v] of DEFAULT_SETTINGS) {
  out.push(`INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES (${q(k)}, ${q(v)}, date('now'));`);
}
out.push('');

const sql = out.join('\n');
if (process.argv.includes('--stdout')) {
  process.stdout.write(sql);
} else {
  const target = path.resolve(here, '../seed.sql');
  await writeFile(target, sql, 'utf8');
  console.log(`seed.sql 已生成：${target}`);
}
