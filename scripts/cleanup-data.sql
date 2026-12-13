-- 清空业务数据（保留 settings 里的个人偏好）
-- 用法：npx wrangler d1 execute worker-ledger-db --remote --file=./scripts/cleanup-data.sql
DELETE FROM expenses;
DELETE FROM summaries;
DELETE FROM todos;
