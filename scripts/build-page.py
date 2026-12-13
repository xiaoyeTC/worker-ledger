#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把资料库在线页面改造成 Cloudflare 版：
- 删除 /page/page_comm/inject.js
- 把 window.__SMART_PAGE__.database 数据层替换成 /api/* 薄适配层
- 保留全部 CSS、DOM、渲染逻辑、交互文案
只做按行号切片的定点替换，并在替换前校验锚点，避免误伤样式与结构。
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 原始设计稿不随仓库分发，用 SOURCE_HTML 指到你的副本
SRC = Path(os.environ.get("SOURCE_HTML") or (ROOT.parent / "cloudflare-handoff" / "page" / "worker-ledge-freedom-dashboard.html"))
DST = ROOT / "public" / "index.html"

if not SRC.exists():
    raise SystemExit("找不到原始设计稿：设置环境变量 SOURCE_HTML 指向 worker-ledge-freedom-dashboard.html")

src = SRC.read_text(encoding="utf-8")
lines = src.splitlines(keepends=True)
nl = "\r\n" if lines[0].endswith("\r\n") else "\n"

assert len(lines) == 1289, f"源文件行数变了：{len(lines)}"

def at(n, must_start=None, must_contain=None):
    """校验第 n 行（1 基）的锚点。"""
    line = lines[n - 1].rstrip("\r\n")
    if must_start and not line.startswith(must_start):
        raise SystemExit(f"第 {n} 行锚点不符，期望以 {must_start!r} 开头，实际：{line[:80]!r}")
    if must_contain and must_contain not in line:
        raise SystemExit(f"第 {n} 行锚点不符，期望包含 {must_contain!r}，实际：{line[:120]!r}")
    return line

# ---------- 锚点校验 ----------
at(4, must_contain="inject.js")
at(759, must_start="    var DB_EXPENSE")
at(763, must_start="    var db =")
at(813, must_start="    function pager(")
at(831, must_start="    function querySettings")
at(833, must_start="    function runWrite(")
at(842, must_start="    }")
at(844, must_start="    function mapExpense(")
at(849, must_start="    }")
at(850, must_start="    function expenseProps(")
at(856, must_start="    }")
at(858, must_start="    function loadAll(")
at(870, must_start="    }")
at(878, must_start="    function writeOneSetting(")
at(888, must_start="    }")
at(1047, must_contain="db.deleteRecord")
at(1077, must_contain="db.deleteRecord")
at(1230, must_contain="db.addRecord")
at(1246, must_contain="db.updateRecord")
at(1260, must_contain="db.updateRecord")
at(1268, must_start="    $('#expense-date').value = localDate();")
at(1284, must_start="    }")

# ---------- 替换块 ----------

# 759-763：数据层底座 + 登录遮罩 + 轮询
BLOCK_API = """    /* ===== Cloudflare 数据层：Pages Functions + D1 ===== */
    var API = '/api';
    var POLL_MS = 7000;
    var session = { authed: false };
    var syncInFlight = false, syncFails = 0, lastSignature = '', pollTimer = null, loginEl = null;

    /* 所有读写都走这里：带 Cookie、解析 JSON、401 立刻弹口令框 */
    function apiJson(path, opts) {
      opts = opts || {};
      var init = {
        method: opts.method || 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'accept': 'application/json' }
      };
      if (opts.body !== undefined) {
        init.headers['content-type'] = 'application/json';
        init.body = JSON.stringify(opts.body);
      }
      return fetch(API + path, init).then(function (res) {
        return res.text().then(function (text) {
          var data = null;
          try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
          if (!res.ok) {
            var err = new Error((data && (data.error || data.message)) || ('请求失败（HTTP ' + res.status + '）'));
            err.status = res.status;
            if (res.status === 401) onUnauthorized();
            throw err;
          }
          return data || {};
        });
      }, function () {
        throw new Error('网络连接失败，请检查网络后点「重试」');
      });
    }

    function onUnauthorized() {
      session.authed = false;
      showLogin('登录已过期，请重新输入访问口令');
    }

    /* 口令遮罩：动态创建 + 内联样式，不动页面原有 CSS 与 DOM */
    function showLogin(msg) {
      if (loginEl) {
        var old = loginEl.querySelector('[data-login-msg]');
        if (old) old.textContent = msg || '';
        return;
      }
      var mask = el('div');
      mask.setAttribute('role', 'dialog');
      mask.setAttribute('aria-modal', 'true');
      mask.style.cssText = 'position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(22,59,61,.55);';

      var card = el('div');
      card.style.cssText = 'width:100%;max-width:360px;background:#fffdf7;color:#163b3d;border-radius:22px;padding:26px 24px;box-shadow:0 18px 48px rgba(22,59,61,.28);';

      var title = el('div', '', '打工人小账本');
      title.style.cssText = 'font-size:20px;font-weight:700;margin-bottom:6px;';
      var hint = el('div', '', '这是私人账本，输入访问口令后继续。');
      hint.style.cssText = 'font-size:13px;color:#6b8b86;line-height:1.6;margin-bottom:16px;';

      var input = el('input');
      input.type = 'password';
      input.autocomplete = 'current-password';
      input.placeholder = '访问口令';
      input.setAttribute('data-login-input', '');
      input.style.cssText = 'width:100%;box-sizing:border-box;padding:12px 14px;border:1px solid #d9e4dd;border-radius:14px;font-size:15px;background:#f8f5ed;color:#163b3d;outline:none;';

      var msgNode = el('div', '', msg || '');
      msgNode.setAttribute('data-login-msg', '');
      msgNode.style.cssText = 'min-height:18px;font-size:12.5px;color:#d95f5f;line-height:1.5;margin:8px 2px 12px;';

      var btn = el('button', '', '进入账本');
      btn.type = 'button';
      btn.style.cssText = 'width:100%;padding:13px 16px;border:0;border-radius:14px;background:#16856f;color:#fff;font-size:15px;font-weight:600;cursor:pointer;';

      var busy = false;
      function submit() {
        if (busy) return;
        var code = String(input.value || '').trim();
        if (!code) { msgNode.textContent = '请输入访问口令'; input.focus(); return; }
        busy = true; btn.disabled = true; btn.textContent = '正在验证…'; msgNode.textContent = '';
        apiJson('/login', { method: 'POST', body: { passcode: code } }).then(function () {
          busy = false; btn.disabled = false; btn.textContent = '进入账本';
          session.authed = true;
          hideLogin();
          loadAll();
        }, function (e) {
          busy = false; btn.disabled = false; btn.textContent = '进入账本';
          msgNode.textContent = errText(e);
          input.select();
        });
      }
      btn.addEventListener('click', submit);
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); submit(); }
      });

      card.appendChild(title);
      card.appendChild(hint);
      card.appendChild(input);
      card.appendChild(msgNode);
      card.appendChild(btn);
      mask.appendChild(card);
      document.body.appendChild(mask);
      loginEl = mask;
      setTimeout(function () { input.focus(); }, 60);
    }

    function hideLogin() {
      if (!loginEl) return;
      if (loginEl.parentNode) loginEl.parentNode.removeChild(loginEl);
      loginEl = null;
    }

    /* 正在编辑表单时暂停轮询，避免覆盖输入中的内容 */
    function isEditing() {
      if (editExpenseId || editSummaryId) return true;
      if (Object.keys(pendingSettings).length) return true;
      var a = document.activeElement;
      if (!a) return false;
      var tag = String(a.tagName || '').toUpperCase();
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
    }

    function pollOnce() {
      if (!session.authed || document.hidden || busyCount > 0 || syncInFlight || isEditing()) return;
      syncInFlight = true;
      apiJson('/all').then(function (data) {
        syncInFlight = false;
        syncFails = 0;
        var before = lastSignature;
        applyData(data);
        if (lastSignature !== before) {
          clearAlert();
          fillForms();
          renderAll();
          $('#top-reminder').textContent = '已同步其他设备的改动 · ' + state.expenses.length + ' 笔流水';
        }
      }, function (e) {
        syncInFlight = false;
        syncFails++;
        if (syncFails >= 2) { syncFails = 0; readFail(e); }
      });
    }

    function startPolling() {
      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(pollOnce, POLL_MS);
      document.addEventListener('visibilitychange', function () { if (!document.hidden) pollOnce(); });
    }
"""

# 813-831：查询函数改成 /api 版本（数据主体仍由 /api/all 一次性拉取）
BLOCK_QUERY = """    /* 三张表由 /api/all 一次取回；这里保留同名查询函数，便于单独刷新某张表 */
    function queryExpenses() { return apiJson('/expenses').then(function (r) { return r.expenses || []; }); }
    function querySummaries() { return apiJson('/summaries').then(function (r) { return r.summaries || []; }); }
    function querySettings() { return apiJson('/settings').then(function (r) { return r.settings || []; }); }
"""

# 833-842：runWrite 保留失败重试语义
BLOCK_RUNWRITE = """    function runWrite(label, action, onSuccess) {
      setBusy(true);
      var p;
      try { p = action(); } catch (e) { writeFail(label, e); return; }
      if (!p || typeof p.then !== 'function') { writeFail(label, new Error('调用未返回 Promise')); return; }
      p.then(function (res) { setBusy(false); clearAlert(); if (onSuccess) onSuccess(res); }, function (e) {
        writeFail(label, e, function () { clearAlert(); runWrite(label, action, onSuccess); });
      });
    }
"""

# 844-849：map 改为读 id
BLOCK_MAP = """    function mapExpense(r) {
      return { id: txt(r, 'id') || txt(r, '_id'), date: txt(r, '日期').slice(0, 10) || localDate(), category: txt(r, '分类') || '其他', amount: num(r['金额']), note: txt(r, '备注'), kind: txt(r, '支出类型') || '弹性' };
    }
    function mapSummary(r) {
      return { id: txt(r, 'id') || txt(r, '_id'), month: txt(r, '月份').slice(0, 7), income: num(r['收入']), fixed: num(r['固定支出']) || (num(r['支出']) - num(r['弹性支出'])), flexible: num(r['弹性支出']), balance: num(r['结余']) };
    }
"""

# 850-856：写库字段改成扁平对象
BLOCK_PROPS = """    function expenseProps(it) {
      return { '日期': it.date, '分类': it.category, '金额': num(it.amount), '备注': it.note || '', '换算工时': Number((equivalentHours(it.amount) || 0).toFixed(2)), '支出类型': it.kind || '弹性' };
    }
    function summaryProps(it) {
      var total = num(it.fixed) + num(it.flexible);
      return { '月份': it.month, '收入': num(it.income), '支出': total, '结余': num(it.income) - total, '固定支出': num(it.fixed), '弹性支出': num(it.flexible) };
    }
"""

# 858-870：loadAll 走 /api/all
BLOCK_LOADALL = """    function signatureOf(expenses, summaries, settings) {
      try { return JSON.stringify([expenses, summaries, settings]); } catch (e) { return ''; }
    }
    function applyData(data) {
      state.expenses = (data.expenses || []).map(mapExpense).filter(function (x) { return x.id; });
      state.summaries = (data.summaries || []).map(mapSummary).filter(function (x) { return x.month; });
      state.settings = {}; state.settingIds = {};
      (data.settings || []).forEach(function (r) {
        var k = txt(r, '设置键');
        if (!k) return;
        state.settings[k] = txt(r, '设置值');
        var rid = txt(r, 'id') || txt(r, '_id');
        if (rid) state.settingIds[k] = rid;
      });
      lastSignature = signatureOf(state.expenses, state.summaries, state.settings);
    }
    function loadAll() {
      if (!session.authed) { showLogin(''); return Promise.resolve(); }
      if (syncInFlight) return Promise.resolve();
      syncInFlight = true;
      $('#top-reminder').textContent = '正在从线上同步…';
      return apiJson('/all').then(function (data) {
        syncInFlight = false;
        applyData(data);
        clearAlert();
        fillForms(); renderAll();
        $('#top-reminder').textContent = '数据已在线同步 · ' + state.expenses.length + ' 笔流水 · ' + state.summaries.length + ' 个月结';
      }, function (e) {
        syncInFlight = false;
        readFail(e);
      });
    }
"""

# 878-888：设置按「设置键」upsert
BLOCK_WRITE_SETTING = """    function writeOneSetting(key, value, done) {
      runWrite('保存设置「' + key + '」', function () {
        return apiJson('/settings', {
          method: 'POST',
          body: { '设置键': key, '设置值': String(value), '更新时间': localDate() }
        });
      }, function (r) {
        if (r && r.record && r.record.id) state.settingIds[key] = String(r.record.id);
        if (done) done();
      });
    }
"""

# 单行替换
LINE_REMOVE_EXPENSE = """      runWrite('删除流水「' + (it.note || it.category) + '」', function () { return apiJson('/expenses/' + encodeURIComponent(it.id), { method: 'DELETE' }); }, function () { toast('已删除，线上表同步更新'); loadAll(); });
"""
LINE_REMOVE_SUMMARY = """      runWrite('删除月度总结「' + s.month + '」', function () { return apiJson('/summaries/' + encodeURIComponent(s.id), { method: 'DELETE' }); }, function () { toast('已删除，线上表同步更新'); loadAll(); });
"""
LINE_QUICK_ADD = """        runWrite('记一笔 ' + money(amt), function () { return apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
"""
LINE_EXPENSE_SAVE = """        runWrite(label, function () { return id ? apiJson('/expenses/' + encodeURIComponent(id), { method: 'PUT', body: expenseProps(it) }) : apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
"""
LINE_SUMMARY_SAVE = """        runWrite('保存月度总结 ' + it.month, function () { return id ? apiJson('/summaries/' + encodeURIComponent(id), { method: 'PUT', body: summaryProps(it) }) : apiJson('/summaries', { method: 'POST', body: summaryProps(it) }); }, function () {
"""

# 1268-1284：启动 + 轮询
BLOCK_BOOT = """    $('#expense-date').value = localDate();
    $('#summary-month').value = monthStr(0);
    restoreDraft();
    bindEvents();
    renderAll();
    startPolling();
    boot();

    function boot() {
      apiJson('/login').then(function (r) {
        if (r && r.authenticated) { session.authed = true; hideLogin(); loadAll(); }
        else { $('#top-reminder').textContent = '输入访问口令后开始记账'; showLogin(''); }
      }, function (e) {
        $('#top-reminder').textContent = '暂时连不上服务器，请点「重试」';
        showLogin(errText(e));
      });
    }
"""

repl = {
    4: (4, ""),
    759: (763, BLOCK_API),
    813: (831, BLOCK_QUERY),
    833: (842, BLOCK_RUNWRITE),
    844: (849, BLOCK_MAP),
    850: (856, BLOCK_PROPS),
    858: (870, BLOCK_LOADALL),
    878: (888, BLOCK_WRITE_SETTING),
    1047: (1047, LINE_REMOVE_EXPENSE),
    1077: (1077, LINE_REMOVE_SUMMARY),
    1230: (1230, LINE_QUICK_ADD),
    1246: (1246, LINE_EXPENSE_SAVE),
    1260: (1260, LINE_SUMMARY_SAVE),
    1268: (1284, BLOCK_BOOT),
}

out = []
i = 1
while i <= len(lines):
    if i in repl:
        end, text = repl[i]
        if text:
            out.append(text.replace("\n", nl) if nl != "\n" else text)
        i = end + 1
    else:
        out.append(lines[i - 1])
        i += 1

html = "".join(out)
DST.parent.mkdir(parents=True, exist_ok=True)
DST.write_text(html, encoding="utf-8")

# ---------- 自检 ----------
forbidden = ["__SMART_PAGE__", "DB_EXPENSE", "DB_SUMMARY", "DB_SETTINGS", "inject.js",
             "db.addRecord", "db.updateRecord", "db.deleteRecord", "db.query", "db.onUpdated", "var db ="]
bad = [t for t in forbidden if t in html]
if bad:
    raise SystemExit("仍残留旧数据层引用：" + ", ".join(bad))

print(f"已生成 {DST}")
print(f"源 {len(src)} 字节 / {len(lines)} 行 → 目标 {len(html)} 字节 / {len(html.splitlines())} 行")
print("旧 SDK 引用已清零")
