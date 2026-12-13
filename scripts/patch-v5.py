#!/usr/bin/env python3
"""v5 补丁：金额输入支持简单算式（15+15 → 30）。

在 v4 产物（public/index.html）上原地打补丁：
1. 两个记账金额框从 type=number 改成 type=text（number 框不允许输入 + 号），
   去掉 inputmode，否则手机数字键盘上没有加号。
2. 金额框下面挂一个 .amount-hint 提示位，只显示算式结果或错误，平时不占高度。
3. 注入 parseAmount（手写递归下降，不用 eval）、amountValue、tidyAmount、bindAmountInput。
4. 提交时先算表达式，算不出来就中文提示并且不提交；失焦后把算式替换成结果。

用法：python scripts/patch-v5.py [输入文件] [输出文件]
"""

import io
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'public/index.html'
DST = sys.argv[2] if len(sys.argv) > 2 else SRC

MARK = '/* v5: amount expressions */'

with io.open(SRC, encoding='utf-8') as fh:
    html = fh.read()
html = html.replace('\r\n', '\n')

if MARK in html:
    sys.exit('这个文件已经打过 v5 补丁，先重新生成再打')


def rep(old, new, count=1, label=''):
    global html
    hit = html.count(old)
    if hit != count:
        sys.exit('锚点命中 %d 次（期望 %d）%s：%s' % (hit, count, label, old[:90]))
    html = html.replace(old, new)


HINT = '<span aria-live="polite" class="amount-hint" id="%s"></span>'

# ---------- 1. 输入框改成 text + 提示位 ----------
rep(
    '<input data-page-node-id="3U9P8Rdl9B3dpbpNnI8hZx" id="quick-amount" inputmode="decimal" min="0" '
    'name="amount" placeholder="0.00" required step="0.01" type="number">',
    '<input data-page-node-id="3U9P8Rdl9B3dpbpNnI8hZx" autocomplete="off" id="quick-amount" '
    'name="amount" placeholder="0.00 或 15+15" required type="text">' + (HINT % 'quick-amount-hint'),
    label='首页金额框',
)
rep(
    '<input data-page-node-id="pmUwCYQ1a9RgKMIpfP7zTS" id="expense-amount" inputmode="decimal" min="0" '
    'name="amount" required step="0.01" type="number">',
    '<input data-page-node-id="pmUwCYQ1a9RgKMIpfP7zTS" autocomplete="off" id="expense-amount" '
    'name="amount" placeholder="0.00 或 15+15" required type="text">' + (HINT % 'expense-amount-hint'),
    label='记账页金额框',
)

# ---------- 2. 注入解析器 ----------
NUM_LINE = '    function num(v) { var n = Number(v); return isFinite(n) ? n : 0; }\n'

HELPERS = NUM_LINE + '''
    /* v5: amount expressions */
    function parseAmount(raw) {
      var s = String(raw == null ? '' : raw).replace(/[\\s,\\uff0c]/g, '')
        .replace(/[\\uff10-\\uff19]/g, function (ch) { return String.fromCharCode(ch.charCodeAt(0) - 0xfee0); })
        .replace(/\\uff0b/g, '+').replace(/[\\u2014\\u2013\\uff0d]/g, '-')
        .replace(/[\\u00d7xX\\uff0a]/g, '*').replace(/[\\u00f7\\uff0f]/g, '/')
        .replace(/\\uff08/g, '(').replace(/\\uff09/g, ')').replace(/[\\u00a5\\uffe5]/g, '');
      if (!s) return { ok: false, empty: true };
      if (!/^[0-9+\\-*/().]+$/.test(s)) return { ok: false };
      var pos = 0;
      function peek() { return s.charAt(pos); }
      function factor() {
        var c = peek();
        if (c === '+') { pos++; return factor(); }
        if (c === '-') { pos++; return -factor(); }
        if (c === '(') { pos++; var inner = expr(); if (peek() !== ')') throw new Error('paren'); pos++; return inner; }
        var start = pos;
        while (pos < s.length && /[0-9.]/.test(s.charAt(pos))) pos++;
        if (start === pos) throw new Error('num');
        var n = Number(s.slice(start, pos));
        if (!isFinite(n)) throw new Error('num');
        return n;
      }
      function term() {
        var v = factor();
        while (peek() === '*' || peek() === '/') {
          var op = s.charAt(pos++), r = factor();
          if (op === '/') { if (!r) throw new Error('div0'); v = v / r; } else { v = v * r; }
        }
        return v;
      }
      function expr() {
        var v = term();
        while (peek() === '+' || peek() === '-') { var op = s.charAt(pos++), r = term(); v = op === '+' ? v + r : v - r; }
        return v;
      }
      try {
        var value = expr();
        if (pos !== s.length || !isFinite(value)) return { ok: false };
        return { ok: true, value: value, expr: /[+\\-*/]/.test(s) };
      } catch (e) { return { ok: false }; }
    }
    function amountValue(raw) { var r = parseAmount(raw); return r.ok ? r.value : NaN; }
    function tidyAmount(v) { return String(Math.round(v * 100) / 100); }
    function bindAmountInput(input, hint, preview, withMoney) {
      function paint() {
        var raw = String(input.value == null ? '' : input.value).trim();
        var r = parseAmount(raw);
        hint.textContent = '';
        hint.classList.remove('amount-bad');
        input.removeAttribute('aria-invalid');
        if (!raw) { preview.textContent = ''; return; }
        if (!r.ok) {
          hint.textContent = '这个算式看不懂，试试 15+15';
          hint.classList.add('amount-bad');
          input.setAttribute('aria-invalid', 'true');
          return;
        }
        if (r.expr) {
          hint.textContent = '= ' + money(r.value) + ' \\u00b7 ' + equivalent(r.value);
          preview.textContent = '';
          return;
        }
        preview.textContent = r.value > 0 ? (withMoney ? money(r.value) + ' \\u2248 ' : '\\u2248 ') + equivalent(r.value) : '';
      }
      input.addEventListener('input', paint);
      input.addEventListener('blur', function () {
        var r = parseAmount(input.value);
        if (r.ok && r.expr) { input.value = tidyAmount(r.value); paint(); }
      });
      return paint;
    }
'''

rep(NUM_LINE, HELPERS, label='num 定义')

# ---------- 3. 提交时先算算式 ----------
rep(
    "var fd = new FormData(e.target), amt = num(fd.get('amount'));",
    "var fd = new FormData(e.target), amt = amountValue(fd.get('amount'));\n"
    "        if (isNaN(amt)) { toast('金额只能填数字或简单算式，比如 15+15'); return; }",
    count=2,
    label='两个表单的金额读取',
)

# ---------- 4. 输入/失焦联动 ----------
rep(
    "      $('#quick-amount').addEventListener('input', function () { var v = num(this.value); "
    "$('#quick-equivalent').textContent = v > 0 ? money(v) + ' \u2248 ' + equivalent(v) : ''; });",
    "      bindAmountInput($('#quick-amount'), $('#quick-amount-hint'), $('#quick-equivalent'), true);",
    label='首页金额监听',
)
rep(
    "      $('#expense-amount').addEventListener('input', function () { var v = num(this.value); "
    "$('#expense-equivalent-preview').textContent = v > 0 ? '\u2248 ' + equivalent(v) : ''; });",
    "      bindAmountInput($('#expense-amount'), $('#expense-amount-hint'), $('#expense-equivalent-preview'), false);",
    label='记账页金额监听',
)

# ---------- 5. 样式 ----------
STYLE = '''    .amount-hint { display: block; margin-top: 6px; font-size: 12px; line-height: 1.5; color: var(--positive-strong, #1f8f74); font-variant-numeric: tabular-nums; }
    .amount-hint:empty { display: none; }
    .amount-hint.amount-bad { color: var(--coral) !important; }
'''
idx = html.rfind('</style>')
if idx < 0:
    sys.exit('找不到 </style>')
html = html[:idx] + STYLE + html[idx:]

with io.open(DST, 'w', encoding='utf-8', newline='\n') as fh:
    fh.write(html)

print('v5 done: %d bytes / %d lines' % (len(html.encode('utf-8')), html.count('\n') + 1))
