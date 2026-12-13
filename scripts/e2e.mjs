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