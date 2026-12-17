# 打工人小账本

一个跑在 Cloudflare 上的记账小应用：**Cloudflare Pages 托管静态页 + Pages Functions 提供 REST API + D1 存数据**。
零前端框架、零 CDN、零构建步骤，一个 `wrangler pages deploy` 就能上线，数据只有一份在 D1 里——换设备、换浏览器、无痕窗口打开都是同一本账。

界面默认是奶油薄荷手账风（另有「暖纸」「拾光」两套皮肤，每套可选浅色 / 深色 / 跟随系统）：桌面侧栏或顶部导航 / 手机底部 Tab、内联 SVG 图标、小猪存钱罐插画、原生 SVG 存款曲线。
功能上除了常规流水与月度总结，还有「10 秒记账」（每笔支出换算成要打多久工）、自由基金与安全垫、校园预算、校园待办和大学生情景模拟。

![桌面端首页](docs/screenshots/06-dashboard-1440.png)

## 目录

- [特性](#特性)
- [技术栈](#技术栈)
- [目录结构](#目录结构)
- [本地跑起来](#本地跑起来)
- [部署到 Cloudflare](#部署到-cloudflare)
- [API](#api)
- [数据表](#数据表)
- [鉴权与安全](#鉴权与安全)
- [测试](#测试)
- [设计说明](#设计说明)
- [已知限制](#已知限制)
- [License](#license)

## 特性

- **一份数据，多端同步**：页面每 7 秒轮询 `GET /api/all`；正在提交写入（`busyCount > 0`）或标签页隐藏时暂停；只有你正在编辑已有记录时才不回填表单，不会覆盖正在输入的内容；预算参数保存完成后轮询自动恢复（v16）。
- **访问口令 + 会话**：`ACCESS_PASSCODE` 放环境变量，登录后签发 HMAC 签名的 HttpOnly Cookie（30 天）。未授权 API 一律 401，前端弹口令遮罩而不是白屏。
- **防爆破**：按来源 IP（只存 `sha256(ip|AUTH_SECRET)`）统计失败次数，15 分钟内错 5 次锁 10 分钟，期间口令正确也返回 429。
- **金额支持算式**：金额框可以直接写 `15+15`、`3×4`、`20÷5`、`(2+3)*4`，边输边显示结果，失焦后落成数字；手写递归下降解析器，不用 `eval`。
- **主题三态**：浅色（太阳）/ 深色（月亮）/ 自动（跟随系统），选择写回 `settings.theme`，跨设备保持。
- **三套皮肤**：奶油薄荷（原版手账）/ 暖纸（首富的记账本）/ 拾光（大学生活手记），和主题放在同一个菜单里，选择写回 `settings.skin`；每套皮肤各有浅色与深色两版，共 6 种外观。
- **失败可见**：读写失败有中文提示和「重试」按钮，不静默丢数据；重试新建流水 / 待办时复用同一个客户端 id，服务端幂等（重复提交返回 `duplicate: true`），不会重复入账；`localStorage` 只做首帧主题预着色和未提交草稿，不当主存储。
- **原生实现**：无 React/Vue，无 npm 前端依赖，无 CDN；图标是内联 SVG sprite，曲线是手写 SVG path。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | 单文件 HTML + 原生 JS（IIFE），CSS 变量做主题 |
| 后端 | Cloudflare Pages Functions（Workers 运行时，ESM） |
| 数据库 | Cloudflare D1（SQLite），5 张表 |
| 鉴权 | HMAC-SHA256 签名 Cookie（WebCrypto），无第三方依赖 |
| 工具链 | wrangler 4 / Node 18+ / Python 3（只在重新生成页面时用） |

```
浏览器（public/index.html，零依赖原生 JS）
   │  fetch /api/*（同源，Cookie 会话）
   ▼
Pages Functions（functions/api/**，Workers 运行时）
   │  鉴权中间件 → 参数校验/归一化 → SQL
   ▼
D1（expenses / summaries / settings / todos / login_guard）
```

## 目录结构

```
.
├── public/
│   └── index.html              # 整站（CSS / SVG / JS 全在这一个文件里）
├── functions/api/              # Pages Functions，文件路径即路由
│   ├── _middleware.js          # 鉴权：除 /api/login 外全部要会话
│   ├── _shared.js              # 响应封装、Cookie、HMAC、时间工具
│   ├── _model.js               # 列定义、字段归一化、校验
│   ├── all.js                  # GET /api/all 一次拉四张表（轮询用）
│   ├── login.js / logout.js    # 口令登录、退出
│   ├── expenses/               # GET/POST /api/expenses，GET/PUT/DELETE /api/expenses/:id
│   ├── summaries/              # 同上，月度总结
│   ├── todos/                  # 同上，校园待办
│   └── settings/               # POST /api/settings 按键 upsert
├── schema.sql                  # 建表 + 索引
├── seed.sql                    # 初始数据（示例设置）
├── migrations/                 # 线上旧库的增量迁移，按序号跑
├── wrangler.toml               # D1 binding / Pages 配置
├── scripts/
│   ├── e2e.mjs                 # CDP 端到端验收（128 项断言）
│   ├── cleanup-data.sql        # 清空流水/月结/待办，保留设置
│   └── patch-v*.py             # 页面增量改造脚本（见「设计说明」）
└── docs/
    ├── DEPLOY.md               # 从零部署、改口令、绑域名、常见问题
    └── screenshots/            # 验收截图
```

## 本地跑起来

前置：Node 18+、一个 Cloudflare 账号（本地开发其实不需要）。

```bash
npm install                     # 只装 wrangler

cp .dev.vars.example .dev.vars  # 本地口令与签名密钥
npx wrangler d1 execute worker-ledger-db --local --file=./schema.sql
npx wrangler d1 execute worker-ledger-db --local --file=./seed.sql

npx wrangler pages dev public --port 8788 --ip 127.0.0.1
# 打开 http://127.0.0.1:8788 ，口令见 .dev.vars 里的 ACCESS_PASSCODE
```

`wrangler pages dev` 会把 `functions/` 一起挂起来，所以本地和线上走的是同一套 API。
数据库落在 `.wrangler/state/`，删掉这个目录就等于重置本地库。

## 部署到 Cloudflare

最短路径（细节和排错见 [`docs/DEPLOY.md`](docs/DEPLOY.md)）：

```bash
# 1. 建库：输出里的 database_id 填进 wrangler.toml（本地开发与 d1 命令要用）
npx wrangler d1 create worker-ledger-db

# 2. 建表 + 灌初始数据（schema.sql 幂等，会建 5 张表）
npx wrangler d1 execute worker-ledger-db --remote --file=./schema.sql
npx wrangler d1 execute worker-ledger-db --remote --file=./seed.sql

# 3. 建 Pages 项目
npx wrangler pages project create worker-ledger --production-branch main

# 4. 口令与签名密钥（写进 Pages 环境变量，不要进仓库）
npx wrangler pages secret put ACCESS_PASSCODE --project-name worker-ledger
npx wrangler pages secret put AUTH_SECRET     --project-name worker-ledger

# 5. 部署
npx wrangler pages deploy public --project-name worker-ledger --branch main
```

部署完拿到 `https://<项目名>.pages.dev`。想绑自己的域名，见 `docs/DEPLOY.md` 的「绑定自定义域名」。

> **⚠️ 第一次部署前还要在面板绑一次 D1**：本仓库的 `wrangler.toml` 故意不写 `pages_build_output_dir`（原因见下），`wrangler pages deploy` 会忽略该文件，里面的 `[[d1_databases]]` 只对本地 `wrangler pages dev` 和 `wrangler d1` 命令生效，**不会**被带进线上部署。请到 Cloudflare 面板 → Workers & Pages → `worker-ledger` → **Settings → Bindings**（旧版界面在 **Functions → D1 database bindings**）添加一条 D1 database binding：变量名 `DB` → 数据库 `worker-ledger-db`，保存后重新部署一次（`npx wrangler pages deploy public --project-name worker-ledger --branch main`）才会生效。没绑定时页面能打开，但所有 `/api/*` 会返回 500（`env.DB` 未定义）。
> 如果你更希望让 `wrangler.toml` 当配置源：把 `database_id` 换成真实 id 并取消注释 `pages_build_output_dir = "public"`，之后每次 `wrangler pages deploy` 都会按文件写入 D1 绑定与 `[vars]`；代价是面板里的变量 / 绑定变成只读（见下）。

> 注意：环境变量在**部署时**注入。在面板里改了 `ACCESS_PASSCODE` 必须重新部署一次才生效，旧部署会继续用旧口令。

> 变量有「文本」和「密钥」两种类型：密钥写进去就不可回读（面板显示「值已加密」），改只能整条覆盖；文本可以随时在面板里看和改。
> **面板里的变量能不能编辑，取决于 `wrangler.toml` 里有没有 `pages_build_output_dir`**：有这个字段时，Cloudflare 把配置文件当成配置源（官方原话：*can not edit the same fields in the dashboard*），面板那一整块变成只读，而且每次 `wrangler pages deploy` 都会把文件里的 `[vars]` 重新写回去，面板改过的文本值会被打回。
> 本仓库故意**不写**这个字段：wrangler 部署时会警告 `missing the "pages_build_output_dir" field … Ignoring configuration file for now`，然后忽略该文件——面板因此成为配置源，变量和绑定都能在面板里直接改。`wrangler.toml` 只剩下本地开发和 D1 命令在用。
> 代价：部署时不再由文件注入变量，口令/密钥要么在面板里维护，要么用 `wrangler pages secret put` 单独推送。

## API

所有接口同源，除 `POST /api/login`、`POST /api/logout`、`GET /api/meta` 外都需要会话 Cookie；未授权返回 `401 {"ok":false,"error":"..."}`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/all` | 一次返回 `{expenses, summaries, settings, todos, version, serverTime}`，轮询用 |
| GET | `/api/meta` | 公开接口，返回 `{appName}`（取自环境变量 `APP_NAME`），登录页也要用 |
| GET | `/api/expenses` | 流水列表 |
| POST | `/api/expenses` | 新增流水 |
| PUT / DELETE | `/api/expenses/:id` | 修改 / 删除 |
| GET / POST | `/api/summaries` | 月度总结列表 / 新增 |
| PUT / DELETE | `/api/summaries/:id` | 修改 / 删除 |
| GET / POST | `/api/todos` | 待办列表 / 新增 |
| PUT / DELETE | `/api/todos/:id` | 修改 / 删除 |
| GET / POST | `/api/settings` | 设置列表 / 按「设置键」upsert |
| GET / POST | `/api/login` | 查会话状态 / 用口令换 Cookie |
| POST | `/api/logout` | 清 Cookie |

写接口的幂等约定（v16）：

- `POST /api/expenses`、`POST /api/todos` 可以带客户端生成的 `id`（8–64 位字母、数字、`-` 或 `_`，前端用 `crypto.randomUUID()`）。同一个 `id` 重复提交不会多插一条，返回 `200 {"ok":true,"record":{…},"duplicate":true}`；首次创建返回 `201`。
- `PUT /api/expenses/:id`、`PUT /api/summaries/:id`、`PUT /api/todos/:id` 是整条替换，重复提交结果相同。
- `DELETE /api/expenses/:id`、`/api/summaries/:id`、`/api/todos/:id` 幂等：记录已经不存在也返回 `200 {"ok":true,"id":"…"}`。
- `POST /api/summaries` 按「月份」upsert，`POST /api/settings` 按「设置键」upsert，天然幂等。

字段用中文列名，和数据库一一对应，例如一条流水：

```json
{
  "id": "1f0c…",
  "日期": "2026-12-13",
  "分类": "吃饭",
  "金额": 30,
  "备注": "食堂午饭",
  "换算工时": 0.85,
  "支出类型": "弹性",
  "收支": "支出"
}
```

## 数据表

| 表 | 关键列 |
| --- | --- |
| `expenses` | 日期 / 分类 / 金额 / 备注 / 换算工时 / 支出类型 / 收支 |
| `summaries` | 月份 / 收入 / 支出 / 结余 / 固定支出 / 弹性支出 |
| `settings` | 设置键（唯一）/ 设置值 / 更新时间（`theme` = light/dark/auto，`skin` = mint/paper/journal） |
| `todos` | 标题 / 周期 / 备注 / 开始 / 截止 / 完成于 |
| `login_guard` | 键（`sha256(ip + AUTH_SECRET)` 前 16 字节 hex）/ 失败次数 / 更新时间 / 锁定到 |

每张业务表都带 `id`（前端新建时用 `crypto.randomUUID()` 生成，服务端也接受自己生成的合法 id）与 `updated_at`；`settings` 以「设置键」为主键。收入流水的 `支出类型` 存空串（v16 起不再写「弹性」）。
索引见 `schema.sql`，`login_guard` 的清理在登录成功与失败计数时顺带做。

## 鉴权与安全

- 口令只存在 Pages 环境变量（`ACCESS_PASSCODE`，密钥或文本类型都行；生产用文本类型是为了能在面板里直接改），比较时用常量时间比较，错误响应延迟 400ms 抹平时序差异。
- 会话 token = `v1.<过期秒>.<HMAC-SHA256>`，签名密钥是 `AUTH_SECRET`，服务端校验，客户端无法伪造；Cookie 是 `HttpOnly; SameSite=Lax; Secure`（HTTPS 下）。
- 改 `ACCESS_PASSCODE` 不会踢掉已登录的浏览器；要让所有旧会话立刻失效，换 `AUTH_SECRET`。
- 数据库里不存明文 IP，`login_guard` 只存哈希。
- 前端 `localStorage` 只放两样东西：主题偏好（首帧预着色，防止深色闪白）和未提交的表单草稿。业务数据永远以 D1 为准。
- 接口不接受 Header 里的明文口令：`X-Ledger-Token` 已删除，`Authorization: Bearer` 只认 HMAC 会话 token，避免绕开登录限速。
- 登录失败计数在一条 SQL 里原子自增（并发也绕不过 5 次上限）；守卫表不可用时登录 fail-closed 返回 503，不会因为数据库抖动就放行。
- 金额上限 ¥1,000,000,000、换算工时上限 1,000,000 小时，越界或非数字一律 400；数据库错误只回通用文案，原文只写服务端日志。

## 测试

> ⚠️ `scripts/cleanup-data.sql` 会清空三张业务表，**只用于本地开发库**（`--local`）。生产库是真实账本，任何时候都不要对 `--remote` 跑它；误删只能用 `wrangler d1 time-travel restore` 回滚。生产验收请让 e2e 自己按标记删除测试数据：每轮测试数据都带 `E2E#<runId>-` 前缀，脚本只删这个前缀的记录，并且**非本地地址默认不清理**，要清必须显式 `ALLOW_PROD_CLEANUP=1`。

`scripts/e2e.mjs` 用 CDP 直接驱动本机 Edge/Chrome，覆盖 128 项断言：401 → 口令遮罩 → 错误口令中文提示 → 登录 → 记收入/支出 → 金额算式 → 待办增删改查与分组 → 换独立 profile（等同无痕）看到同一份数据 → 修改 → 轮询同步 → 删除 → 390px 与 1440px 无横向滚动 → 逐元素越界扫描 → 主题三态 → 皮肤切换与写回 → 切回奶油薄荷后侧栏仍在 → 删除二次确认 → 首页文案轮换 → 控制台无报错。

其中新增的 39 项是 v16 审查修复的专项回归（见下文「v16 审查修复」）：记账时轮询不再停摆、草稿完整恢复（含方向/分类/日期）、响应丢失后重试不重复入账（客户端生成 id + 服务端幂等）、待办按有效截止日判断逾期与分组（每周跨周滚动、每月按月末钳制）、「今天 N 件」不再把逾期算进去、负值 KPI 用警示色、弹性超支文案、收入不再带「支出类型」与「约 N 小时兼职」、月结编辑锁月份且金额支持两位小数、「用本月流水填充」不再四舍五入到元、情景模拟三态（未设目标 / 已达成 / 正常）、图表小金额刻度自适应、主题菜单键盘导航、待办筛选 aria-pressed、手机端待办操作按钮 44px。

```bash
# 本地
BASE=http://127.0.0.1:8788/ PASSCODE=dev-passcode node scripts/e2e.mjs

# 生产
BASE=https://your-domain.example/ PASSCODE=... node scripts/e2e.mjs
```

跑之前建议先清库（有些断言依赖「干净账本」）：

```bash
npx wrangler d1 execute worker-ledger-db --local --file=./scripts/cleanup-data.sql
```

脚本会启动两个浏览器 profile（`.e2e-profile-a` / `.e2e-profile-b`），截图落在 `docs/screenshots/`。
默认找 `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`，其他系统改脚本里的 `EDGE` 常量即可。

## 设计说明

### 数据层替换

页面原本依赖宿主注入的 `window.__SMART_PAGE__.database`（`query` / `addRecord` / `updateRecord` / `deleteRecord` / `onUpdated`）。
改造时把这层换成薄的 `apiJson` 适配层，其余（`mapExpense` / `mapSummary` / `runWrite` / `writeOneSetting` 的调用点与重试语义）保持原样：

| 原 SDK | 现在 |
| --- | --- |
| `db.query(...)` | `fetch('/api/all')` + 本地按表拆分 |
| `db.addRecord / updateRecord / deleteRecord` | `POST/PUT/DELETE /api/{表}` |
| `db.onUpdated` | 7 秒轮询 + 数据签名比对（`POLL_MS=7000`、`pollInFlight` / `busyCount` 防抖、`dataGen` 丢弃过期响应） |
| `runWrite` 失败重试 | 保留：失败给中文提示 + 「重试」按钮，点了重放同一个写操作；新建时前端预先生成 `id`，服务端幂等，重放不会重复入账（v16） |

### 皮肤系统

皮肤主要换「颜色 + 圆角 + 数字字体 + 背景纹理」，版式上只把已有节点在侧栏与顶栏之间搬动（见下面「换版式」），不重写 DOM，所以三套皮肤共用一套模板：

- `html` 上两个属性：`data-theme`（light / dark）与 `data-skin`（mint / paper / journal），组合成 6 种外观。
- 每套皮肤在 `html[data-theme="…"][data-skin="…"]` 下覆写全部 28 个 CSS token（`--paper` / `--ink` / `--positive` / `--brand` / `--line` / `--radius` …），选择器权重高于 `:root` 与 `html[data-theme="dark"]`。
- 主题菜单里分成「主题」和「皮肤」两组，选项写回 `settings.theme` / `settings.skin`，另一台设备打开自动跟随。
- 首帧预着色脚本从 `localStorage['ledger.theme']` / `['ledger.skin']` 读上次的选择，先上色再渲染，避免刷新时闪一下白。
- 设计来源：奶油薄荷是原版手账风；暖纸取自「首富的记账本」（米白纸面 + 横线 + 橄榄绿 + DIN 数字）；拾光取自「拾光集·大学生活手记」（蓝绿渐变 + 白色卡片 + 22px 圆角）。
- 换版式：奶油薄荷用左侧栏；暖纸和拾光切成顶部导航（暖纸是白色圆角导航条 + 墨黑胶囊，拾光是无底色 Tab + 下划线选中态，顶栏保留蓝绿渐变横幅）。DOM 不重写——运行时把已有的 `.brand` / `#desktop-nav` / `.sidebar-footer` 搬进顶部容器，事件监听原样保留，切回奶油薄荷再搬回侧栏。
- 换肤不只是换色：每套皮肤还会重排「表面质感」——暖纸把面板换成白底细边大圆角、侧栏激活态改成墨黑胶囊；拾光给顶栏加蓝绿渐变横幅、卡片改成无边框 + 蓝色柔光、侧栏激活态改成白色浮起。只动 CSS，DOM 与信息结构不变。
- 皮肤自带整块背景时要注意继承：基底 `body` 设了 `background-size: 22px 22px`（点阵纸），换肤后必须同时把 `background-size` 改回 `100% 100%`，否则渐变会被切成 22px 方格。
- 顶部导航的排版约束：`.nav-list` 是 flex 子项，必须写 `min-width: 0` 才会在放不下时内部横向滚动，否则它按内容宽度撑开、把最后一项裁掉（曾经「有趣发现」只剩半个图标）；`.brand` / `.sidebar-footer` 从侧栏搬过来时会带上原来的虚线边框，要在 `.top-nav` 作用域里 `border: 0` 清掉。宽度不足时按 1280 / 1120 两级依次收掉品牌标题、品牌整块和按钮文字。

### 页面生成链

`public/index.html` 是从一份原始设计稿按锚点增量生成的，改造脚本可追溯、可重复执行：

```bash
python scripts/build-page.py      # 原始设计稿 → public/index.html（数据层换成 /api）
python scripts/patch-v2.py        # + 收入流水 / 校园待办
python scripts/patch-v3.py        # + 待办日期范围 / 分组 / 侧栏顺序
python scripts/patch-v4.py        # + 主题三态与深色配色
python scripts/patch-v5.py        # + 金额算式
python scripts/patch-v6.py        # + 「最近 N 笔」标题跟真实条数走
python scripts/patch-v7.py        # + 三套皮肤（奶油薄荷 / 暖纸 / 拾光）
python scripts/patch-v8.py        # + 皮肤外观增强（白卡 / 胶囊导航 / 渐变顶栏）
python scripts/patch-v9.py        # + 版式模板（暖纸/拾光切成顶部导航）
python scripts/patch-v10.py       # + 记账删除二次确认、首页一句话轮换
python scripts/patch-v11.py       # 修复切回奶油薄荷后侧栏被搬空
python scripts/patch-v12.py       # + 顶部导航排版（7 项不再被裁、去掉多余虚线）
python scripts/patch-v13.py       # + 顶部导航居中分布（放不下时自动退回左对齐）
python scripts/patch-v14.py       # 健壮性修复（收入不再算弹性支出 / 设置失败重试 / 轮询丢快照 / 草稿分表单）
python scripts/patch-v15.py       # 站点名称改由环境变量 APP_NAME 驱动（/api/meta）
python scripts/patch-v16.py       # 审计修复：轮询/草稿/幂等重试、待办有效截止日、对比度、月结与情景模拟等（见下）
```

原始设计稿不随仓库分发（属个人设计稿），所以这几个脚本要配 `SOURCE_HTML` 环境变量指到你的副本才能跑；
日常改样式或加功能，直接改 `public/index.html`，或者照 `patch-*.py` 的写法新加一个增量脚本——每个脚本都会校验锚点唯一，对不上就整体失败，不会改出半个页面。

### v16 审查修复

2026-12 对线上版本做了一次只读 UI + 功能审查（报告不进仓库），随后按审查结论修了以下问题。前端改动全部在 `scripts/patch-v16.py`（43 处 JS/CSS 替换 + 11 处 HTML 替换 + 移除 1 行死字段），后端改了 `functions/api/_model.js`、`expenses/`、`todos/`、`summaries/`。

**严重（数据正确性 / 丢数据风险）**

| 编号 | 原来的现象 | 现在 |
| --- | --- | --- |
| C-01 | 在预算/自由基金表单里改过参数、或在记账表单打过字之后，7 秒轮询永久停摆（`isEditing()` 把 `dirtyForms` 当成永远在编辑） | 轮询只让位给「正在提交」和「正在编辑已有记录」；参数保存成功、表单提交或重置后清除脏标记；轮询拿到新数据时，只在没在编辑时才回填表单，不会覆盖你正在输入的内容 |
| C-02 | 提交后响应丢失（超时/断网），点「重试」会把同一笔再 POST 一次 → 重复入账 | 新建流水/待办时前端先生成稳定 id，重试复用同一个 id；服务端 `POST /api/expenses`、`POST /api/todos` 改为 `ON CONFLICT(id) DO NOTHING`，已存在则返回 200 + `duplicate: true`；`DELETE` 改为幂等；月结按月份 upsert、设置按键 upsert 本来幂等，PUT 也天然幂等 |
| C-03 | 刷新后草稿只恢复金额和备注：方向、分类、日期、周期被重置回默认（收入变支出） | 草稿显式覆盖所有字段：先恢复方向并重建对应分类选项，再回填分类/日期（校验格式）/金额/备注；恢复后刷新金额提示与月结合计预览 |

**一般（体验 / 可读性 / 语义）**

| 编号 | 原来的现象 | 现在 |
| --- | --- | --- |
| M-01 | 深色下待办：已完成勾选框白字亮底 1.76:1、筛选选中态与未选中几乎一样、确认删除与普通删除同色、拾光/暖纸深色主按钮对比不足 | 追加高优先级深色规则：勾选/筛选选中用亮底深字，确认删除用红底深字；拾光深色主按钮 `#8fb6e8`、暖纸深色 `#a8ce7e` 均配深字 |
| M-02 | 深色下登录遮罩仍是一整块亮白卡片；输入框无标签 | 遮罩颜色改用 CSS 变量跟随主题；`role="dialog"` + `aria-labelledby`，输入框 `aria-label="访问口令"`，错误消息 `role="alert"` |
| M-03 | 启动时连不上服务器，文案说「请点重试」但页面上没有重试按钮 | `boot()` 失败时显示 `#storage-alert` 错误横幅与可点的「重试」按钮，点它重新走 `boot()`；恢复后自动清横幅 |
| M-04 | 编辑月度总结时把月份改到已存在的月份，永远 409，只能取消 | 编辑态月份输入框只读，标题提示「编辑时不能改月份；要换月份请取消后新建」 |
| M-05 | 月结金额只收整数（step=1），流水有小数；「用本月流水填充」各自四舍五入到元，和明细对不上 | 月结三个金额框 `step="0.01"`；填充与 `summaryProps` 统一保留两位小数 |
| M-06 | 收入流水也落库 `支出类型: 弹性`，列表显示「弹性」，toast 还写「约 N 小时兼职」 | 收入 `支出类型` 存空串、列表不显示类型、toast 只写「收入已存到线上」 |
| M-07 | 弹性超支时首页写「还剩 -¥50，慢慢花」，预算页负数照显；预算/自由基金可以填负数并参与计算 | 超支显示「本月弹性预算已超支 ¥50，接下来省着点」/「超支 ¥50」；负数输入被拒绝并还原为上次保存的值 |
| M-08 | 金额算式非法时，旧的「≈ N 小时兼职」预览还留在那 | 非法算式清空预览并标红提示，提交也被拦下 |
| M-09 | 没设目标或目标已达成时，情景模拟三张卡都是「0 个月」且全标「最快」 | 未设目标：`— / 先设目标`；已达成：`已达成 / 目标已达成`；只有正常状态且额外结余 > 0 的方案才标「最快」 |
| M-10 | 待办计数「今天 N 件」把逾期项也算进去 | 只统计今天到期；逾期单独在分组里 |
| M-11 | 带截止日的每周/每月待办：本周勾掉后，跨周/跨月 `完成于` 失效，同一个旧截止日立刻变成「已逾期 N 天」 | 新增 `todoEffectiveDue()`：每周待办取本周对应的星期几，每月待办取当月对应日（按月末钳制）；逾期、逾期天数、分组、卡片显示都用有效截止日；存库的仍是原始截止日 |
| M-12 | 首页「本月可用额度」、预算页「每天可用」为负数时仍是绿色 `positive` | 负数切到 `expense-color`（警示红），0 或正数保持原样 |
| M-13 | 六个子页顶部横幅标题与内容区 H2 一字不差，一屏两遍「自由基金」 | 横幅保留，内容区 H2 改成引导短句（如「离想去的地方还有多远」），id 与 `aria-labelledby` 不变 |
| M-14 | 自由基金曲线 Y 轴小金额三档全是 `¥0k`；目标月份只展示不参与判断 | 小于 1000 时刻度显示 `¥0 / ¥27 / ¥54`；目标月份与预计达成月份比较，给出「可按期达成 / 比目标月份晚 N 个月 / 目标月份已过 / 已达成」提示 |
| M-15 | 浅色下 muted 小字、危险色按钮、次要按钮文字对比度不足（3.0–3.9:1） | 三套皮肤浅色分别加深 `--muted / --danger / --warning`；次要按钮文字用 `--positive-strong`（`:not(.active)`，不压过选中态）；六种外观实测文字对比度最低 4.94:1 |
| M-16 | 自由基金「估算起始月」是死字段，存了不参与任何计算 | 表单与 `FREEDOM_KEYS` 移除该字段 |

**优化（细节）**

| 编号 | 内容 |
| --- | --- |
| L-01 | 预算/自由基金空闲状态文案「等待同步」→「已同步」 |
| L-02 | 拾光皮肤浅色下收入选中态被通用规则覆盖成蓝色 → 恢复暖黄底深黄字（深色仍为 `--sun` 底 `#3a2a08`） |
| L-03 | 图例里目标线的圆点改用 `var(--blue)`，与曲线上目标线同色 |
| L-04 | 待办筛选按钮加 `aria-pressed`；主题菜单打开后聚焦当前项，支持 ↑ ↓ Home End Esc（Esc 关闭并把焦点还给按钮）；`#sync-button` / `#mobile-sync-button` 加 `aria-label` |
| L-05 | 手机（≤767px）待办「编辑/删除」按钮高度补到 44px |

**未在本次处理（记录在案）**

- L-06 增量同步：仍是每 7 秒全量拉 `/api/all`，数据量变大后请求体积线性增长。
- L-07 站点名称闪现：`/api/meta` 返回前标题先显示默认「打工人小账本」。
- L-08 360px 宽首页最近记录标题按设计省略号截断。
- 已知限制里的「toast 偶尔挡住保存按钮」与「预算/月结金额框不支持算式」保持不变。

## 已知限制

- 同步是 7 秒轮询，不是实时推送；同一秒内两边同时改同一条记录时，后写入的覆盖先写入的（没有冲突合并）。
- 口令是单用户模式，没有多账号、没有按用户隔离数据。
- 移动端弹 toast 时偶尔会挡住表单底部的保存按钮（约 2 秒后自动消失）。
- 金额算式只接在记账金额框上；校园预算与月度总结的金额框还是纯数字输入。

## License

[MIT](LICENSE)
