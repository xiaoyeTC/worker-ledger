# -*- coding: utf-8 -*-
"""v9: 版式模板——皮肤不只换色，还换导航骨架。

奶油薄荷 = 左侧栏；暖纸 / 拾光 = 顶部导航（DOM 不动，运行时把已有的
brand / #desktop-nav / .sidebar-footer 搬进顶部容器，事件监听原样保留）。
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else 'public/index.html'

CSS = r'''
    /* ===== v9: 版式模板（顶部导航） ===== */
    .top-nav { display: none; }

    @media (min-width: 768px) {
      html[data-layout="top"] .sidebar { display: none !important; }
      html[data-layout="top"] .main {
        width: 100%;
        margin-left: 0;
        padding: 20px 34px 50px;
      }
      html[data-layout="top"] .top-nav {
        display: flex;
        align-items: center;
        gap: 16px;
        max-width: 1180px;
        margin: 0 auto 20px;
        padding: 10px 14px;
      }
      html[data-layout="top"] .top-nav .brand { display: flex; align-items: center; gap: 10px; margin: 0; }
      html[data-layout="top"] .top-nav .brand-mark {
        width: 38px; height: 38px; margin: 0; border-radius: 12px;
      }
      html[data-layout="top"] .top-nav .brand h1 { margin: 0; font-size: 16px; letter-spacing: -0.03em; }
      html[data-layout="top"] .top-nav .brand p { display: none; }
      html[data-layout="top"] .top-nav .nav-list {
        display: flex; flex: 1; gap: 4px; overflow-x: auto; scrollbar-width: none;
      }
      html[data-layout="top"] .top-nav .nav-list::-webkit-scrollbar { display: none; }
      html[data-layout="top"] .top-nav .nav-button {
        width: auto; padding: 9px 13px; font-size: 14px; white-space: nowrap;
      }
      html[data-layout="top"] .top-nav .nav-button .app-icon { width: 17px; height: 17px; }
      html[data-layout="top"] #theme-button-mobile { display: none; }
      html[data-layout="top"] .top-nav .sidebar-footer {
        position: static; display: flex; gap: 6px; margin: 0;
      }
    }

    /* 暖纸：白色圆角导航条 + 墨黑胶囊 */
    html[data-layout="top"][data-skin="paper"] .top-nav {
      border: 1px solid #e7e5d9;
      border-radius: 20px;
      background: #fff;
      box-shadow: 0 14px 30px -26px rgba(44, 46, 39, 0.5);
    }
    html[data-layout="top"][data-skin="paper"] .top-nav .nav-button { border-radius: 999px; }
    html[data-layout="top"][data-skin="paper"] .top-nav .nav-button.active { color: #f7f6ef; background: #2c2e27; }
    html[data-layout="top"][data-skin="paper"] .top-nav .nav-button.active .app-icon { color: #f7f6ef; }
    html[data-theme="dark"][data-layout="top"][data-skin="paper"] .top-nav {
      border-color: #302f26; background: #1b1b14;
    }
    html[data-theme="dark"][data-layout="top"][data-skin="paper"] .top-nav .nav-button.active {
      color: #14140f; background: #a8ce7e;
    }

    /* 拾光：无底色 Tab，选中态下划线 */
    html[data-layout="top"][data-skin="journal"] .top-nav {
      padding: 0 4px;
      border-bottom: 1px solid #e6eefa;
      border-radius: 0;
      background: transparent;
    }
    html[data-layout="top"][data-skin="journal"] .top-nav .nav-button {
      padding: 10px 12px 12px;
      border-radius: 0;
      border-bottom: 2px solid transparent;
      color: var(--muted);
      background: transparent;
    }
    html[data-layout="top"][data-skin="journal"] .top-nav .nav-button.active {
      color: #4d7fc0;
      background: transparent;
      border-bottom-color: #7fa8de;
      box-shadow: none;
    }
    html[data-layout="top"][data-skin="journal"] .top-nav .nav-button.active .app-icon { color: #4d7fc0; }
    html[data-layout="top"][data-skin="journal"] .top-nav .brand-mark { display: none; }
    html[data-theme="dark"][data-layout="top"][data-skin="journal"] .top-nav { border-bottom-color: #22303f; }
    html[data-theme="dark"][data-layout="top"][data-skin="journal"] .top-nav .nav-button.active {
      color: #8fb6e8; border-bottom-color: #4d7fc0;
    }
'''

PREPAINT_OLD = """        document.documentElement.setAttribute('data-skin', sk);"""
PREPAINT_NEW = """        document.documentElement.setAttribute('data-skin', sk);
        document.documentElement.setAttribute('data-layout', sk === 'mint' ? 'side' : 'top');"""

JS_OLD = """    function applySkin(key, opts) {"""
JS_NEW = """    /* ===== v9: 版式模板 ===== */
    var topNavEl = null;
    function ensureTopNav() {
      if (topNavEl) return topNavEl;
      topNavEl = document.createElement('div');
      topNavEl.className = 'top-nav';
      topNavEl.id = 'top-nav';
      var host = document.querySelector('.main');
      if (host) host.insertBefore(topNavEl, host.firstChild);
      return topNavEl;
    }
    function applyLayout(layout) {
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
    }
    function skinLayout(key) { return key === 'mint' ? 'side' : 'top'; }

    function applySkin(key, opts) {"""

SKIN_CALL_OLD = """      document.documentElement.setAttribute('data-skin', skinMode);"""
SKIN_CALL_NEW = """      document.documentElement.setAttribute('data-skin', skinMode);
      applyLayout(skinLayout(skinMode));"""


def main():
    with io.open(TARGET, encoding='utf-8') as fh:
        html = fh.read().replace('\r\n', '\n')

    if 'v9: 版式模板' in html:
        raise SystemExit('已经打过 v9 补丁，先重新生成')

    for old, new, label in (
        (PREPAINT_OLD, PREPAINT_NEW, 'prepaint'),
        (JS_OLD, JS_NEW, 'applySkin'),
        (SKIN_CALL_OLD, SKIN_CALL_NEW, 'skin call'),
    ):
        if html.count(old) != 1:
            raise SystemExit('%s 锚点命中 %d 次' % (label, html.count(old)))
        html = html.replace(old, new)

    idx = html.find('</style>')
    html = html[:idx] + CSS + '\n  ' + html[idx:]

    with io.open(TARGET, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(html)
    print('v9 ok: %d bytes' % len(html.encode('utf-8')))


if __name__ == '__main__':
    main()
