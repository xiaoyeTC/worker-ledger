# -*- coding: utf-8 -*-
"""v8: 让皮肤切换有「换了个应用」的观感，而不只是换底纹。

只在 CSS 层加料，不动 DOM：暖纸 = 白卡 + 墨黑胶囊 + 橄榄绿；拾光 = 渐变顶栏 + 白卡 + 蓝。
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else 'public/index.html'

SKIN_LOOK = r'''
    /* ===== v8: 皮肤外观增强（只动 CSS，不动 DOM） ===== */

    /* 皮肤自带整块背景：清掉基底的 22px 平铺尺寸，否则渐变会被切成方格 */
    html[data-skin="paper"] body,
    html[data-skin="journal"] body {
      background-size: 100% 100%;
      background-repeat: no-repeat;
    }

    /* ---- 暖纸：首富的记账本 ---- */
    html[data-skin="paper"] .sidebar {
      border-right: 1px solid #e6e4d9;
      background: #fbfaf5;
      backdrop-filter: none;
    }
    html[data-skin="paper"] .brand-mark {
      border-radius: 16px;
      background: #4f7040;
    }
    html[data-skin="paper"] .nav-button { border-radius: 999px; }
    html[data-skin="paper"] .nav-button.active { color: #f7f6ef; background: #2c2e27; }
    html[data-skin="paper"] .nav-button.active .app-icon { color: #f7f6ef; }
    html[data-skin="paper"] .topbar-copy h2 { letter-spacing: -0.028em; }
    html[data-skin="paper"] .panel {
      border: 1px solid #e7e5d9;
      border-radius: 26px;
      background: #fff;
      box-shadow: 0 1px 2px rgba(44, 46, 39, 0.045), 0 20px 36px -30px rgba(44, 46, 39, 0.45);
    }
    html[data-skin="paper"] .panel::after { display: none; }
    html[data-skin="paper"] .panel.mint { border-color: #e4ebd6; background: #f4f8ec; }
    html[data-skin="paper"] .panel.coral { border-color: #f3ded9; background: #fdf2f0; }
    html[data-skin="paper"] .panel.sun { border-color: #f2e7ca; background: #fdf8ea; }
    html[data-skin="paper"] .panel.featured { border-color: #e7e5d9; background: #fff; }
    html[data-skin="paper"] .panel.soft { border: 1px dashed #e2e0d3; background: #faf9f3; box-shadow: none; }
    html[data-skin="paper"] button.primary { border-color: #4f7040; border-radius: 999px; background: #4f7040; }
    html[data-skin="paper"] .theme-button { border-color: #e2e0d3; background: #fdf8ea; }
    html[data-skin="paper"] .icon-base { border-radius: 16px; background: #fff; transform: none; }
    html[data-skin="paper"] .progress-track { background: #eceae0; }
    html[data-skin="paper"] .kpi-value {
      font-family: "DIN Alternate", "Bahnschrift", "Avenir Next Condensed", "Segoe UI", sans-serif;
      font-weight: 700;
      letter-spacing: -0.02em;
    }
    html[data-skin="paper"] .top-reminder { border-style: solid; border-color: #f0e4c4; }

    html[data-theme="dark"][data-skin="paper"] .sidebar { border-right-color: #2b2a22; background: #17160f; }
    html[data-theme="dark"][data-skin="paper"] .brand-mark { background: #a8ce7e; color: #14140f; }
    html[data-theme="dark"][data-skin="paper"] .nav-button.active { color: #14140f; background: #a8ce7e; }
    html[data-theme="dark"][data-skin="paper"] .nav-button.active .app-icon { color: #14140f; }
    html[data-theme="dark"][data-skin="paper"] .panel {
      border-color: #302f26;
      background: #1b1b14;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3), 0 22px 38px -30px rgba(0, 0, 0, 0.8);
    }
    html[data-theme="dark"][data-skin="paper"] .panel.mint { border-color: #2f3a22; background: #1f2618; }
    html[data-theme="dark"][data-skin="paper"] .panel.coral { border-color: #3a2723; background: #251b18; }
    html[data-theme="dark"][data-skin="paper"] .panel.sun { border-color: #3a3323; background: #241f16; }
    html[data-theme="dark"][data-skin="paper"] .panel.featured { background: #22221a; }
    html[data-theme="dark"][data-skin="paper"] .panel.soft { border-color: #2c2b22; background: #191911; }
    html[data-theme="dark"][data-skin="paper"] .icon-base { border-color: #3a392e; background: #22221a; }
    html[data-theme="dark"][data-skin="paper"] .theme-button { border-color: #3a392e; background: #241f16; }

    /* ---- 拾光：大学生活手记 ---- */
    html[data-skin="journal"] .sidebar {
      border-right: 1px solid #e6eefa;
      background: linear-gradient(180deg, #f3f8fe 0%, #f8fbfe 100%);
      backdrop-filter: none;
    }
    html[data-skin="journal"] .brand-mark {
      border-radius: 14px;
      background: linear-gradient(135deg, #7fa8de, #7fc9ad);
    }
    html[data-skin="journal"] .nav-button { border-radius: 12px; }
    html[data-skin="journal"] .nav-button.active {
      color: #4d7fc0;
      background: #fff;
      box-shadow: 0 4px 14px rgba(97, 125, 168, 0.16);
    }
    html[data-skin="journal"] .nav-button.active .app-icon { color: #4d7fc0; }
    html[data-skin="journal"] .topbar {
      padding: 16px 22px;
      border: 1px solid rgba(127, 168, 222, 0.22);
      border-radius: 24px;
      background: linear-gradient(115deg, #e9f2fd 0%, #eef8fb 46%, #eaf8f1 100%);
    }
    html[data-skin="journal"] .panel {
      border: 1px solid transparent;
      border-radius: 22px;
      background: #fff;
      box-shadow: 0 4px 16px rgba(97, 125, 168, 0.09);
    }
    html[data-skin="journal"] .panel::after { display: none; }
    html[data-skin="journal"] .panel.mint { background: #edf8f4; }
    html[data-skin="journal"] .panel.coral { background: #fdeeee; }
    html[data-skin="journal"] .panel.sun { background: #fdf7e9; }
    html[data-skin="journal"] .panel.featured { background: #fff; }
    html[data-skin="journal"] .panel.soft { border: 1px solid #eaf0f8; background: #f8fbff; box-shadow: none; }
    html[data-skin="journal"] button.primary { border-color: #4d7fc0; border-radius: 999px; background: #4d7fc0; }
    html[data-skin="journal"] .theme-button { border-color: #dce7f5; background: #fff; }
    html[data-skin="journal"] .icon-base {
      border-radius: 12px;
      border-color: rgba(127, 168, 222, 0.28);
      background: #f2f7fd;
      transform: none;
    }
    html[data-skin="journal"] .progress-track { background: #e9eff8; }
    html[data-skin="journal"] .top-reminder { border-style: solid; border-color: #e6eefa; background: #f4f9ff; }

    html[data-theme="dark"][data-skin="journal"] .sidebar {
      border-right-color: #22303f;
      background: linear-gradient(180deg, #131e2c 0%, #0f1824 100%);
    }
    html[data-theme="dark"][data-skin="journal"] .brand-mark { background: linear-gradient(135deg, #4d7fc0, #4e9e86); }
    html[data-theme="dark"][data-skin="journal"] .nav-button.active {
      color: #dcebfb;
      background: #1d2b3d;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
    }
    html[data-theme="dark"][data-skin="journal"] .nav-button.active .app-icon { color: #8fb6e8; }
    html[data-theme="dark"][data-skin="journal"] .topbar {
      border-color: rgba(143, 182, 232, 0.2);
      background: linear-gradient(115deg, #16233a 0%, #152635 48%, #132a2c 100%);
    }
    html[data-theme="dark"][data-skin="journal"] .panel {
      border-color: transparent;
      background: #172130;
      box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    }
    html[data-theme="dark"][data-skin="journal"] .panel.mint { background: #16262a; }
    html[data-theme="dark"][data-skin="journal"] .panel.coral { background: #241b1f; }
    html[data-theme="dark"][data-skin="journal"] .panel.sun { background: #241f18; }
    html[data-theme="dark"][data-skin="journal"] .panel.featured { background: #1b2636; }
    html[data-theme="dark"][data-skin="journal"] .panel.soft { border-color: #22303f; background: #141d29; }
    html[data-theme="dark"][data-skin="journal"] .icon-base { border-color: #2b3a4d; background: #1b2636; }
    html[data-theme="dark"][data-skin="journal"] .theme-button { border-color: #2b3a4d; background: #1b2636; }

    html[data-theme="dark"][data-skin="paper"] .progress-track { background: #2e2d23; }
    html[data-theme="dark"][data-skin="journal"] .progress-track { background: #223044; }

    /* 手机底部 Tab 也跟着皮肤走 */
    html[data-skin="paper"] .mobile-nav { border-color: #e6e4d9; background: #fbfaf5; }
    html[data-skin="paper"] .mobile-nav button.active { color: #f7f6ef; background: #2c2e27; }
    html[data-skin="journal"] .mobile-nav { border-color: #e6eefa; background: #fbfdff; }
    html[data-skin="journal"] .mobile-nav button.active { color: #4d7fc0; background: #eef4fc; }
    html[data-theme="dark"][data-skin="paper"] .mobile-nav { border-color: #2b2a22; background: #17160f; }
    html[data-theme="dark"][data-skin="paper"] .mobile-nav button.active { color: #14140f; background: #a8ce7e; }
    html[data-theme="dark"][data-skin="journal"] .mobile-nav { border-color: #22303f; background: #131e2c; }
    html[data-theme="dark"][data-skin="journal"] .mobile-nav button.active { color: #dcebfb; background: #1d2b3d; }

    @media (max-width: 720px) {
      html[data-skin="journal"] .topbar { padding: 13px 16px; border-radius: 20px; }
      html[data-skin="journal"] .panel, html[data-skin="paper"] .panel { border-radius: 20px; }
    }
'''

def main():
    with io.open(TARGET, encoding='utf-8') as fh:
        html = fh.read().replace('\r\n', '\n')

    if 'v8: 皮肤外观增强' in html:
        raise SystemExit('已经打过 v8 补丁，先重新生成')

    anchor = '</style>'
    if html.count(anchor) < 1:
        raise SystemExit('找不到 </style>')
    idx = html.find(anchor)
    html = html[:idx] + SKIN_LOOK + '\n  ' + html[idx:]

    with io.open(TARGET, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(html)
    print('v8 ok: %d bytes' % len(html.encode('utf-8')))

if __name__ == '__main__':
    main()
