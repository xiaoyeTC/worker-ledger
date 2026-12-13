#!/usr/bin/env python3
"""v6 补丁：「最近 4 笔」标题显示实际条数。

标题原本是固定文案「最近 4 笔」，账本为空时读起来像「有 4 笔但没显示」。
改成有数据时显示真实条数（最近 1~4 笔），没数据时显示「最近记录」。

在 v5 产物（public/index.html）上原地打补丁。

用法：python scripts/patch-v6.py [输入文件] [输出文件]
"""

import io
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'public/index.html'
DST = sys.argv[2] if len(sys.argv) > 2 else SRC

MARK = '/* v6: recent count */'

with io.open(SRC, encoding='utf-8') as fh:
    html = fh.read()
html = html.replace('\r\n', '\n')

if MARK in html:
    sys.exit('这个文件已经打过 v6 补丁，先重新生成再打')


def rep(old, new, count=1, label=''):
    global html
    hit = html.count(old)
    if hit != count:
        sys.exit('锚点命中 %d 次（期望 %d）%s：%s' % (hit, count, label, old[:90]))
    html = html.replace(old, new)


OLD = """      var recent = state.expenses.slice().sort(function (a, c) { return a.date < c.date ? 1 : a.date > c.date ? -1 : 0; }).slice(0, 4);
      var box = $('#dashboard-recent-list'); box.replaceChildren();"""

NEW = """      var recent = state.expenses.slice().sort(function (a, c) { return a.date < c.date ? 1 : a.date > c.date ? -1 : 0; }).slice(0, 4);
      /* v6: recent count —— 标题跟着实际条数走，空账本不说「最近 4 笔」 */
      var recentTitle = $('#dashboard-recent-title span');
      if (recentTitle) { recentTitle.textContent = recent.length ? '最近 ' + recent.length + ' 笔' : '最近记录'; }
      var box = $('#dashboard-recent-list'); box.replaceChildren();"""

rep(OLD, NEW, label='最近记录标题')

with io.open(DST, 'w', encoding='utf-8', newline='\n') as fh:
    fh.write(html)

print('v6 完成：%d bytes / %d 行' % (len(html.encode('utf-8')), html.count('\n') + 1))
