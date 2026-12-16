"""2026-12-16 발행분 계산 로직 검증 (QuickJS + 가짜 DOM).

국민연금 11건, 자동차보험 14건, Etsy 8건.
"""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]
EN_ROOT = ROOT.parent / 'neminiss.github.io'

DOM_STUB = """
var __v = {};
function __el(id) {
  if (!__v[id]) {
    __v[id] = { id: id, value: '', textContent: '', innerHTML: '', style: {}, checked: false,
      classList: { add: function(){}, remove: function(){}, toggle: function(){}, contains: function(){ return false; } },
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return '0'; } };
  }
  return __v[id];
}
var document = { getElementById: function(i){ return __el(i); }, documentElement: __el('__root'),
  addEventListener: function(){}, querySelectorAll: function(){ return []; } };
var window = {};
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
"""


def inline_script(path):
    html = path.read_text(encoding='utf-8')
    scripts = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', html, re.S)
    return [s for s in scripts if 'ld+json' not in s and len(s.strip()) > 200][-1]


def context(js):
    ctx = quickjs.Context()
    ctx.eval(DOM_STUB)
    ctx.eval(js)
    return ctx


passes = []
fails = []


def check(name, got, want, tol=0.0):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) else got == want
    (passes if ok else fails).append((name, got, want))


# ---------- 국민연금 ----------
np_ctx = context(inline_script(ROOT / 'tools' / 'national-pension' / 'index.html'))
probe = """
(function(){
  var T = window.NP_TOOL;
  return JSON.stringify({
    c1988: T.eraConstant(1990).c, w1988: T.eraConstant(1990).w,
    c2003: T.eraConstant(2003).c,
    c2010: T.eraConstant(2010).c,
    c2026: T.eraConstant(2026).c,
    age1950: T.claimAge(1950), age1955: T.claimAge(1955), age1962: T.claimAge(1962),
    age1967: T.claimAge(1967), age1975: T.claimAge(1975),
    r119: T.payoutRate(119), r120: T.payoutRate(120), r180: T.payoutRate(180),
    r240: T.payoutRate(240), r480: T.payoutRate(480),
    basic240: T.basicAnnual(240, 2026, 3193511),
    basic480: T.basicAnnual(480, 2026, 3193511),
    mEarly: T.monthlyFor(686605, 25550, -5, 3000000),
    mDefer: T.monthlyFor(686605, 0, 5, 3000000),
    beEarly5: T.breakEvenAge(-5, 686605, 0, 65, 3000000),
    beDefer5: T.breakEvenAge(5, 686605, 0, 65, 3000000)
  });
})()
"""
d = json.loads(np_ctx.eval(probe))
check('국민연금 1988~1998 상수', d['c1988'], 2.4)
check('국민연금 1988~1998 B 가중', d['w1988'], 0.75)
check('국민연금 1999~2007 상수', d['c2003'], 1.8)
check('국민연금 2010 상수(1.47)', round(d['c2010'], 4), 1.47)
check('국민연금 2026 상수', d['c2026'], 1.29)
check('수급연령 1950년생', d['age1950'], 60)
check('수급연령 1955년생', d['age1955'], 61)
check('수급연령 1962년생', d['age1962'], 63)
check('수급연령 1967년생', d['age1967'], 64)
check('수급연령 1975년생', d['age1975'], 65)
check('지급률 119개월 없음', d['r119'], 0)
check('지급률 120개월 50%', d['r120'], 0.5)
check('지급률 180개월 75%', d['r180'], 0.75)
check('지급률 240개월 100%', d['r240'], 1)
check('지급률 480개월 상한 100%', d['r480'], 1)
# 1.29 x (A+B) = 8,239,258.38
check('기본연금액 20년(2026 가입)', round(d['basic240'], 2), round(1.29 * 3193511 * 2, 2), 0.01)
# 40년: x2 가산 → 16,478,516.76
check('기본연금액 40년(2026 가입)', round(d['basic480'], 2), round(1.29 * 3193511 * 2 * 2, 2), 0.01)
check('조기 5년 월액(부양가족 포함)', d['mEarly'], 506170)
check('연기 5년 월액', d['mDefer'], round(686605 * 1.36 / 10) * 10, 5)
check('조기 5년 손익분기 76~78세', 1 if 76 <= d['beEarly5'] <= 78.5 else 0, 1)
check('연기 5년 손익분기 83~85세', 1 if 83 <= d['beDefer5'] <= 85 else 0, 1)

# ---------- 자동차보험 ----------
ci_ctx = context(inline_script(ROOT / 'tools' / 'car-insurance' / 'index.html'))
probe = """
(function(){
  var T = window.CI_TOOL, R = T.rateFor;
  return JSON.stringify({
    s1000: R(T.SAMSUNG.g, 1000), s1001: R(T.SAMSUNG.g, 1001), s12000: R(T.SAMSUNG.g, 12000),
    s15000: R(T.SAMSUNG.g, 15000), s15001: R(T.SAMSUNG.g, 15001),
    se1000: R(T.SAMSUNG.e, 1000),
    db1000: R(T.DB, 1000), db1001: R(T.DB, 1001), db7500: R(T.DB, 7500),
    db15000: R(T.DB, 15000), db15001: R(T.DB, 15001),
    hPhoto3000: R(T.HYUNDAI.photo, 3000), hConn18000: R(T.HYUNDAI.connected, 18000),
    h18001: R(T.HYUNDAI.photo, 18001),
    kb1000: R(T.KB.g.photo, 1000), kb4001: R(T.KB.g.photo, 4001),
    kbConn12000: R(T.KB.g.connected, 12000), kbEvConn1000: R(T.KB.e.connected, 1000)
  });
})()
"""
d = json.loads(ci_ctx.eval(probe))
check('삼성 1,000km', d['s1000'], 40)
check('삼성 1,001km', d['s1001'], 34)
check('삼성 12,000km', d['s12000'], 5)
check('삼성 15,000km', d['s15000'], 1)
check('삼성 15,001km', d['s15001'], 0)
check('삼성 전기 1,000km', d['se1000'], 42)
check('DB 1,000km', d['db1000'], 41.8)
check('DB 1,001km(500km 구간)', d['db1001'], 35.2)
check('DB 7,500km', d['db7500'], 18.4)
check('DB 15,000km', d['db15000'], 3.2)
check('DB 15,001km', d['db15001'], 0)
check('현대 사진 3,000km', d['hPhoto3000'], 36.3)
check('현대 커넥티드 18,000km', d['hConn18000'], 3.4)
check('현대 18,001km', d['h18001'], 0)
check('KB 사진 1,000km(2,000 구간)', d['kb1000'], 35.3)
check('KB 사진 4,001km(5,000 구간)', d['kb4001'], 26.5)
check('KB 커넥티드 12,000km', d['kbConn12000'], 13.0)
check('KB 전기 커넥티드 1,000km', d['kbEvConn1000'], 39.5)

# ---------- Etsy ----------
etsy_ctx = quickjs.Context()
etsy_ctx.eval(DOM_STUB)
etsy_ctx.eval((EN_ROOT / 'en' / 'tools' / 'etsy-fees' / 'calc.js').read_text(encoding='utf-8'))
probe = """
(function(){
  var A = window.EtsyFees;
  var p = JSON.parse(JSON.stringify(A.DEFAULTS));
  var f = A.fees(p);
  var c = A.compare(p);
  return JSON.stringify({
    itemPlusShip: f.itemPlusShip, transaction: f.transaction, processing: f.processing,
    offsite: f.offsite, total: f.total, net: f.net, take: f.takeRate,
    shopifyPer: A.platformFee(A.PLATFORMS[1], p), gumroadPer: A.platformFee(A.PLATFORMS[2], p),
    beShopify: A.breakEvenOrders('shopify', p),
    priceNet10: A.priceForNet(10, p),
    biggerOffsite: A.fees({price:32,shipCharged:4,shipCost:5,cogs:9,taxRate:7,offsiteShare:100,bigShop:true,currency:false,monthlyOrders:120,targetProfit:10}).offsite
  });
})()
"""
d = json.loads(etsy_ctx.eval(probe))
check('Etsy 주문액(36)', d['itemPlusShip'], 36)
check('Etsy 거래수수료 6.5%', round(d['transaction'], 4), 2.34, 0.001)
check('Etsy 결제수수료 3%+$0.25', round(d['processing'], 4), round(36 * 1.07 * 0.03 + 0.25, 4), 0.001)
check('Etsy Offsite 기대값(20%)', round(d['offsite'], 4), round(36 * 0.15 * 0.2, 4), 0.001)
check('Etsy 총수수료', round(d['total'], 4), round(0.2 + 2.34 + 36 * 1.07 * 0.03 + 0.25 + 1.08, 4), 0.001)
check('Etsy 순이익', round(d['net'], 4), round(36 - 5 - 9 - d['total'], 4), 0.001)
check('Etsy 실효 수수료율 14%', 1 if 0.13 < d['take'] < 0.15 else 0, 1)
check('Shopify 건당 수수료', round(d['shopifyPer'], 4), round((36 + 36 * 0.07) * 0.029 + 0.3, 4), 0.001)
check('Gumroad 건당 수수료', round(d['gumroadPer'], 4), round(36 * 0.129 + 0.8, 4), 0.001)
check('Shopify 손익분기 10~12건', 1 if 10 <= d['beShopify'] <= 12 else 0, 1)
check('목표 순이익 $10 가격 24달러', 1 if 23.5 <= d['priceNet10'] <= 24.5 else 0, 1)
check('12% 상한 적용 Offsite', round(d['biggerOffsite'], 4), round(36 * 0.12, 4), 0.001)

for name, got, want in passes:
    print(f'  ✓ {name}: {got}')
for name, got, want in fails:
    print(f'  ✗ {name}: got {got}, want {want}')
print(f'\n{len(passes)} passed, {len(fails)} failed')
sys.exit(1 if fails else 0)
