#!/usr/bin/env python3
"""v10：记账删除二次确认 + 首页一句文案轮换。

用法：python scripts/patch-v10.py [input] [output]
默认原地改写 public/index.html。锚点不唯一即报错退出。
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

# 1) 记账/月度总结卡片：删除改两步确认（与待办一致）
OLD_DEL = """      var db2 = el('button', 'danger', '删除'); db2.type = 'button'; db2.addEventListener('click', onDelete);"""
NEW_DEL = """      var db2 = el('button', 'danger', '删除'); db2.type = 'button';
      var disarm = null;
      db2.addEventListener('click', function () {
        if (!onDelete) return;
        if (db2.dataset.armed === '1') { clearTimeout(disarm); onDelete(); return; }
        db2.dataset.armed = '1'; db2.textContent = '确认删除'; db2.classList.add('confirming');
        disarm = setTimeout(function () { db2.dataset.armed = ''; db2.textContent = '删除'; db2.classList.remove('confirming'); }, 2600);
      });"""
src = sub(src, OLD_DEL, NEW_DEL, "recordCard 删除按钮")

# 2) 首页 hero 文案包一层，便于轮换
OLD_HERO = """<p data-page-node-id="o3szNeJcw6etKiHCIv5FGr"><!--pnid:QZ8WzYdfToJzJ1Nqc2MRol-->不用苛责每一笔钱，只要知道这个月还剩多少余地，日子就踏实了。</p>"""
NEW_HERO = """<p data-page-node-id="o3szNeJcw6etKiHCIv5FGr"><span id="hero-quote"><!--pnid:QZ8WzYdfToJzJ1Nqc2MRol-->不用苛责每一笔钱，只要知道这个月还剩多少余地，日子就踏实了。</span></p>"""
src = sub(src, OLD_HERO, NEW_HERO, "hero 文案")

# 3) 轮换样式
CSS_ANCHOR = "    .hero-copy { max-width: 650px; }"
CSS_NEW = """    .hero-copy { max-width: 650px; }
    .hero-copy p { min-height: 1.75em; }
    #hero-quote { display: inline-block; transition: opacity .45s ease, transform .45s ease; }
    #hero-quote.quote-out { opacity: 0; transform: translateY(-4px); }
    @media (prefers-reduced-motion: reduce) { #hero-quote { transition: none; } }"""
src = sub(src, CSS_ANCHOR, CSS_NEW, "hero 样式")

# 4) 轮换控制器：插在皮肤控制器之后（applySkin 定义结束后）
JS_ANCHOR = """    function skinLayout(key) { return key === 'mint' ? 'side' : 'top'; }"""
JS_NEW = """    function skinLayout(key) { return key === 'mint' ? 'side' : 'top'; }

    /* ===== 首页一句话：多条轮换 ===== */
    var HERO_QUOTES = [
      '不用苛责每一笔钱，只要知道这个月还剩多少余地，日子就踏实了。',
      '记账不是为了省钱，是为了把「钱去哪了」这个问题提前回答掉。',
      '一杯奶茶 15 块，约等于 20 分钟家教——值不值，你自己说了算。',
      '收入到手先分三份：要花的、要存的、可以随便花的。',
      '月底不慌的人，多半是月初记过账的人。',
      '花得明白，比省得辛苦更有用。',
      '今天少点一次外卖，周末就能安心多吃一顿好的。',
      '存钱罐不会说话，但它记得你每一次忍住。',
      '预算不是限制，是提前替未来的自己留好余地。',
      '每一笔小钱都记下来，一个月后你会感谢现在的自己。',
      '自由基金里的每一块钱，都是你给自己留的退路。',
      '把支出换算成工时，很多东西就没那么想买了。'
    ];
    var heroQuoteIndex = 0, heroQuoteTimer = null;
    function heroQuoteEl() { return document.getElementById('hero-quote'); }
    function showHeroQuote(next) {
      var node = heroQuoteEl(); if (!node) return;
      var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduce) { node.textContent = next; return; }
      node.classList.add('quote-out');
      setTimeout(function () { node.textContent = next; node.classList.remove('quote-out'); }, 460);
    }
    function nextHeroQuote() {
      heroQuoteIndex = (heroQuoteIndex + 1) % HERO_QUOTES.length;
      showHeroQuote(HERO_QUOTES[heroQuoteIndex]);
    }
    function startHeroQuotes() {
      if (heroQuoteTimer || !heroQuoteEl()) return;
      heroQuoteTimer = setInterval(function () {
        if (document.hidden) return;
        nextHeroQuote();
      }, 7000);
    }"""
src = sub(src, JS_ANCHOR, JS_NEW, "轮换控制器")

# 5) 启动
BOOT_OLD = """    restoreDraft();
    applyTheme(themeCacheMode(), { silent: true });"""
BOOT_NEW = """    restoreDraft();
    startHeroQuotes();
    applyTheme(themeCacheMode(), { silent: true });"""
src = sub(src, BOOT_OLD, BOOT_NEW, "启动轮换")

OUT.write_text(src, encoding="utf-8", newline="\n")
print("written %s (%d bytes, %d lines)" % (OUT, len(src.encode()), src.count("\n") + 1))
