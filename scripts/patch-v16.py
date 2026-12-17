#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch-v16.py —— 按 AUDIT-REPORT.md 对 v15 产物做一次「审查修复」补丁（原地改写 public/index.html）。

覆盖：
  C-01 输入时轮询停摆（isEditing 不再拦轮询；轮询只在非编辑时回填表单；设置全部保存完清 dirtyForms）
  C-02 重试重复入账（新建流水/待办带稳定 id；服务端 ON CONFLICT(id) DO NOTHING 幂等）
  C-03 草稿恢复回退方向/分类/日期（显式回填并刷新预览）
  M-01..M-16 / L-01..L-05 见 AUDIT-REPORT.md

用法：python scripts/patch-v16.py [in.html] [out.html]（默认原地改写 public/index.html）
锚点命中数 ≠ 1 即退出；重复执行会因已存在标记而退出。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else SRC
MARKER = "/* v16: audit fixes */"

src = SRC.read_text(encoding="utf-8")
if MARKER in src:
    sys.exit("patch-v16: 已经打过补丁（发现 %s）" % MARKER)
src = src.replace("\r\n", "\n")

CSS_V16 = r'''
    /* ===== v16: audit fixes（对比度 / 深色待办 / 触控热区） ===== */
    html[data-theme="light"] { --muted: #5c706e; --danger: #b23a36; --warning: #855a10; }
    html[data-theme="light"][data-skin="paper"] { --muted: #676a5f; --danger: #8f3f36; --warning: #7a5a12; }
    html[data-theme="light"][data-skin="journal"] { --muted: #5c687e; --danger: #a84a46; --warning: #8a6418; --positive-strong: #2f6f60; }
    html[data-theme="light"] button.secondary:not(.active) { color: var(--positive-strong); }
    html[data-theme="light"][data-skin="journal"] .segmented button.active { color: var(--positive-strong); }
    html[data-theme="light"][data-skin="journal"] .segmented button.active.is-income { background: var(--sun-pale); color: var(--warning); }
    html[data-theme="dark"][data-skin="journal"] .segmented button.active.is-income { background: var(--sun); color: #3a2a08; }
    html[data-theme="light"][data-skin="journal"] button.primary { border-color: #3f6fae; background: #3f6fae; }
    html[data-theme="dark"][data-skin="journal"] button.primary { color: #08111d; border-color: #8fb6e8; background: #8fb6e8; }
    html[data-theme="dark"][data-skin="journal"] button.primary:hover { background: #a5c6ef; }
    html[data-theme="dark"][data-skin="paper"] button.primary { color: #14140f; border-color: #a8ce7e; background: #a8ce7e; }
    html[data-theme="dark"][data-skin="paper"] button.primary:hover { background: #b9da94; }
    html[data-theme="light"] .todo-check.done { color: #fffaf3; border-color: var(--positive-strong); background: var(--positive-strong); }
    html[data-theme="dark"] .todo-check.done { color: #06231c; border-color: var(--positive); background: var(--positive); }
    html[data-theme="dark"] .todo-filter button.active { color: #06231c; border-color: var(--positive-strong); background: var(--positive-strong); }
    html[data-theme="dark"] .todo-actions button.confirming { color: #1a0b0a; border-color: var(--danger); background: var(--danger); }
    .todo-item.done .record-meta { opacity: 1; }
    .legend-dot.target { background: var(--blue); }
    @media (max-width: 767px) { .todo-actions button { min-height: 44px; padding: 8px 12px; } }
'''

reps = []

# ---------------------------------------------------------------- CSS
reps.append((
    "css-append",
    "  /* v14: robustness fixes (js only) */\n</style>",
    "  /* v14: robustness fixes (js only) */\n" + CSS_V16 + "</style>",
))

# ---------------------------------------------------------------- M-02 showLogin
reps.append((
    "showLogin-styles",
    """      var mask = el('div');
      mask.setAttribute('role', 'dialog');
      mask.setAttribute('aria-modal', 'true');
      mask.style.cssText = 'position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(22,59,61,.55);';

      var card = el('div');
      card.style.cssText = 'width:100%;max-width:360px;background:#fffdf7;color:#163b3d;border-radius:22px;padding:26px 24px;box-shadow:0 18px 48px rgba(22,59,61,.28);';

      var title = el('div', '', window.__APP_NAME__ || '打工人小账本');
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
""",
    """      var mask = el('div');
      mask.setAttribute('role', 'dialog');
      mask.setAttribute('aria-modal', 'true');
      mask.setAttribute('aria-labelledby', 'ledger-login-title');
      mask.style.cssText = 'position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(9,24,24,.62);';

      var card = el('div');
      card.style.cssText = 'width:100%;max-width:360px;background:var(--surface,#fffdf7);color:var(--ink-deep,#163b3d);border:1px solid var(--line,#d7ded5);border-radius:22px;padding:26px 24px;box-shadow:0 18px 48px rgba(0,0,0,.28);';

      var title = el('div', '', window.__APP_NAME__ || '打工人小账本');
      title.id = 'ledger-login-title';
      title.style.cssText = 'font-size:20px;font-weight:700;margin-bottom:6px;';
      var hint = el('div', '', '这是私人账本，输入访问口令后继续。');
      hint.style.cssText = 'font-size:13px;color:var(--muted,#6b8b86);line-height:1.6;margin-bottom:16px;';

      var input = el('input');
      input.type = 'password';
      input.autocomplete = 'current-password';
      input.placeholder = '访问口令';
      input.setAttribute('aria-label', '访问口令');
      input.setAttribute('data-login-input', '');
      input.style.cssText = 'width:100%;box-sizing:border-box;padding:12px 14px;border:1px solid var(--line-strong,#b9cdc5);border-radius:14px;font-size:15px;background:var(--paper,#f8f5ed);color:var(--ink-deep,#163b3d);outline:none;';

      var msgNode = el('div', '', msg || '');
      msgNode.setAttribute('data-login-msg', '');
      msgNode.setAttribute('role', 'alert');
      msgNode.style.cssText = 'min-height:18px;font-size:12.5px;color:var(--danger,#b23a36);line-height:1.5;margin:8px 2px 12px;';

      var btn = el('button', '', '进入账本');
      btn.type = 'button';
      btn.style.cssText = 'width:100%;padding:13px 16px;border:0;border-radius:14px;background:var(--positive-strong,#116b5b);color:' + (document.documentElement.getAttribute('data-theme') === 'dark' ? '#06231c' : '#fffaf3') + ';font-size:15px;font-weight:700;cursor:pointer;';
""",
))

# ---------------------------------------------------------------- C-01 pollOnce
reps.append((
    "poll-guard",
    "      if (!session.authed || document.hidden || busyCount > 0 || pollInFlight || isEditing()) return;",
    "      if (!session.authed || document.hidden || busyCount > 0 || pollInFlight) return;",
))
reps.append((
    "poll-fill",
    """        if (lastSignature !== before) {
          clearAlert();
          fillForms();
          renderAll();
""",
    """        if (lastSignature !== before) {
          clearAlert();
          if (!isEditing()) fillForms();
          renderAll();
""",
))

# ---------------------------------------------------------------- newId helper
reps.append((
    "newId",
    "    function num(v) { var n = Number(v); return isFinite(n) ? n : 0; }\n",
    """    function num(v) { var n = Number(v); return isFinite(n) ? n : 0; }
    /* v16: 新建记录先拿一个稳定 id，失败重试复用同一个，服务端据此幂等去重 */
    function newId() {
      try { if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID(); } catch (e) {}
      return 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
    }
""",
))

# ---------------------------------------------------------------- M-08 bad expression clears preview
reps.append((
    "amount-bad-preview",
    """        if (!r.ok) {
          hint.textContent = '这个算式看不懂，试试 15+15';
          hint.classList.add('amount-bad');
          input.setAttribute('aria-invalid', 'true');
          return;
        }
""",
    """        if (!r.ok) {
          hint.textContent = '这个算式看不懂，试试 15+15';
          hint.classList.add('amount-bad');
          input.setAttribute('aria-invalid', 'true');
          preview.textContent = '';
          return;
        }
""",
))

# ---------------------------------------------------------------- C-02 / M-06 / M-05 props
reps.append((
    "expenseProps",
    """    function expenseProps(it) {
      return { '日期': it.date, '分类': it.category, '金额': num(it.amount), '备注': it.note || '', '换算工时': Number((equivalentHours(it.amount) || 0).toFixed(2)), '支出类型': it.kind || '弹性', '收支': it.direction === '收入' ? '收入' : '支出' };
    }
    function summaryProps(it) {
      var total = num(it.fixed) + num(it.flexible);
      return { '月份': it.month, '收入': num(it.income), '支出': total, '结余': num(it.income) - total, '固定支出': num(it.fixed), '弹性支出': num(it.flexible) };
    }
""",
    """    function expenseProps(it) {
      var p = { '日期': it.date, '分类': it.category, '金额': num(it.amount), '备注': it.note || '', '换算工时': Number((equivalentHours(it.amount) || 0).toFixed(2)), '支出类型': it.direction === '收入' ? '' : (it.kind || '弹性'), '收支': it.direction === '收入' ? '收入' : '支出' };
      if (it.id) p.id = it.id;
      return p;
    }
    function summaryProps(it) {
      var total = Math.round((num(it.fixed) + num(it.flexible)) * 100) / 100;
      return { '月份': it.month, '收入': num(it.income), '支出': total, '结余': Math.round((num(it.income) - total) * 100) / 100, '固定支出': num(it.fixed), '弹性支出': num(it.flexible) };
    }
""",
))

# ---------------------------------------------------------------- C-01 flushSettings clears dirty flags
reps.append((
    "flush-dirty-clear",
    """          $('#budget-save-state').textContent = '参数保存在线上';
          $('#freedom-save-state').textContent = '目标保存在线上';
          if (Object.keys(pendingSettings).length) { clearTimeout(settingTimer); settingTimer = setTimeout(function () { flushSettings(0); }, 150); }
          return;
""",
    """          $('#budget-save-state').textContent = '参数保存在线上';
          $('#freedom-save-state').textContent = '目标保存在线上';
          if (Object.keys(pendingSettings).length) { clearTimeout(settingTimer); settingTimer = setTimeout(function () { flushSettings(0); }, 150); }
          else { delete dirtyForms['budget-form']; delete dirtyForms['freedom-form']; }
          return;
""",
))

# ---------------------------------------------------------------- M-16 startMonth
reps.append((
    "freedom-keys",
    "    var FREEDOM_KEYS = ['targetAmount', 'targetDate', 'currentSaved', 'basicMonthlyCost', 'startMonth', 'reason'];",
    "    var FREEDOM_KEYS = ['targetAmount', 'targetDate', 'currentSaved', 'basicMonthlyCost', 'reason'];",
))
reps.append((
    "freedom-fn",
    "      return { target: num(state.settings.targetAmount), targetDate: state.settings.targetDate || '', saved: num(state.settings.currentSaved), basic: num(state.settings.basicMonthlyCost), startMonth: state.settings.startMonth || '', reason: state.settings.reason || '' };",
    "      return { target: num(state.settings.targetAmount), targetDate: state.settings.targetDate || '', saved: num(state.settings.currentSaved), basic: num(state.settings.basicMonthlyCost), reason: state.settings.reason || '' };",
))

# ---------------------------------------------------------------- T13 title follows skin
reps.append((
    "theme-title",
    "        btn.setAttribute('title', '外观：' + info.label + '（' + info.hint + '）');",
    "        btn.setAttribute('title', '外观：' + info.label + '（' + skinInfo(skinMode).label + '）');",
))
reps.append((
    "skin-title",
    """      skinMode = normalizeSkin(key);
      document.documentElement.setAttribute('data-skin', skinMode);
      applyLayout(skinLayout(skinMode));
""",
    """      skinMode = normalizeSkin(key);
      document.documentElement.setAttribute('data-skin', skinMode);
      [$('#theme-button'), $('#theme-button-mobile')].forEach(function (btn) {
        if (!btn) return;
        btn.setAttribute('title', '外观：' + themeModeInfo(themeMode).label + '（' + skinInfo(skinMode).label + '）');
      });
      applyLayout(skinLayout(skinMode));
""",
))

# ---------------------------------------------------------------- L-04 menu focus + keyboard
reps.append((
    "menu-focus",
    """      anchor.setAttribute('aria-expanded', 'true');

      var onDocDown = function (e) {
""",
    """      anchor.setAttribute('aria-expanded', 'true');
      var curItem = menu.querySelector('.theme-menu-item.is-current') || menu.querySelector('.theme-menu-item');
      if (curItem) curItem.focus();

      var onDocDown = function (e) {
""",
))
reps.append((
    "menu-keys",
    "      var onKey = function (e) { if (e.key === 'Escape') { closeThemeMenu(); } };",
    """      var onKey = function (e) {
        if (!themeMenuEl) return;
        if (e.key === 'Escape') { var back = themeMenuAnchor; closeThemeMenu(); if (back && back.focus) back.focus(); return; }
        var items = $$('.theme-menu-item', themeMenuEl);
        if (!items.length) return;
        var idx = items.indexOf(document.activeElement);
        if (e.key === 'ArrowDown') { e.preventDefault(); items[(idx + 1 + items.length) % items.length].focus(); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); items[(idx - 1 + items.length) % items.length].focus(); }
        else if (e.key === 'Home') { e.preventDefault(); items[0].focus(); }
        else if (e.key === 'End') { e.preventDefault(); items[items.length - 1].focus(); }
      };""",
))

# ---------------------------------------------------------------- M-12 / M-07 dashboard
reps.append((
    "dash-budget",
    "      $('#dashboard-budget').textContent = b.income > 0 ? money(available) : '待设置';\n",
    """      $('#dashboard-budget').textContent = b.income > 0 ? money(available) : '待设置';
      $('#dashboard-budget').classList.toggle('expense-color', b.income > 0 && available < 0);
      $('#dashboard-budget').classList.toggle('positive', !(b.income > 0 && available < 0));
""",
))
reps.append((
    "dash-flex",
    "      if (flexLeft !== null) $('#top-reminder').textContent = '本月弹性预算还剩 ' + money(flexLeft) + '，慢慢花';",
    "      if (flexLeft !== null) $('#top-reminder').textContent = flexLeft < 0 ? '本月弹性预算已超支 ' + money(-flexLeft) + '，接下来省着点' : '本月弹性预算还剩 ' + money(flexLeft) + '，慢慢花';",
))

# ---------------------------------------------------------------- M-12 / M-07 budget
reps.append((
    "budget-daily",
    "      $('#daily-allowance').textContent = b.income > 0 ? money(daily) : '待设置';\n",
    """      $('#daily-allowance').textContent = b.income > 0 ? money(daily) : '待设置';
      $('#daily-allowance').classList.toggle('expense-color', b.income > 0 && daily < 0);
      $('#daily-allowance').classList.toggle('positive', !(b.income > 0 && daily < 0));
""",
))
reps.append((
    "budget-flex",
    "      $('#flex-remaining').textContent = b.flexBudget > 0 ? money(flexLeft) : '待设置';\n",
    """      $('#flex-remaining').textContent = b.flexBudget > 0 ? (flexLeft < 0 ? '超支 ' + money(-flexLeft) : money(flexLeft)) : '待设置';
      $('#flex-remaining').classList.toggle('expense-color', b.flexBudget > 0 && flexLeft < 0);
""",
))

# ---------------------------------------------------------------- M-06 expenses list meta
reps.append((
    "expense-meta",
    "        box.appendChild(recordCard(it.note || it.category, (inc ? '收入 · ' : '') + it.category + ' · ' + it.kind + ' · ' + it.date,",
    "        box.appendChild(recordCard(it.note || it.category, (inc ? '收入 · ' : '') + it.category + (inc ? '' : ' · ' + it.kind) + ' · ' + it.date,",
))

# ---------------------------------------------------------------- C-02 todoProps
reps.append((
    "todoProps",
    "      return { '标题': it.title, '周期': it.cycle, '备注': it.note || '', '开始': it.start || '', '截止': it.due || '', '完成于': it.doneAt || '' };",
    """      var p = { '标题': it.title, '周期': it.cycle, '备注': it.note || '', '开始': it.start || '', '截止': it.due || '', '完成于': it.doneAt || '' };
      if (it.id) p.id = it.id;
      return p;""",
))

# ---------------------------------------------------------------- M-11 effective due date
reps.append((
    "todo-effective-due",
    """    function todoOverdue(t) {
      return !!(t.due && !todoDone(t) && t.due < localDate());
    }
    function todoDaysLate(t) {
      var due = new Date(t.due + 'T00:00:00'), today = new Date(localDate() + 'T00:00:00');
      var n = Math.round((today - due) / 86400000);
      return n > 0 ? n : 0;
    }
    function todoBucket(t) {
      if (todoDone(t)) return 'done';
      if (todoOverdue(t)) return 'overdue';
      if (!t.due) return 'later';
      if (t.due === localDate()) return 'today';
      if (t.due <= weekEndStr()) return 'week';
      return 'later';
    }
""",
    """    /* v16: 每周/每月待办的「有效截止日」跟着当前周/月滚动，跨周后不再拿旧日期判逾期 */
    function todoEffectiveDue(t) {
      var due = t && t.due ? String(t.due) : '';
      if (!due) return '';
      if (t.cycle !== '每周' && t.cycle !== '每月') return due;
      var now = new Date(), y = now.getFullYear(), m = now.getMonth(), parts = due.split('-');
      if (t.cycle === '每周') {
        var anchor = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
        if (isNaN(anchor.getTime())) return due;
        var ws = new Date(y, m, now.getDate());
        ws.setDate(ws.getDate() - ((ws.getDay() + 6) % 7));
        var eff = new Date(ws.getFullYear(), ws.getMonth(), ws.getDate() + ((anchor.getDay() + 6) % 7));
        return localDate(eff);
      }
      var last = new Date(y, m + 1, 0).getDate();
      var day = Math.min(Math.max(1, Number(parts[2]) || 1), last);
      return y + '-' + pad(m + 1) + '-' + pad(day);
    }
    function todoOverdue(t) {
      var d = todoEffectiveDue(t);
      return !!(d && !todoDone(t) && d < localDate());
    }
    function todoDaysLate(t) {
      var d = todoEffectiveDue(t);
      if (!d) return 0;
      var due = new Date(d + 'T00:00:00'), today = new Date(localDate() + 'T00:00:00');
      var n = Math.round((today - due) / 86400000);
      return n > 0 ? n : 0;
    }
    function todoBucket(t) {
      if (todoDone(t)) return 'done';
      if (todoOverdue(t)) return 'overdue';
      var due = todoEffectiveDue(t);
      if (!due) return 'later';
      if (due === localDate()) return 'today';
      if (due <= weekEndStr()) return 'week';
      return 'later';
    }
""",
))
reps.append((
    "todo-range",
    """    function todoRange(t) {
      if (t.start && t.due) return shortDate(t.start) + ' → ' + shortDate(t.due);
      if (t.due) return '截止 ' + shortDate(t.due);
      if (t.start) return '从 ' + shortDate(t.start);
      return '';
    }
    function todoCard(t) {
      var done = todoDone(t), overdue = todoOverdue(t);
""",
    """    function todoRange(t, dueOverride) {
      var due = dueOverride === undefined ? t.due : dueOverride;
      if (t.start && due) return shortDate(t.start) + ' → ' + shortDate(due);
      if (due) return '截止 ' + shortDate(due);
      if (t.start) return '从 ' + shortDate(t.start);
      return '';
    }
    function todoCard(t) {
      var done = todoDone(t), overdue = todoOverdue(t), effDue = todoEffectiveDue(t);
""",
))
reps.append((
    "todo-range-use",
    "      var range = todoRange(t);\n",
    "      var range = todoRange(t, effDue);\n",
))

# ---------------------------------------------------------------- M-10 today count + L-04 aria-pressed
reps.append((
    "todo-today-count",
    "      var todayN = open.filter(function (t) { var b = todoBucket(t); return b === 'today' || b === 'overdue'; }).length;",
    "      var todayN = open.filter(function (t) { return todoBucket(t) === 'today'; }).length;",
))
reps.append((
    "todo-filter-aria",
    "      $$('#todo-filter button').forEach(function (b) { b.classList.toggle('active', b.dataset.filter === todoFilter); });",
    "      $$('#todo-filter button').forEach(function (b) { var on = b.dataset.filter === todoFilter; b.classList.toggle('active', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });",
))

# ---------------------------------------------------------------- M-04 summary month readonly
reps.append((
    "summary-edit-month",
    """      $('#monthly-form-title').textContent = '改这个月'; $('#monthly-submit').textContent = '保存修改'; $('#monthly-cancel').hidden = false;
      updateSummaryPreview(); activate('monthly');
""",
    """      $('#monthly-form-title').textContent = '改这个月'; $('#monthly-submit').textContent = '保存修改'; $('#monthly-cancel').hidden = false;
      $('#summary-month').readOnly = true; $('#summary-month').title = '编辑时不能改月份；要换月份请取消后新建';
      updateSummaryPreview(); activate('monthly');
""",
))
reps.append((
    "summary-reset-month",
    "      editSummaryId = ''; clearDraft('monthly'); $('#monthly-form').reset(); $('#summary-month').value = monthStr(0);",
    "      editSummaryId = ''; clearDraft('monthly'); $('#monthly-form').reset(); $('#summary-month').readOnly = false; $('#summary-month').title = ''; $('#summary-month').value = monthStr(0);",
))

# ---------------------------------------------------------------- M-14 chart ticks
reps.append((
    "chart-tick",
    "t.textContent = '¥' + Math.round(maxV * r / 1000) + 'k'; svg.appendChild(t);",
    "t.textContent = maxV >= 1000 ? '¥' + Math.round(maxV * r / 1000) + 'k' : '¥' + Math.round(maxV * r); svg.appendChild(t);",
))

# ---------------------------------------------------------------- M-14 / M-16 target month row
reps.append((
    "freedom-target-month",
    """      var months = monthsToTarget(avg);
      var rows = [
        formulaRow('完成率', money(f.saved) + ' ÷ ' + money(f.target) + ' = ' + (f.target > 0 ? pct(ratio) : '待设置')),
        formulaRow('最近月均结余', money(avg) + ' / 月'),
        formulaRow('还差', money(Math.max(0, f.target - f.saved))),
        formulaRow('预计还需', isFinite(months) ? months + ' 个月' : '先记几个月月度总结'),
        formulaRow('目标月份', f.targetDate ? monthLabel(f.targetDate) + (isFinite(months) ? '（按当前速度约 ' + n2f(months / 12) + ' 年）' : '') : '未设置')
      ];
""",
    """      var months = monthsToTarget(avg);
      var targetNote = '';
      if (f.targetDate) {
        targetNote = monthLabel(f.targetDate);
        if (!(f.target > 0)) { targetNote += '（还没设目标金额）'; }
        else if (isFinite(months) && months > 0) {
          var tp = String(f.targetDate).split('-');
          var need = (Number(tp[0]) - new Date().getFullYear()) * 12 + (Number(tp[1]) - 1 - new Date().getMonth());
          targetNote += '（按当前速度约 ' + n2f(months / 12) + ' 年' + (need <= 0 ? '，目标月份已过' : months <= need ? '，可按期达成' : '，比目标月份晚 ' + (months - need) + ' 个月') + '）';
        } else if (isFinite(months) && months <= 0) { targetNote += '（已达成）'; }
        else { targetNote += '（先记几个月月度总结）'; }
      }
      var rows = [
        formulaRow('完成率', money(f.saved) + ' ÷ ' + money(f.target) + ' = ' + (f.target > 0 ? pct(ratio) : '待设置')),
        formulaRow('最近月均结余', money(avg) + ' / 月'),
        formulaRow('还差', money(Math.max(0, f.target - f.saved))),
        formulaRow('预计还需', !(f.target > 0) ? '待设置' : isFinite(months) ? months + ' 个月' : '先记几个月月度总结'),
        formulaRow('目标月份', targetNote || '未设置')
      ];
""",
))

# ---------------------------------------------------------------- M-09 scenarios
reps.append((
    "scenario-vars",
    "      var base = monthsToTarget(avg), left = Math.max(0, f.target - f.saved);\n",
    "      var base = monthsToTarget(avg), left = Math.max(0, f.target - f.saved);\n      var notSet = !(f.target > 0), reached = !notSet && left <= 0;\n",
))
reps.append((
    "scenario-body",
    """      var box = $('#scenario-results'); box.replaceChildren();
      defs.forEach(function (d) {
        var c = el('article', 'scenario-card' + (d.months === best ? ' fastest' : ''));
        c.appendChild(el('h3', '', d.name));
        c.appendChild(el('div', 'kpi-value', isFinite(d.months) ? d.months + ' 个月' : '暂不可估'));
        c.appendChild(el('p', 'subtle', '每月多攒 ' + money(d.extra) + '，' + d.note));
        c.appendChild(el('span', 'tag', isFinite(base) && isFinite(d.months) ? '比现在快 ' + Math.max(0, base - d.months) + ' 个月' : '先设置目标与月结'));
        box.appendChild(c);
      });
      var winner = defs.filter(function (d) { return d.months === best; })[0];
      $('#scenario-conclusion').textContent = !f.target ? '去「自由基金」设一个目标金额，三个方案就能比出快慢。'
        : !isFinite(best) ? '还看不出快慢：先记几个月月度总结，或把兼职时薪填上，才有可用的攒钱速度。'
        : '只改一个变量时，「' + winner.name + '」最快，约 ' + best + ' 个月达成，每月能多攒 ' + money(winner.extra) + '。把三个滑块调到自己真能坚持的程度更靠谱。';
    }
""",
    """      var box = $('#scenario-results'); box.replaceChildren();
      defs.forEach(function (d) {
        var fastest = !notSet && !reached && d.months === best && d.extra > 0;
        var c = el('article', 'scenario-card' + (fastest ? ' fastest' : ''));
        c.appendChild(el('h3', '', d.name));
        c.appendChild(el('div', 'kpi-value', notSet ? '—' : reached ? '已达成' : (isFinite(d.months) ? d.months + ' 个月' : '暂不可估')));
        c.appendChild(el('p', 'subtle', '每月多攒 ' + money(d.extra) + '，' + d.note));
        c.appendChild(el('span', 'tag', notSet ? '先设目标' : reached ? '目标已达成' : (isFinite(base) && isFinite(d.months) ? '比现在快 ' + Math.max(0, base - d.months) + ' 个月' : '先设置目标与月结')));
        box.appendChild(c);
      });
      var winner = defs.filter(function (d) { return d.months === best && d.extra > 0; })[0];
      $('#scenario-conclusion').textContent = notSet ? '去「自由基金」设一个目标金额，三个方案就能比出快慢。'
        : reached ? '目标已经达成啦！可以把目标调高一点，或者保持现在的节奏。'
        : !isFinite(best) ? '还看不出快慢：先记几个月月度总结，或把兼职时薪填上，才有可用的攒钱速度。'
        : winner ? '只改一个变量时，「' + winner.name + '」最快，约 ' + best + ' 个月达成，每月能多攒 ' + money(winner.extra) + '。把三个滑块调到自己真能坚持的程度更靠谱。'
        : '当前三个滑块都没有带来额外结余：试着调高削减比例或兼职时长，或者先记几个月月度总结。';
    }
""",
))

# ---------------------------------------------------------------- C-03 restoreDraft
reps.append((
    "restoreDraft",
    """    function restoreDraft() {
      DRAFT_FORMS.forEach(function (p) {
        var f = $(p[0]); if (!f) return;
        try {
          var raw = localStorage.getItem(draftKey(p[1]));
          if (!raw) return;
          var d = JSON.parse(raw) || {};
          Object.keys(d).forEach(function (k) { var c = f.elements.namedItem(k); if (c && !c.value) c.value = d[k]; });
        } catch (e) { /* 草稿损坏时忽略 */ }
      });
    }
""",
    """    function restoreDraft() {
      DRAFT_FORMS.forEach(function (p) {
        var f = $(p[0]); if (!f) return;
        try {
          var raw = localStorage.getItem(draftKey(p[1]));
          if (!raw) return;
          var d = JSON.parse(raw);
          if (!d || typeof d !== 'object') return;
          /* v16: 草稿里的方向、分类、日期、周期即使和默认值相同也要显式回填，不能只看「字段为空」 */
          if (p[1] === 'quick' || p[1] === 'expense') setDirection(p[0], d.direction === '收入' ? '收入' : '支出');
          Object.keys(d).forEach(function (k) {
            if (k === 'direction') return;
            var c = f.elements.namedItem(k); if (!c) return;
            if (k === 'category') { c.value = d[k]; if (c.value !== d[k]) c.value = c.options.length ? c.options[0].value : c.value; }
            else if (k === 'date' || k === 'month') { if (/^\\d{4}-\\d{2}(-\\d{2})?$/.test(d[k])) c.value = d[k]; }
            else c.value = d[k];
          });
        } catch (e) { /* 草稿损坏时忽略 */ }
      });
    }
""",
))

# ---------------------------------------------------------------- bindEvents: sync aria labels
reps.append((
    "sync-aria",
    """      $('#mobile-sync-button').addEventListener('click', function () { clearAlert(); loadAll(); toast('正在重新同步线上数据'); });
""",
    """      $('#mobile-sync-button').addEventListener('click', function () { clearAlert(); loadAll(); toast('正在重新同步线上数据'); });
      $('#sync-button').setAttribute('aria-label', '立即同步线上数据');
      $('#mobile-sync-button').setAttribute('aria-label', '同步线上数据');
""",
))

# ---------------------------------------------------------------- C-02 / M-06 quick expense submit
reps.append((
    "quick-submit",
    """        var it = { date: localDate(), category: String(fd.get('category') || (dir === '收入' ? '生活费' : '其他')), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性'), direction: dir };
        runWrite((dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt), function () { return apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
          e.target.reset(); clearDraft('quick'); setDirection('#dashboard-expense-form', '支出'); $('#quick-equivalent').textContent = money(amt) + ' ≈ ' + equivalent(amt);
          toast((dir === '收入' ? '收入已存到线上' : '已存到线上') + ' · 约 ' + equivalent(amt)); loadAll();
        });
""",
    """        var it = { id: newId(), date: localDate(), category: String(fd.get('category') || (dir === '收入' ? '生活费' : '其他')), amount: amt, note: String(fd.get('note') || ''), kind: String(fd.get('kind') || '弹性'), direction: dir };
        runWrite((dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt), function () { return apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
          e.target.reset(); clearDraft('quick'); setDirection('#dashboard-expense-form', '支出'); $('#quick-equivalent').textContent = money(amt) + ' ≈ ' + equivalent(amt);
          toast(dir === '收入' ? '收入已存到线上' : '已存到线上 · 约 ' + equivalent(amt)); loadAll();
        });
""",
))

# ---------------------------------------------------------------- bindAmountInput keep paint handles
reps.append((
    "quick-paint-handle",
    "      bindAmountInput($('#quick-amount'), $('#quick-amount-hint'), $('#quick-equivalent'), true);",
    "      var quickPaint = bindAmountInput($('#quick-amount'), $('#quick-amount-hint'), $('#quick-equivalent'), true);",
))
reps.append((
    "expense-paint-handle",
    "      bindAmountInput($('#expense-amount'), $('#expense-amount-hint'), $('#expense-equivalent-preview'), false);",
    "      var expensePaint = bindAmountInput($('#expense-amount'), $('#expense-amount-hint'), $('#expense-equivalent-preview'), false);",
))

# ---------------------------------------------------------------- M-05 monthly fill rounding
reps.append((
    "monthly-fill",
    """        f.elements.namedItem('income').value = Math.round(sumIn(list));
        f.elements.namedItem('fixed').value = Math.round(sum(list.filter(function (x) { return x.kind === '固定'; })));
        f.elements.namedItem('flexible').value = Math.round(sum(list.filter(function (x) { return x.kind !== '固定'; })));
""",
    """        f.elements.namedItem('income').value = Math.round(sumIn(list) * 100) / 100;
        f.elements.namedItem('fixed').value = Math.round(sum(list.filter(function (x) { return x.kind === '固定'; })) * 100) / 100;
        f.elements.namedItem('flexible').value = Math.round(sum(list.filter(function (x) { return x.kind !== '固定'; })) * 100) / 100;
""",
))

# ---------------------------------------------------------------- C-02 todo submit
reps.append((
    "todo-submit",
    """        var id = editTodoId, label = id ? '修改待办' : '添加待办「' + title + '」';
        runWrite(label, function () { return id ? apiJson('/todos/' + encodeURIComponent(id), { method: 'PUT', body: todoProps(it) }) : apiJson('/todos', { method: 'POST', body: todoProps(it) }); }, function () {
""",
    """        var id = editTodoId, label = id ? '修改待办' : '添加待办「' + title + '」';
        if (!id) it.id = newId();
        runWrite(label, function () { return id ? apiJson('/todos/' + encodeURIComponent(id), { method: 'PUT', body: todoProps(it) }) : apiJson('/todos', { method: 'POST', body: todoProps(it) }); }, function () {
""",
))

# ---------------------------------------------------------------- M-07 reject negatives in settings forms
reps.append((
    "settings-negatives",
    """      $('#budget-form').addEventListener('input', function (e) { if (e.target.name && BUDGET_KEYS.indexOf(e.target.name) >= 0) { setSetting(e.target.name, e.target.value); renderAll(); } });
      $('#freedom-form').addEventListener('input', function (e) { if (e.target.name && FREEDOM_KEYS.indexOf(e.target.name) >= 0) { setSetting(e.target.name, e.target.value); renderAll(); } });
""",
    """      function settingInput(e, keys) {
        if (!e.target.name || keys.indexOf(e.target.name) < 0) return;
        if (!(Number(e.target.value) >= 0)) {
          toast('这里不能填负数，已还原为上次保存的值');
          e.target.value = state.settings[e.target.name] || '';
          renderAll();
          return;
        }
        setSetting(e.target.name, e.target.value); renderAll();
      }
      $('#budget-form').addEventListener('input', function (e) { settingInput(e, BUDGET_KEYS); });
      $('#freedom-form').addEventListener('input', function (e) { settingInput(e, FREEDOM_KEYS); });
""",
))

# ---------------------------------------------------------------- C-02 / M-06 expense submit
reps.append((
    "expense-submit",
    """        var id = editExpenseId, label = id ? '修改流水' : (dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt);
        runWrite(label, function () { return id ? apiJson('/expenses/' + encodeURIComponent(id), { method: 'PUT', body: expenseProps(it) }) : apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
          resetExpenseForm(); clearDraft('expense'); toast(id ? '修改已写回线上' : (dir === '收入' ? '收入已存到线上' : '已存到线上') + ' · 约 ' + equivalent(amt)); loadAll();
        });
""",
    """        var id = editExpenseId, label = id ? '修改流水' : (dir === '收入' ? '记一笔收入 ' : '记一笔 ') + money(amt);
        if (!id) it.id = newId();
        runWrite(label, function () { return id ? apiJson('/expenses/' + encodeURIComponent(id), { method: 'PUT', body: expenseProps(it) }) : apiJson('/expenses', { method: 'POST', body: expenseProps(it) }); }, function () {
          resetExpenseForm(); clearDraft('expense'); toast(id ? '修改已写回线上' : (dir === '收入' ? '收入已存到线上' : '已存到线上 · 约 ' + equivalent(amt))); loadAll();
        });
""",
))

# ---------------------------------------------------------------- paint after bindEvents
reps.append((
    "bindEvents-tail",
    """      $('#monthly-cancel').addEventListener('click', resetMonthlyForm);
      $('#scenario-form').addEventListener('input', renderScenarios);
    }
""",
    """      $('#monthly-cancel').addEventListener('click', resetMonthlyForm);
      $('#scenario-form').addEventListener('input', renderScenarios);
      /* v16: 草稿恢复发生在 bindEvents 之前，这里补一次预览刷新（不派发事件，避免误标为正在编辑） */
      if (quickPaint) quickPaint();
      if (expensePaint) expensePaint();
      updateSummaryPreview();
    }
""",
))

# ---------------------------------------------------------------- M-03 boot failure shows retry button
reps.append((
    "boot",
    """    function boot() {
      apiJson('/login').then(function (r) {
        if (r && r.authenticated) { session.authed = true; hideLogin(); loadAll(); }
        else { $('#top-reminder').textContent = '输入访问口令后开始记账'; showLogin(''); }
      }, function (e) {
        $('#top-reminder').textContent = '暂时连不上服务器，请点「重试」';
        showLogin(errText(e));
      });
    }
""",
    """    function boot() {
      apiJson('/login').then(function (r) {
        if (r && r.authenticated) { clearAlert(true); session.authed = true; hideLogin(); loadAll(); }
        else { clearAlert(true); $('#top-reminder').textContent = '输入访问口令后开始记账'; showLogin(''); }
      }, function (e) {
        $('#top-reminder').textContent = '暂时连不上服务器，请点「重试」';
        showLogin(errText(e));
        showAlert('暂时连不上服务器：' + errText(e) + '。请检查网络后点「重试」。', function () { clearAlert(true); boot(); }, 'boot');
      });
    }
""",
))

# ---------------------------------------------------------------- C-03: bindEvents must not reset a restored draft's direction back to 支出
reps.append((
    "draft-direction-reset",
    """      setDirection('#dashboard-expense-form', '支出');
      setDirection('#expense-form', '支出');
""",
    """      /* v16: 草稿已经恢复了方向时不能再重置回「支出」，否则刷新后收入草稿会退回支出（分类选项也跟着错） */
      function draftExists(name) { try { return !!localStorage.getItem(draftKey(name)); } catch (e) { return false; } }
      if (!draftExists('quick')) setDirection('#dashboard-expense-form', '支出');
      if (!draftExists('expense')) setDirection('#expense-form', '支出');
""",
))

# ================================================================ apply text replacements
for name, old, new in reps:
    n = src.count(old)
    if n != 1:
        sys.exit("patch-v16: 锚点 [%s] 命中 %d 次（应为 1）" % (name, n))
    src = src.replace(old, new, 1)

# ---------------------------------------------------------------- HTML tweaks (short anchors)
html_reps = [
    ("budget-save-state", 'id="budget-save-state"><!--pnid:yJw0FpUUVR4n9VnPMVTNZk-->等待同步</span>', 'id="budget-save-state"><!--pnid:yJw0FpUUVR4n9VnPMVTNZk-->已同步</span>'),
    ("freedom-save-state", 'id="freedom-save-state"><!--pnid:vonUGHolIpbWaY2Z37FMhH-->等待同步</span>', 'id="freedom-save-state"><!--pnid:vonUGHolIpbWaY2Z37FMhH-->已同步</span>'),
    ("budget-h2", 'id="budget-title"><!--pnid:CgAUejSpMapnl8ssYnBbVt-->我的校园预算</h2>', 'id="budget-title"><!--pnid:CgAUejSpMapnl8ssYnBbVt-->这个月能自由支配多少？</h2>'),
    ("expenses-h2", 'id="expenses-title"><!--pnid:dduakvIBWmZxuzEf3Z7jgD-->10 秒记账</h2>', 'id="expenses-title"><!--pnid:dduakvIBWmZxuzEf3Z7jgD-->每一笔，都算得清</h2>'),
    ("monthly-h2", 'id="monthly-title"><!--pnid:TvcRYxYTFTw05YrtBvHEYh-->月度总结</h2>', 'id="monthly-title"><!--pnid:TvcRYxYTFTw05YrtBvHEYh-->给这个月留一页账</h2>'),
    ("freedom-h2", 'id="freedom-title"><!--pnid:kmSqUPsPHlPb49nDbzDNIz-->自由基金</h2>', 'id="freedom-title"><!--pnid:kmSqUPsPHlPb49nDbzDNIz-->离想去的地方还有多远</h2>'),
    ("insights-h2", 'id="insights-title"><!--pnid:zQEAsM9e68LDUsal54n77l-->有趣发现</h2>', 'id="insights-title"><!--pnid:zQEAsM9e68LDUsal54n77l-->看看时间和钱都去了哪</h2>'),
    ("todos-h2", 'id="todos-title">校园待办</h2>', 'id="todos-title">先做要紧的那一件</h2>'),
    ("summary-income-step", 'name="income" required step="1" type="number"', 'name="income" required step="0.01" type="number"'),
    ("summary-fixed-step", 'name="fixed" required step="1" type="number"', 'name="fixed" required step="0.01" type="number"'),
    ("summary-flex-step", 'name="flexible" required step="1" type="number"', 'name="flexible" required step="0.01" type="number"'),
]
for name, old, new in html_reps:
    n = src.count(old)
    if n != 1:
        sys.exit("patch-v16: HTML 锚点 [%s] 命中 %d 次（应为 1）" % (name, n))
    src = src.replace(old, new, 1)

# M-16: remove the dead "估算起始月" field line
lines = src.split("\n")
dead = [i for i, l in enumerate(lines) if 'for="start-month"' in l]
if len(dead) != 1:
    sys.exit("patch-v16: start-month 字段命中 %d 行（应为 1）" % len(dead))
del lines[dead[0]]
src = "\n".join(lines)

# marker for idempotence (put inside the style tag's v16 comment already; add explicit token)
assert MARKER not in src
src = src.replace("    /* ===== v16: audit fixes（对比度 / 深色待办 / 触控热区） ===== */", "    /* ===== v16: audit fixes（对比度 / 深色待办 / 触控热区） ===== */\n    " + MARKER, 1)

OUT.write_text(src, encoding="utf-8", newline="")
print("patch-v16: %d 处 JS/CSS 替换 + %d 处 HTML 替换 + 移除 1 行死字段 -> %s (%d bytes, %d lines)" % (len(reps), len(html_reps), OUT, len(src.encode("utf-8")), src.count("\n") + 1))
