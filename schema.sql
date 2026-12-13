-- 打工人小账本 · D1 建表脚本
-- 字段严格对应 cloudflare-handoff/schema/*.json 的三张表（中文字段名原样保留）
-- 另有两处向后兼容的扩展：
--   expenses."收支"  → 支出 / 收入（原表只记支出，2026-12 增加收入流水）
--   todos            → 校园待办（每周 / 每月 / 长期）
-- 用法：npx wrangler d1 execute worker-ledger-db --remote --file=./schema.sql

-- 1) 流水表（支出 + 收入）
CREATE TABLE IF NOT EXISTS expenses (
  id          TEXT PRIMARY KEY,
  "日期"      TEXT NOT NULL,
  "分类"      TEXT NOT NULL DEFAULT '其他',
  "金额"      REAL NOT NULL DEFAULT 0,
  "备注"      TEXT NOT NULL DEFAULT '',
  "换算工时"  REAL NOT NULL DEFAULT 0,
  "支出类型"  TEXT NOT NULL DEFAULT '弹性',
  "收支"      TEXT NOT NULL DEFAULT '支出',
  updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_expenses_date      ON expenses("日期" DESC);
CREATE INDEX IF NOT EXISTS idx_expenses_category  ON expenses("分类");
CREATE INDEX IF NOT EXISTS idx_expenses_kind      ON expenses("支出类型");
CREATE INDEX IF NOT EXISTS idx_expenses_direction ON expenses("收支");

-- 2) 收支总结表（月度）
CREATE TABLE IF NOT EXISTS summaries (
  id          TEXT PRIMARY KEY,
  "月份"      TEXT NOT NULL,
  "收入"      REAL NOT NULL DEFAULT 0,
  "支出"      REAL NOT NULL DEFAULT 0,
  "结余"      REAL NOT NULL DEFAULT 0,
  "固定支出"  REAL NOT NULL DEFAULT 0,
  "弹性支出"  REAL NOT NULL DEFAULT 0,
  updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_summaries_month ON summaries("月份");

-- 3) 个人设置表（key-value，设置键唯一）
CREATE TABLE IF NOT EXISTS settings (
  "设置键"    TEXT PRIMARY KEY,
  "设置值"    TEXT NOT NULL DEFAULT '',
  "更新时间"  TEXT NOT NULL DEFAULT ''
);

-- 4) 校园待办表
CREATE TABLE IF NOT EXISTS todos (
  id          TEXT PRIMARY KEY,
  "标题"      TEXT NOT NULL,
  "周期"      TEXT NOT NULL DEFAULT '一次性',
  "备注"      TEXT NOT NULL DEFAULT '',
  "开始"      TEXT NOT NULL DEFAULT '',
  "截止"      TEXT NOT NULL DEFAULT '',
  "完成于"    TEXT NOT NULL DEFAULT '',
  "更新时间"  TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_todos_cycle ON todos("周期");
CREATE INDEX IF NOT EXISTS idx_todos_due ON todos("截止");

-- 5) 登录失败计数 / 锁定（防口令爆破，只存 IP 哈希）
CREATE TABLE IF NOT EXISTS login_guard (
  键        TEXT PRIMARY KEY,
  失败次数  INTEGER NOT NULL DEFAULT 0,
  更新时间  TEXT NOT NULL,
  锁定到    TEXT
);

CREATE INDEX IF NOT EXISTS idx_login_guard_updated ON login_guard("更新时间");
