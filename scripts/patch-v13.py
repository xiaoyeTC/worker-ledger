#!/usr/bin/env python3
"""v13：顶部导航把 7 个入口居中，收掉右侧那段突兀的空白。

v12 已经让导航不再被裁切；这里只调分布——`.nav-list` 是 `flex: 1`，
左对齐时「有趣发现」和右侧「立即同步 / 浅色」之间会留出一大段空白。

用法：python scripts/patch-v13.py [input] [output]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else INP

CSS = """
    /* ===== v13: 顶部导航居中分布 ===== */
    @media (min-width: 768px) {
      html[data-layout="top"] .top-nav .nav-list {
        justify-content: center;
        padding: 0 6px;
      }
      /* 空间不足时才退回左对齐，保证首项不会被挤出可视区 */
      html[data-layout="top"] .top-nav .nav-list.is-tight { justify-content: flex-start; }
    }
"""

JS = """
    // v13: 顶栏放不下时退回左对齐（居中会导致首项被裁）
    function syncTopNavFit() {
      var list = document.getElementById('desktop-nav');
      if (!list) return;
      if (!window.__topNavFitBound) {
        window.__topNavFitBound = true;
        window.addEventListener('resize', syncTopNavFit);
        window.addEventListener('orientationchange', syncTopNavFit);
      }
      list.classList.toggle('is-tight', list.scrollWidth - list.clientWidth > 1);
    }
"""


def main():
    src = INP.read_text(encoding="utf-8").replace("\r\n", "\n")
    if "v13: 顶部导航居中分布" in src:
        sys.exit("已经打过 v13 补丁了")
    anchor = "  </style>"
    if src.count(anchor) != 1:
        sys.exit("</style> 锚点不唯一：%d" % src.count(anchor))
    src = src.replace(anchor, CSS + anchor)

    # 把 fit 同步挂到已有的布局切换与 resize 上
    hook = "function applyLayout(layout) {"
    if src.count(hook) != 1:
        sys.exit("applyLayout 锚点不唯一：%d" % src.count(hook))
    src = src.replace(hook, JS + "\n    " + hook)
    tail = "      applyLayout(skinLayout(skinMode));"
    if src.count(tail) != 1:
        sys.exit("applyLayout 调用锚点不唯一：%d" % src.count(tail))
    src = src.replace(tail, tail + "\n      requestAnimationFrame(syncTopNavFit);")

    OUT.write_text(src, encoding="utf-8", newline="\n")
    print("written %s (%d bytes, %d lines)" % (OUT, len(src.encode()), src.count("\n") + 1))


if __name__ == "__main__":
    main()
