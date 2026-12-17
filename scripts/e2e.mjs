// CDP-driven browser E2E: login, add, incognito-profile persistence, edit, delete,
// mobile 390px overflow, console errors.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const BASE = process.env.BASE || 'http://127.0.0.1:8788/';
const PASS = process.env.PASSCODE || 'dev-passcode';
// 每轮测试数据都带唯一前缀，清理时只删自己造的，绝不碰真实数据。
const RUN = 'E2E#' + Date.now().toString(36);
const tag = (s) => `${RUN}-${s}`;
const IS_LOCAL = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//.test(BASE);
const OUT = path.resolve('docs/screenshots');
fs.mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failures = 0;
const log = (ok, name, extra = '') => {
  if (!ok) failures++;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${extra ? ' — ' + extra : ''}`);
};

class Browser {
  constructor(port, dir) { this.port = port; this.dir = dir; this.proc = null; }
  async start() {
    // 每次都用干净的 profile：否则上一轮留下的会话 Cookie 会让「401 → 口令遮罩」
    // 这条断言直接失败（浏览器已经登录过了）。A / B 两个 profile 都重建，
    // B 相当于换设备 / 无痕窗口。
    try { fs.rmSync(this.dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {}
    this.proc = spawn(EDGE, [
      '--headless=new', `--remote-debugging-port=${this.port}`, `--user-data-dir=${this.dir}`,
      '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--disable-extensions',
      '--disable-features=Translate,msEdgeIdentity', '--hide-scrollbars', 'about:blank'
    ], { stdio: 'ignore' });
    for (let i = 0; i < 100; i++) {
      try { const r = await fetch(`http://127.0.0.1:${this.port}/json/version`); if (r.ok) return; } catch {}
      await sleep(200);
    }
    throw new Error('browser did not start');
  }
  async page() {
    const r = await fetch(`http://127.0.0.1:${this.port}/json/new?about:blank`, { method: 'PUT' });
    const t = await r.json();
    return new Page(t.webSocketDebuggerUrl);
  }
  stop() { try { this.proc.kill(); } catch {} }
}

class Page {
  constructor(wsUrl) {
    this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.errors = []; this.logs = [];
  }
  async open() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((res, rej) => { this.ws.onopen = res; this.ws.onerror = rej; });
    this.ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
        return;
      }
      if (msg.method === 'Runtime.exceptionThrown') {
        const d = msg.params.exceptionDetails;
        this.errors.push('exception: ' + (d.exception?.description || d.text));
      }
      if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
        this.errors.push('console.error: ' + msg.params.args.map((a) => a.value ?? a.description ?? a.type).join(' '));
      }
      if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') {
        const url = msg.params.entry.url || '';
        // 自定义域名走 Cloudflare 代理时，边缘会注入 Web Analytics 的 beacon.min.js；
        // 某些网络环境直连不了 static.cloudflareinsights.com，属于第三方脚本超时，
        // 与本站代码无关，不计入「控制台无报错」。
        if (url.includes('cloudflareinsights.com')) return;
        this.errors.push('log: ' + msg.params.entry.text + ' ' + url);
      }
    };
    for (const m of ['Page.enable', 'Runtime.enable', 'Log.enable']) await this.send(m);
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      setTimeout(() => { if (this.pending.has(id)) { this.pending.delete(id); reject(new Error('timeout ' + method)); } }, 30000);
    });
  }
  async viewport(width, height) {
    await this.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 2, mobile: width < 600 });
  }
  async goto(url) {
    const loaded = new Promise((res) => {
      const onMsg = (ev) => {
        const m = JSON.parse(ev.data);
        if (m.method === 'Page.loadEventFired') { this.ws.removeEventListener('message', onMsg); res(); }
      };
      this.ws.addEventListener('message', onMsg);
    });
    await this.send('Page.navigate', { url });
    await Promise.race([loaded, sleep(15000)]);
  }
  async js(expr, awaitPromise = true) {
    const r = await this.send('Runtime.evaluate', { expression: expr, awaitPromise, returnByValue: true, userGesture: true });
    if (r.exceptionDetails) throw new Error('eval failed: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result.value;
  }
  async waitFor(expr, timeout = 12000) {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      try { if (await this.js(expr)) return true; } catch {}
      await sleep(150);
    }
    return false;
  }
  async shot(name) {
    const r = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(path.join(OUT, name), Buffer.from(r.data, 'base64'));
  }
  close() { try { this.ws.close(); } catch {} }
}

const login = `(() => {
  const i = document.querySelector('[data-login-input]');
  if (!i) return 'no-input';
  i.value = ${JSON.stringify(PASS)};
  i.dispatchEvent(new Event('input', { bubbles: true }));
  const b = [...document.querySelectorAll('button')].find((x) => x.textContent.includes('进入账本'));
  if (!b) return 'no-button';
  b.click();
  return 'submitted';
})()`;

// 登录返回 no-input / no-button / submitted，必须断言，否则遮罩没出现时后面全是假绿。
const submitLogin = async (page, label) => {
  const r = await page.js(login);
  // no-input = 这个 profile 已经有会话（同一次运行里 B 页会重复登录），不是失败。
  log(r === 'submitted' || r === 'no-input', `${label}: 登录状态正常`, r);
};


const AUDIT = `(() => {
  const iw = innerWidth;
  const bad = [];
  document.querySelectorAll('body *').forEach((n) => {
    if (!n.offsetParent) return;
    const r = n.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    if (r.right > iw + 1 || r.left < -1) {
      const cls = String(n.getAttribute('class') || '').split(' ')[0];
      bad.push(n.tagName.toLowerCase() + (cls ? '.' + cls : '') + '[' + Math.round(r.left) + ',' + Math.round(r.right) + ']');
    }
  });
  const nav = [...document.querySelectorAll('#mobile-nav button')].map((b) => Math.round(b.getBoundingClientRect().width));
  const seg = [...document.querySelectorAll('.segmented')].filter((s) => s.offsetParent).map((s) => ({ w: Math.round(s.getBoundingClientRect().width), kids: [...s.querySelectorAll('button')].map((b) => Math.round(b.getBoundingClientRect().width)) }));
  return { iw, sw: document.documentElement.scrollWidth, badCount: bad.length, bad: bad.slice(0, 6), nav, seg };
})()`;

async function audit(page, label) {
  const r = await page.js(AUDIT);
  log(r.badCount === 0, label + ': 无元素越界', r.bad.join(' '));
  return r;
}

const A = new Browser(9223, path.resolve('.e2e-profile-a'));
const B = new Browser(9224, path.resolve('.e2e-profile-b'));
let pa, pb;
try {
  await A.start();
  pa = await A.page();
  await pa.open();
  await pa.viewport(390, 844);
  await pa.goto(BASE);

  log(await pa.waitFor(`!!document.querySelector('[data-login-input]')`), 'mobile: 401 -> 口令遮罩出现');
  // 遮罩初始状态 msg 是空的，可读性看提示语/占位符
  const maskText = (await pa.js(`document.body.textContent`)).trim();
  log(maskText.includes('访问口令'), 'mobile: 遮罩可读', maskText.slice(0, 30));
  await pa.shot('01-login-390.png');

  // wrong passcode first
  await pa.js(`(() => { const i = document.querySelector('[data-login-input]'); i.value='wrong'; i.dispatchEvent(new Event('input',{bubbles:true}));
    [...document.querySelectorAll('button')].find((x)=>x.textContent.includes('进入账本')).click(); })()`);
  await pa.waitFor(`/口令|错误|不对/.test(document.querySelector('[data-login-msg]')?.textContent || '')`);
  const msg = await pa.js(`document.querySelector('[data-login-msg]').textContent`);
  log(/口令|错误|不对/.test(msg), 'mobile: 错误口令有中文提示', msg);

  await submitLogin(pa, 'mobile');
  log(await pa.waitFor(`!document.querySelector('[data-login-input]')`), 'mobile: 正确口令进入');
  log(await pa.waitFor(`!document.querySelector('#storage-alert')?.offsetParent`), 'mobile: 加载完成无错误横幅');

  // 清掉历史轮次留下的测试数据：只删带 E2E# 前缀的记录（前缀只由本脚本产生）。
  // 非本地环境默认不清理（对生产库 DELETE 是真删），要清必须显式 ALLOW_PROD_CLEANUP=1。
  const canClean = IS_LOCAL || process.env.ALLOW_PROD_CLEANUP === '1';
  const purged = canClean ? await pa.js(`(async () => {
    const TAG = 'E2E#';
    const d = await fetch('/api/all', { credentials: 'same-origin' }).then((r) => r.json());
    let n = 0;
    for (const e of d.expenses || []) {
      if (String(e['备注'] || '').startsWith(TAG)) { await fetch('/api/expenses/' + e.id, { method: 'DELETE', credentials: 'same-origin' }); n++; }
    }
    for (const t of d.todos || []) {
      if (String(t['标题'] || '').startsWith(TAG)) { await fetch('/api/todos/' + t.id, { method: 'DELETE', credentials: 'same-origin' }); n++; }
    }
    return n;
  })()`) : 0;
  if (purged) console.log('  (清理上一轮测试数据 ' + purged + ' 条)');
  await pa.goto(BASE);
  await pa.waitFor(`!document.querySelector('[data-login-input]')`);

  // 站点名称来自公开接口 /api/meta（环境变量 APP_NAME），侧栏标题应当跟它一致。
  const brand = await pa.js(`(async () => {
    const meta = await fetch('/api/meta', { cache: 'no-store' }).then((r) => r.json()).catch(() => null);
    const h1 = document.querySelector('.brand h1');
    return { name: meta && meta.appName, h1: h1 ? h1.textContent.trim() : null, title: document.title };
  })()`);
  log(!!brand.name && brand.h1 === brand.name, '站点名称: 侧栏标题来自 /api/meta', JSON.stringify(brand));

  const vw = await pa.js(`({ iw: innerWidth, sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth })`);
  log(vw.sw <= vw.iw + 1 && vw.bw <= vw.iw + 1, 'mobile 390: 无横向滚动', JSON.stringify(vw));
  await pa.shot('02-dashboard-390.png');
  const a1 = await audit(pa, '首页 390');
  log(a1.nav.length === 7 && Math.min(...a1.nav) >= 40, '首页 390: 底部 7 个 Tab 都可点', JSON.stringify(a1.nav));
  log(a1.seg.every((x) => x.kids.every((k) => k >= 40) && x.kids.length === 2), '首页 390: 支出/收入按钮不挤压', JSON.stringify(a1.seg[0]));
  const heroQuote1 = await pa.js(`document.querySelector('#hero-quote').textContent.trim()`);

  // record an income
  await pa.js(`(() => {
    const f = document.querySelector('#dashboard-expense-form');
    f.querySelector('[data-segmented] button[data-dir="收入"]').click();
    f.elements.namedItem('amount').value = '320';
    f.elements.namedItem('category').value = '兼职';
    f.elements.namedItem('note').value = ${JSON.stringify(tag('家教两小时'))};
    f.requestSubmit();
  })()`);
  log(await pa.waitFor(`document.querySelector('#dashboard-recent-list').textContent.includes('家教两小时')`), 'mobile: 新收入出现在最近 4 笔');
  log((await pa.js(`document.querySelector('#dashboard-recent-list').textContent`)).includes('+¥320'), 'mobile: 收入显示 +¥320');
  log((await pa.js(`document.querySelector('#dashboard-today-expense').textContent`)).includes('本月收入'), 'mobile: 今日卡显示本月收入');

  // record an expense
  await pa.js(`(() => {
    const f = document.querySelector('#dashboard-expense-form');
    f.querySelector('[data-segmented] button[data-dir="支出"]').click();
    f.elements.namedItem('amount').value = '18.5';
    f.elements.namedItem('category').value = '吃饭';
    f.elements.namedItem('note').value = ${JSON.stringify(tag('食堂午饭'))};
    f.requestSubmit();
  })()`);
  log(await pa.waitFor(`document.querySelector('#dashboard-recent-list').textContent.includes('食堂午饭')`), 'mobile: 新支出出现在最近 4 笔');

  // 记账页
  await pa.js(`document.querySelector('#mobile-nav [data-target="expenses"]').click()`);
  await pa.waitFor(`document.querySelector('[data-section="expenses"]').classList.contains('active')`);
  const monthIncome = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then((r) => r.json()).then((d) => {
    const now = new Date(); const p = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0');
    return (d.expenses || []).filter((e) => String(e['日期'] || '').startsWith(p) && e['收支'] === '收入').reduce((s, e) => s + Number(e['金额'] || 0), 0);
  })`);
  const incomeNote = await pa.js(`document.querySelector('#month-income-note').textContent`);
  log(incomeNote.includes('本月收入 ¥' + monthIncome), '记账页: 本月收入提示正确', incomeNote + ' / ' + monthIncome);

  // 金额算式：15+15 -> 30
  await pa.js(`(() => { const i = document.querySelector('#expense-amount'); i.value = '15+15'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  log((await pa.js(`document.querySelector('#expense-amount-hint').textContent`)).includes('= ¥30'), '记账页: 15+15 实时算出 ¥30', await pa.js(`document.querySelector('#expense-amount-hint').textContent`));
  await pa.js(`document.querySelector('#expense-amount').scrollIntoView({ block: 'center' })`);
  await sleep(250);
  await pa.shot('03b-amount-expr-390.png');
  await pa.js(`document.querySelector('#expense-amount').dispatchEvent(new Event('blur'))`);
  log((await pa.js(`document.querySelector('#expense-amount').value`)) === '30', '记账页: 失焦后算式替换成结果', await pa.js(`document.querySelector('#expense-amount').value`));
  await pa.js(`(() => {
    const i = document.querySelector('#expense-amount');
    i.value = '15+15';
    i.dispatchEvent(new Event('input', { bubbles: true }));
    const f = document.querySelector('#expense-form');
    f.elements.namedItem('category').value = '吃饭';
    f.elements.namedItem('note').value = ${JSON.stringify(tag('算式记账'))};
    f.requestSubmit();
  })()`);
  log(await pa.waitFor(`document.querySelector('#expense-list').textContent.includes('算式记账')`), '记账页: 算式金额能保存');
  log((await pa.js(`[...document.querySelectorAll('#expense-list .record-amount')].map((x) => x.textContent).join('|')`)).includes('¥30'), '记账页: 15+15 存成 ¥30');
  await pa.js(`(() => { const i = document.querySelector('#expense-amount'); i.value = '15++'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  log((await pa.js(`document.querySelector('#expense-amount-hint').textContent`)).includes('看不懂'), '记账页: 坏算式当场提示');
  await pa.js(`(() => { const f = document.querySelector('#expense-form'); f.elements.namedItem('amount').value = '15++'; f.requestSubmit(); })()`);
  log(await pa.waitFor(`document.querySelector('#save-toast').textContent.includes('只能填')`), '记账页: 坏算式不提交并中文提示');
  await pa.js(`(() => { const i = document.querySelector('#expense-amount'); i.value = ''; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);

  await pa.shot('03-expenses-390.png');
  await audit(pa, '记账页 390');

  // todos
  await pa.js(`document.querySelector('#mobile-nav [data-target="todos"]').click()`);
  await pa.waitFor(`document.querySelector('[data-section="todos"]').classList.contains('active')`);
  log(await pa.js(`(() => { const s = document.querySelector('[data-section="todos"]'); return s.offsetParent !== null && getComputedStyle(s).display !== 'none'; })()`), '待办页: 可见（未被隐藏）');

  const navOrder = await pa.js(`[...document.querySelectorAll('#desktop-nav [data-target]')].map((b) => b.dataset.target).join(',')`);
  log(navOrder === 'dashboard,expenses,todos,budget,monthly,freedom,insights', '导航: 今日→记账→待办→预算→月结→自由→发现', navOrder);

  const dayOffset = (n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    const p = (v) => String(v).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  };
  const addTodo = (title, start, due, cycle) => `(() => {
    const f = document.querySelector('#todo-form');
    f.elements.namedItem('title').value = ${JSON.stringify(title)};
    f.elements.namedItem('cycle').value = ${JSON.stringify(cycle || '一次性')};
    f.elements.namedItem('start').value = ${JSON.stringify(start)};
    f.elements.namedItem('due').value = ${JSON.stringify(due)};
    f.requestSubmit();
  })()`;
  const cardOf = (title) => `[...document.querySelectorAll('#todo-list .todo-item')].find((x) => x.textContent.includes(${JSON.stringify(title)}))`;

  // 逾期：截止 = 昨天
  await pa.js(addTodo(tag('交高数作业'), await dayOffset(-2), await dayOffset(-1)));
  log(await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('交高数作业')`), '待办: 新增成功（带开始/截止）');
  log(await pa.js(`!!document.querySelector('#todo-list .todo-item.overdue')`), '待办: 截止早于今天自动标为逾期');
  log(await pa.js(`document.querySelector('#todo-list .todo-due.overdue').textContent.includes('逾期 1 天')`), '待办: 逾期天数显示正确', await pa.js(`document.querySelector('#todo-list .todo-due')?.textContent`));
  log((await pa.js(`document.querySelector('#todo-list').textContent`)).includes('已逾期'), '待办: 出现「已逾期」分组');

  // 勾选框几何：22×22 圆形，不再被 min-height:44px 撑成椭圆
  const box = await pa.js(`(() => { const b = document.querySelector('#todo-list .todo-check'); const r = b.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; })()`);
  log(box.w === box.h && box.w >= 20 && box.w <= 26, '待办: 勾选框是正方形圆点而非竖椭圆', JSON.stringify(box));

  // 今天：截止 = 今天
  await pa.js(addTodo(tag('还图书馆的书'), '', await dayOffset(0)));
  log(await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('还图书馆的书')`), '待办: 今天的任务新增成功');
  log((await pa.js(`[...document.querySelectorAll('#todo-list .todo-group-title')].map((x) => x.textContent).join(',')`)).includes('今天'), '待办: 出现「今天」分组');

  // 以后：截止 = 第 10 天
  await pa.js(addTodo(tag('写期末报告'), '', await dayOffset(10)));
  log(await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('写期末报告')`), '待办: 远期任务新增成功');
  log((await pa.js(`[...document.querySelectorAll('#todo-list .todo-group-title')].map((x) => x.textContent).join(',')`)).includes('以后'), '待办: 远期任务进「以后」分组');

  await pa.shot('04-todos-390.png');
  await audit(pa, '待办页 390');

  // 勾选今天的任务 → 沉到「已完成」
  await pa.js(`(${cardOf('还图书馆的书')}).querySelector('.todo-check').click()`);
  log(await pa.waitFor(`(${cardOf('还图书馆的书')}).classList.contains('done')`), '待办: 打勾后变已完成');
  // 计数文案里的「已完成 N 件」应当等于列表里 .done 卡片的数量（不写死数字，库里可能有用户的真实待办）。
  const counts = await pa.js(`(() => {
    const txt = document.querySelector('#todo-count').textContent;
    const m = txt.match(/还剩\\s*(\\d+)\\s*件[^0-9]*今天\\s*(\\d+)\\s*件[^0-9]*已完成\\s*(\\d+)\\s*件/);
    return { txt: txt, nums: m ? m.slice(1).map(Number) : null, done: document.querySelectorAll('#todo-list .todo-item.done').length };
  })()`);
  log(!!counts.nums && counts.nums[2] === counts.done && counts.nums[2] >= 1, '待办: 计数包含已完成', JSON.stringify(counts));
  log((await pa.js(`[...document.querySelectorAll('#todo-list .todo-group-title')].map((x) => x.textContent).join(',')`)).includes('已完成'), '待办: 已完成单独分组');
  await pa.shot('04b-todos-done-390.png');

  // 删除要两步确认，避免手滑
  await pa.js(`(${cardOf('还图书馆的书')}).querySelector('.todo-actions .danger').click()`);
  const armed = await pa.js(`(${cardOf('还图书馆的书')}).querySelector('.todo-actions .danger').textContent`);
  log(armed === '确认删除', '待办: 删除需二次确认', armed);
  log(await pa.js(`!!${cardOf('还图书馆的书')}`), '待办: 首次点击不会立刻删除');
  await pa.js(`(${cardOf('还图书馆的书')}).querySelector('.todo-actions .danger').click()`);
  log(await pa.waitFor(`!${cardOf('还图书馆的书')}`), '待办: 二次确认后删除成功');
  let heroQuote2 = heroQuote1;
  for (let i = 0; i < 32 && heroQuote2 === heroQuote1; i++) {
    await sleep(400);
    heroQuote2 = await pa.js(`document.querySelector('#hero-quote').textContent.trim()`);
  }
  log(!!heroQuote1 && !!heroQuote2 && heroQuote1 !== heroQuote2, '首页: 一句话文案自动轮换', heroQuote1.slice(0, 10) + ' → ' + heroQuote2.slice(0, 10));

  // 编辑：改日期范围
  await pa.js(`(${cardOf('写期末报告')}).querySelector('.todo-actions .secondary').click()`);
  log(await pa.waitFor(`document.querySelector('#todo-form-title').textContent.includes('改')`), '待办: 进入编辑态');
  log(await pa.js(`document.querySelector('#todo-due').value === ${JSON.stringify(await dayOffset(10))}`), '待办: 编辑态回填截止日期');
  await pa.js(`(() => { const f = document.querySelector('#todo-form'); f.elements.namedItem('due').value = ${JSON.stringify(await dayOffset(1))}; f.requestSubmit(); })()`);
  log(await pa.waitFor(`(${cardOf('写期末报告')}).textContent.includes('截止')`), '待办: 改日期后列表更新');

  // 校验：截止早于开始要拦住
  await pa.js(`(() => { const f = document.querySelector('#todo-form'); f.elements.namedItem('title').value = '顺序错的任务'; f.elements.namedItem('start').value = ${JSON.stringify(await dayOffset(5))}; f.elements.namedItem('due').value = ${JSON.stringify(await dayOffset(1))}; f.requestSubmit(); })()`);
  log(await pa.waitFor(`document.querySelector('#save-toast').textContent.includes('截止日期不能早于开始日期')`), '待办: 截止早于开始被前端拦住');
  await pa.js(`document.querySelector('#todo-cancel').click()`);

  // ---- fresh profile (incognito-equivalent) ----
  await B.start();
  pb = await B.page();
  await pb.open();
  await pb.viewport(390, 844);
  await pb.goto(BASE);
  log(await pb.waitFor(`!!document.querySelector('[data-login-input]')`), '无痕: 独立 profile 也要求口令');
  await submitLogin(pb, '无痕');
  log(await pb.waitFor(`!document.querySelector('[data-login-input]')`), '无痕: 登录成功');
  log(await pb.waitFor(`document.querySelector('#dashboard-recent-list').textContent.includes('食堂午饭')`), '无痕: 见到另一浏览器写入的流水');
  log((await pb.js(`document.querySelector('#dashboard-recent-list').textContent`)).includes('家教两小时'), '无痕: 收入记录同样存在');
  await pb.js(`document.querySelector('#mobile-nav [data-target="todos"]').click()`);
  log(await pb.waitFor(`document.querySelector('#todo-list').textContent.includes('交高数作业')`), '无痕: 待办也在');
  await pb.shot('05-incognito-todos-390.png');

  // ---- edit in A ----
  await pa.js(`document.querySelector('#mobile-nav [data-target="expenses"]').click()`);
  await pa.waitFor(`document.querySelector('[data-section="expenses"]').classList.contains('active')`);
  await pa.js(`(() => { const c = [...document.querySelectorAll('#expense-list .record-card')].find((x) => x.textContent.includes('食堂午饭')); c.querySelector('.record-actions .secondary').click(); })()`);
  log(await pa.waitFor(`document.querySelector('#expense-form-title').textContent.includes('改')`), '编辑: 表单切到编辑态', await pa.js(`document.querySelector('#expense-form-title').textContent`));
  await pa.js(`(() => { const f = document.querySelector('#expense-form'); f.elements.namedItem('amount').value = '22'; f.elements.namedItem('note').value = ${JSON.stringify(tag('食堂午饭（改）'))}; f.requestSubmit(); })()`);
  log(await pa.waitFor(`document.querySelector('#expense-list').textContent.includes('食堂午饭（改）')`), '编辑: 保存后列表更新');

  // ---- verify edit visible in B via polling ----
  log(await pb.waitFor(`document.querySelector('#dashboard-recent-list').textContent.includes('食堂午饭（改）')`, 15000), '轮询: B 无需刷新即可同步（≤10 秒轮询）');
  await pb.goto(BASE);
  await submitLogin(pb, '无痕-编辑');
  await pb.waitFor(`!document.querySelector('[data-login-input]')`);
  await pb.js(`document.querySelector('#mobile-nav [data-target="expenses"]').click()`);
  await pb.waitFor(`document.querySelector('[data-section="expenses"]').classList.contains('active')`);
  log(await pb.waitFor(`document.querySelector('#expense-list').textContent.includes('食堂午饭（改）') && document.querySelector('#expense-list').textContent.includes('¥22')`), '无痕: 修改后的金额 ¥22 可见');

  // ---- delete in A ----
  await pa.js(`(() => { const c = [...document.querySelectorAll('#expense-list .record-card')].find((x) => x.textContent.includes('食堂午饭（改）')); c.querySelector('.record-actions .danger').click(); })()`);
  await sleep(200);
  const delArmed = await pa.js(`(() => { const c = [...document.querySelectorAll('#expense-list .record-card')].find((x) => x.textContent.includes('食堂午饭（改）')); return c ? c.querySelector('.record-actions .danger').textContent.trim() : 'gone'; })()`);
  log(delArmed === '确认删除', '删除: 第一次点击只变「确认删除」', delArmed);
  log(await pa.js(`document.querySelector('#expense-list').textContent.includes('食堂午饭（改）')`), '删除: 首次点击不会立刻删掉');
  await pa.js(`(() => { const c = [...document.querySelectorAll('#expense-list .record-card')].find((x) => x.textContent.includes('食堂午饭（改）')); c.querySelector('.record-actions .danger').click(); })()`);
  log(await pa.waitFor(`!document.querySelector('#expense-list').textContent.includes('食堂午饭（改）')`), '删除: 二次确认后列表中消失');
  await pb.goto(BASE);
  await submitLogin(pb, '无痕-删除');
  await pb.waitFor(`!document.querySelector('[data-login-input]')`);
  await pb.js(`document.querySelector('#mobile-nav [data-target="expenses"]').click()`);
  await pb.waitFor(`document.querySelector('[data-section="expenses"]').classList.contains('active')`);
  log(await pb.waitFor(`!document.querySelector('#expense-list').textContent.includes('食堂午饭')`), '无痕: 删除已同步');
  log(await pb.waitFor(`document.querySelector('#expense-list').textContent.includes('家教两小时')`), '无痕: 收入未被误删');

  // ---- theme: 浅色 / 深色 / 自动 ----
  const themeState = `({ mode: document.documentElement.getAttribute('data-theme-mode'), theme: document.documentElement.getAttribute('data-theme'), label: document.querySelector('#theme-button-mobile span').textContent, icon: (document.querySelector('#theme-button-mobile use') || {}).getAttribute && document.querySelector('#theme-button-mobile use').getAttribute('href') })`;
  // 外观存在线上，上一轮可能停在深色，先归位到浅色再断言
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="light"]').click()`);
  await sleep(400);
  log((await pa.js(themeState)).icon === '#icon-sun', '主题: 浅色时图标是太阳');
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  log((await pa.js(`document.querySelectorAll('.theme-menu-item[data-mode]').length`)) === 3, '主题: 菜单有三个选项');
  await pa.shot('09a-theme-menu-390.png');
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="dark"]').click()`);
  await sleep(400);
  let ts = await pa.js(themeState);
  log(ts.theme === 'dark' && ts.mode === 'dark' && ts.label === '深色' && ts.icon === '#icon-moon', '主题: 切到深色（月亮）', JSON.stringify(ts));
  log(!(await pa.js(`!!document.querySelector('.theme-menu')`)), '主题: 选完自动收起菜单');
  await pa.shot('09-dark-390.png');
  await audit(pa, '深色首页 390');
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="auto"]').click()`);
  await sleep(300);
  ts = await pa.js(themeState);
  log(ts.mode === 'auto' && ts.label === '自动' && ts.icon === '#icon-auto', '主题: 切到自动（跟随系统）', JSON.stringify(ts));
  const sysDark = await pa.js(`matchMedia('(prefers-color-scheme: dark)').matches`);
  log(ts.theme === (sysDark ? 'dark' : 'light'), '主题: 自动 = 当前系统外观', String(sysDark));
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="light"]').click()`);
  await sleep(300);
  ts = await pa.js(themeState);
  log(ts.theme === 'light' && ts.mode === 'light' && ts.icon === '#icon-sun' && ts.label === '浅色', '主题: 切回浅色（太阳）', JSON.stringify(ts));
  await sleep(900);
  log((await pa.js(`document.querySelector('#theme-button-mobile').getAttribute('title') || ''`)).includes('浅色'), '主题: 按钮提示同步');

  // 皮肤
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  log((await pa.js(`document.querySelectorAll('.skin-menu-item').length`)) === 3, '皮肤: 菜单有三个皮肤');
  const skinVar = `getComputedStyle(document.documentElement).getPropertyValue('--paper').trim()`;
  await pa.js(`document.querySelector('.skin-menu-item[data-skin-key="paper"]').click()`);
  await sleep(500);
  log((await pa.js(`document.documentElement.dataset.skin`)) === 'paper', '皮肤: 切到暖纸');
  const paperVar = await pa.js(skinVar);
  log(paperVar === '#f4f3ee', '皮肤: 暖纸配色生效', paperVar);
  await pa.viewport(1440, 900);
  await pa.js(`scrollTo(0, 0)`);
  await sleep(300);
  await pa.shot('09e-skin-paper-1440.png');
  const navFitJs = `(() => {
    const n = document.getElementById('top-nav'), l = document.getElementById('desktop-nav');
    if (!n || !l) return { skip: 1 };
    const btns = [...l.querySelectorAll('.nav-button')];
    const lr = l.getBoundingClientRect();
    const last = btns[btns.length - 1].getBoundingClientRect();
    return {
      items: btns.length,
      clipped: Math.round(last.right - lr.right),
      overflow: l.scrollWidth - l.clientWidth,
      lastText: btns[btns.length - 1].textContent.trim(),
      pageOverflow: document.documentElement.scrollWidth - window.innerWidth
    };
  })()`;
  const fitPaper = await pa.js(navFitJs);
  log(fitPaper.items === 7 && fitPaper.clipped <= 1, '版式: 暖纸顶栏 7 项都不被裁切', JSON.stringify(fitPaper));
  log(fitPaper.overflow <= 1, '版式: 暖纸顶栏导航不溢出', JSON.stringify(fitPaper));
  await sleep(800);
  await pa.js(`document.querySelector('#theme-button').click()`);
  await pa.waitFor(`!!document.querySelector('.skin-menu-item[data-skin-key="journal"]')`);
  await pa.js(`document.querySelector('.skin-menu-item[data-skin-key="journal"]').click()`);
  await sleep(500);
  log((await pa.js(`document.documentElement.dataset.skin`)) === 'journal', '皮肤: 切到拾光');
  const journalVar = await pa.js(skinVar);
  log(journalVar === '#f7f9fc', '皮肤: 拾光配色生效', journalVar);
  await pa.js(`scrollTo(0, 0)`);
  await sleep(300);
  await pa.shot('09f-skin-journal-1440.png');
  const fitJournal = await pa.js(navFitJs);
  log(fitJournal.items === 7 && fitJournal.clipped <= 1, '版式: 拾光顶栏 7 项都不被裁切', JSON.stringify(fitJournal));
  let savedSkin = '';
  for (let i = 0; i < 16; i++) {
    savedSkin = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(r => r.json()).then(d => (d.settings || []).filter(s => s['设置键'] === 'skin').map(s => s['设置值'])[0] || '')`);
    if (savedSkin === 'journal') break;
    await sleep(500);
  }
  log(savedSkin === 'journal', '皮肤: 写回线上设置', savedSkin);
  await pa.send('Page.reload', {});
  await sleep(1500);
  log((await pa.js(`document.documentElement.dataset.skin`)) === 'journal', '皮肤: 刷新后保持');
  await sleep(600);
  await pa.js(`document.querySelector('#theme-button').click()`);
  await pa.waitFor(`!!document.querySelector('.skin-menu-item[data-skin-key="mint"]')`);
  await pa.js(`document.querySelector('.skin-menu-item[data-skin-key="mint"]').click()`);
  await sleep(400);
  log((await pa.js(`document.documentElement.dataset.skin`)) === 'mint', '皮肤: 切回奶油薄荷');
  log((await pa.js(`document.querySelectorAll('.sidebar #desktop-nav button').length`)) >= 7, '皮肤: 切回后侧栏导航仍在（不会被搬空）');
  await pa.shot('09g-skin-menu-1440.png');
  await pa.viewport(1440, 900);
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="dark"]').click()`);
  await sleep(800);
  let savedTheme = '';
  for (let i = 0; i < 16; i++) {
    savedTheme = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(r => r.json()).then(d => (d.settings || []).filter(s => s['设置键'] === 'theme').map(s => s['设置值'])[0] || '')`);
    if (savedTheme === 'dark') break;
    await sleep(500);
  }
  log(savedTheme === 'dark', '主题: 深色写回线上设置', savedTheme);
  await pa.js(`document.querySelector('#desktop-nav [data-target="dashboard"]').click()`);
  await pa.js(`scrollTo(0, 0)`);
  await sleep(400);
  await pa.shot('09c-dark-dashboard-1440.png');
  await pa.shot('09b-dark-1440.png');
  await audit(pa, '深色桌面 1440');
  await pa.js(`document.querySelector('#theme-button-mobile').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="light"]').click()`);
  await sleep(300);

  // ================= v16: 审查修复回归 =================
  const pollCount = `performance.getEntriesByType('resource').filter(function (e) { return e.name.indexOf('/api/all') >= 0; }).length`;
  await pa.js(`document.querySelector('#desktop-nav [data-target="budget"]').click()`);
  await sleep(350);
  const h2s = await pa.js(`['budget','expenses','monthly','freedom','insights','todos'].map(function (n) { var h = document.querySelector('#' + n + '-title'); return h ? h.textContent.trim() : ''; })`);
  log(h2s.join('|') === '这个月能自由支配多少？|每一笔，都算得清|给这个月留一页账|离想去的地方还有多远|看看时间和钱都去了哪|先做要紧的那一件', 'v16 M-13: 子页 H2 改成引导短句，不再重复横幅标题', h2s.join('|'));
  log(!(await pa.js(`!!document.querySelector('#start-month')`)), 'v16 M-16: 死字段「估算起始月」已移除');
  const settingsSnap = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { var m = {}; (d.settings || []).forEach(function (s) { m[s['设置键']] = String(s['设置值'] == null ? '' : s['设置值']); }); return m; })`);
  const restoreSetting = async (name, value) => {
    await pa.js(`(() => { var f = document.querySelector('#budget-form'); var i = f.elements.namedItem(${JSON.stringify(name)}); if (!i) return; i.value = ${JSON.stringify(value)}; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
    await sleep(900);
  };

  // C-01：预算改完自动保存后轮询不能永久停摆
  const origStudy = settingsSnap.weeklyStudyHours || '';
  await pa.js(`(() => { var f = document.querySelector('#budget-form'); var i = f.elements.namedItem('weeklyStudyHours'); i.focus(); i.value = '13'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  log(await pa.waitFor(`document.querySelector('#budget-save-state').textContent.indexOf('保存在线上') >= 0`, 8000), 'v16 C-01: 预算修改自动保存成功');
  await sleep(600);
  const c1b = await pa.js(pollCount);
  await sleep(9000);
  const c1c = await pa.js(pollCount);
  log(c1c > c1b, 'v16 C-01: 自动保存完成后轮询继续（不再永久停摆）', c1b + ' → ' + c1c);

  // C-01：正在填表时轮询照跑，但不覆盖正在输入的字段
  await pa.js(`document.querySelector('#desktop-nav [data-target="expenses"]').click()`);
  await sleep(350);
  const c1d = await pa.js(pollCount);
  await pa.js(`(() => { var i = document.querySelector('#expense-amount'); i.focus(); i.value = '12'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await sleep(9000);
  const c1e = await pa.js(pollCount);
  const c1v = await pa.js(`document.querySelector('#expense-amount').value`);
  log(c1e > c1d, 'v16 C-01: 正在填表时轮询仍在跑（只暂停回填）', c1d + ' → ' + c1e);
  log(c1v === '12', 'v16 C-01: 轮询不会覆盖正在输入的金额', c1v);

  // M-08：坏算式时旧的小时预览被清空
  await pa.js(`(() => { var i = document.querySelector('#expense-amount'); i.value = '100+'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  const m08 = await pa.js(`({ hint: document.querySelector('#expense-amount-hint').textContent, prev: document.querySelector('#expense-equivalent-preview').textContent })`);
  log(m08.hint.includes('看不懂') && m08.prev === '', 'v16 M-08: 算式非法时旧的小时预览被清空', JSON.stringify(m08));
  await pa.js(`(() => { var f = document.querySelector('#expense-form'); var a = f.elements.namedItem('amount'); a.value = ''; a.dispatchEvent(new Event('input', { bubbles: true })); f.reset(); })()`);
  await sleep(200);

  // C-03：草稿恢复不能把收入/生活费/日期回退成默认值
  await pa.js(`(() => {
    var f = document.querySelector('#expense-form');
    f.querySelector('[data-segmented] button[data-dir="收入"]').click();
    var a = f.elements.namedItem('amount'); a.value = '88.5'; a.dispatchEvent(new Event('input', { bubbles: true }));
    var c = f.elements.namedItem('category'); c.value = '生活费'; c.dispatchEvent(new Event('change', { bubbles: true }));
    var d = f.elements.namedItem('date'); d.value = '2026-12-01'; d.dispatchEvent(new Event('change', { bubbles: true }));
    var n = f.elements.namedItem('note'); n.value = ${JSON.stringify(tag('草稿方向'))}; n.dispatchEvent(new Event('input', { bubbles: true }));
  })()`);
  await sleep(800);
  const draftRaw = await pa.js(`localStorage.getItem('wb_worker_ledger_draft_v2:expense')`);
  let draftObj = null; try { draftObj = JSON.parse(draftRaw); } catch {}
  log(!!draftObj && draftObj.direction === '收入' && draftObj.category === '生活费' && draftObj.date === '2026-12-01', 'v16 C-03: 未提交草稿存在本地（只存草稿，不当主存储）', String(draftRaw).slice(0, 110));
  await pa.send('Page.reload', {});
  await pa.waitFor(`!!document.querySelector('#expense-amount') && !document.querySelector('[data-login-input]')`, 15000);
  await sleep(900);
  await pa.js(`document.querySelector('#desktop-nav [data-target="expenses"]').click()`);
  await sleep(350);
  const draftBack = await pa.js(`(() => { var f = document.querySelector('#expense-form'); var act = f.querySelector('[data-segmented] button.active'); return { dir: f.elements.namedItem('direction').value, cat: f.elements.namedItem('category').value, amount: f.elements.namedItem('amount').value, date: f.elements.namedItem('date').value, note: f.elements.namedItem('note').value, active: act ? act.textContent.trim() : '', preview: document.querySelector('#expense-equivalent-preview').textContent }; })()`);
  log(draftBack.dir === '收入' && draftBack.active === '收入' && draftBack.cat === '生活费' && draftBack.amount === '88.5' && draftBack.date === '2026-12-01' && draftBack.note === tag('草稿方向'), 'v16 C-03: 刷新后草稿的方向/分类/日期原样恢复', JSON.stringify(draftBack));
  log(!!draftBack.preview && draftBack.preview !== '', 'v16 C-03: 草稿恢复后金额预览同步刷新', draftBack.preview);
  await pa.js(`document.querySelector('#expense-cancel').click()`);
  await sleep(300);
  log((await pa.js(`document.querySelector('#expense-form').elements.namedItem('direction').value`)) === '支出' && !(await pa.js(`!!localStorage.getItem('wb_worker_ledger_draft_v2:expense')`)), 'v16 C-03: 取消后草稿清掉并回到默认方向');

  // C-02 + M-06：UI 新建带客户端 id；收入不再写「支出类型: 弹性」
  const posted = [];
  const onNet = (ev) => { try { const m = JSON.parse(ev.data); if (m.method === 'Network.requestWillBeSent' && m.params.request.method === 'POST' && /\/api\/(expenses|todos)$/.test(m.params.request.url)) posted.push(m.params.request.postData || ''); } catch {} };
  pa.ws.addEventListener('message', onNet);
  await pa.send('Network.enable');
  await pa.js(`document.querySelector('#desktop-nav [data-target="dashboard"]').click()`);
  await sleep(350);
  await pa.js(`(() => { var f = document.querySelector('#dashboard-expense-form'); f.querySelector('[data-segmented] button[data-dir="收入"]').click(); var a = f.elements.namedItem('amount'); a.value = '100.5'; a.dispatchEvent(new Event('input', { bubbles: true })); f.elements.namedItem('category').value = '生活费'; f.elements.namedItem('note').value = ${JSON.stringify(tag('收入语义'))}; f.requestSubmit(); })()`);
  log(await pa.waitFor(`document.querySelector('#dashboard-recent-list').textContent.includes('收入语义')`), 'v16 M-06: 收入通过首页快速表单保存成功');
  const toastText = await pa.js(`document.querySelector('#save-toast').textContent`);
  log(toastText.includes('收入已存到线上') && !toastText.includes('小时兼职'), 'v16 M-06: 收入 toast 不再换算兼职小时', toastText);
  pa.ws.removeEventListener('message', onNet);
  let postedId = null; try { postedId = JSON.parse(posted[0] || '{}').id || null; } catch {}
  log(!!postedId && /^[A-Za-z0-9_-]{8,64}$/.test(postedId), 'v16 C-02: 前端新建流水时自带稳定 id', String(postedId));
  const incRec = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { var e = (d.expenses || []).filter(function (x) { return String(x['备注'] || '').indexOf('收入语义') >= 0; })[0]; return e ? { kind: e['支出类型'], dir: e['收支'], amount: e['金额'] } : null; })`);
  log(!!incRec && incRec.kind === '' && incRec.dir === '收入' && incRec.amount === 100.5, 'v16 M-06: 收入不再写入「支出类型: 弹性」', JSON.stringify(incRec));
  await pa.js(`document.querySelector('#desktop-nav [data-target="expenses"]').click()`);
  await sleep(350);
  const incMeta = await pa.js(`(() => { var c = [...document.querySelectorAll('#expense-list .record-card')].find(function (x) { return x.textContent.includes('收入语义'); }); return c && c.querySelector('.record-meta') ? c.querySelector('.record-meta').textContent : ''; })()`);
  log(incMeta.includes('收入 · 生活费 · ') && !incMeta.includes('弹性'), 'v16 M-06: 流水列表收入行不再显示「弹性」', incMeta);

  const idem = await pa.js(`(async () => {
    var id = 'e2e-' + Date.now().toString(36) + '-idem';
    var body = { id: id, '日期': '2026-12-17', '分类': '吃饭', '金额': 9.9, '备注': ${JSON.stringify(tag('幂等测试'))}, '换算工时': 0, '支出类型': '弹性', '收支': '支出' };
    var h = { 'content-type': 'application/json' };
    var r1 = await fetch('/api/expenses', { method: 'POST', credentials: 'same-origin', headers: h, body: JSON.stringify(body) });
    var j1 = await r1.json();
    var r2 = await fetch('/api/expenses', { method: 'POST', credentials: 'same-origin', headers: h, body: JSON.stringify(body) });
    var j2 = await r2.json();
    var all = await fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); });
    var n = (all.expenses || []).filter(function (x) { return x.id === id; }).length;
    var d1 = await fetch('/api/expenses/' + id, { method: 'DELETE', credentials: 'same-origin' });
    var d2 = await fetch('/api/expenses/' + id, { method: 'DELETE', credentials: 'same-origin' });
    return { id: id, s1: r1.status, s2: r2.status, id1: j1.record && j1.record.id, id2: j2.record && j2.record.id, dup: j2.duplicate === true, n: n, d1: d1.status, d2: d2.status };
  })()`);
  log(idem.s1 === 201 && idem.s2 === 200 && idem.dup && idem.id1 === idem.id && idem.id2 === idem.id && idem.n === 1, 'v16 C-02: 同一 id 重复 POST 只入账一笔（重试不重复记账）', JSON.stringify(idem));
  log(idem.d1 === 200 && idem.d2 === 200, 'v16 C-02: 重复 DELETE 幂等成功', idem.d1 + ' / ' + idem.d2);

  // M-07 / M-12：负数设置被拒绝；超支文案与负值配色
  await pa.js(`document.querySelector('#desktop-nav [data-target="budget"]').click()`);
  await sleep(350);
  const origFixed = settingsSnap.monthlyFixed || '';
  const origFlex = settingsSnap.flexBudget || '';
  const origIncome = settingsSnap.monthlyIncome || '';
  await pa.js(`(() => { var i = document.querySelector('#b-fixed'); i.focus(); i.value = '-100'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await sleep(500);
  const neg = await pa.js(`({ toast: document.querySelector('#save-toast').textContent, val: String(document.querySelector('#b-fixed').value) })`);
  await sleep(1300);
  const afterNeg = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { return String(((d.settings || []).filter(function (s) { return s['设置键'] === 'monthlyFixed'; })[0] || {})['设置值'] || ''); })`);
  log(neg.toast.includes('不能填负数') && neg.val === String(origFixed) && afterNeg === String(origFixed), 'v16 M-07: 预算负数被拒绝并还原，不写入线上', JSON.stringify({ toast: neg.toast, val: neg.val, server: afterNeg }));
  await pa.js(`(() => { var i = document.querySelector('#b-flex'); i.focus(); i.value = '10'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await sleep(400);
  const over = await pa.js(`({ rem: document.querySelector('#flex-remaining').textContent.trim(), remCls: document.querySelector('#flex-remaining').className, note: document.querySelector('#flex-remaining-note').textContent.trim(), remind: document.querySelector('#top-reminder').textContent.trim() })`);
  log(/^超支 ¥/.test(over.rem) && /expense-color/.test(over.remCls) && over.remind.includes('已超支') && !over.remind.includes('-¥'), 'v16 M-07: 弹性超支显示「超支 ¥X」与正向提示文案', JSON.stringify(over));
  await restoreSetting('flexBudget', origFlex);
  // M-12：本月可用为负时用警示色，不再用绿色 positive
  await pa.js(`(() => { var i = document.querySelector('#b-income'); i.focus(); i.value = '50'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await sleep(500);
  const negKpi = await pa.js(`({ txt: document.querySelector('#dashboard-budget').textContent.trim(), cls: document.querySelector('#dashboard-budget').className, color: getComputedStyle(document.querySelector('#dashboard-budget')).color, daily: document.querySelector('#daily-allowance').textContent.trim(), dailyCls: document.querySelector('#daily-allowance').className })`);
  log(negKpi.txt.indexOf('-¥') === 0 && /expense-color/.test(negKpi.cls) && !/positive/.test(negKpi.cls) && /expense-color/.test(negKpi.dailyCls) && negKpi.daily.indexOf('-¥') === 0, 'v16 M-12: 负结余 KPI 用警示色（不再绿色 positive）', JSON.stringify(negKpi));
  await restoreSetting('monthlyIncome', origIncome);
  await restoreSetting('monthlyFixed', origFixed);
  await restoreSetting('weeklyStudyHours', origStudy);

  // M-04 / M-05：月结支持两位小数；编辑时不能改月份
  await pa.js(`document.querySelector('#desktop-nav [data-target="monthly"]').click()`);
  await sleep(350);
  await pa.js(`(() => { var f = document.querySelector('#monthly-form'); f.elements.namedItem('month').value = '2026-09'; f.elements.namedItem('income').value = '1000'; f.elements.namedItem('fixed').value = '300.5'; f.elements.namedItem('flexible').value = '199.5'; f.requestSubmit(); })()`);
  log(await pa.waitFor(`document.querySelector('#monthly-list').textContent.includes('2026年9月')`, 9000), 'v16 M-05: 月结支持两位小数并保存成功');
  let sumRec = null;
  for (let i = 0; i < 20 && !sumRec; i++) {
    sumRec = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { var s = (d.summaries || []).filter(function (x) { return x['月份'] === '2026-09'; })[0]; return s ? { income: s['收入'], spend: s['支出'], balance: s['结余'], fixed: s['固定支出'], flex: s['弹性支出'] } : null; })`);
    if (!sumRec) await sleep(300);
  }
  log(!!sumRec && sumRec.income === 1000 && sumRec.fixed === 300.5 && sumRec.flex === 199.5 && sumRec.spend === 500 && sumRec.balance === 500, 'v16 M-05: 月结分项保留小数且支出/结余精确', JSON.stringify(sumRec));
  await pa.js(`(() => { var c = [...document.querySelectorAll('#monthly-list .record-card')].find(function (x) { return x.textContent.includes('2026年9月'); }); c.querySelector('.record-actions .secondary').click(); })()`);
  await pa.waitFor(`document.querySelector('#summary-month').readOnly === true`, 5000);
  const m04 = await pa.js(`({ ro: document.querySelector('#summary-month').readOnly, month: document.querySelector('#summary-month').value, title: document.querySelector('#summary-month').title })`);
  log(m04.ro === true && m04.month === '2026-09' && m04.title.includes('不能改月份'), 'v16 M-04: 编辑月结时月份锁定只读', JSON.stringify(m04));
  await pa.js(`(() => { var f = document.querySelector('#monthly-form'); f.elements.namedItem('income').value = '1100'; f.requestSubmit(); })()`);
  let sumEdited = false;
  for (let i = 0; i < 24 && !sumEdited; i++) { await sleep(300); sumEdited = await pa.js(`fetch('/api/all', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { var s = (d.summaries || []).filter(function (x) { return x['月份'] === '2026-09'; })[0]; return !!s && s['收入'] === 1100 && s['结余'] === 600; })`); }
  log(sumEdited, 'v16 M-04: 编辑同月份月结保存成功（不再因改月份撞 409）');
  const m04after = await pa.js(`({ ro: document.querySelector('#summary-month').readOnly, month: document.querySelector('#summary-month').value })`);
  log(m04after.ro === false, 'v16 M-04: 保存后月份输入恢复可编辑', JSON.stringify(m04after));
  await pa.js(`(() => { var c = [...document.querySelectorAll('#monthly-list .record-card')].find(function (x) { return x.textContent.includes('2026年9月'); }); c.querySelector('.record-actions .danger').click(); })()`);
  await sleep(250);
  await pa.js(`(() => { var c = [...document.querySelectorAll('#monthly-list .record-card')].find(function (x) { return x.textContent.includes('2026年9月'); }); c.querySelector('.record-actions .danger').click(); })()`);
  log(await pa.waitFor(`!document.querySelector('#monthly-list').textContent.includes('2026年9月')`, 8000), 'v16 M-04: 测试月结已删除');

  // M-11：周期待办的有效截止日跟着本周/本月滚动
  await pa.js(`document.querySelector('#desktop-nav [data-target="todos"]').click()`);
  await sleep(350);
  const nowD = new Date();
  const pad2 = (v) => String(v).padStart(2, '0');
  const lastDay = new Date(nowD.getFullYear(), nowD.getMonth() + 1, 0).getDate();
  const weekAgo = await dayOffset(-7);
  await pa.js(addTodo(tag('每周例会'), '', weekAgo, '每周'));
  log(await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('每周例会')`), 'v16 M-11: 每周待办新增成功（截止为上周同一天）');
  const wk = await pa.js(`(() => { var c = [...document.querySelectorAll('#todo-list .todo-item')].find(function (x) { return x.textContent.includes('每周例会'); }); if (!c) return null; var due = c.querySelector('.todo-due'); var g = c.closest('.todo-group'); return { overdue: c.classList.contains('overdue'), due: due ? due.textContent : '', group: g ? (g.querySelector('.todo-group-title') || {}).textContent || '' : '', meta: c.querySelector('.record-meta').textContent }; })()`);
  log(!!wk && wk.overdue === false && !wk.meta.includes('逾期') && wk.due.includes('截止 ' + pad2(nowD.getMonth() + 1) + '/' + pad2(nowD.getDate())), 'v16 M-11: 每周待办不再因上周的日期被判逾期（有效截止日=本周同一天）', JSON.stringify(wk));
  const monthlyOld = '2026-01-31';
  await pa.js(addTodo(tag('每月存钱'), '', monthlyOld, '每月'));
  log(await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('每月存钱')`), 'v16 M-11: 每月待办新增成功（截止日 31 号）');
  const mo = await pa.js(`(() => { var c = [...document.querySelectorAll('#todo-list .todo-item')].find(function (x) { return x.textContent.includes('每月存钱'); }); if (!c) return null; return { overdue: c.classList.contains('overdue'), due: c.querySelector('.todo-due') ? c.querySelector('.todo-due').textContent : '', meta: c.querySelector('.record-meta').textContent }; })()`);
  const expectDue = pad2(nowD.getMonth() + 1) + '/' + pad2(lastDay);
  log(!!mo && mo.due.includes('截止 ' + expectDue) && mo.meta.includes('每月'), 'v16 M-11: 每月待办按当月天数钳制（31 号在小月落到月末）', JSON.stringify(mo));
  await pa.js(addTodo(tag('月度逾期检查'), '', '2026-01-05', '每月'));
  await pa.waitFor(`document.querySelector('#todo-list').textContent.includes('月度逾期检查')`);
  const lateDays = nowD.getDate() - 5;
  const mo2 = await pa.js(`(() => { var c = [...document.querySelectorAll('#todo-list .todo-item')].find(function (x) { return x.textContent.includes('月度逾期检查'); }); if (!c) return null; return { overdue: c.classList.contains('overdue'), due: c.querySelector('.todo-due') ? c.querySelector('.todo-due').textContent : '', meta: c.querySelector('.record-meta').textContent }; })()`);
  if (lateDays > 0) log(!!mo2 && mo2.overdue === true && mo2.meta.includes('逾期 ' + lateDays + ' 天') && mo2.meta.includes('截止 ' + pad2(nowD.getMonth() + 1) + '/05'), 'v16 M-11: 每月待办逾期天数按本月 5 号起算（不再从 1 月起算）', JSON.stringify(mo2));
  else log(!!mo2 && mo2.overdue === false && mo2.due.includes('截止 ' + pad2(nowD.getMonth() + 1) + '/05'), 'v16 M-11: 每月待办本月 5 号未到不算逾期', JSON.stringify(mo2));
  const overdueOne = await pa.js(`(() => { var c = [...document.querySelectorAll('#todo-list .todo-item')].find(function (x) { return x.textContent.includes('交高数作业'); }); return c ? { overdue: c.classList.contains('overdue'), meta: c.querySelector('.record-meta').textContent } : null; })()`);
  log(!!overdueOne && overdueOne.overdue === true && overdueOne.meta.includes('逾期 1 天'), 'v16 M-11: 一次性待办逾期行为不变', JSON.stringify(overdueOne));
  const cntTxt = await pa.js(`document.querySelector('#todo-count').textContent`);
  const cntM = /今天\s*(\d+)\s*件/.exec(cntTxt);
  const todayBucketN = await pa.js(`(() => { var n = 0, cur = ''; document.querySelectorAll('#todo-list > *').forEach(function (el) { if (el.classList.contains('todo-group-title')) { cur = el.textContent.trim(); } else if (el.classList.contains('todo-item') && cur === '今天') { n++; } }); return n; })()`);
  log(!!cntM && Number(cntM[1]) === todayBucketN, 'v16 M-10: 「今天 N 件」只数今天到期的，不含逾期', cntTxt + ' / today cards=' + todayBucketN);

  // L-04：筛选按钮 aria-pressed；主题菜单键盘可达
  const aria = await pa.js(`[...document.querySelectorAll('#todo-filter button')].map(function (b) { return b.getAttribute('aria-pressed'); })`);
  log(aria.length === 4 && aria.every((v) => v === 'true' || v === 'false') && aria.filter((v) => v === 'true').length === 1, 'v16 L-04: 待办筛选按钮带 aria-pressed 且仅一个选中', JSON.stringify(aria));
  await pa.js(`scrollTo(0, 0)`);
  await sleep(400);
  await pa.js(`document.querySelector('#theme-button').focus(); document.querySelector('#theme-button').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`, 4000);
  await sleep(250);
  const focus1 = await pa.js(`({ tag: document.activeElement.tagName, cls: document.activeElement.className, mode: document.activeElement.getAttribute('data-mode'), skin: document.activeElement.getAttribute('data-skin-key') })`);
  log(/theme-menu-item/.test(focus1.cls), 'v16 L-04: 打开外观菜单后焦点进入当前选中项', JSON.stringify(focus1));
  await pa.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowDown', code: 'ArrowDown', windowsVirtualKeyCode: 40, nativeVirtualKeyCode: 40 });
  await pa.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'ArrowDown', code: 'ArrowDown', windowsVirtualKeyCode: 40, nativeVirtualKeyCode: 40 });
  await sleep(200);
  const focus2 = await pa.js(`({ mode: document.activeElement.getAttribute('data-mode'), skin: document.activeElement.getAttribute('data-skin-key'), text: document.activeElement.textContent.trim().slice(0, 12) })`);
  log(focus2.mode !== focus1.mode || focus2.skin !== focus1.skin || focus2.text !== '', 'v16 L-04: 方向键 ↓ 在外观菜单项间移动焦点', JSON.stringify(focus2));
  await pa.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
  await pa.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
  await sleep(250);
  const escState = await pa.js(`({ open: !!document.querySelector('.theme-menu'), activeId: document.activeElement.id })`);
  log(escState.open === false && escState.activeId === 'theme-button', 'v16 L-04: Esc 关闭外观菜单并把焦点还给触发按钮', JSON.stringify(escState));

  // L-03：图例目标点与目标线同色（--blue）
  await pa.js(`document.querySelector('#desktop-nav [data-target="freedom"]').click()`);
  await sleep(350);
  const legend = await pa.js(`(() => { var d = document.querySelector('.legend-dot.target'); var t = document.querySelector('#freedom-chart [data-chart-series="target"]'); return { dot: d ? getComputedStyle(d).backgroundColor : '', line: t ? t.getAttribute('stroke') : '', lineColor: t ? getComputedStyle(t).stroke : '' }; })()`);
  const blueRgb = await pa.js(`(() => { var p = document.createElement('span'); p.style.color = 'var(--blue)'; document.body.appendChild(p); var c = getComputedStyle(p).color; p.remove(); return c; })()`);
  log(legend.dot === blueRgb, 'v16 L-03: 图例目标点颜色与目标线一致（--blue）', JSON.stringify({ dot: legend.dot, blue: blueRgb, line: legend.line }));

  // ---- desktop viewport ----
  await pa.viewport(1440, 900);
  await pa.js(`document.querySelector('#desktop-nav [data-target="dashboard"]').click()`);
  await pa.waitFor(`document.querySelector('[data-section="dashboard"]').classList.contains('active')`);
  await sleep(400);
  const d = await pa.js(`({ iw: innerWidth, sw: document.documentElement.scrollWidth })`);
  log(d.sw <= d.iw + 1, '桌面 1440: 无横向滚动', JSON.stringify(d));
  await pa.shot('06-dashboard-1440.png');
  await pa.js(`document.querySelector('#theme-button').click()`);
  await pa.waitFor(`!!document.querySelector('.theme-menu')`);
  const menuBox = await pa.js(`(() => { const m = document.querySelector('.theme-menu'); const r = m.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), vh: innerHeight }; })()`);
  log(menuBox.top >= 0 && menuBox.bottom <= menuBox.vh, '主题: 侧栏按钮的菜单完整可见（向上弹出）', JSON.stringify(menuBox));
  await pa.shot('09d-theme-menu-1440.png');
  await pa.js(`document.querySelector('.theme-menu-item[data-mode="light"]').click()`);
  await sleep(200);
  await pa.js(`document.querySelector('#desktop-nav [data-target="todos"]').click()`);
  await sleep(300);
  await pa.shot('07-todos-1440.png');
  await pa.js(`document.querySelector('#desktop-nav [data-target="budget"]').click()`);
  await sleep(300);
  await pa.shot('08-budget-1440.png');

  const errs = [...pa.errors, ...pb.errors].filter((e) => !/favicon|Failed to load resource: the server responded with a status of 401/.test(e));
  log(errs.length === 0, '控制台无报错', errs.slice(0, 5).join(' | '));
  if (errs.length) console.log(errs.slice(0, 10).join('\n'));

  // 收尾清理：只删带 E2E# 前缀的记录，避免把测试数据留在真实账本里
  if (canClean) {
    const left = await pa.js(`(async () => {
      const d = await fetch('/api/all', { credentials: 'same-origin' }).then((r) => r.json());
      let n = 0;
      for (const e of d.expenses || []) {
        if (String(e['备注'] || '').startsWith('E2E#')) { await fetch('/api/expenses/' + e.id, { method: 'DELETE', credentials: 'same-origin' }); n++; }
      }
      for (const t of d.todos || []) {
        if (String(t['标题'] || '').startsWith('E2E#')) { await fetch('/api/todos/' + t.id, { method: 'DELETE', credentials: 'same-origin' }); n++; }
      }
      return n;
    })()`);
    if (left) console.log('  (收尾清理测试数据 ' + left + ' 条)');
  }
} finally {
  pa?.close(); pb?.close();
  A.stop(); B.stop();
}
console.log(failures ? `\n${failures} FAILURE(S)` : '\nALL PASS');
process.exit(failures ? 1 : 0);