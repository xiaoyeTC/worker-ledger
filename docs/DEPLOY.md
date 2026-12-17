# 部署手册

从零把这套「打工人小账本」部署到自己的 Cloudflare 账号。全程只用 `wrangler`，不需要打开控制台点按钮。

> 版本要求：`wrangler >= 4.173.1`（`wrangler.toml` 的 `compatibility_date = "2026-12-01"`，旧版 workerd 会直接拒绝启动）。
> 本文所有命令都在项目根目录（含 `wrangler.toml` 的那一层）执行。

## 0. 前置

```bash
node -v            # >= 18
npx wrangler@4.173.1 whoami   # 确认已登录；未登录执行 npx wrangler login
```

`whoami` 需要看到账号名与 `account_id`。若提示 token 过期，重新 `npx wrangler login` 即可。

## 1. 建 D1 数据库

```bash
npx wrangler d1 create worker-ledger-db
```

输出里会有：

```
database_name = "worker-ledger-db"
database_id   = "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
```

把 `database_id` 填进 `wrangler.toml` 的 `[[d1_databases]]` 段（`binding` 必须保持 `"DB"`，代码里用的是 `env.DB`）。

> 这段配置供本地 `wrangler pages dev` 与 `wrangler d1` 命令使用；**线上的 D1 绑定不来自它**（本仓库的 `wrangler.toml` 没有 `pages_build_output_dir`，部署时会被忽略，见 §4 与 §5）。

## 2. 建表 + 初始数据

```bash
npx wrangler d1 execute worker-ledger-db --remote --file=./schema.sql
npx wrangler d1 execute worker-ledger-db --remote --file=./seed.sql
```

- `schema.sql` 幂等（`CREATE TABLE IF NOT EXISTS`），可以重复执行；全新库建五张表：`expenses`、`summaries`、`settings`、`todos`、`login_guard`（登录限速用，`/api/all` 不返回它）。
- `seed.sql` 由 `node scripts/import-csv.mjs` 从 `cloudflare-handoff/data/*.csv` 生成；原始 CSV 里流水与月结都是空的，所以只写入 `theme=light` 和一组「校园预算」示例值（`monthlyIncome=1200`、`monthlyFixed=100`、`flexBudget=200`、`weeklyClassHours=4`、`weeklyStudyHours=15`）。想灌自己的数据：把 CSV 换成真实内容后重新生成即可。
- **已经上线的旧库**（v1，没有 `收支` 列和 `todos` 表）只跑一次增量迁移，不要重跑 `seed.sql`（会把预算改回示例值）：

  ```bash
  npx wrangler d1 execute worker-ledger-db --remote --file=./migrations/002-income-todos.sql
  ```

校验：

```bash
# Windows 下别用 --command "SELECT ..."（cmd 会拆词报 'C:\Program' is not recognized），改用文件
printf 'SELECT "设置键","设置值" FROM settings;\n' > check.sql
npx wrangler d1 execute worker-ledger-db --remote --file=./check.sql
rm check.sql
```

## 3. 建 Pages 项目

```bash
npx wrangler pages project create worker-ledger --production-branch main
```

项目名决定默认域名：`https://worker-ledger.pages.dev`（后缀由 Cloudflare 按名字生成，以实际输出为准）。

## 4. 配置口令（环境变量）

```bash
# 访问口令：自己定，登录时输入
printf 'xiaozhubao-2026' | npx wrangler pages secret put ACCESS_PASSCODE --project-name worker-ledger
# 站点名称（可选）：面板里加 APP_NAME，改完重新部署即可，页面侧栏 / 标签页 / 登录卡片都跟着变

# 会话签名密钥：32 字节随机值，泄漏后需立即更换（会让所有已登录会话失效）
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))" \
  | npx wrangler pages secret put AUTH_SECRET --project-name worker-ledger
```

- 两个变量都缺失时，`/api/*` 返回 `500 服务端未配置访问口令`，页面会提示而不是白屏。
- 改口令：重跑第一条命令即可，**已签发的会话仍然有效**（token 只由 `AUTH_SECRET` 签名）；要让旧会话立刻失效，就同时换 `AUTH_SECRET`。

> 变量有「文本」和「密钥」两种类型：密钥写进去就不可回读（面板显示「值已加密」），改只能整条覆盖；文本可以随时在面板里看和改。
> **面板里的变量能不能编辑，取决于 `wrangler.toml` 里有没有 `pages_build_output_dir`**：有这个字段时，Cloudflare 把配置文件当成配置源（官方原话：*can not edit the same fields in the dashboard*），面板那一整块变成只读，而且每次 `wrangler pages deploy` 都会把文件里的 `[vars]` 重新写回去，面板改过的文本值会被打回。
> 本仓库故意**不写**这个字段：wrangler 部署时会警告 `missing the "pages_build_output_dir" field … Ignoring configuration file for now`，然后忽略该文件——面板因此成为配置源，变量和绑定都能在面板里直接改。`wrangler.toml` 只剩下本地开发和 D1 命令在用。
> 代价：部署时不再由文件注入变量，口令/密钥要么在面板里维护，要么用 `wrangler pages secret put` 单独推送。
- 密钥只存 Cloudflare 侧，不进仓库；本地开发用 `.dev.vars`（已在 `.gitignore` 里）。

## 5. 部署

```bash
npx wrangler pages deploy public --project-name worker-ledger --branch main --commit-dirty=true
```

输出末尾给出 `https://<hash>.worker-ledger.pages.dev`，生产别名是 `https://worker-ledger.pages.dev`。

部署内容包括：

- `public/` 静态资源（只有 `index.html`）
- `functions/` 下的 Pages Functions（自动打包为 `_worker.js`）

> **绑定来源（重要）**：本仓库的 `wrangler.toml` 故意不写 `pages_build_output_dir`（这样面板里的变量才是可编辑的，见 §4），所以 `wrangler pages deploy` 会忽略该文件——`[[d1_databases]]` 只对本地 `wrangler pages dev` 和 `wrangler d1` 命令生效，**不会**被带进线上部署。因此首次部署前必须在 Cloudflare 面板手工绑定一次：Workers & Pages → `worker-ledger` → **Settings → Bindings**（旧版界面在 **Functions → D1 database bindings**）→ 添加 **D1 database**，变量名 `DB` → 数据库 `worker-ledger-db`，保存后重新 `wrangler pages deploy` 一次才生效。漏绑时页面能打开，但所有 `/api/*` 都会返回 `500`（Pages Functions 里 `env.DB` 为 `undefined`）。
>
> 若改用控制台 Git 集成部署，同样要在面板补这条绑定。反过来，如果你更希望由配置文件当配置源：把真实 `database_id` 填进 `wrangler.toml` 并取消注释 `pages_build_output_dir = "public"`，之后每次 `wrangler pages deploy` 都会按文件写入 D1 绑定与 `[vars]`；代价是面板里的变量 / 绑定整块变成只读。

## 5.5 绑定自定义域名（可选）

Pages 默认域名 `https://<项目名>.pages.dev` 已经能用了。要换成自己的域名（本例 `ledger.example.com`），分两步：

**① 在 Pages 项目里登记域名**

控制台：Pages 项目 → **Custom domains** → **Set up a custom domain** → 输入 `ledger.example.com` → 激活。
命令行（`pages:write` 权限即可）：

```bash
curl -X POST "https://api.cloudflare.com/client/v4/accounts/$ACCOUNT_ID/pages/projects/worker-ledger/domains" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" -H 'content-type: application/json' \
  -d '{"name":"ledger.example.com"}'
```

**② 在同一个 zone 里加 DNS 记录**

| 类型 | 名称 | 内容 | 代理 |
| --- | --- | --- | --- |
| CNAME | `jz` | `worker-ledger.pages.dev` | 已代理（橙色云） |

> 用 API 加自定义域名时，Cloudflare **不会**替你建 DNS 记录（控制台流程才会），所以要手动补这一条。记录生效后 Pages 里的域名状态会从 `pending` 变成 `active`，Universal SSL 同时签发，`https://ledger.example.com` 即可访问。

**③ 确认**

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://ledger.example.com/        # 200
curl -s -o /dev/null -w '%{http_code}\n' https://ledger.example.com/api/all # 401
```

> 注意：`wrangler` 的 OAuth 令牌默认**没有** `dns_records:write` 权限，用 `curl` 建 DNS 记录会返回 `403 code 10000 Authentication error`。要么在控制台点两下，要么单独建一个带 `Zone → DNS → Edit` 的 API Token。
>
> 自定义域名走 Cloudflare 代理时，边缘会注入 Web Analytics 的 `static.cloudflareinsights.com/beacon.min.js`。它是 Cloudflare 自己加的，与本站代码无关；某些内网环境加载不到会在控制台留一条 `ERR_TIMED_OUT`，`scripts/e2e.mjs` 已把这一条排除在「控制台无报错」之外。

## 6. 验收清单

```bash
BASE=https://ledger.example.com   # 或 https://worker-ledger.pages.dev

# 1) 首页能打开，且已不含宿主注入脚本
curl -s $BASE/ | grep -c '__SMART_PAGE__'      # 期望 0

# 2) 未授权被拦
curl -s -o /dev/null -w '%{http_code}\n' $BASE/api/all          # 期望 401

# 3) 登录拿 Cookie
curl -s -c jar.txt -X POST $BASE/api/login \
  -H 'content-type: application/json' -d '{"passcode":"<你的口令>"}'   # 期望 200

# 4) 四张表都能读到（返回里应有 expenses / summaries / settings / todos 四个数组，settings 含 theme=light，值域 light / dark / auto）
curl -s -b jar.txt $BASE/api/all
```

浏览器侧（建议用无痕窗口，避免旧缓存）：

1. 输入口令进入账本；
2. 「10 秒记账」新增一笔（切到「收入」再记一笔收入）→ 刷新后仍在；
3. 另开一个无痕窗口登录 → 能看到同一笔（同一份 D1 数据）；
4. 在第二个窗口改金额 → 第一个窗口 7 秒内自动刷新；
5. 删除 → 两个窗口都消失；
6. DevTools 切 390×844，六个页签均无横向滚动条；
7. Console 无红色报错。

## 7. 本地调试

```bash
npm install
npm run db:local && npm run seed:local
npm run dev            # http://127.0.0.1:8788
```

本地口令取 `.dev.vars` 里的 `ACCESS_PASSCODE`（示例为 `dev-passcode`）。本地 D1 数据存在 `.wrangler/state` 下，删掉该目录即重置。

## 8. 回滚 / 重新部署

```bash
# 看历史部署
npx wrangler pages deployment list --project-name worker-ledger

# 重新部署当前目录（覆盖生产）
npx wrangler pages deploy public --project-name worker-ledger --branch main
```

D1 数据不随部署变化。下面的 SQL 会清空**全部**业务数据（流水、月结、待办、设置、登录限速记录），**只允许在你自己的测试环境执行，生产账本不要跑**；生产误删只能靠 `wrangler d1 time-travel restore` 回滚：

```bash
printf 'DELETE FROM expenses; DELETE FROM summaries; DELETE FROM todos; DELETE FROM settings; DELETE FROM login_guard;\n' > reset.sql
npx wrangler d1 execute worker-ledger-db --remote --file=./reset.sql
rm reset.sql
```

## 9. 常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| `This Worker requires compatibility date ... newest date supported ...` | wrangler 太旧，升级到 `4.173.1+` |
| `--command "SELECT ..."` 报 `'C:\Program' is not recognized` | Windows cmd 拆词，改用 `--file` |
| `Unable to read SQL text file "/tmp/..."` | Windows 版 wrangler 看不到 MSYS 的 `/tmp`，SQL 文件放项目目录 |
| 页面一直转圈 / 401 | 未登录或 `AUTH_SECRET` 换过，重新输入口令 |
| 保存提示「写入失败」 | 点提示里的「重试」；若持续失败看 `npx wrangler pages deployment tail` 日志 |
| 换设备看不到数据 | 确认访问的是同一个域名（不同 Pages 项目 = 不同 D1） |
| 在面板改了 `ACCESS_PASSCODE`，旧口令还能登 | Pages 的环境变量只在**下一次部署**时注入。改完必须重新 `wrangler pages deploy` 一次，运行中的旧部署不会热更 |
| 改完口令，当前浏览器没被踢下线 | 会话是 `AUTH_SECRET` 签名的独立 Cookie，与口令无关；要验证请开无痕窗口。想强制所有人重新登录就换 `AUTH_SECRET` 并重新部署 |
| 面板「创建部署」能不能代替 wrangler | 能，但它是整站重传：传错目录或漏了 `functions/` 会让 `/api/*` 全部 404。日常用 wrangler 部署更稳 |
| 自定义域名打开还是旧版页面 | CNAME 目标写成了**某一次部署**的地址（形如 `9a72521f.<项目>.pages.dev`），它会永远停在那次部署。改成项目域名 `<项目>.pages.dev`（不带部署 ID），等 1 分钟即可跟上最新部署 |
| 登录提示「尝试次数过多，请在 N 分钟后重试」 | 防爆破生效：同一 IP 15 分钟内错 5 次会锁 10 分钟，期间口令正确也返回 `429`。等倒计时结束，或 `DELETE FROM login_guard WHERE 键 = ...` 清掉自己那一行（键是 `sha256(IP\|AUTH_SECRET)` 的前 16 字节 hex，认不出来就整表清空） |

## 10. 交互细节（v10 / v11）

- **删除要两步**：记账流水、月度总结、待办都是「先点一次变『确认删除』，2.6 秒内再点才真删」，避免手滑。
- **首页一句话会轮换**：12 条文案每 7 秒换一条，切到后台标签页时暂停。
- **切回奶油薄荷侧栏不能空**：`applyLayout` 早期版本只在 `.sidebar` 里找品牌/导航/底部按钮，节点被搬到 `#top-nav` 后就找不到了，切回来会留下空侧栏。v11 改成从整个文档查，并在 `#top-nav` 空时把它移除。
