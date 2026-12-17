"""2026-12-17 영문 스토어 플랫폼 비용 계산 로직 검증 (QuickJS + 가짜 DOM)."""
import json
import re
import sys
from pathlib import Path

import quickjs

EN = Path(__file__).resolve().parents[2] / 'neminiss.github.io'

DOM_STUB = """
var __v = {};
var __defaults = { revenue: '5000', aov: '50', platform: 'shopify-basic', hosting: '21', extensions: '279', apps: '0' };
function __el(id) {
  if (!__v[id]) {
    __v[id] = { id: id, value: __defaults[id] !== undefined ? __defaults[id] : '', textContent: '', innerHTML: '', className: '', checked: id === 'yearly',
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return '0'; } };
  }
  return __v[id];
}
var document = { getElementById: function(i){ return __el(i); }, addEventListener: function(){} };
var window = {};
"""

page = EN / 'en' / 'tools' / 'store-platform-cost' / 'index.html'
html = page.read_text(encoding='utf-8')
scripts = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', html, re.S)
js = [s for s in scripts if 'ld+json' not in s and len(s.strip()) > 200][-1]

ctx = quickjs.Context()
ctx.eval(DOM_STUB)
ctx.eval(js)


def ev(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


passes, fails = [], []


def check(name, got, want, tol=0.5):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passes if ok else fails).append((name, got, want))


base = "{revenueMonthly:5000,aov:50,yearly:true,thirdParty:false,hosting:21,extensions:279,apps:0}"

basic = ev(ctx, "window.StoreCost.costOf('shopify-basic', %s)" % base)
check('EN Shopify Basic plan 348', basic['plan'], 348)
check('EN Shopify Basic card 2,100', basic['card'], 2100)
check('EN Shopify Basic total 2,448', basic['total'], 2448)

woo = ev(ctx, "window.StoreCost.costOf('woocommerce', %s)" % base)
check('EN Woo plan 252+279', woo['plan'], 531)
check('EN Woo pct 2.9%', woo['pct'], 0.029)
check('EN Woo total 2,631', woo['total'], 2631)

grow = ev(ctx, "window.StoreCost.costOf('shopify-grow', %s)" % base)
check('EN Grow plan 1,068', grow['plan'], 1068)
check('EN Grow card 1,980 (2.7% + 30c x1,200)', grow['card'], 1980)

# third-party gateway on Basic: 2% of 60,000 = 1,200
tp = ev(ctx, "window.StoreCost.costOf('shopify-basic', {revenueMonthly:5000,aov:50,yearly:true,thirdParty:true,hosting:21,extensions:279,apps:0})")
check('EN Basic third-party fee 1,200', tp['gateway'], 1200)
check('EN Basic third-party total 3,648', tp['total'], 3648)

# Squarespace Basic store fee 2%
sq = ev(ctx, "window.StoreCost.costOf('squarespace-basic', %s)" % base)
check('EN Squarespace Basic plan 228', sq['plan'], 228)
check('EN Squarespace Basic store fee 1,200', sq['store'], 1200)

# monthly billing
mon = ev(ctx, "window.StoreCost.costOf('shopify-basic', {revenueMonthly:5000,aov:50,yearly:false,thirdParty:false,hosting:21,extensions:279,apps:0})")
check('EN Basic monthly plan 468', mon['plan'], 468)
check('EN Basic monthly total 2,568', mon['total'], 2568)

# zero revenue should not divide by zero
z = ev(ctx, "window.StoreCost.costOf('shopify-basic', {revenueMonthly:0,aov:50,yearly:true,thirdParty:false,hosting:21,extensions:279,apps:0})")
check('EN zero revenue eff rate 0', z['effRate'], 0)

# effective take rate
check('EN Basic effective rate', round(basic['effRate'], 4), round(2448 / 60000, 4))

# high volume: Grow total below Basic
hi = "{revenueMonthly:60000,aov:50,yearly:true,thirdParty:false,hosting:21,extensions:279,apps:0}"
basic_hi = ev(ctx, "window.StoreCost.costOf('shopify-basic', %s)" % hi)
grow_hi = ev(ctx, "window.StoreCost.costOf('shopify-grow', %s)" % hi)
check('EN 6만달러 Grow가 Basic보다 저렴', grow_hi['total'] < basic_hi['total'], True)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, got, want in fails:
    print("FAIL: %s got=%r want=%r" % (name, got, want))
sys.exit(1 if fails else 0)
