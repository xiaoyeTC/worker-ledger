#!/usr/bin/env python3
"""v11：修复「切回奶油薄荷后侧栏被搬空」的版式 bug；菜单定位兜底。

根因：applyLayout 用 sidebar.querySelector 找 brand / #desktop-nav / .sidebar-footer，
一旦这些节点被搬到 #top-nav，再切回侧栏时 sidebar 里已经查不到它们 → 直接 return，
节点永远留在隐藏的 #top-nav 里，侧栏变空、导航消失。

用法：python scripts/patch-v11.py [input] [output]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else INP


def sub(text, old, new, label):
    n = text.count(old)
    if n != 1:
        sys.exit("锚点不唯一（%s）：命中 %d 次\n%s" % (label, n, old[:200]))
    return text.replace(old, new)


src = INP.read_text(encoding="utf-8").replace("\r\n", "\n")

OLD = """    function applyLayout(layout) {
      var mode = layout === 'top' ? 'top' : 'side';
      document.documentElement.setAttribute('data-layout', mode);
      var sidebar = document.querySelector('.sidebar');
      if (!sidebar) return;
      var brand = sidebar.querySelector('.brand');
      var nav = sidebar.querySelector('#desktop-nav');
      var footer = sidebar.querySelector('.sidebar-footer');
      if (!brand || !nav || !footer) return;
      var host = mode === 'top' ? ensureTopNav() : sidebar;
      if (brand.parentNode !== host) host.appendChild(brand);
      if (nav.parentNode !== host) host.appendChild(nav);
      if (footer.parentNode !== host) host.appendChild(footer);
    }"""

NEW = """    function applyLayout(layout) {
      var mode = layout === 'top' ? 'top' : 'side';
      document.documentElement.setAttribute('data-layout', mode);
      var sidebar = document.querySelector('.sidebar');
      if (!sidebar) return;
      /* 节点可能已经被搬到 #top-nav 里，必须从整个文档查，不能只在 sidebar 里查 */
      var brand = document.querySelector('.brand');
      var nav = document.getElementById('desktop-nav');
      var footer = document.querySelector('.sidebar-footer');
      if (!brand || !nav || !footer) return;
      var host = mode === 'top' ? ensureTopNav() : sidebar;
      [brand, nav, footer].forEach(function (node) {
        if (node.parentNode !== host) host.appendChild(node);
      });
      var topNav = document.getElementById('top-nav');
      if (topNav && mode === 'side' && !topNav.childNodes.length) { topNav.parentNode.removeChild(topNav); topNavEl = null; }
    }"""
src = sub(src, OLD, NEW, "applyLayout")

OLD2 = """      var r = themeMenuAnchor.getBoundingClientRect();
      var box = themeMenuEl.getBoundingClientRect();
      var left = Math.min(Math.max(10, r.left), Math.max(10, window.innerWidth - box.width - 10));
      var top = r.top - box.height - 8;"""
NEW2 = """      var r = themeMenuAnchor.getBoundingClientRect();
      var box = themeMenuEl.getBoundingClientRect();
      if (!r.width && !r.height) {
        /* 锚点不可见（例如当前版式下这个按钮被隐藏）→ 靠右上角兜底，别飞到左上角 */
        themeMenuEl.style.left = Math.max(10, window.innerWidth - box.width - 16) + 'px';
        themeMenuEl.style.top = '72px';
        return;
      }
      var left = Math.min(Math.max(10, r.left), Math.max(10, window.innerWidth - box.width - 10));
      var top = r.top - box.height - 8;"""
src = sub(src, OLD2, NEW2, "placeThemeMenu")

OUT.write_text(src, encoding="utf-8", newline="\n")
print("written %s (%d bytes, %d lines)" % (OUT, len(src.encode()), src.count("\n") + 1))
