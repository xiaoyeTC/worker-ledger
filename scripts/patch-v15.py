#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v15：站点名称改由环境变量 APP_NAME 驱动（/api/meta）。

在 v14 产物上原地打补丁：
  1. 在 </body> 前插入一段引导脚本，拉取 /api/meta 并把名字写到侧栏标题、页面 title、登录浮层；
  2. activate() 里的 document.title 拼接改用 window.__APP_NAME__；
  3. 登录浮层的标题也改用 window.__APP_NAME__。

用法：python scripts/patch-v15.py [输入文件] [输出文件]
不带参数时输入输出都是 public/index.html（原地）。
"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else SRC

MARK = "/* v15: app name from APP_NAME */"

BOOT = """
<script>
/* v15: app name from APP_NAME */
(function () {
  var DEFAULT = '打工人小账本';
  window.__APP_NAME__ = DEFAULT;
  function paint(name) {
    if (!name) return;
    window.__APP_NAME__ = name;
    var h1 = document.querySelector('.brand h1');
    if (h1) h1.textContent = name;
    var t = document.title || '';
    if (t.indexOf(DEFAULT) >= 0) document.title = t.split(DEFAULT).join(name);
  }
  window.__paintAppName = paint;
  fetch('/api/meta', { credentials: 'same-origin', cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) { if (d && d.appName) paint(d.appName); })
    .catch(function () {});
})();
</script>
"""

REPLACEMENTS = [
    (
        "      document.title = PAGE_NAMES[name] + ' | 打工人小账本';",
        "      document.title = PAGE_NAMES[name] + ' | ' + (window.__APP_NAME__ || '打工人小账本');",
    ),
    (
        "      var title = el('div', '', '打工人小账本');",
        "      var title = el('div', '', window.__APP_NAME__ || '打工人小账本');",
    ),
]


def main():
    text = io.open(SRC, encoding="utf-8").read()
    if MARK in text:
        sys.exit("已经打过 v15 补丁：%s" % SRC)

    for old, new in REPLACEMENTS:
        n = text.count(old)
        if n != 1:
            sys.exit("锚点命中 %d 次（应为 1）：%r" % (n, old[:60]))
        text = text.replace(old, new, 1)

    if text.count("</body>") != 1:
        sys.exit("</body> 不唯一，无法插入引导脚本")
    text = text.replace("</body>", BOOT + "</body>", 1)

    io.open(OUT, "w", encoding="utf-8", newline="").write(text)
    print("patch-v15 完成：%s（%d bytes）" % (OUT, len(text.encode("utf-8"))))


if __name__ == "__main__":
    main()
