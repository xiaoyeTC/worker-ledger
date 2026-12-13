-- ⚠️ 危险：这个脚本会 DELETE 掉 expenses / summaries / todos 三张表的所有数据。
--
-- 只允许在本地开发库使用：
--   npx wrangler d1 execute worker-ledger-db --local --file=./scripts/cleanup-data.sql
--
-- 绝对不要对 --remote 执行。生产库里是用户的真实账本，删掉要靠 D1 Time Travel 回滚：
--   npx wrangler d1 time-travel restore worker-ledger-db --timestamp="2026-12-13T11:15:00Z"
-- （需要先在 wrangler.toml 里填真实 database_id）
--
-- 生产验收时改用「按标记删自己的测试数据」，不要再整表清空。
DELETE FROM expenses;
DELETE FROM summaries;
DELETE FROM todos;
