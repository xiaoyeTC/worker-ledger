#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v4：主题三态（浅色 / 深色 / 自动）+ 太阳月亮图标切换 + 深色模式美化。

在 v3 产物（public/index.html）上打补丁，默认原地改写：
    python scripts/patch-v4.py            # public/index.html -> public/index.html
    python scripts/patch-v4.py in.html out.html

设计约束：
* 不动既有 CSS 规则与 DOM 结构，只在 </style> 前追加作用域为 html[data-theme="dark"] 的覆盖样式；
* 主题菜单是运行时动态创建的浮层（与登录遮罩同样的做法），不改页面骨架；
* 设置仍写回 settings 表的 theme 键，值域 light / dark / auto。
"""

import sys
import pathlib

DEFAULT = pathlib.Path(__file__).resolve().parent.parent / "public" / "index.html"

APPENDED_CSS = """    /* ===== v4 主题：浅色 / 深色 / 自动 ===== */
    html[data-theme="dark"] {
      --ink-deep: #eef7f2;
      --ink: #cfe2da;
      --muted: #93aaa3;
      --positive: #62d3b2;
      --positive-strong: #7fe3c6;
      --positive-pale: rgba(98, 211, 178, 0.14);
      --brand: #62d3b2;
      --brand-soft: rgba(98, 211, 178, 0.10);
      --danger: #ff9a92;
      --danger-pale: rgba(255, 154, 146, 0.14);
      --warning: #f2cd86;
      --warning-pale: rgba(242, 205, 134, 0.13);
      --paper: #0d1514;
      --surface: #16211f;
      --surface-soft: #1a2724;
      --surface-raised: #1e2c28;
      --line: rgba(160, 214, 195, 0.16);
      --line-strong: rgba(160, 214, 195, 0.26);
      --blue: #9cc4ea;
      --coral: #ff9a92;
      --coral-pale: rgba(255, 154, 146, 0.13);
      --sun: #f2cd86;
      --sun-pale: rgba(242, 205, 134, 0.13);
      --shadow: 0 1px 0 rgba(255, 255, 255, 0.03), 0 10px 30px rgba(0, 0, 0, 0.38);
      --shadow-soft: 0 6px 18px rgba(0, 0, 0, 0.32);
      color-scheme: dark;
      scrollbar-color: #35504a #0d1514;
    }
    html[data-theme="dark"] body {
      background-color: var(--paper);
      background-image:
        radial-gradient(circle at 84% -10%, rgba(98, 211, 178, 0.17), transparent 44%),
        radial-gradient(circle at 6% 106%, rgba(242, 205, 134, 0.10), transparent 46%),
        radial-gradient(circle, rgba(160, 214, 195, 0.09) 1px, transparent 1.4px);
      background-size: auto, auto, 22px 22px;
      background-attachment: fixed, fixed, fixed;
    }
    html[data-theme="dark"] .sidebar {
      background:
        radial-gradient(circle at 18% 0%, rgba(98, 211, 178, 0.14), transparent 52%),
        linear-gradient(180deg, #14201d 0%, #101b19 58%, #0d1715 100%);
      border-right-color: var(--line);
    }
    html[data-theme="dark"] .brand { border-bottom-color: var(--line-strong); }
    html[data-theme="dark"] .brand-mark { box-shadow: 4px 5px 0 rgba(242, 205, 134, 0.16); }
    html[data-theme="dark"] .nav-button { color: var(--ink); }
    html[data-theme="dark"] .nav-button.active {
      color: var(--positive-strong);
      background: linear-gradient(90deg, rgba(98, 211, 178, 0.20), rgba(98, 211, 178, 0.06));
      box-shadow: inset 3px 0 var(--positive);
    }
    html[data-theme="dark"] .topbar { border-bottom-color: var(--line-strong); }
    html[data-theme="dark"] .theme-button { background: rgba(242, 205, 134, 0.10); border-color: var(--line-strong); }
    html[data-theme="dark"] .panel {
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.045), rgba(255, 255, 255, 0.012) 46%), var(--surface);
      border-color: var(--line);
    }
    html[data-theme="dark"] .panel.featured {
      background: linear-gradient(180deg, rgba(98, 211, 178, 0.10), rgba(255, 255, 255, 0.012) 58%), var(--surface-raised);
    }
    html[data-theme="dark"] .panel.mint { background: rgba(98, 211, 178, 0.12); }
    html[data-theme="dark"] .panel.sun { background: rgba(242, 205, 134, 0.11); }
    html[data-theme="dark"] .panel.coral { background: rgba(255, 154, 146, 0.11); }
    html[data-theme="dark"] .panel.soft { background: rgba(255, 255, 255, 0.025); }
    html[data-theme="dark"] .panel::after { background: rgba(242, 205, 134, 0.22); }
    html[data-theme="dark"] button.primary { color: #06231c; border-color: var(--positive-strong); background: var(--positive-strong); font-weight: 700; }
    html[data-theme="dark"] button.primary:hover { background: #9cecd4; }
    html[data-theme="dark"] button.secondary { color: var(--positive-strong); background: rgba(98, 211, 178, 0.14); }
    html[data-theme="dark"] button.danger { color: var(--danger); background: rgba(255, 154, 146, 0.16); }
    html[data-theme="dark"] input, html[data-theme="dark"] select, html[data-theme="dark"] textarea {
      background: #1b2a26;
      border-color: var(--line-strong);
      color: var(--ink-deep);
    }
    html[data-theme="dark"] input::placeholder, html[data-theme="dark"] textarea::placeholder { color: #7d968f; }
    html[data-theme="dark"] .progress-track { background: rgba(255, 255, 255, 0.09); }
    html[data-theme="dark"] .segmented { background: #101c1a; border-color: var(--line-strong); }
    html[data-theme="dark"] .segmented button { color: var(--muted); }
    html[data-theme="dark"] .segmented button.active { background: var(--positive-strong); color: #06231c; }
    html[data-theme="dark"] .segmented button.active.is-income { background: var(--sun); color: #3a2a08; }
    html[data-theme="dark"] input[type="date"]::-webkit-calendar-picker-indicator,
    html[data-theme="dark"] input[type="time"]::-webkit-calendar-picker-indicator {
      filter: invert(0.82) brightness(1.15);
      cursor: pointer;
    }
    html[data-theme="dark"] .tag { color: var(--positive-strong); background: rgba(98, 211, 178, 0.15); }
    html[data-theme="dark"] .safety-item { border-color: var(--line); }
    html[data-theme="dark"] .safety-item.reached { background: rgba(98, 211, 178, 0.14); }
    html[data-theme="dark"] .recent-note {
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.04), rgba(255, 255, 255, 0)), var(--surface);
      border-color: var(--line);
    }
    html[data-theme="dark"] .category-icon { background: rgba(98, 211, 178, 0.14); }
    html[data-theme="dark"] .toast { color: var(--ink-deep); background: #17322b; border-color: rgba(98, 211, 178, 0.5); }
    html[data-theme="dark"] .storage-alert { background: rgba(255, 154, 146, 0.14); border-color: rgba(255, 154, 146, 0.3); }
    html[data-theme="dark"] .top-reminder { background: rgba(242, 205, 134, 0.10); border-color: rgba(242, 205, 134, 0.28); }
    html[data-theme="dark"] .mobile-nav { background: #131f1c; border-color: var(--line-strong); }
    html[data-theme="dark"] .mobile-nav button.active { color: var(--positive-strong); background: rgba(98, 211, 178, 0.14); }
    html[data-theme="dark"] .mobile-tools button { background: #1b2a26; border-color: var(--line-strong); }
    html[data-theme="dark"] .hero-illustration { filter: drop-shadow(0 10px 0 rgba(0, 0, 0, 0.3)); }
    html[data-theme="dark"] .empty-state .app-icon { color: var(--positive); }
    html[data-theme="dark"] #freedom-chart text { fill: var(--muted); }
    html[data-theme="dark"] ::selection { background: rgba(98, 211, 178, 0.32); }
    .theme-menu-item { cursor: pointer; }
    .theme-menu-item:hover { background: color-mix(in srgb, var(--positive) 9%, transparent); }
    .theme-menu-item.is-current { color: var(--positive-strong); background: color-mix(in srgb, var(--positive) 15%, transparent); }
    .theme-menu-item .theme-menu-tick { opacity: 0; }
    .theme-menu-item.is-current .theme-menu-tick { opacity: 1; }
"""

PREPAINT = """
    /* 首帧前先按缓存定色，避免深色用户看到白屏闪一下 */
    (function () {
      try {
        var m = localStorage.getItem('ledger.theme') || 'auto';
        var dark = m === 'dark' || (m !== 'light' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
        document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
        document.documentElement.setAttribute('data-theme-mode', m);
      } catch (e) { /* 缓存不可用时按浅色渲染 */ }
    })();
"""

MOON_SYMBOL = ('<symbol data-page-node-id="mRG8i3JCTGHho9eLtlKM9y" id="icon-moon" viewBox="0 0 24 24">'
               '<path data-page-node-id="hRphLAOOp1pBdCxcy83FNX" d="M19.5 15.5A8 8 0 0 1 8.5 4.5a8 8 0 1 0 11 11z"/></symbol>')

NEW_SYMBOLS = MOON_SYMBOL + (
    '<symbol id="icon-sun" viewBox="0 0 24 24">'
    '<circle cx="12" cy="12" r="4.1"/>'
    '<path d="M12 2.6v2.3M12 19.1v2.3M2.6 12h2.3M19.1 12h2.3M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/>'
    '</symbol>'
    '<symbol id="icon-auto" viewBox="0 0 24 24">'
    '<circle cx="12" cy="12" r="8.4"/>'
    '<path d="M12 3.6a8.4 8.4 0 0 0 0 16.8z" fill="currentColor" stroke="none"/>'
    '</symbol>'
)

OLD_FILLFORMS = ("      if (state.settings.theme === 'dark') { document.documentElement.setAttribute('data-theme', 'dark'); "
                 "$('#theme-label').textContent = '切换浅色'; }")
NEW_FILLFORMS = "      applyTheme(state.settings.theme || 'auto', { silent: true });"

THEME_JS = """    /* ===== 主题三态：浅色 / 深色 / 自动（跟随系统） ===== */
    var THEME_CACHE_KEY = 'ledger.theme';
    var THEME_MODES = [
      { key: 'light', label: '浅色', hint: '奶油薄荷', icon: 'sun' },
      { key: 'dark', label: '深色', hint: '夜间墨绿', icon: 'moon' },
      { key: 'auto', label: '自动', hint: '跟随系统', icon: 'auto' }
    ];
    var themeMode = 'auto';
    var themeMenuEl = null;
    var themeMenuAnchor = null;
    var themeMenuListeners = null;

    function normalizeThemeMode(v) { return v === 'light' || v === 'dark' || v === 'auto' ? v : 'auto'; }
    function themeModeInfo(key) {
      for (var i = 0; i < THEME_MODES.length; i++) { if (THEME_MODES[i].key === key) return THEME_MODES[i]; }
      return THEME_MODES[2];
    }
    function themeCacheMode() {
      try { return normalizeThemeMode(localStorage.getItem(THEME_CACHE_KEY)); } catch (e) { return 'auto'; }
    }
    function systemPrefersDark() { return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches); }
    function resolveTheme(mode) { return mode === 'auto' ? (systemPrefersDark() ? 'dark' : 'light') : mode; }

    function applyTheme(mode, opts) {
      opts = opts || {};
      themeMode = normalizeThemeMode(mode);
      var info = themeModeInfo(themeMode);
      document.documentElement.setAttribute('data-theme', resolveTheme(themeMode));
      document.documentElement.setAttribute('data-theme-mode', themeMode);
      [$('#theme-button'), $('#theme-button-mobile')].forEach(function (btn) {
        if (!btn) return;
        var use = btn.querySelector('use');
        if (use) use.setAttribute('href', '#icon-' + info.icon);
        var span = btn.querySelector('span');
        if (span) span.textContent = info.label;
        btn.setAttribute('title', '外观：' + info.label + '（' + info.hint + '）');
        btn.setAttribute('aria-haspopup', 'menu');
        btn.setAttribute('aria-expanded', themeMenuEl ? 'true' : 'false');
      });
      try { localStorage.setItem(THEME_CACHE_KEY, themeMode); } catch (e) { /* 缓存失败不影响使用 */ }
      if (themeMenuEl) syncThemeMenu();
      if (!opts.silent) toast('外观已切换为「' + info.label + '」' + (themeMode === 'auto' ? ' · 跟随系统' : ''));
    }

    function setThemeMode(mode) {
      applyTheme(mode);
      setSetting('theme', themeMode);
    }

    function syncThemeMenu() {
      if (!themeMenuEl) return;
      $$('.theme-menu-item', themeMenuEl).forEach(function (row) {
        var on = row.getAttribute('data-mode') === themeMode;
        row.classList.toggle('is-current', on);
        row.setAttribute('aria-checked', on ? 'true' : 'false');
      });
    }

    function placeThemeMenu() {
      if (!themeMenuEl || !themeMenuAnchor) return;
      var r = themeMenuAnchor.getBoundingClientRect();
      var box = themeMenuEl.getBoundingClientRect();
      var left = Math.min(Math.max(10, r.left), Math.max(10, window.innerWidth - box.width - 10));
      var top = r.top - box.height - 8;
      if (top < 10) top = Math.min(r.bottom + 8, window.innerHeight - box.height - 10);
      themeMenuEl.style.left = left + 'px';
      themeMenuEl.style.top = Math.max(10, top) + 'px';
    }

    function closeThemeMenu() {
      if (!themeMenuEl) return;
      themeMenuEl.parentNode.removeChild(themeMenuEl);
      themeMenuEl = null;
      themeMenuAnchor = null;
      if (themeMenuListeners) {
        themeMenuListeners.forEach(function (it) { it[0].removeEventListener(it[1], it[2], it[3]); });
        themeMenuListeners = null;
      }
      $$('#theme-button, #theme-button-mobile').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
    }

    function openThemeMenu(anchor) {
      if (themeMenuEl) { closeThemeMenu(); return; }
      var menu = el('div', 'theme-menu');
      menu.setAttribute('role', 'menu');
      menu.setAttribute('aria-label', '选择外观');
      menu.style.cssText = 'position:fixed;z-index:9998;min-width:190px;padding:6px;border:1px solid var(--line-strong);border-radius:16px;background:var(--surface);box-shadow:0 18px 44px rgba(22,59,61,.22);';
      THEME_MODES.forEach(function (info) {
        var row = el('button', 'theme-menu-item');
        row.type = 'button';
        row.setAttribute('role', 'menuitemradio');
        row.setAttribute('data-mode', info.key);
        row.style.cssText = 'display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:8px 10px;border:0;border-radius:11px;background:transparent;font-size:14px;text-align:left;';
        row.appendChild(icon(info.icon));
        var copy = el('span');
        copy.style.cssText = 'display:grid;gap:1px;flex:1;min-width:0;';
        var name = el('span', '', info.label);
        name.style.cssText = 'font-weight:650;';
        var hint = el('span', '', info.hint);
        hint.style.cssText = 'font-size:11.5px;color:var(--muted);';
        copy.appendChild(name);
        copy.appendChild(hint);
        row.appendChild(copy);
        var tick = el('span', 'theme-menu-tick', '✓');
        tick.style.cssText = 'font-size:13px;font-weight:800;';
        row.appendChild(tick);
        row.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          setThemeMode(info.key);
          closeThemeMenu();
        });
        menu.appendChild(row);
      });
      document.body.appendChild(menu);
      themeMenuEl = menu;
      themeMenuAnchor = anchor;
      syncThemeMenu();
      placeThemeMenu();
      anchor.setAttribute('aria-expanded', 'true');

      var onDocDown = function (e) {
        if (!themeMenuEl) return;
        if (themeMenuEl.contains(e.target)) return;
        var onButton = e.target && e.target.closest ? e.target.closest('#theme-button, #theme-button-mobile') : null;
        if (onButton) return;
        closeThemeMenu();
      };
      var onKey = function (e) { if (e.key === 'Escape') { closeThemeMenu(); } };
      var onReposition = function () { placeThemeMenu(); };
      document.addEventListener('click', onDocDown, true);
      document.addEventListener('keydown', onKey, true);
      window.addEventListener('resize', onReposition);
      window.addEventListener('scroll', onReposition, true);
      themeMenuListeners = [
        [document, 'click', onDocDown, true],
        [document, 'keydown', onKey, true],
        [window, 'resize', onReposition, false],
        [window, 'scroll', onReposition, true]
      ];
    }

    function toggleThemeMenu(anchor) {
      if (themeMenuEl) { closeThemeMenu(); } else { openThemeMenu(anchor); }
    }

"""

OLD_TOGGLE = """      function toggleTheme() {
        var dark = document.documentElement.getAttribute('data-theme') === 'dark';
        document.documentElement.setAttribute('data-theme', dark ? 'light' : 'dark');
        $('#theme-label').textContent = dark ? '切换深色' : '切换浅色';
        $$('#theme-button-mobile span').forEach(function (s) { s.textContent = dark ? '切换深色' : '切换浅色'; });
        setSetting('theme', dark ? 'light' : 'dark');
      }
      $('#theme-button').addEventListener('click', toggleTheme);
      $('#theme-button-mobile').addEventListener('click', toggleTheme);"""

NEW_TOGGLE = """      $('#theme-button').addEventListener('click', function (e) { e.stopPropagation(); toggleThemeMenu(this); });
      $('#theme-button-mobile').addEventListener('click', function (e) { e.stopPropagation(); toggleThemeMenu(this); });
      if (window.matchMedia) {
        var schemeQuery = window.matchMedia('(prefers-color-scheme: dark)');
        var onSchemeChange = function () { if (themeMode === 'auto') { applyTheme('auto', { silent: true }); } };
        if (schemeQuery.addEventListener) { schemeQuery.addEventListener('change', onSchemeChange); }
        else if (schemeQuery.addListener) { schemeQuery.addListener(onSchemeChange); }
      }"""

OLD_INIT = "    restoreDraft();\n    bindEvents();"
NEW_INIT = "    restoreDraft();\n    applyTheme(themeCacheMode(), { silent: true });\n    bindEvents();"

OLD_MOBILE_SPAN = ('<span data-page-node-id="RNLfV0tkVqxulBitoHVKMz"><!--pnid:zcfQ4s9TpzljKt6TDi6Vkg-->切换深色</span>')
NEW_MOBILE_SPAN = ('<span data-page-node-id="RNLfV0tkVqxulBitoHVKMz" id="theme-label-mobile"><!--pnid:zcfQ4s9TpzljKt6TDi6Vkg-->浅色</span>')

OLD_DESK_LABEL = '<span data-page-node-id="560o4Nny7Unvb0upJxUO7w" id="theme-label"><!--pnid:9zOc89UnBpkHsbR1Q68o2L-->切换深色</span>'
NEW_DESK_LABEL = '<span data-page-node-id="560o4Nny7Unvb0upJxUO7w" id="theme-label"><!--pnid:9zOc89UnBpkHsbR1Q68o2L-->浅色</span>'


# 设置项连点时会丢写：上一次写入还没返回时又改了同一个键，
# 旧写入的成功回调会把新值从 pendingSettings 里删掉，新值就永远不会发出去
# （典型表现：快速点 深色 → 自动 → 浅色，刷新后又变回旧值）。
# 修法：只有排队中的值仍等于刚写进去的值才出队；收尾时若还有新值，再排一轮。
OLD_FLUSH_TAIL = (
    "        if (i >= keys.length) { $('#budget-save-state').textContent = '参数保存在线上'; "
    "$('#freedom-save-state').textContent = '目标保存在线上'; return; }\n"
)
NEW_FLUSH_TAIL = (
    "        if (i >= keys.length) {\n"
    "          $('#budget-save-state').textContent = '参数保存在线上';\n"
    "          $('#freedom-save-state').textContent = '目标保存在线上';\n"
    "          if (Object.keys(pendingSettings).length) { clearTimeout(settingTimer); "
    "settingTimer = setTimeout(flushSettings, 150); }\n"
    "          return;\n"
    "        }\n"
)

OLD_FLUSH_WRITE = (
    "        var k = keys[i++];\n"
    "        pendingSettings[k] = batch[k];\n"
    "        writeOneSetting(k, batch[k], function () { delete pendingSettings[k]; next(); });\n"
)
NEW_FLUSH_WRITE = (
    "        var k = keys[i++], v = String(batch[k]);\n"
    "        pendingSettings[k] = v;\n"
    "        writeOneSetting(k, v, function () {\n"
    "          if (pendingSettings[k] === v) delete pendingSettings[k];\n"
    "          next();\n"
    "        });\n"
)


def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit('锚点「%s」出现 %d 次（应为 1 次），已中止以免误改。' % (label, n))
    return text.replace(old, new, 1)


def main():
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    dst = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src
    text = src.read_text(encoding='utf-8').replace('\r\n', '\n')
    before = len(text.encode('utf-8'))

    # 1) </style> 前追加深色美化 CSS，后面接首帧预着色脚本
    if 'v4 主题：浅色 / 深色 / 自动' in text:
        raise SystemExit('输入文件已打过 v4 补丁，请从 v3 产物重新生成。')
    text = replace_once(text, '  </style>\n',
                        APPENDED_CSS + '  </style>\n  <script>' + PREPAINT + '  </script>\n',
                        '</style>')

    # 2) 图标精灵补太阳 / 自动
    text = replace_once(text, MOON_SYMBOL, NEW_SYMBOLS, 'icon-moon')

    # 3) 两个按钮的初始文案与 mobile label id
    text = replace_once(text, OLD_DESK_LABEL, NEW_DESK_LABEL, 'theme-label')
    text = replace_once(text, OLD_MOBILE_SPAN, NEW_MOBILE_SPAN, 'theme-label-mobile')

    # 4) fillForms 里的主题应用
    text = replace_once(text, OLD_FILLFORMS, NEW_FILLFORMS, 'fillForms 主题')

    # 5) 主题控制器函数（放在 fillForms 之前）
    text = replace_once(text, '    function fillForms() {', THEME_JS + '    function fillForms() {', 'fillForms 定义')

    # 6) 旧的二元 toggle 换成三态菜单
    text = replace_once(text, OLD_TOGGLE, NEW_TOGGLE, 'toggleTheme')

    # 7) 启动时先按缓存上色
    text = replace_once(text, OLD_INIT, NEW_INIT, 'init')

    # 8) 修「连点设置项丢写」：写入回调不再无条件清空排队中的新值
    text = replace_once(text, OLD_FLUSH_TAIL, NEW_FLUSH_TAIL, 'flushSettings 收尾')
    text = replace_once(text, OLD_FLUSH_WRITE, NEW_FLUSH_WRITE, 'flushSettings 写入')

    dst.write_text(text, encoding='utf-8')
    after = len(text.encode('utf-8'))
    print('patched %s -> %s : %d -> %d bytes' % (src, dst, before, after))


if __name__ == '__main__':
    main()
