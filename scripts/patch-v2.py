#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性补丁：给「打工人小账本」加收入流水与校园待办。"""
import io
import sys

import os
PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'public', 'index.html')

with io.open(PATH, encoding='utf-8') as f:
    src = f.read()

edits = []


def rep(old, new, count=1):
    edits.append((old, new, count))


# ---------- 1. CSS ----------
CSS = u'''
    /* ===== 扩展：收入流水与校园待办（沿用原有变量与圆角语言） ===== */
    .mobile-nav { grid-template-columns: repeat(7, minmax(0, 1fr)); }
    .segmented { display: inline-flex; gap: 4px; padding: 4px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface-soft); }
    .segmented button { min-height: 36px; padding: 6px 16px; border: 0; border-radius: 10px; background: transparent; color: var(--muted); font-size: 13px; font-weight: 700; }
    .segmented button.active { background: var(--positive-pale); color: var(--positive-strong); }
    .segmented button.active.is-income { background: var(--sun-pale); color: var(--warning); }
    .income-color { color: var(--positive); }
    .category-icon[data-category="生活费"], .category-icon[data-category="兼职"] { color: var(--blue); background: color-mix(in srgb, var(--blue) 15%, var(--surface)); }
    .category-icon[data-category="奖学金"] { color: var(--warning); background: var(--sun-pale); }
    .category-icon[data-category="红包"] { color: var(--coral); background: var(--coral-pale); }
    .todo-filter { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
    .todo-filter button { padding: 7px 12px; font-size: 13px; }
    .todo-filter button.active { color: #fffaf3; border-color: var(--positive-strong); background: var(--positive-strong); }
    .todo-item { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 12px 0; border-top: 1px dashed var(--line); }
    .todo-item:first-child { border-top: 0; }
    .todo-check { display: grid; place-items: center; width: 34px; height: 34px; padding: 0; border: 2px solid var(--line-strong); border-radius: 50%; background: var(--surface); color: transparent; font-size: 15px; font-weight: 800; }
    .todo-check.done { color: #fffaf3; border-color: var(--positive); background: var(--positive); }
    .todo-item.done .record-title { color: var(--muted); text-decoration: line-through; }
    .todo-item.done .record-meta { opacity: .72; }
    .todo-actions { display: flex; gap: 6px; }
    .todo-actions button { min-width: 40px; padding: 7px 9px; }
    .todo-cycle { display: inline-block; margin-right: 6px; padding: 1px 8px; border-radius: 999px; background: var(--surface-soft); color: var(--muted); font-size: 11px; font-weight: 800; }
    @media (max-width: 560px) {
      .todo-item { grid-template-columns: auto minmax(0, 1fr); align-items: start; }
      .todo-actions { grid-column: 2; justify-content: flex-start; }
    }
'''
rep(u'  </style>', CSS + u'  </style>')

# ---------- 2. 导航：桌面侧栏 + 手机底部 Tab ----------
rep(
    u'href="#icon-spark"></use></svg><span data-page-node-id="ZjHlLaLDCEzz2II7MF4ccQ"><!--pnid:3s4rPKVISSEt82iTlrr0iM-->有趣发现</span></button>',
    u'href="#icon-spark"></use></svg><span data-page-node-id="ZjHlLaLDCEzz2II7MF4ccQ"><!--pnid:3s4rPKVISSEt82iTlrr0iM-->有趣发现</span></button>\n'
    u'        <button class="nav-button" data-target="todos" type="button"><svg aria-hidden="true" class="app-icon" viewBox="0 0 24 24"><use href="#icon-form"></use></svg><span>校园待办</span></button>',
)

rep(
    u'href="#icon-spark"></use></svg><span data-page-node-id="N1GYyBt5qgZC1sRcblPqZq"><!--pnid:KZRoQWOIebLOouTK0OjVcu-->发现</span></button>',
    u'href="#icon-spark"></use></svg><span data-page-node-id="N1GYyBt5qgZC1sRcblPqZq"><!--pnid:KZRoQWOIebLOouTK0OjVcu-->发现</span></button>\n'
    u'      <button data-target="todos" type="button"><svg aria-hidden="true" class="app-icon" viewBox="0 0 24 24"><use href="#icon-form"></use></svg><span>待办</span></button>',
)

# ---------- 3. 表单：支出 / 收入切换 ----------
SEG = (
    u'\n                <div class="field span-full"><label>这笔是</label>'
    u'<div class="segmented" data-segmented="%s" role="group" aria-label="收支类型">'
    u'<button aria-pressed="true" class="active" data-dir="支出" type="button">支出</button>'
    u'<button aria-pressed="false" data-dir="收入" type="button">收入</button></div>'
    u'<input name="direction" type="hidden" value="支出"></div>'
)
rep(u'<form data-page-node-id="Xhx7aYRrBhr5MSU9ukojBS" id="dashboard-expense-form">',
    u'<form data-page-node-id="Xhx7aYRrBhr5MSU9ukojBS" id="dashboard-expense-form">' + (SEG % 'dashboard-expense-form'))
rep(u'<form data-page-node-id="0nov7e86EQkT3ec8Lzm5Mg" class="panel form-grid" id="expense-form">',
    u'<form data-page-node-id="0nov7e86EQkT3ec8Lzm5Mg" class="panel form-grid" id="expense-form">' + (SEG % 'expense-form'))

# ---------- 4. 记账页「本月收入」小注 ----------
rep(
    u'<div data-page-node-id="PS0doNOJ0BQyFUMhWfBa1M" class="kpi-value" id="month-expense"><!--pnid:ADiLeTXZb9RzNmjpo22t0V-->¥0</div></article>',
    u'<div data-page-node-id="PS0doNOJ0BQyFUMhWfBa1M" class="kpi-value" id="month-expense"><!--pnid:ADiLeTXZb9RzNmjpo22t0V-->¥0</div><div class="kpi-note" id="month-income-note"></div></article>',
)

# ---------- 5. 月度总结：用流水填充 ----------
rep(
    u'<button data-page-node-id="gVnBokdsUPp5sDZOgdwF3f" class="primary" id="monthly-submit" type="submit"><!--pnid:PbydQzEEN6WwEcIQlE13Xp-->保存月度总结</button>',
    u'<button data-page-node-id="gVnBokdsUPp5sDZOgdwF3f" class="primary" id="monthly-submit" type="submit"><!--pnid:PbydQzEEN6WwEcIQlE13Xp-->保存月度总结</button>\n'
    u'                <button class="secondary" id="monthly-fill" type="button">用本月流水填充</button>',
)

# ---------- 6. 待办页面 ----------
TODO_SECTION = u'''        <section aria-labelledby="todos-title" class="page-section" data-section="todos">
          <div class="section-heading"><div><h2 id="todos-title">校园待办</h2><p>每周、每月、长期的事都记在这儿。每周／每月的事打勾后，到了新的一周、新的一月会自动变回待办，不用手动重置。</p></div></div>
          <div class="grid two">
            <form class="panel form-grid" id="todo-form">
              <h3 class="panel-title"><svg aria-hidden="true" class="app-icon" viewBox="0 0 24 24"><use href="#icon-form"></use></svg><span id="todo-form-title">加一件事</span></h3>
              <div class="field span-full"><label for="todo-title">要做什么</label><input id="todo-title" maxlength="80" name="title" placeholder="比如：交高数作业 / 洗床单 / 给家里打电话" required type="text"></div>
              <div class="field"><label for="todo-cycle">周期</label><select id="todo-cycle" name="cycle"><option value="每周">每周</option><option value="每月">每月</option><option value="长期">长期</option></select></div>
              <div class="field"><label for="todo-note">备注</label><input id="todo-note" maxlength="60" name="note" placeholder="可不填" type="text"></div>
              <div class="form-actions span-full"><button class="primary" id="todo-submit" type="submit">加入待办</button><button class="secondary" hidden id="todo-cancel" type="button">取消编辑</button><span class="subtle" id="todo-count"></span></div>
            </form>
            <article class="panel">
              <h3>待办清单</h3>
              <div class="todo-filter" id="todo-filter" role="group" aria-label="按周期筛选">
                <button class="secondary active" data-filter="全部" type="button">全部</button>
                <button class="secondary" data-filter="每周" type="button">每周</button>
                <button class="secondary" data-filter="每月" type="button">每月</button>
                <button class="secondary" data-filter="长期" type="button">长期</button>
              </div>
              <div class="record-list" id="todo-list"></div>
            </article>
          </div>
        </section>
'''
rep(u'id="scenario-conclusion"></p></article>\n        </section>\n      </div>\n    </main>',
    u'id="scenario-conclusion"></p></article>\n        </section>\n' + TODO_SECTION + u'      </div>\n    </main>')

# ---------- 7. JS：状态与常量 ----------
rep(u"var state = { expenses: [], summaries: [], settings: {}, settingIds: {} };",
    u"var state = { expenses: [], summaries: [], settings: {}, settingIds: {}, todos: [] };")

rep(u"var editExpenseId = '', editSummaryId = '', expenseLimit = 30;",
    u"var editExpenseId = '', editSummaryId = '', editTodoId = '', editTodoDone = '', todoFilter = '全部', expenseLimit = 30;")

rep(u"var CATEGORIES = ['吃饭', '交通', '购物', '娱乐', '学习', '住宿', '其他'];",
    u"var CATEGORIES = ['吃饭', '交通', '购物', '娱乐', '学习', '住宿', '其他'];\n"
    u"    var INCOME_CATEGORIES = ['生活费', '兼职', '奖学金', '红包', '报销', '其他'];")

rep(u"var CAT_ICON = { '吃饭': 'bowl', '交通': 'bus', '购物': 'bag', '娱乐': 'star', '学习': 'form', '住宿': 'house', '其他': 'dot' };",
    u"var CAT_ICON = { '吃饭': 'bowl', '交通': 'bus', '购物': 'bag', '娱乐': 'star', '学习': 'form', '住宿': 'house', '其他': 'dot', '生活费': 'coin', '兼职': 'clock', '奖学金': 'star', '红包': 'bag', '报销': 'receipt' };")

rep(u"var PAGE_NAMES = { dashboard: '今日驾驶舱', budget: '我的校园预算', expenses: '10 秒记账', monthly: '月度总结', freedom: '自由基金', insights: '有趣发现' };",
    u"var PAGE_NAMES = { dashboard: '今日驾驶舱', budget: '我的校园预算', expenses: '10 秒记账', monthly: '月度总结', freedom: '自由基金', insights: '有趣发现', todos: '校园待办' };")

# ---------- 8. JS：字段映射 ----------
rep(
    u"      return { id: txt(r, 'id') || txt(r, '_id'), date: txt(r, '日期').slice(0, 10) || localDate(), category: txt(r, '分类') || '其他', amount: num(r['金额']), note: txt(r, '备注'), kind: txt(r, '支出类型') || '弹性' };",
    u"      return { id: txt(r, 'id') || txt(r, '_id'), date: txt(r, '日期').slice(0, 10) || localDate(), category: txt(r, '分类') || '其他', amount: num(r['金额']), note: txt(r, '备注'), kind: txt(r, '支出类型') || '弹性', direction: txt(r, '收支') === '收入' ? '收入' : '支出' };",
)

rep(
    u"      return { '日期': it.date, '分类': it.category, '金额': num(it.amount), '备注': it.note || '', '换算工时': Number((equivalentHours(it.amount) || 0).toFixed(2)), '支出类型': it.kind || '弹性' };",
    u"      return { '日期': it.date, '分类': it.category, '金额': num(it.amount), '备注': it.note || '', '换算工时': Number((equivalentHours(it.amount) || 0).toFixed(2)), '支出类型': it.kind || '弹性', '收支': it.direction === '收入' ? '收入' : '支出' };",
)

# ---------- 9. JS：签名 / 应用数据 ----------
rep(u"    function signatureOf(expenses, summaries, settings) {\n      try { return JSON.stringify([expenses, summaries, settings]); } catch (e) { return ''; }\n    }",
    u"    function signatureOf() {\n      try { return JSON.stringify(Array.prototype.slice.call(arguments)); } catch (e) { return ''; }\n    }")

rep(u"      lastSignature = signatureOf(state.expenses, state.summaries, state.settings);",
    u"      state.todos = (data.todos || []).map(mapTodo).filter(function (x) { return x.id && x.title; });\n"
    u"      lastSignature = signatureOf(state.expenses, state.summaries, state.settings, state.todos);")

rep(u"$('#top-reminder').textContent = '数据已在线同步 · ' + state.expenses.length + ' 笔流水 · ' + state.summaries.length + ' 个月结';",
    u"$('#top-reminder').textContent = '数据已在线同步 · ' + state.expenses.length + ' 笔流水 · ' + state.summaries.length + ' 个月结 · ' + state.todos.length + ' 项待办';")

rep(u"$('#top-reminder').textContent = '已同步其他设备的改动 · ' + state.expenses.length + ' 笔流水';",
    u"$('#top-reminder').textContent = '已同步其他设备的改动 · ' + state.expenses.length + ' 笔流水 · ' + state.todos.length + ' 项待办';")

rep(u"      renderDashboard(); renderBudget(); renderExpenses(); renderMonthly(); renderFreedom(); renderInsights(); fitKpi();",
    u"      renderDashboard(); renderBudget(); renderExpenses(); renderMonthly(); renderTodos(); renderFreedom(); renderInsights(); fitKpi();")

# ---------- 10. JS：isEditing / setBusy / 草稿 ----------
rep(u"      if (editExpenseId || editSummaryId) return true;",
    u"      if (editExpenseId || editSummaryId || editTodoId) return true;")

rep(u"$$('#expense-submit, #monthly-submit, #dashboard-expense-form button[type=\"submit\"]')",
    u"$$('#expense-submit, #monthly-submit, #todo-submit, #dashboard-expense-form button[type=\"submit\"]')")

rep(u"var DRAFT_KEY = 'wb_worker_ledger_draft_v1', DRAFT_FORMS = [['#dashboard-expense-form', 'quick'], ['#expense-form', 'expense'], ['#monthly-form', 'monthly']];",
    u"var DRAFT_KEY = 'wb_worker_ledger_draft_v1', DRAFT_FORMS = [['#dashboard-expense-form', 'quick'], ['#expense-form', 'expense'], ['#monthly-form', 'monthly'], ['#todo-form', 'todo']];")

# ---------- 11. JS：合计函数区分收入 ----------
rep(u"    function sum(arr) { return arr.reduce(function (a, b) { return a + num(b.amount); }, 0); }",
    u"    function isIncome(x) { return !!x && x.direction === '收入'; }\n"
    u"    function sum(arr) { return arr.filter(function (x) { return !isIncome(x); }).reduce(function (a, b) { return a + num(b.amount); }, 0); }\n"
    u"    function sumIn(arr) { return arr.filter(isIncome).reduce(function (a, b) { return a + num(b.amount); }, 0); }")

# ---------- 12. JS：方向切换工具 ----------
DIR_HELPERS = u'''    /* ===== 收支方向：支出 / 收入 ===== */
    function fillCategoryOptions(sel, dir) {
      var list = dir === '收入' ? INCOME_CATEGORIES : CATEGORIES;
      var keep = list.indexOf(sel.value) >= 0 ? sel.value : list[0];
      sel.replaceChildren.apply(sel, list.map(function (c) { var o = el('option'); o.value = c; o.textContent = c; return o; }));
      sel.value = keep;
    }
    function setDirection(formSel, dir) {
      var f = $(formSel); if (!f) return;
      dir = dir === '收入' ? '收入' : '支出';
      var hidden = f.elements.namedItem('direction');
      if (hidden) hidden.value = dir;
      $$('[data-segmented]', f).forEach(function (g) {
        $$('button', g).forEach(function (b) {
          var on = b.dataset.dir === dir;
          b.classList.toggle('active', on);
          b.classList.toggle('is-income', on && dir === '收入');
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
      });
      var sel = f.elements.namedItem('category');
      if (sel) fillCategoryOptions(sel, dir);
      var kindLabel = f.querySelector('label[for="' + (f.id === 'expense-form' ? 'expense-kind' : 'quick-type') + '"]');
      if (kindLabel) kindLabel.textContent = dir === '收入' ? '收入类型' : '支出类型';
      if (f.id === 'expense-form' && !editExpenseId) {
        $('#expense-form-title').textContent = dir === '收入' ? '记一笔收入' : '记下一笔';
        $('#expense-submit').textContent = dir === '收入' ? '保存收入' : '保存支出';
      }
    }

'''
rep(u"    function loadAll() {", DIR_HELPERS + u"    function loadAll() {")

# ---------- 13. JS：待办模块 ----------
TODO_JS = u'''    /* ===== 校园待办：每周 / 每月 / 长期 ===== */
    function mapTodo(r) {
      return { id: txt(r, 'id') || txt(r, '_id'), title: txt(r, '标题'), cycle: txt(r, '周期') || '长期', note: txt(r, '备注'), doneAt: txt(r, '完成于').slice(0, 10) };
    }
    function todoProps(it) {
      return { '标题': it.title, '周期': it.cycle, '备注': it.note || '', '完成于': it.doneAt || '' };
    }
    function weekStart(d) {
      var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
      return x;
    }
    function todoDone(t) {
      if (!t.doneAt) return false;
      if (t.cycle === '长期') return true;
      if (t.cycle === '每月') return t.doneAt.slice(0, 7) === monthStr(0);
      var d = new Date(t.doneAt + 'T00:00:00');
      if (isNaN(d.getTime())) return false;
      var s = weekStart(new Date()), e = new Date(s.getTime());
      e.setDate(e.getDate() + 7);
      return d >= s && d < e;
    }
    function todoCard(t) {
      var done = todoDone(t);
      var row = el('div', 'todo-item' + (done ? ' done' : ''));
      var check = el('button', 'todo-check' + (done ? ' done' : ''), done ? '✓' : '');
      check.type = 'button';
      check.setAttribute('aria-label', done ? '标记未完成' : '标记完成');
      check.setAttribute('aria-pressed', done ? 'true' : 'false');
      check.addEventListener('click', function () { toggleTodo(t, done); });
      var copy = el('div');
      copy.appendChild(el('div', 'record-title', t.title));
      var meta = el('div', 'record-meta');
      meta.appendChild(el('span', 'todo-cycle', t.cycle));
      meta.appendChild(document.createTextNode(t.note || (done ? '已完成' : '待完成')));
      copy.appendChild(meta);
      var actions = el('div', 'todo-actions');
      var eb = el('button', 'secondary', '编辑'); eb.type = 'button'; eb.addEventListener('click', function () { editTodo(t); });
      var db2 = el('button', 'danger', '删除'); db2.type = 'button'; db2.addEventListener('click', function () { removeTodo(t); });
      actions.appendChild(eb); actions.appendChild(db2);
      row.appendChild(check); row.appendChild(copy); row.appendChild(actions);
      return row;
    }
    function renderTodos() {
      var order = { '每周': 0, '每月': 1, '长期': 2 };
      var list = state.todos.slice().sort(function (a, b) {
        var da = todoDone(a) ? 1 : 0, db = todoDone(b) ? 1 : 0;
        if (da !== db) return da - db;
        if (order[a.cycle] !== order[b.cycle]) return order[a.cycle] - order[b.cycle];
        return a.title < b.title ? -1 : a.title > b.title ? 1 : 0;
      });
      var shown = todoFilter === '全部' ? list : list.filter(function (t) { return t.cycle === todoFilter; });
      var box = $('#todo-list'); box.replaceChildren();
      if (!shown.length) box.appendChild(emptyState(todoFilter === '全部' ? '还没有待办，左边加一件吧' : '这个周期还没有待办'));
      shown.forEach(function (t) { box.appendChild(todoCard(t)); });
      var weekly = list.filter(function (t) { return t.cycle === '每周' && !todoDone(t); }).length;
      var monthly = list.filter(function (t) { return t.cycle === '每月' && !todoDone(t); }).length;
      var longTerm = list.filter(function (t) { return t.cycle === '长期' && !todoDone(t); }).length;
      $('#todo-count').textContent = list.length ? ('本周还剩 ' + weekly + ' 件 · 本月 ' + monthly + ' 件 · 长期 ' + longTerm + ' 件') : '还没有待办';
      $$('#todo-filter button').forEach(function (b) { b.classList.toggle('active', b.dataset.filter === todoFilter); });
    }
    function editTodo(t) {
      editTodoId = t.id; editTodoDone = t.doneAt;
      var f = $('#todo-form');
      f.elements.namedItem('title').value = t.title;
      f.elements.namedItem('cycle').value = t.cycle;
      f.elements.namedItem('note').value = t.note || '';
      $('#todo-form-title').textContent = '改这件事'; $('#todo-submit').textContent = '保存修改'; $('#todo-cancel').hidden = false;
      activate('todos'); $('#todo-title').focus();
    }
    function resetTodoForm() {
      editTodoId = ''; editTodoDone = '';
      $('#todo-form').reset();
      $('#todo-form-title').textContent = '加一件事'; $('#todo-submit').textContent = '加入待办'; $('#todo-cancel').hidden = true;
    }
    function toggleTodo(t, done) {
      var next = done ? '' : localDate();
      runWrite((done ? '取消完成「' : '完成「') + t.title + '」', function () {
        return apiJson('/todos/' + encodeURIComponent(t.id), { method: 'PUT', body: { '完成于': next } });
      }, function () { toast(next ? '已完成，记录写回线上' : '已放回待办'); loadAll(); });
    }
    function removeTodo(t) {
      if (!t.id) return;
      runWrite('删除待办「' + t.title + '」', function () { return apiJson('/todos/' + encodeURIComponent(t.id), { method: 'DELETE' }); }, function () { toast('已删除，线上表同步更新'); loadAll(); });
    }

'''
rep(u"    function renderMonthly() {", TODO_JS + u"    function renderMonthly() {")

# ---------- 14. JS：首页最近 4 笔 + 今日/本月 ----------
rep(u"      var list = monthExpenses(m), spent = sum(list);\n      var b = budget(), available = b.income - b.fixed;",
    u"      var list = monthExpenses(m), spent = sum(list), income = sumIn(list);\n      var b = budget(), available = b.income - b.fixed;")

rep(u"      $('#dashboard-today-expense').textContent = '今天 ' + money(sum(list.filter(function (x) { return x.date === today; })));",
    u"      $('#dashboard-today-expense').textContent = '今天 ' + money(sum(list.filter(function (x) { return x.date === today; }))) + (income > 0 ? ' · 本月收入 ' + money(income) : '');")

rep(u"""      recent.forEach(function (it) {
        var card = el('article', 'recent-note');
        var cp = el('div', 'recent-copy'); cp.appendChild(el('div', 'record-title', it.note || it.category)); cp.appendChild(el('div', 'record-meta', it.category + ' · ' + it.date));
        var sd = el('div', 'recent-side'); sd.appendChild(el('div', 'record-amount expense-color', money(it.amount))); sd.appendChild(el('div', 'record-meta', equivalent(it.amount)));
        var holder = el('span', 'category-icon'); holder.dataset.category = it.category; holder.appendChild(icon(CAT_ICON[it.category] || 'dot'));
        card.appendChild(holder); card.appendChild(cp); card.appendChild(sd); box.appendChild(card);
      });""",
    u"""      recent.forEach(function (it) {
        var inc = isIncome(it);
        var card = el('article', 'recent-note');
        var cp = el('div', 'recent-copy'); cp.appendChild(el('div', 'record-title', it.note || it.category)); cp.appendChild(el('div', 'record-meta', (inc ? '收入 · ' : '') + it.category + ' · ' + it.date));
        var sd = el('div', 'recent-side'); sd.appendChild(el('div', 'record-amount ' + (inc ? 'income-color' : 'expense-color'), (inc ? '+' : '') + money(it.amount))); sd.appendChild(el('div', 'record-meta', inc ? '已进账' : equivalent(it.amount)));
        var holder = el('span', 'category-icon'); holder.dataset.category = it.category; holder.appendChild(icon(CAT_ICON[it.category] || 'dot'));
        card.appendChild(holder); card.appendChild(cp); card.appendChild(sd); box.appendChild(card);
      });""")

# ---------- 15. JS：记账页列表 ----------
rep(u"""      var records = state.expenses.slice().sort(function (a, c) { return a.date < c.date ? 1 : a.date > c.date ? -1 : 0; });
      var box = $('#expense-list'); box.replaceChildren();
      if (!records.length) { box.appendChild(emptyState('还没有流水，用左边表单记一笔')); }
      records.slice(0, expenseLimit).forEach(function (it) {
        box.appendChild(recordCard(it.note || it.category, it.category + ' · ' + it.kind + ' · ' + it.date, money(it.amount) + ' · ' + equivalent(it.amount), 'expense-color', it.category,
          function () { editExpense(it); }, function () { removeExpense(it); }));
      });""",
    u"""      var income = sumIn(list);
      $('#month-income-note').textContent = income > 0 ? '本月收入 ' + money(income) : '还没记收入，记账时切到「收入」就行';
      var records = state.expenses.slice().sort(function (a, c) { return a.date < c.date ? 1 : a.date > c.date ? -1 : 0; });
      var box = $('#expense-list'); box.replaceChildren();
      if (!records.length) { box.appendChild(emptyState('还没有流水，用左边表单记一笔')); }
      records.slice(0, expenseLimit).forEach(function (it) {
        var inc = isIncome(it);
        box.appendChild(recordCard(it.note || it.category, (inc ? '收入 · ' : '') + it.category + ' · ' + it.kind + ' · ' + it.date,
          (inc ? '+' : '') + money(it.amount) + ' · ' + (inc ? '已进账' : equivalent(it.amount)), inc ? 'income-color' : 'expense-color', it.category,
          function () { editExpense(it); }, function () { removeExpense(it); }));
      });""")

# ---------- 16. JS：编辑 / 重置表单 ----------
rep(u"""    function editExpense(it) {
      editExpenseId = it.id;
      var f = $('#expense-form');
      f.elements.namedItem('date').value = it.date; f.elements.namedItem('amount').value = it.amount;
      f.elements.namedItem('category').value = it.category; f.elements.namedItem('kind').value = it.kind; f.elements.namedItem('note').value = it.note;
      $('#expense-form-title').textContent = '改这一笔'; $('#expense-submit').textContent = '保存修改'; $('#expense-cancel').hidden = false;
      activate('expenses'); $('#expense-amount').focus();
    }
    function resetExpenseForm() {
      editExpenseId = ''; $('#expense-form').reset(); $('#expense-date').value = localDate();
      $('#expense-form-title').textContent = '记下一笔'; $('#expense-submit').textContent = '保存支出'; $('#expense-cancel').hidden = true;
      $('#expense-equivalent-preview').textContent = '';
    }""",
    u"""    function editExpense(it) {
      editExpenseId = it.id;
      var f = $('#expense-form');
      setDirection('#expense-form', it.direction);
      f.elements.namedItem('date').value = it.date; f.elements.namedItem('amount').value = it.amount;
      f.elements.namedItem('category').value = it.category; f.elements.namedItem('kind').value = it.kind; f.elements.namedItem('note').value = it.note;
      $('#expense-form-title').textContent = '改这一笔'; $('#expense-submit').textContent = '保存修改'; $('#expense-cancel').hidden = false;
      activate('expenses'); $('#expense-amount').focus();
    }
    function resetExpenseForm() {
      editExpenseId = ''; $('#expense-form').reset(); $('#expense-date').value = localDate();
      setDirection('#expense-form', '支出');
      $('#expense-form-title').textContent = '记下一笔'; $('#expense-submit').textContent = '保存支出'; $('#expense-cancel').hidden = true;
      $('#expense-equivalent-preview').textContent = '';
    }""")

# ---------- 17. JS：首页快捷表单提交 ----------
rep(u"        var it = { date: localDate(), category: String(fd.get('category') || '其他'), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性') };\n"
    u"        runWrite('记一笔 ' + money(amt), function () { return apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {\n"
    u"          e.target.reset(); clearDraft(); $('#quick-equivalent').textContent = money(amt) + ' ≈ ' + equivalent(amt);\n"
    u"          toast('已存到线上 · 约 ' + equivalent(amt)); loadAll();\n"
    u"        });",
    u"        var dir = String(fd.get('direction') || '支出');\n"
    u"        var it = { date: localDate(), category: String(fd.get('category') || (dir === '收入' ? '生活费' : '其他')), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性'), direction: dir };\n"
    u"        runWrite((dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt), function () { return apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {\n"
    u"          e.target.reset(); clearDraft(); setDirection('#dashboard-expense-form', '支出'); $('#quick-equivalent').textContent = money(amt) + ' ≈ ' + equivalent(amt);\n"
    u"          toast((dir === '收入' ? '收入已存到线上' : '已存到线上') + ' · 约 ' + equivalent(amt)); loadAll();\n"
    u"        });")

# ---------- 18. JS：记账页表单提交 ----------
rep(u"        var it = { date: String(fd.get('date') || localDate()), category: String(fd.get('category') || '其他'), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性') };\n"
    u"        var id = editExpenseId, label = id ? '修改流水' : '记一笔 ' + money(amt);",
    u"        var dir = String(fd.get('direction') || '支出');\n"
    u"        var it = { date: String(fd.get('date') || localDate()), category: String(fd.get('category') || (dir === '收入' ? '生活费' : '其他')), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性'), direction: dir };\n"
    u"        var id = editExpenseId, label = id ? '修改流水' : (dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt);")

rep(u"          resetExpenseForm(); clearDraft(); toast(id ? '修改已写回线上' : '已存到线上 · 约 ' + equivalent(amt)); loadAll();",
    u"          resetExpenseForm(); clearDraft(); toast(id ? '修改已写回线上' : (dir === '收入' ? '收入已存到线上' : '已存到线上') + ' · 约 ' + equivalent(amt)); loadAll();")

# ---------- 19. JS：事件绑定 ----------
rep(u"      $('#budget-form').addEventListener('input', function (e) {",
    u"""      $$('[data-segmented]').forEach(function (g) {
        g.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('button[data-dir]') : null;
          if (!b) return;
          setDirection('#' + g.dataset.segmented, b.dataset.dir);
        });
      });
      setDirection('#dashboard-expense-form', '支出');
      setDirection('#expense-form', '支出');

      $('#monthly-fill').addEventListener('click', function () {
        var m = $('#summary-month').value || monthStr(0), list = monthExpenses(m), f = $('#monthly-form');
        f.elements.namedItem('income').value = Math.round(sumIn(list));
        f.elements.namedItem('fixed').value = Math.round(sum(list.filter(function (x) { return x.kind === '固定'; })));
        f.elements.namedItem('flexible').value = Math.round(sum(list.filter(function (x) { return x.kind !== '固定'; })));
        updateSummaryPreview();
        toast('已按 ' + m + ' 的流水填好，确认后再保存');
      });

      $('#todo-form').addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(e.target), title = String(fd.get('title') || '').trim();
        if (!title) { toast('先写一句要做什么'); return; }
        var it = { title: title, cycle: String(fd.get('cycle') || '长期'), note: String(fd.get('note') || ''), doneAt: editTodoDone };
        var id = editTodoId, label = id ? '修改待办' : '添加待办「' + title + '」';
        runWrite(label, function () { return id ? apiJson('/todos/' + encodeURIComponent(id), { method: 'PUT', body: todoProps(it) }) : apiJson('/todos', { method: 'POST', body: todoProps(it) }); }, function () {
          resetTodoForm(); clearDraft(); toast(id ? '待办已更新' : '已加入待办'); loadAll();
        });
      });
      $('#todo-cancel').addEventListener('click', resetTodoForm);
      $('#todo-filter').addEventListener('click', function (e) {
        var b = e.target.closest ? e.target.closest('button[data-filter]') : null;
        if (!b) return;
        todoFilter = b.dataset.filter; renderTodos();
      });

      $('#budget-form').addEventListener('input', function (e) {""")

# ---------- apply ----------
out = src
for old, new, count in edits:
    n = out.count(old)
    if n != count:
        sys.stderr.write('MISMATCH (%d != %d): %r\n' % (n, count, old[:120]))
        sys.exit(1)
    out = out.replace(old, new)

with io.open(PATH, 'w', encoding='utf-8', newline='') as f:
    f.write(out)

print('patched: %d edits, %d -> %d bytes' % (len(edits), len(src.encode('utf-8')), len(out.encode('utf-8'))))
