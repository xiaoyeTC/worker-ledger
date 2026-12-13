-- 打工人小账本 · 增量迁移 002：收入流水 + 校园待办
-- 只对「已经上线的旧库」执行一次；全新库直接跑 schema.sql 即可，不需要执行本文件。
-- 用法：npx wrangler d1 execute worker-ledger-db --remote --file=./migrations/002-income-todos.sql
--
-- 说明：SQLite 的 ADD COLUMN 没有 IF NOT EXISTS，重复执行会报
--       "duplicate column name: 收支"，属于预期，跳过即可。

ALTER TABLE expenses ADD COLUMN "收支" TEXT NOT NULL DEFAULT '支出';
CREATE INDEX IF NOT EXISTS idx_expenses_direction ON expenses("收支");

CREATE TABLE IF NOT EXISTS todos (
  id          TEXT PRIMARY KEY,
  "标题"      TEXT NOT NULL,
  "周期"      TEXT NOT NULL DEFAULT '长期',
  "备注"      TEXT NOT NULL DEFAULT '',
  "完成于"    TEXT NOT NULL DEFAULT '',
  "更新时间"  TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_todos_cycle ON todos("周期");
