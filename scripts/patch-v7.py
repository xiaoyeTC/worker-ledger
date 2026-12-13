#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v7：三套皮肤（奶油薄荷 / 暖纸 / 拾光）+ 主题菜单里的皮肤切换。

在 v6 产物上原地打补丁：python scripts/patch-v7.py [输入] [输出]
锚点不唯一就直接退出，避免改错行。
"""
import io
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'public/index.html'
DST = sys.argv[2] if len(sys.argv) > 2 else SRC

s = io.open(SRC, encoding='utf-8').read()
if '\r\n' in s:
    s = s.replace('\r\n', '\n')


def sub(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit('[patch-v7] 锚点「%s」命中 %d 次，期望 1 次' % (label, n))
    s = s.replace(old, new)


# ---------------------------------------------------------------- 1. CSS
SKIN_CSS = r'''
    /* ===== v7: 三套皮肤（html[data-skin]） ===== */
    .theme-menu-sep { display: flex; align-items: center; gap: 8px; margin: 7px 4px 3px; padding: 2px 6px; font-size: 11px; font-weight: 700; letter-spacing: .08em; color: var(--muted); }
    .theme-menu-sep::after { content: ""; flex: 1; height: 1px; background: var(--line); }
    .skin-menu-item { cursor: pointer; }
    .skin-menu-item:hover { background: color-mix(in srgb, var(--positive) 9%, transparent); }
    .skin-menu-item.is-current { color: var(--positive-strong); background: color-mix(in srgb, var(--positive) 15%, transparent); }
    .skin-menu-item .theme-menu-tick { opacity: 0; }
    .skin-menu-item.is-current .theme-menu-tick { opacity: 1; }
    .skin-swatch { display: inline-flex; width: 26px; height: 26px; border-radius: 9px; overflow: hidden; border: 1px solid var(--line-strong); flex: none; }
    .skin-swatch i { display: block; width: 50%; height: 100%; }

    /* 暖纸：米白纸面 + 橄榄绿，横线纸纹理，数字用窄体 */
    html[data-theme="light"][data-skin="paper"] {
      color-scheme: light;
      --ink-deep: #2c2e27; --ink: #454840; --muted: #8e9186;
      --positive: #4f7040; --positive-strong: #3e5a32; --positive-pale: #dceac6;
      --brand: #4f7040; --brand-soft: #dceac6;
      --danger: #b25b50; --danger-pale: #f5cfc9;
      --warning: #9c7620; --warning-pale: #f7e9c4;
      --paper: #f4f3ee; --surface: #ffffff; --surface-soft: #f0efe7; --surface-raised: #faf9f4;
      --line: #eae9e1; --line-strong: #d6d5c9;
      --blue: #3f6b99; --coral: #b25b50; --coral-pale: #f5cfc9; --sun: #dfbe6a; --sun-pale: #f7e9c4;
      --shadow: 0 1px 0 rgba(44,46,39,.04), 0 10px 26px rgba(44,46,39,.06);
      --shadow-soft: 0 6px 18px rgba(44,46,39,.07);
      --radius: 24px; --control-radius: 14px;
    }
    html[data-theme="light"][data-skin="paper"] body {
      background-color: var(--paper);
      background-image:
        linear-gradient(180deg, rgba(79,112,64,.07), transparent 32%),
        repeating-linear-gradient(180deg, transparent 0 27px, rgba(44,46,39,.042) 27px 28px);
    }
    html[data-theme="dark"][data-skin="paper"] {
      color-scheme: dark;
      --ink-deep: #f4f2e8; --ink: #d8d5c7; --muted: #9a988a;
      --positive: #a8ce7e; --positive-strong: #c4e39b; --positive-pale: #2a3520;
      --brand: #a8ce7e; --brand-soft: #2a3520;
      --danger: #e79c92; --danger-pale: #3e2622;
      --warning: #dfbe6a; --warning-pale: #3b321c;
      --paper: #14140f; --surface: #1c1c16; --surface-soft: #23231b; --surface-raised: #2a2a21;
      --line: #33322a; --line-strong: #4a4940;
      --blue: #88aed6; --coral: #e79c92; --coral-pale: #3e2622; --sun: #dfbe6a; --sun-pale: #3b321c;
      --shadow: 0 1px 0 rgba(255,255,255,.025), 0 10px 26px rgba(0,0,0,.34);
      --shadow-soft: 0 6px 18px rgba(0,0,0,.30);
      --radius: 24px; --control-radius: 14px;
    }
    html[data-theme="dark"][data-skin="paper"] body {
      background-color: var(--paper);
      background-image:
        linear-gradient(180deg, rgba(168,206,126,.09), transparent 34%),
        repeating-linear-gradient(180deg, transparent 0 27px, rgba(255,255,255,.022) 27px 28px);
    }
    html[data-skin="paper"] .kpi-value,
    html[data-skin="paper"] .record-amount,
    html[data-skin="paper"] output,
    html[data-skin="paper"] .metric-value { font-family: "DIN Alternate", "Bahnschrift", "Avenir Next", "PingFang SC", "Microsoft YaHei", sans-serif; letter-spacing: -0.012em; }
    html[data-skin="paper"] .panel { border-radius: var(--radius); }

    /* 拾光：冷白蓝调 + 蓝绿点缀，22px 圆角，淡蓝投影 */
    html[data-theme="light"][data-skin="journal"] {
      color-scheme: light;
      --ink-deep: #2c3a4e; --ink: #3a4557; --muted: #8a94a6;
      --positive: #4e9e86; --positive-strong: #3b8271; --positive-pale: #ecf8f2;
      --brand: #4d7fc0; --brand-soft: #edf3fc;
      --danger: #c96a66; --danger-pale: #fdeeee;
      --warning: #c89a3e; --warning-pale: #fdf6e7;
      --paper: #f7f9fc; --surface: #ffffff; --surface-soft: #eef3fb; --surface-raised: #fbfcfe;
      --line: #e8edf5; --line-strong: #d3dcea;
      --blue: #4d7fc0; --coral: #c96a66; --coral-pale: #fdeeee; --sun: #e8b45f; --sun-pale: #fdf6e7;
      --shadow: 0 4px 16px rgba(97,125,168,.10);
      --shadow-soft: 0 6px 20px rgba(97,125,168,.09);
      --radius: 22px; --control-radius: 14px;
    }
    html[data-theme="light"][data-skin="journal"] body {
      background-color: var(--paper);
      background-image:
        linear-gradient(158deg, #f9fbff 0%, #f2f6fd 40%, #edf4fb 72%, #eef7f3 100%);
    }
    html[data-theme="dark"][data-skin="journal"] {
      color-scheme: dark;
      --ink-deep: #eaf1fa; --ink: #c6d2e2; --muted: #8a97ab;
      --positive: #7fd0b4; --positive-strong: #a2e2cb; --positive-pale: #173a32;
      --brand: #8fb6e8; --brand-soft: #1b2e47;
      --danger: #f09a96; --danger-pale: #3c2426;
      --warning: #f0bf6d; --warning-pale: #3b2f1b;
      --paper: #0f1622; --surface: #172130; --surface-soft: #1d2938; --surface-raised: #223044;
      --line: #2a3648; --line-strong: #3b4a60;
      --blue: #8fb6e8; --coral: #f09a96; --coral-pale: #3c2426; --sun: #f0bf6d; --sun-pale: #3b2f1b;
      --shadow: 0 1px 0 rgba(255,255,255,.02), 0 10px 28px rgba(0,0,0,.34);
      --shadow-soft: 0 6px 20px rgba(0,0,0,.30);
      --radius: 22px; --control-radius: 14px;
    }
    html[data-theme="dark"][data-skin="journal"] body {
      background-color: var(--paper);
      background-image:
        linear-gradient(158deg, #101a27 0%, #0e1723 46%, #0c1420 100%);
    }
    html[data-skin="journal"] .panel { border-radius: var(--radius); border-color: color-mix(in srgb, var(--line-strong) 62%, transparent); }
    html[data-skin="journal"] .nav-button.active { background: color-mix(in srgb, var(--brand) 14%, transparent); color: var(--brand); }
    /* 皮肤微调：面板底色、分段控件、深色侧栏 */
    html[data-skin="journal"] .panel.mint { background: color-mix(in srgb, var(--brand) 8%, var(--surface)); }
    html[data-skin="journal"] .segmented button.active { background: var(--brand-soft); color: var(--brand); }
    html[data-theme="dark"][data-skin="journal"] .panel.mint { background: rgba(143, 182, 232, 0.13); }
    html[data-theme="dark"][data-skin="journal"] .segmented button.active { background: var(--brand); color: #08111d; }
    html[data-theme="dark"][data-skin="journal"] .nav-button.active { color: var(--brand); background: linear-gradient(90deg, rgba(143,182,232,.18), rgba(143,182,232,.05)); }
    html[data-theme="dark"][data-skin="journal"] .sidebar {
      background:
        radial-gradient(circle at 18% 0%, rgba(143, 182, 232, 0.13), transparent 52%),
        linear-gradient(180deg, #131f30 0%, #101a29 58%, #0c1523 100%);
    }
    html[data-theme="dark"][data-skin="paper"] .panel.mint { background: rgba(168, 206, 126, 0.12); }
    html[data-theme="dark"][data-skin="paper"] .sidebar {
      background:
        radial-gradient(circle at 18% 0%, rgba(168, 206, 126, 0.10), transparent 52%),
        linear-gradient(180deg, #1a1913 0%, #16150f 58%, #12110b 100%);
    }
</style>'''

sub("""    .amount-hint.amount-bad { color: var(--coral) !important; }
</style>""", """    .amount-hint.amount-bad { color: var(--coral) !important; }
""" + SKIN_CSS, 'CSS 插入点')

# ---------------------------------------------------------------- 2. 首帧预着色
sub("""        document.documentElement.setAttribute('data-theme-mode', m);""",
    """        document.documentElement.setAttribute('data-theme-mode', m);
        var sk = localStorage.getItem('ledger.skin') || 'mint';
        if (sk !== 'mint' && sk !== 'paper' && sk !== 'journal') sk = 'mint';
        document.documentElement.setAttribute('data-skin', sk);""",
    '首帧预着色')

# ---------------------------------------------------------------- 3. 皮肤控制器
SKIN_JS = r'''    /* ===== 皮肤三套：奶油薄荷 / 暖纸 / 拾光 ===== */
    var SKIN_CACHE_KEY = 'ledger.skin';
    var SKINS = [
      { key: 'mint', label: '奶油薄荷', hint: '手账原版', swatch: ['#f8f5ed', '#16856f'] },
      { key: 'paper', label: '暖纸', hint: '首富的记账本', swatch: ['#f4f3ee', '#4f7040'] },
      { key: 'journal', label: '拾光', hint: '大学生活手记', swatch: ['#f7f9fc', '#4d7fc0'] }
    ];
    var skinMode = 'mint';

    function normalizeSkin(v) { return v === 'paper' || v === 'journal' ? v : 'mint'; }
    function skinInfo(key) {
      for (var i = 0; i < SKINS.length; i++) { if (SKINS[i].key === key) return SKINS[i]; }
      return SKINS[0];
    }
    function skinCacheMode() {
      try { return normalizeSkin(localStorage.getItem(SKIN_CACHE_KEY)); } catch (e) { return 'mint'; }
    }

    function applySkin(key, opts) {
      opts = opts || {};
      skinMode = normalizeSkin(key);
      document.documentElement.setAttribute('data-skin', skinMode);
      try { localStorage.setItem(SKIN_CACHE_KEY, skinMode); } catch (e) { /* 缓存失败不影响使用 */ }
      if (themeMenuEl) syncThemeMenu();
      if (!opts.silent) toast('皮肤已切换为「' + skinInfo(skinMode).label + '」');
    }

    function setSkin(key) {
      applySkin(key);
      setSetting('skin', skinMode);
    }

'''

sub('    function normalizeThemeMode(v)', SKIN_JS + '    function normalizeThemeMode(v)', '皮肤控制器插入点')

# ---------------------------------------------------------------- 4. 菜单同步
sub("""      $$('.theme-menu-item', themeMenuEl).forEach(function (row) {
        var on = row.getAttribute('data-mode') === themeMode;
        row.classList.toggle('is-current', on);
        row.setAttribute('aria-checked', on ? 'true' : 'false');
      });""",
    """      $$('.theme-menu-item', themeMenuEl).forEach(function (row) {
        if (!row.getAttribute('data-mode')) return;
        var on = row.getAttribute('data-mode') === themeMode;
        row.classList.toggle('is-current', on);
        row.setAttribute('aria-checked', on ? 'true' : 'false');
      });
      $$('.skin-menu-item', themeMenuEl).forEach(function (row) {
        var onSkin = row.getAttribute('data-skin-key') === skinMode;
        row.classList.toggle('is-current', onSkin);
        row.setAttribute('aria-checked', onSkin ? 'true' : 'false');
      });""",
    '菜单同步')

# ---------------------------------------------------------------- 5. 菜单里加皮肤分组
SKIN_ROWS = r'''      var sep = el('div', 'theme-menu-sep', '皮肤');
      menu.appendChild(sep);
      SKINS.forEach(function (info) {
        var srow = el('button', 'theme-menu-item skin-menu-item');
        srow.type = 'button';
        srow.setAttribute('role', 'menuitemradio');
        srow.setAttribute('data-skin-key', info.key);
        srow.style.cssText = 'display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:8px 10px;border:0;border-radius:11px;background:transparent;font-size:14px;text-align:left;';
        var sw = el('span', 'skin-swatch');
        var sw1 = el('i'); sw1.style.background = info.swatch[0];
        var sw2 = el('i'); sw2.style.background = info.swatch[1];
        sw.appendChild(sw1); sw.appendChild(sw2);
        srow.appendChild(sw);
        var scopy = el('span');
        scopy.style.cssText = 'display:grid;gap:1px;flex:1;min-width:0;';
        var sname = el('span', '', info.label);
        sname.style.cssText = 'font-weight:650;';
        var shint = el('span', '', info.hint);
        shint.style.cssText = 'font-size:11.5px;color:var(--muted);';
        scopy.appendChild(sname); scopy.appendChild(shint);
        srow.appendChild(scopy);
        var stick = el('span', 'theme-menu-tick', '✓');
        stick.style.cssText = 'font-size:13px;font-weight:800;';
        srow.appendChild(stick);
        srow.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          setSkin(info.key);
          closeThemeMenu();
        });
        menu.appendChild(srow);
      });
      document.body.appendChild(menu);'''

sub("""        menu.appendChild(row);
      });
      document.body.appendChild(menu);""",
    """        menu.appendChild(row);
      });
""" + SKIN_ROWS, '菜单皮肤分组')

# ---------------------------------------------------------------- 6. 菜单宽度
sub("min-width:190px;padding:6px", "min-width:208px;padding:6px", '菜单宽度')

# ---------------------------------------------------------------- 7. fillForms / 初始化
sub("""      applyTheme(state.settings.theme || 'auto', { silent: true });""",
    """      applyTheme(state.settings.theme || 'auto', { silent: true });
      applySkin(state.settings.skin || 'mint', { silent: true });""",
    'fillForms 应用皮肤')

sub("""    applyTheme(themeCacheMode(), { silent: true });""",
    """    applyTheme(themeCacheMode(), { silent: true });
    applySkin(skinCacheMode(), { silent: true });""",
    '初始化应用皮肤')

io.open(DST, 'w', encoding='utf-8', newline='\n').write(s)
print('[patch-v7] ok ->', DST, len(s.encode('utf-8')), 'bytes')
