-- 打工人小账本 · 初始数据（由 scripts/import-csv.mjs 从 cloudflare-handoff/data/*.csv 生成）
-- 用法：npx wrangler d1 execute worker-ledger-db --remote --file=./seed.sql

-- expenses：0 行

-- summaries：0 行

-- settings：1 行
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('theme', 'light', '2026-12-12');

-- 校园预算初始值（示例，可在页面「校园预算 / 自由基金」里改）
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('monthlyIncome', '1200', date('now'));
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('monthlyFixed', '100', date('now'));
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('flexBudget', '200', date('now'));
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('weeklyClassHours', '4', date('now'));
INSERT OR REPLACE INTO settings ("设置键", "设置值", "更新时间") VALUES ('weeklyStudyHours', '15', date('now'));
