#!/usr/bin/env python3
"""v12：顶部导航排版修复。

问题：`.nav-list { flex: 1 }` 没有 `min-width: 0`，内容比容器宽时不会滚动而是溢出，
1440 下「有趣发现」被裁掉一半；品牌块与底部按钮把侧栏的虚线边框也带进了导航条。

用法：python scripts/patch-v12.py [input] [output]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "index.html"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else INP

CSS = """
    /* ===== v12: 顶部导航排版 ===== */
    @media (min-width: 768px) {
      html[data-layout="top"] .top-nav {
        gap: 10px;
        padding: 9px 12px;
        flex-wrap: nowrap;
        overflow: hidden;
      }
      html[data-layout="top"] .top-nav .brand {
        flex: 0 0 auto;
        border: 0;
        padding: 0;
        background: transparent;
      }
      html[data-layout="top"] .top-nav .brand-mark {
        width: 34px; height: 34px; border-radius: 11px;
      }
      html[data-layout="top"] .top-nav .brand h1 { font-size: 15px; white-space: nowrap; }
      html[data-layout="top"] .top-nav .nav-list {
        flex: 1 1 auto;
        min-width: 0;
        gap: 2px;
        overflow-x: auto;
        overflow-y: hidden;
        scrollbar-width: none;
        -ms-overflow-style: none;
        padding: 0 2px;
        scroll-behavior: smooth;
      }
      html[data-layout="top"] .top-nav .nav-list::-webkit-scrollbar { width: 0; height: 0; }
      html[data-layout="top"] .top-nav .nav-button {
        flex: 0 0 auto;
        gap: 5px;
        padding: 8px 10px;
        font-size: 13px;
        min-height: 34px;
        white-space: nowrap;
      }
      html[data-layout="top"] .top-nav .nav-button .app-icon { width: 15px; height: 15px; }
      html[data-layout="top"] .top-nav .sidebar-footer {
        flex: 0 0 auto;
        border: 0;
        padding: 0;
        margin: 0 0 0 2px;
        background: transparent;
      }
      html[data-layout="top"] .top-nav .sidebar-footer button {
        min-height: 34px;
        padding: 6px 10px;
        font-size: 13px;
        gap: 5px;
        white-space: nowrap;
      }
      html[data-layout="top"] .top-nav .sidebar-footer button .app-icon { width: 15px; height: 15px; }
    }

    /* 窄一点的桌面：先收掉品牌副标题，再收掉整块品牌，把宽度全留给导航 */
    @media (min-width: 768px) and (max-width: 1279px) {
      html[data-layout="top"] .top-nav .brand h1 { display: none; }
    }
    @media (min-width: 768px) and (max-width: 1120px) {
      html[data-layout="top"] .top-nav .brand { display: none; }
      html[data-layout="top"] .top-nav .sidebar-footer button span { display: none; }
      html[data-layout="top"] .top-nav .sidebar-footer button { padding: 6px 8px; }
    }

    /* 拾光：顶部 tab 收一点内边距，避免 7 项挤成两行 */
    html[data-layout="top"][data-skin="journal"] .top-nav .nav-button { padding: 10px 10px 12px; }
    html[data-layout="top"][data-skin="paper"] .top-nav .nav-button.active { box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.04); }
"""


def main():
    src = INP.read_text(encoding="utf-8").replace("\r\n", "\n")
    if "v12: 顶部导航排版" in src:
        sys.exit("已经打过 v12 补丁了")
    anchor = "  </style>"
    if src.count(anchor) != 1:
        sys.exit("</style> 锚点不唯一：%d" % src.count(anchor))
    src = src.replace(anchor, CSS + anchor)
    OUT.write_text(src, encoding="utf-8", newline="\n")
    print("written %s (%d bytes, %d lines)" % (OUT, len(src.encode()), src.count("\n") + 1))


if __name__ == "__main__":
    main()
