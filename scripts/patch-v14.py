#!/usr/bin/env python3
"""v14：审查后的一轮健壮性修复（只改 JS 逻辑，不动 CSS/DOM）。

修的都是「失败之后」和「算账口径」：
1. 弹性预算把收入也算成支出（flexibleSpent 少了 !isIncome）。
2. 设置批次写到一半失败 → 回调断链、pendingSettings 卡住 → 轮询永久停摆。
3. 写入失败横幅被后续任意一次成功静默清掉，等于没提示。
4. 轮询与 loadAll 共用 syncInFlight，写后刷新会被丢弃，旧快照还会覆盖刚写的数据。
5. isEditing() 把「光标停在输入框」当编辑中，轮询可能无限期暂停。
6. 草稿四个表单共用一个 key，提交 A 会清掉 B 的草稿。
7. closeThemeMenu 对已脱离文档的节点抛 TypeError。
8. 删掉 patch 链遗留的死代码（单表查询函数、syncTimer）。

用法：python scripts/patch-v14.py [input] [output]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else INP

s = INP.read_text(encoding="utf-8").replace("\r\n", "\n")

if "/* v14:" in s:
    raise SystemExit("这个文件已经打过 v14 补丁")

REPLACEMENTS = []


def rep(old, new, tag):
    REPLACEMENTS.append((old, new, tag))


# 1) 弹性支出不能把收入算进去
rep(
    "    function flexibleSpent(m) { return monthExpenses(m).filter(function (x) { return x.kind !== '固定'; }).reduce(function (a, b) { return a + num(b.amount); }, 0); }",
    "    function flexibleSpent(m) { return monthExpenses(m).filter(function (x) { return !isIncome(x) && x.kind !== '固定'; }).reduce(function (a, b) { return a + num(b.amount); }, 0); }",
    "flexibleSpent",
)

# 2) 失败提示改成粘性，只有同一笔操作重试成功才清
rep(
    """    function showAlert(msg, retry) {
      var bar = $('#storage-alert');
      $('#storage-alert-text').textContent = msg;
      bar.hidden = false;
      retryAction = retry || null;
      $('#retry-button').hidden = !retryAction;
    }
    function clearAlert() { $('#storage-alert').hidden = true; retryAction = null; }""",
    """    /* v14: 写入失败的提示是粘性的——轮询或别的写入成功不能顺手把它抹掉 */
    var alertSticky = '';
    function showAlert(msg, retry, owner) {
      var bar = $('#storage-alert');
      $('#storage-alert-text').textContent = msg;
      bar.hidden = false;
      retryAction = retry || null;
      $('#retry-button').hidden = !retryAction;
      alertSticky = owner ? String(owner) : '';
    }
    function clearAlert(force, owner) {
      if (!force && alertSticky && owner !== alertSticky) return;
      $('#storage-alert').hidden = true; retryAction = null; alertSticky = '';
    }""",
    "alert-sticky",
)

rep(
    "    function readFail(e) { showAlert('在线数据读取失败：' + errText(e) + '。界面已显示，请点「重试」重新拉取。', function () { loadAll(); }); $('#top-reminder').textContent = '数据未同步，点上方「重试」'; }",
    "    function readFail(e) { showAlert('在线数据读取失败：' + errText(e) + '。界面已显示，请点「重试」重新拉取。', function () { clearAlert(true); loadAll(); }); $('#top-reminder').textContent = '数据未同步，点上方「重试」'; }",
    "readFail",
)

rep(
    """    function writeFail(label, e, replay) {
      setBusy(false);
      showAlert('写入失败：' + label + '（' + errText(e) + '）。这笔改动没有保存，请点「重试」。', replay || function () { loadAll(); });
    }""",
    """    function writeFail(label, e, replay) {
      setBusy(false);
      showAlert('写入失败：' + label + '（' + errText(e) + '）。这笔改动没有保存，请点「重试」。', replay || function () { clearAlert(true); loadAll(); }, label);
    }""",
    "writeFail",
)

# 3) runWrite：成功只清自己的失败提示；新增 onFail 让调用方拿到失败回调
rep(
    """    function runWrite(label, action, onSuccess) {
      setBusy(true);
      var p;
      try { p = action(); } catch (e) { writeFail(label, e); return; }
      if (!p || typeof p.then !== 'function') { writeFail(label, new Error('调用未返回 Promise')); return; }
      p.then(function (res) { setBusy(false); clearAlert(); if (onSuccess) onSuccess(res); }, function (e) {
        writeFail(label, e, function () { clearAlert(); runWrite(label, action, onSuccess); });
      });
    }""",
    """    function runWrite(label, action, onSuccess, onFail) {
      setBusy(true);
      var p;
      try { p = action(); } catch (e) { writeFail(label, e); if (onFail) onFail(e); return; }
      if (!p || typeof p.then !== 'function') {
        var bad = new Error('调用未返回 Promise');
        writeFail(label, bad);
        if (onFail) onFail(bad);
        return;
      }
      p.then(function (res) { setBusy(false); clearAlert(false, label); if (onSuccess) onSuccess(res); }, function (e) {
        writeFail(label, e, function () { clearAlert(true); runWrite(label, action, onSuccess, onFail); });
        if (onFail) onFail(e);
      });
    }""",
    "runWrite",
)

# 4) 删掉 patch 链遗留的单表查询函数
rep(
    """    /* 三张表由 /api/all 一次取回；这里保留同名查询函数，便于单独刷新某张表 */
    function queryExpenses() { return apiJson('/expenses').then(function (r) { return r.expenses || []; }); }
    function querySummaries() { return apiJson('/summaries').then(function (r) { return r.summaries || []; }); }
    function querySettings() { return apiJson('/settings').then(function (r) { return r.settings || []; }); }

""",
    """    /* v14: 四张表统一走 /api/all，单表查询函数已删除，避免多份快照互相覆盖 */

""",
    "dead-query",
)

# 5) 轮询与整表刷新拆开 flag，并用世代号丢弃过期快照
rep(
    "    var syncInFlight = false, syncFails = 0, lastSignature = '', pollTimer = null, loginEl = null;",
    "    var dataGen = 0, pollInFlight = false, loadInFlight = null, syncFails = 0, lastSignature = '', pollTimer = null, loginEl = null;",
    "flags",
)

rep(
    """    function pollOnce() {
      if (!session.authed || document.hidden || busyCount > 0 || syncInFlight || isEditing()) return;
      syncInFlight = true;
      apiJson('/all').then(function (data) {
        syncInFlight = false;
        syncFails = 0;""",
    """    function pollOnce() {
      if (!session.authed || document.hidden || busyCount > 0 || pollInFlight || isEditing()) return;
      pollInFlight = true;
      var gen = dataGen;
      apiJson('/all').then(function (data) {
        pollInFlight = false;
        if (gen !== dataGen) return; // 期间发生过写入或整表刷新，丢弃这份过期快照
        syncFails = 0;""",
    "pollOnce-head",
)

rep(
    """      }, function (e) {
        syncInFlight = false;
        syncFails++;""",
    """      }, function (e) {
        pollInFlight = false;
        syncFails++;""",
    "pollOnce-tail",
)

rep(
    """    function loadAll() {
      if (!session.authed) { showLogin(''); return Promise.resolve(); }
      if (syncInFlight) return Promise.resolve();
      syncInFlight = true;
      $('#top-reminder').textContent = '正在从线上同步…';
      return apiJson('/all').then(function (data) {
        syncInFlight = false;
        applyData(data);
        clearAlert();
        fillForms(); renderAll();
        $('#top-reminder').textContent = '数据已在线同步 · ' + state.expenses.length + ' 笔流水 · ' + state.summaries.length + ' 个月结 · ' + state.todos.length + ' 项待办';
      }, function (e) {
        syncInFlight = false;
        readFail(e);
      });
    }""",
    """    function loadAll() {
      if (!session.authed) { showLogin(''); return Promise.resolve(); }
      if (loadInFlight) return loadInFlight;
      var gen = ++dataGen; // 作废正在飞的轮询，避免它用写入前的快照覆盖刚保存的数据
      $('#top-reminder').textContent = '正在从线上同步…';
      loadInFlight = apiJson('/all').then(function (data) {
        loadInFlight = null;
        if (gen !== dataGen) return;
        applyData(data);
        clearAlert();
        fillForms(); renderAll();
        $('#top-reminder').textContent = '数据已在线同步 · ' + state.expenses.length + ' 笔流水 · ' + state.summaries.length + ' 个月结 · ' + state.todos.length + ' 项待办';
      }, function (e) {
        loadInFlight = null;
        readFail(e);
      });
      return loadInFlight;
    }""",
    "loadAll",
)

# 6) isEditing：只认「真的改过内容」，不再因为光标停在输入框就暂停轮询
rep(
    """    function isEditing() {
      if (editExpenseId || editSummaryId || editTodoId) return true;
      if (Object.keys(pendingSettings).length) return true;
      var a = document.activeElement;
      if (!a) return false;
      var tag = String(a.tagName || '').toUpperCase();
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
    }""",
    """    var dirtyForms = {};
    function isEditing() {
      if (editExpenseId || editSummaryId || editTodoId) return true;
      return Object.keys(dirtyForms).length > 0;
    }""",
    "isEditing",
)

# 7) 设置批次失败不再断链
rep(
    """    function writeOneSetting(key, value, done) {
      runWrite('保存设置「' + key + '」', function () {
        return apiJson('/settings', {
          method: 'POST',
          body: { '设置键': key, '设置值': String(value), '更新时间': localDate() }
        });
      }, function (r) {
        if (r && r.record && r.record.id) state.settingIds[key] = String(r.record.id);
        if (done) done();
      });
    }""",
    """    function writeOneSetting(key, value, done) {
      runWrite('保存设置「' + key + '」', function () {
        return apiJson('/settings', {
          method: 'POST',
          body: { '设置键': key, '设置值': String(value), '更新时间': localDate() }
        });
      }, function (r) {
        if (r && r.record && r.record.id) state.settingIds[key] = String(r.record.id);
        done(true);
      }, function (e) {
        // v14: 失败也必须回调，否则整批设置停在半路，后面的键永远发不出去
        done(false, e);
      });
    }""",
    "writeOneSetting",
)

rep(
    """    function flushSettings() {
      var keys = Object.keys(pendingSettings);
      if (!keys.length) return;
      var batch = pendingSettings; pendingSettings = {};
      var i = 0;
      $('#budget-save-state').textContent = '正在保存到线上…';
      $('#freedom-save-state').textContent = '正在保存到线上…';
      function next() {
        if (i >= keys.length) {
          $('#budget-save-state').textContent = '参数保存在线上';
          $('#freedom-save-state').textContent = '目标保存在线上';
          if (Object.keys(pendingSettings).length) { clearTimeout(settingTimer); settingTimer = setTimeout(flushSettings, 150); }
          return;
        }
        var k = keys[i++], v = String(batch[k]);
        pendingSettings[k] = v;
        writeOneSetting(k, v, function () {
          if (pendingSettings[k] === v) delete pendingSettings[k];
          next();
        });
      }
      next();
    }""",
    """    function flushSettings(attempt) {
      attempt = attempt || 0;
      var keys = Object.keys(pendingSettings);
      if (!keys.length) return;
      var batch = pendingSettings; pendingSettings = {};
      var i = 0, failed = 0;
      $('#budget-save-state').textContent = '正在保存到线上…';
      $('#freedom-save-state').textContent = '正在保存到线上…';
      function next() {
        if (i >= keys.length) {
          if (failed) {
            // 失败的、以及没来得及发的键都放回队列；最多自动重试两轮，之后交给「重试」按钮
            keys.forEach(function (k) { if (!(k in pendingSettings)) pendingSettings[k] = String(batch[k]); });
            if (attempt < 2) {
              $('#budget-save-state').textContent = '保存失败，正在重试…';
              $('#freedom-save-state').textContent = '保存失败，正在重试…';
              clearTimeout(settingTimer);
              settingTimer = setTimeout(function () { flushSettings(attempt + 1); }, 1500);
            } else {
              $('#budget-save-state').textContent = '保存失败，点上方「重试」';
              $('#freedom-save-state').textContent = '保存失败，点上方「重试」';
            }
            return;
          }
          $('#budget-save-state').textContent = '参数保存在线上';
          $('#freedom-save-state').textContent = '目标保存在线上';
          if (Object.keys(pendingSettings).length) { clearTimeout(settingTimer); settingTimer = setTimeout(function () { flushSettings(0); }, 150); }
          return;
        }
        var k = keys[i++], v = String(batch[k]);
        pendingSettings[k] = v;
        writeOneSetting(k, v, function (ok) {
          if (ok) { if (pendingSettings[k] === v) delete pendingSettings[k]; }
          else failed++;
          next();
        });
      }
      next();
    }""",
    "flushSettings",
)

# 8) 死变量 syncTimer
rep(
    "    var pendingSettings = {}, settingTimer = null, syncTimer = null;",
    "    var pendingSettings = {}, settingTimer = null;",
    "syncTimer",
)

# 9) 草稿按表单分 key
rep(
    "    var DRAFT_KEY = 'wb_worker_ledger_draft_v1', DRAFT_FORMS = [['#dashboard-expense-form', 'quick'], ['#expense-form', 'expense'], ['#monthly-form', 'monthly'], ['#todo-form', 'todo']];\n"
    "    var draftTimer = null;\n"
    "    function saveDraft() {\n"
    "      clearTimeout(draftTimer);\n"
    "      draftTimer = setTimeout(function () {\n"
    "        try {\n"
    "          var d = {};\n"
    "          DRAFT_FORMS.forEach(function (p) {\n"
    "            var f = $(p[0]); if (!f) return;\n"
    "            d[p[1]] = {};\n"
    "            Array.prototype.forEach.call(f.elements, function (c) { if (c.name && c.type !== 'submit' && c.type !== 'button') d[p[1]][c.name] = c.value; });\n"
    "          });\n"
    "          localStorage.setItem(DRAFT_KEY, JSON.stringify(d));\n"
    "        } catch (e) { /* 草稿缓存不可用时静默降级，业务数据仍以线上为准 */ }\n"
    "      }, 300);\n"
    "    }\n"
    "    function restoreDraft() {\n"
    "      try {\n"
    "        var raw = localStorage.getItem(DRAFT_KEY);\n"
    "        if (!raw) return;\n"
    "        var d = JSON.parse(raw) || {};\n"
    "        DRAFT_FORMS.forEach(function (p) {\n"
    "          var f = $(p[0]); if (!f || !d[p[1]]) return;\n"
    "          Object.keys(d[p[1]]).forEach(function (k) { var c = f.elements.namedItem(k); if (c && !c.value) c.value = d[p[1]][k]; });\n"
    "        });\n"
    "      } catch (e) { /* 草稿损坏时忽略 */ }\n"
    "    }\n"
    "    function clearDraft() { try { localStorage.removeItem(DRAFT_KEY); } catch (e) { /* 忽略 */ } }",
    "    var DRAFT_PREFIX = 'wb_worker_ledger_draft_v2:', DRAFT_FORMS = [['#dashboard-expense-form', 'quick'], ['#expense-form', 'expense'], ['#monthly-form', 'monthly'], ['#todo-form', 'todo']];\n"
    "    var draftTimer = null;\n"
    "    function draftKey(name) { return DRAFT_PREFIX + name; }\n"
    "    function draftSkip(name) {\n"
    "      if (name === 'expense' && editExpenseId) return true;\n"
    "      if (name === 'monthly' && editSummaryId) return true;\n"
    "      if (name === 'todo' && editTodoId) return true;\n"
    "      return false;\n"
    "    }\n"
    "    function saveDraft() {\n"
    "      clearTimeout(draftTimer);\n"
    "      draftTimer = setTimeout(function () {\n"
    "        DRAFT_FORMS.forEach(function (p) {\n"
    "          var f = $(p[0]); if (!f || draftSkip(p[1])) return;\n"
    "          try {\n"
    "            var d = {};\n"
    "            Array.prototype.forEach.call(f.elements, function (c) { if (c.name && c.type !== 'submit' && c.type !== 'button') d[c.name] = c.value; });\n"
    "            localStorage.setItem(draftKey(p[1]), JSON.stringify(d));\n"
    "          } catch (e) { /* 草稿缓存不可用时静默降级，业务数据仍以线上为准 */ }\n"
    "        });\n"
    "      }, 300);\n"
    "    }\n"
    "    function restoreDraft() {\n"
    "      DRAFT_FORMS.forEach(function (p) {\n"
    "        var f = $(p[0]); if (!f) return;\n"
    "        try {\n"
    "          var raw = localStorage.getItem(draftKey(p[1]));\n"
    "          if (!raw) return;\n"
    "          var d = JSON.parse(raw) || {};\n"
    "          Object.keys(d).forEach(function (k) { var c = f.elements.namedItem(k); if (c && !c.value) c.value = d[k]; });\n"
    "        } catch (e) { /* 草稿损坏时忽略 */ }\n"
    "      });\n"
    "    }\n"
    "    function clearDraft(name) {\n"
    "      var names = name ? [name] : DRAFT_FORMS.map(function (p) { return p[1]; });\n"
    "      names.forEach(function (n) { try { localStorage.removeItem(draftKey(n)); } catch (e) { /* 忽略 */ } });\n"
    "    }",
    "draft",
)

# 10) 草稿清理按表单
rep(
    "          e.target.reset(); clearDraft(); setDirection('#dashboard-expense-form', '支出');",
    "          e.target.reset(); clearDraft('quick'); setDirection('#dashboard-expense-form', '支出');",
    "clearDraft-quick",
)
rep(
    "          resetTodoForm(); clearDraft(); toast(id ? '待办已更新' : '已加入待办');",
    "          resetTodoForm(); clearDraft('todo'); toast(id ? '待办已更新' : '已加入待办');",
    "clearDraft-todo",
)
rep(
    "          resetExpenseForm(); clearDraft(); toast(id ? '修改已写回线上'",
    "          resetExpenseForm(); clearDraft('expense'); toast(id ? '修改已写回线上'",
    "clearDraft-expense",
)
rep(
    "          resetMonthlyForm(); clearDraft(); toast('月度总结已写回线上');",
    "          resetMonthlyForm(); clearDraft('monthly'); toast('月度总结已写回线上');",
    "clearDraft-monthly",
)

# 11) 取消编辑也要清掉自己那份草稿
rep(
    "    function resetExpenseForm() {\n      editExpenseId = ''; $('#expense-form').reset(); $('#expense-date').value = localDate();",
    "    function resetExpenseForm() {\n      editExpenseId = ''; clearDraft('expense'); $('#expense-form').reset(); $('#expense-date').value = localDate();",
    "resetExpenseForm",
)
rep(
    "    function resetTodoForm() {\n      editTodoId = ''; editTodoDone = '';\n      $('#todo-form').reset();",
    "    function resetTodoForm() {\n      editTodoId = ''; editTodoDone = ''; clearDraft('todo');\n      $('#todo-form').reset();",
    "resetTodoForm",
)
rep(
    "    function resetMonthlyForm() {\n      editSummaryId = ''; $('#monthly-form').reset(); $('#summary-month').value = monthStr(0);",
    "    function resetMonthlyForm() {\n      editSummaryId = ''; clearDraft('monthly'); $('#monthly-form').reset(); $('#summary-month').value = monthStr(0);",
    "resetMonthlyForm",
)

# 12) 只记「真的改过内容」的表单
rep(
    "      DRAFT_FORMS.forEach(function (p) { var f = $(p[0]); if (f) { f.addEventListener('input', saveDraft); f.addEventListener('change', saveDraft); } });",
    "      DRAFT_FORMS.forEach(function (p) { var f = $(p[0]); if (f) { f.addEventListener('input', saveDraft); f.addEventListener('change', saveDraft); } });\n"
    "      /* v14: 光标停在输入框不算编辑，只有真的输入过才暂停轮询 */\n"
    "      document.addEventListener('input', function (e) { var f = e.target && e.target.closest ? e.target.closest('form') : null; if (f) dirtyForms[f.id || 'form'] = true; }, true);\n"
    "      document.addEventListener('reset', function (e) { var f = e.target; if (f && f.id) delete dirtyForms[f.id]; }, true);",
    "dirty-binding",
)

# 13) 菜单节点可能已脱离文档
rep(
    "    function closeThemeMenu() {\n      if (!themeMenuEl) return;\n      themeMenuEl.parentNode.removeChild(themeMenuEl);",
    "    function closeThemeMenu() {\n      if (!themeMenuEl) return;\n      if (themeMenuEl.parentNode) themeMenuEl.parentNode.removeChild(themeMenuEl);",
    "closeThemeMenu",
)

for old, new, tag in REPLACEMENTS:
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"锚点 {tag} 命中 {count} 次（应为 1 次），已中止")
    s = s.replace(old, new)

s = s.replace("</style>", "/* v14: robustness fixes (js only) */\n</style>", 1)

with OUT.open("w", encoding="utf-8", newline="") as fh:
    fh.write(s)
print(f"written {OUT} ({len(s)} bytes, {s.count(chr(10)) + 1} lines)")
