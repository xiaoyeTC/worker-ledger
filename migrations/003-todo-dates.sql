-- 003：待办加「开始 / 截止」日期范围（图2 需求：多久到多久）
-- 对已有库执行一次即可；新库直接跑 schema.sql 不需要这个文件。
ALTER TABLE todos ADD COLUMN "开始" TEXT NOT NULL DEFAULT '';
ALTER TABLE todos ADD COLUMN "截止" TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_todos_due ON todos("截止");
