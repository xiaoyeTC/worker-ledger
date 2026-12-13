-- 004：登录失败计数 / 锁定（防口令爆破）
-- 只存 IP 的哈希（IP + AUTH_SECRET 做 SHA-256），不落明文 IP。
CREATE TABLE IF NOT EXISTS login_guard (
  键        TEXT PRIMARY KEY,          -- sha256(ip|AUTH_SECRET) 前 32 位
  失败次数  INTEGER NOT NULL DEFAULT 0,
  更新时间  TEXT NOT NULL,             -- ISO8601
  锁定到    TEXT                       -- ISO8601，空表示未锁定
);

CREATE INDEX IF NOT EXISTS idx_login_guard_updated ON login_guard("更新时间");
