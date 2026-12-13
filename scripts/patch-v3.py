#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 补丁：待办日期范围 + 分组 + 勾选框修复 + 侧栏顺序。

用法：
    python scripts/patch-v3.py            # 就地改 public/index.html
    python scripts/patch-v3.py in out     # 指定输入输出（用于回归比对）

在 v2 产物（scripts/patch-v2.py 之后）上执行，所有锚点缺失都会直接报错退出，
不会写出半成品。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, 'public', 'index.html')

NAV_ORDER = ['dashboard', 'expenses', 'todos', 'budget', 'monthly', 'freedom', 'insights']
NAV_LABELS = {
    'dashboard': '今日驾驶舱 / 今日',
    'expenses': '10 秒记账 / 记账',
    'todos': '校园待办 / 待办',
    'budget': '校园预算 / 预算',
    'monthly': '月度总结 / 月结',
    'freedom': '自由基金 / 自由',
    'insights': '有趣发现 / 发现',
}


def sub_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit('[patch-v3] 锚点不唯一或缺失：%s（命中 %d 次）' % (label, text.count(old)))
    return text.replace(old, new)


def reorder_nav(html, order):
    """把 <nav> 里的 data-target 按钮按 order 重排，保留各自缩进。"""
    out = []
    pos = 0
    pat = re.compile(r'<nav\b[\s\S]*?</nav>')
    btn_pat = re.compile(r'(\n[ \t]*)(<button\b[\s\S]*?</button>)')
    count = 0
    for m in pat.finditer(html):
        block = m.group(0)
        if 'data-target="dashboard"' not in block:
            continue
        matches = list(btn_pat.finditer(block))
        if len(matches) != len(order):
            raise SystemExit('[patch-v3] 导航按钮数量异常：%d' % len(matches))
        by_target = {}
        for bm in matches:
            target = re.search(r'data-target="([^"]+)"', bm.group(2)).group(1)
            by_target[target] = (bm.group(1), bm.group(2))
        if set(by_target) != set(order):
            raise SystemExit('[patch-v3] 导航项不匹配：%s' % sorted(by_target))
        new_inner = ''.join(by_target[t][0] + by_target[t][1] for t in order)
        new_block = block[:matches[0].start()] + new_inner + block[matches[-1].end():]
        out.append(html[pos:m.start()])
        out.append(new_block)
        pos = m.end()
        count += 1
    if count != 2:
        raise SystemExit('[patch-v3] 期望重排 2 个导航（桌面 + 手机），实际 %d' % count)
    out.append(html[pos:])
    return ''.join(out)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    dst = sys.argv[2] if len(sys.argv) > 2 else src
    s = io.open(src, encoding='utf-8').read()
    before = len(s)

    # ---- 1. 侧栏 / 手机 Tab 顺序 ----
    s = reorder_nav(s, NAV_ORDER)

    # ---- 2. 待办表单：周期加「一次性」，补开始 / 截止 ----
    old_form = (
        '              <div class="field"><label for="todo-cycle">周期</label>'
        '<select id="todo-cycle" name="cycle"><option value="每周">每周</option>'
        '<option value="每月">每月</option><option value="长期">长期</option></select></div>\n'
        '              <div class="field"><label for="todo-note">备注</label>'
        '<input id="todo-note" maxlength="60" name="note" placeholder="可不填" type="text"></div>'
    )
    new_form = (
        '              <div class="field"><label for="todo-cycle">周期</label>'
        '<select id="todo-cycle" name="cycle"><option value="一次性">一次性</option>'
        '<option value="每周">每周</option><option value="每月">每月</option>'
        '<option value="长期">长期</option></select></div>\n'
        '              <div class="field span-full"><div class="field-row">'
        '<div class="field"><label for="todo-start">开始</label>'
        '<input id="todo-start" name="start" type="date"></div>'
        '<div class="field"><label for="todo-due">截止</label>'
        '<input id="todo-due" name="due" type="date"></div>'
        '</div></div>\n'
        '              <div class="field span-full"><label for="todo-note">备注</label>'
        '<input id="todo-note" maxlength="60" name="note" placeholder="可不填" type="text"></div>'
    )
    s = sub_once(s, old_form, new_form, '待办表单字段')

    # ---- 3. 说明文案 ----
    s = sub_once(
        s,
        '每周、每月、长期的事都记在这儿。每周／每月的事打勾后，到了新的一周、新的一月会自动变回待办，不用手动重置。',
        '一次性的事写清开始与截止，按日期自动分到「今天 / 本周内 / 已逾期」；每周／每月的事打勾后，到了新的一周、新的一月会自动变回待办，不用手动重置。',
        '待办说明文案',
    )

    # ---- 4. 筛选按钮 ----
    old_filter = (
        '              <div class="todo-filter" id="todo-filter" role="group" aria-label="按周期筛选">\n'
        '                <button class="secondary active" data-filter="全部" type="button">全部</button>\n'
        '                <button class="secondary" data-filter="每周" type="button">每周</button>\n'
        '                <button class="secondary" data-filter="每月" type="button">每月</button>\n'
        '                <button class="secondary" data-filter="长期" type="button">长期</button>\n'
        '              </div>'
    )
    new_filter = (
        '              <div class="todo-filter" id="todo-filter" role="group" aria-label="按状态筛选">\n'
        '                <button class="secondary active" data-filter="全部" type="button">全部</button>\n'
        '                <button class="secondary" data-filter="今天" type="button">今天</button>\n'
        '                <button class="secondary" data-filter="本周" type="button">本周</button>\n'
        '                <button class="secondary" data-filter="已完成" type="button">已完成</button>\n'
        '              </div>'
    )
    s = sub_once(s, old_filter, new_filter, '待办筛选按钮')

    # ---- 5. 样式：修勾选框、分组标题、逾期、日期、紧凑操作 ----
    old_css = '    .todo-cycle { display: inline-block; margin-right: 6px; padding: 1px 8px; border-radius: 999px; background: var(--surface-soft); color: var(--muted); font-size: 11px; font-weight: 800; }'
    new_css = (
        '    .todo-cycle { display: inline-block; margin-right: 6px; padding: 1px 8px; border-radius: 999px; background: var(--surface-soft); color: var(--muted); font-size: 11px; font-weight: 800; }\n'
        '    /* v3：勾选框被全局 button{min-height:44px} 撑成椭圆，这里压回 22px 圆形，点击热区用伪元素补到 44px */\n'
        '    .todo-check { position: relative; width: 22px; height: 22px; min-height: 0; font-size: 13px; }\n'
        '    .todo-check::after { content: ""; position: absolute; inset: -11px; border-radius: 50%; }\n'
        '    .todo-item { padding: 10px 0; }\n'
        '    .todo-group-title { display: flex; align-items: center; gap: 10px; margin: 16px 0 2px; color: var(--muted); font-size: 12px; font-weight: 800; letter-spacing: .06em; }\n'
        '    .todo-group-title::after { content: ""; flex: 1; height: 1px; background: var(--line); }\n'
        '    .todo-due, .todo-note { margin-left: 8px; }\n'
        '    .todo-due.overdue { color: var(--danger); font-weight: 800; }\n'
        '    .todo-item.overdue .record-title { color: var(--danger); }\n'
        '    .todo-actions button { min-height: 0; padding: 6px 10px; font-size: 12px; }\n'
        '    .todo-actions button.confirming { color: #fffaf3; border-color: var(--danger); background: var(--danger); }\n'
        '    .field-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }'
    )
    s = sub_once(s, old_css, new_css, '待办样式')

    # 窄屏把两个日期拆成上下两行
    old_mobile = '      .todo-item { grid-template-columns: auto minmax(0, 1fr); align-items: start; }\n      .todo-actions { grid-column: 2; justify-content: flex-start; }'
    new_mobile = old_mobile + '\n      .field-row { grid-template-columns: 1fr; }'
    s = sub_once(s, old_mobile, new_mobile, '窄屏待办布局')

    # ---- 6. mapTodo 带上开始 / 截止 ----
    old_map = (
        "    function mapTodo(r) {\n"
        "      return { id: txt(r, 'id') || txt(r, '_id'), title: txt(r, '标题'), cycle: txt(r, '周期') || '长期', note: txt(r, '备注'), doneAt: txt(r, '完成于').slice(0, 10) };\n"
        "    }"
    )
    new_map = (
        "    function mapTodo(r) {\n"
        "      return {\n"
        "        id: txt(r, 'id') || txt(r, '_id'), title: txt(r, '标题'), cycle: txt(r, '周期') || '一次性',\n"
        "        note: txt(r, '备注'), start: txt(r, '开始').slice(0, 10), due: txt(r, '截止').slice(0, 10),\n"
        "        doneAt: txt(r, '完成于').slice(0, 10)\n"
        "      };\n"
        "    }"
    )
    s = sub_once(s, old_map, new_map, 'mapTodo')

    # ---- 7. 待办渲染与交互整体替换 ----
    start_marker = '    function todoProps(it) {'
    end_marker = "    function removeTodo(t) {\n      if (!t.id) return;\n      runWrite('删除待办「' + t.title + '」', function () { return apiJson('/todos/' + encodeURIComponent(t.id), { method: 'DELETE' }); }, function () { toast('已删除，线上表同步更新'); loadAll(); });\n    }"
    start = s.find(start_marker)
    if start < 0:
        raise SystemExit('[patch-v3] 找不到 todoProps')
    end = s.find(end_marker)
    if end < 0:
        raise SystemExit('[patch-v3] 找不到 removeTodo 结束锚点')
    end += len(end_marker)

    new_js = r'''    function todoProps(it) {
      return { '标题': it.title, '周期': it.cycle, '备注': it.note || '', '开始': it.start || '', '截止': it.due || '', '完成于': it.doneAt || '' };
    }
    function weekStart(d) {
      var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
      return x;
    }
    function weekEndStr() {
      var e = weekStart(new Date()); e.setDate(e.getDate() + 6); return localDate(e);
    }
    function todoDone(t) {
      if (!t.doneAt) return false;
      if (t.cycle === '一次性' || t.cycle === '长期') return true;
      if (t.cycle === '每月') return t.doneAt.slice(0, 7) === monthStr(0);
      var d = new Date(t.doneAt + 'T00:00:00');
      if (isNaN(d.getTime())) return false;
      var s = weekStart(new Date()), e = new Date(s.getTime());
      e.setDate(e.getDate() + 7);
      return d >= s && d < e;
    }
    function todoOverdue(t) {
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
    function shortDate(v) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(v || '')) return v || '';
      var sameYear = Number(v.slice(0, 4)) === new Date().getFullYear();
      return (sameYear ? '' : v.slice(2, 4) + '/') + v.slice(5).replace('-', '/');
    }
    function todoRange(t) {
      if (t.start && t.due) return shortDate(t.start) + ' → ' + shortDate(t.due);
      if (t.due) return '截止 ' + shortDate(t.due);
      if (t.start) return '从 ' + shortDate(t.start);
      return '';
    }
    function todoCard(t) {
      var done = todoDone(t), overdue = todoOverdue(t);
      var row = el('div', 'todo-item' + (done ? ' done' : '') + (overdue ? ' overdue' : ''));
      var check = el('button', 'todo-check' + (done ? ' done' : ''), done ? '✓' : '');
      check.type = 'button';
      check.setAttribute('aria-label', done ? '标记未完成' : '标记完成');
      check.setAttribute('aria-pressed', done ? 'true' : 'false');
      check.addEventListener('click', function () { toggleTodo(t, done); });
      var copy = el('div');
      copy.appendChild(el('div', 'record-title', t.title));
      var meta = el('div', 'record-meta');
      meta.appendChild(el('span', 'todo-cycle', t.cycle));
      var range = todoRange(t);
      if (range) {
        meta.appendChild(el('span', 'todo-due' + (overdue ? ' overdue' : ''), overdue ? '逾期 ' + todoDaysLate(t) + ' 天 · ' + range : range));
      }
      if (t.note) meta.appendChild(el('span', 'todo-note', t.note));
      copy.appendChild(meta);
      var actions = el('div', 'todo-actions');
      var eb = el('button', 'secondary', '编辑'); eb.type = 'button'; eb.addEventListener('click', function () { editTodo(t); });
      var del = el('button', 'danger', '删除'); del.type = 'button';
      var disarm = null;
      del.addEventListener('click', function () {
        if (del.dataset.armed === '1') { clearTimeout(disarm); removeTodo(t); return; }
        del.dataset.armed = '1'; del.textContent = '确认删除'; del.classList.add('confirming');
        disarm = setTimeout(function () { del.dataset.armed = ''; del.textContent = '删除'; del.classList.remove('confirming'); }, 2600);
      });
      actions.appendChild(eb); actions.appendChild(del);
      row.appendChild(check); row.appendChild(copy); row.appendChild(actions);
      return row;
    }
    function renderTodos() {
      var seq = ['overdue', 'today', 'week', 'later', 'done'];
      var titles = { overdue: '已逾期', today: '今天', week: '本周内', later: '以后', done: '已完成' };
      var cycleOrder = { '一次性': 0, '每周': 1, '每月': 2, '长期': 3 };
      var list = state.todos.slice().sort(function (a, b) {
        var ba = todoBucket(a), bb = todoBucket(b);
        if (ba !== bb) return seq.indexOf(ba) - seq.indexOf(bb);
        if (a.due !== b.due) { if (!a.due) return 1; if (!b.due) return -1; return a.due < b.due ? -1 : 1; }
        if (cycleOrder[a.cycle] !== cycleOrder[b.cycle]) return (cycleOrder[a.cycle] || 0) - (cycleOrder[b.cycle] || 0);
        return a.title < b.title ? -1 : a.title > b.title ? 1 : 0;
      });
      var shown = todoFilter === '全部' ? list : list.filter(function (t) {
        var b = todoBucket(t);
        if (todoFilter === '今天') return b === 'today' || b === 'overdue';
        if (todoFilter === '本周') return b === 'today' || b === 'week' || b === 'overdue';
        return b === 'done';
      });
      var box = $('#todo-list'); box.replaceChildren();
      if (!shown.length) {
        box.appendChild(emptyState(todoFilter === '全部' ? '还没有待办，左边加一件吧' : '这个筛选下没有待办'));
      } else {
        var last = '';
        shown.forEach(function (t) {
          var b = todoBucket(t);
          if (b !== last) { last = b; box.appendChild(el('div', 'todo-group-title', titles[b])); }
          box.appendChild(todoCard(t));
        });
      }
      var open = list.filter(function (t) { return !todoDone(t); });
      var todayN = open.filter(function (t) { var b = todoBucket(t); return b === 'today' || b === 'overdue'; }).length;
      var doneN = list.length - open.length;
      $('#todo-count').textContent = list.length ? ('还剩 ' + open.length + ' 件 · 今天 ' + todayN + ' 件 · 已完成 ' + doneN + ' 件') : '还没有待办';
      $$('#todo-filter button').forEach(function (b) { b.classList.toggle('active', b.dataset.filter === todoFilter); });
    }
    function editTodo(t) {
      editTodoId = t.id; editTodoDone = t.doneAt;
      var f = $('#todo-form');
      f.elements.namedItem('title').value = t.title;
      f.elements.namedItem('cycle').value = t.cycle;
      f.elements.namedItem('note').value = t.note || '';
      f.elements.namedItem('start').value = t.start || '';
      f.elements.namedItem('due').value = t.due || '';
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
    }'''
    s = s[:start] + new_js + s[end:]

    # ---- 8. 提交处理：带上开始 / 截止并校验先后 ----
    old_submit = (
        "        var it = { title: title, cycle: String(fd.get('cycle') || '长期'), note: String(fd.get('note') || ''), doneAt: editTodoDone };"
    )
    new_submit = (
        "        var start = String(fd.get('start') || ''), due = String(fd.get('due') || '');\n"
        "        if (start && due && due < start) { toast('截止日期不能早于开始日期'); return; }\n"
        "        var it = { title: title, cycle: String(fd.get('cycle') || '一次性'), note: String(fd.get('note') || ''), start: start, due: due, doneAt: editTodoDone };"
    )
    s = sub_once(s, old_submit, new_submit, '待办提交参数')

    if len(s) < before:
        raise SystemExit('[patch-v3] 产物比输入还短，拒绝写出')
    io.open(dst, 'w', encoding='utf-8', newline='\n').write(s)
    print('[patch-v3] %d -> %d bytes, %d lines' % (before, len(s), s.count('\n') + 1))


if __name__ == '__main__':
    main()
