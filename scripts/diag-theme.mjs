// 临时诊断：观察切换主题后是否真的发出 POST /api/settings，以及 toast / 保存状态文案。
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const BASE = process.env.BASE || 'http://127.0.0.1:8788/';
const PASS = process.env.PASSCODE || 'dev-passcode';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const proc = spawn(EDGE, ['--headless=new', '--remote-debugging-port=9231', '--user-data-dir=.diag-profile',
  '--no-first-run', '--no-default-browser-check', '--disable-gpu', 'about:blank'], { stdio: 'ignore' });

for (let i = 0; i < 100; i++) {
  try { const r = await fetch('http://127.0.0.1:9231/json/version'); if (r.ok) break; } catch {}
  await sleep(200);
}
const t = await (await fetch('http://127.0.0.1:9231/json/new?about:blank', { method: 'PUT' })).json();
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0; const pending = new Map(); const net = []; const errs = [];
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.resolve(m.result); return; }
  if (m.method === 'Network.requestWillBeSent' && m.params.request.url.includes('/api/')) {
    net.push(['req', m.params.request.method, m.params.request.url.replace(BASE.replace(/\/$/, ''), ''), m.params.request.postData || ''].join(' '));
  }
  if (m.method === 'Network.responseReceived' && m.params.response.url.includes('/api/')) {
    net.push(['res', m.params.response.status, m.params.response.url.replace(BASE.replace(/\/$/, ''), '')].join(' '));
  }
  if (m.method === 'Runtime.exceptionThrown') errs.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
};
const send = (method, params = {}) => { const i = ++id; ws.send(JSON.stringify({ id: i, method, params })); return new Promise((res, rej) => { pending.set(i, { resolve: res, reject: rej }); setTimeout(() => { if (pending.has(i)) { pending.delete(i); rej(new Error('timeout ' + method)); } }, 30000); }); };
for (const m of ['Page.enable', 'Runtime.enable', 'Network.enable']) await send(m);
const js = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true, userGesture: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; };

await send('Page.navigate', { url: BASE });
await sleep(2500);
await js(`(() => { const i = document.querySelector('[data-login-input]'); if (!i) return; i.value = ${JSON.stringify(PASS)}; i.dispatchEvent(new Event('input', { bubbles: true })); [...document.querySelectorAll('button')].find((x) => x.textContent.includes('进入账本')).click(); })()`);
await sleep(2500);
console.log('logged in:', await js(`!document.querySelector('[data-login-input]')`));
net.length = 0;
// 复现 e2e 的顺序：390 下 dark → auto → light，然后 1440 下 dark
await js(`document.querySelector('#theme-button-mobile').click()`); await sleep(300);
await js(`document.querySelector('.theme-menu-item[data-mode="dark"]').click()`); await sleep(400);
await js(`document.querySelector('#theme-button-mobile').click()`); await sleep(300);
await js(`document.querySelector('.theme-menu-item[data-mode="auto"]').click()`); await sleep(300);
await js(`document.querySelector('#theme-button-mobile').click()`); await sleep(300);
await js(`document.querySelector('.theme-menu-item[data-mode="light"]').click()`); await sleep(300);
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
await js(`document.querySelector('#theme-button-mobile').click()`); await sleep(300);
await js(`document.querySelector('.theme-menu-item[data-mode="dark"]').click()`);
await sleep(4000);
console.log('theme attr:', await js(`document.documentElement.getAttribute('data-theme') + '/' + document.documentElement.getAttribute('data-theme-mode')`));
console.log('toast:', await js(`(document.querySelector('#save-toast') || {}).textContent + ' | visible=' + ((document.querySelector('#save-toast') || {}).className || '')`));
console.log('budget-save-state:', await js(`(document.querySelector('#budget-save-state') || {}).textContent`));
console.log('--- network ---');
net.forEach((l) => console.log(l));
console.log('--- errors ---');
errs.forEach((e) => console.log(e));
ws.close(); proc.kill();
