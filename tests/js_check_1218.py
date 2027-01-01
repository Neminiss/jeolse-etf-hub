"""2026-12-18 발행분 계산 로직 검증 (QuickJS + 가짜 DOM).

자동차세 2기분·연납 18건, 상속세 20건, 영문 POD 원가 16건 = 54건.
"""
import json
import re
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]
EN = ROOT.parent / "neminiss.github.io"

DOM_STUB = """
var __v = {};
var __def = %s;
function __el(id) {
  if (!__v[id]) {
    __v[id] = { id: id, value: (__def[id] !== undefined ? __def[id] : ''), textContent: '', innerHTML: '',
      style: {}, checked: false, className: '',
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
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
    return [s for s in scripts if "ld+json" not in s and len(s.strip()) > 200][-1]


def context(js, defaults="{}"):
    ctx = quickjs.Context()
    ctx.eval(DOM_STUB % defaults)
    ctx.eval(js)
    return ctx


passes, fails = [], []


def check(name, got, want, tol=0.0):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passes if ok else fails).append((name, got, want))


def ev(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


# ---------- 자동차세 ----------
ct = context(inline_script(ROOT / "tools" / "car-tax" / "index.html"),
             "{kind:'ice',cc:'1998',use:'private','reg-year':'2026','reg-month':'1'}")


def car(kind, cc, business, ry, rm):
    return ev(ct, "window.CAR_TAX_TOOL.carTax({kind:'%s',cc:%d,business:%s,regYear:%d,regMonth:%d})"
              % (kind, cc, "true" if business else "false", ry, rm))


check("cc당 998cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(998,false)"), 80)
check("cc당 1000cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(1000,false)"), 80)
check("cc당 1001cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(1001,false)"), 140)
check("cc당 1600cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(1600,false)"), 140)
check("cc당 1601cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(1601,false)"), 200)
check("cc당 영업 1998cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(1998,true)"), 19)
check("cc당 영업 2600cc", ev(ct, "window.CAR_TAX_TOOL.ccRate(2600,true)"), 24)

check("1998cc 연세액", car("ice", 1998, False, 2026, 1)["annual"], 399600)
check("1998cc 교육세 포함", car("ice", 1998, False, 2026, 1)["annualTotal"], 519480)
check("1998cc 2기분 자동차세", car("ice", 1998, False, 2026, 1)["second"], 199800)
check("1600cc 경계", car("ice", 1600, False, 2026, 1)["annual"], 224000)
check("1601cc 경계", car("ice", 1601, False, 2026, 1)["annual"], 320200)
check("998cc 연세액", car("ice", 998, False, 2026, 1)["annual"], 79840)
check("998cc 교육세 포함", car("ice", 998, False, 2026, 1)["annualTotal"], 103792)

check("차령 3년차 경감 5%", ev(ct, "window.CAR_TAX_TOOL.ageFactor(3)"), 0.95, 1e-9)
check("차령 12년차 경감 50%", ev(ct, "window.CAR_TAX_TOOL.ageFactor(12)"), 0.5, 1e-9)
check("차령 20년차 50% 고정", ev(ct, "window.CAR_TAX_TOOL.ageFactor(20)"), 0.5, 1e-9)
check("차령 2년차 경감 없음", ev(ct, "window.CAR_TAX_TOOL.ageFactor(2)"), 1)
check("2019년 1월 등록 → 2026년 차령", ev(ct, "window.CAR_TAX_TOOL.carAge(2019,1,2026,1)"), 8)
check("2022년 9월 등록 1기분 차령", ev(ct, "window.CAR_TAX_TOOL.carAge(2022,9,2026,1)"), 4)
check("2022년 9월 등록 2기분 차령", ev(ct, "window.CAR_TAX_TOOL.carAge(2022,9,2026,2)"), 5)
check("1998cc 2019년 등록 연세액", car("ice", 1998, False, 2019, 1)["annual"], 279720)
check("전기차 비영업 연세액", car("ev", 0, False, 2026, 1)["annualTotal"], 130000)
check("전기차 영업 연세액", car("ev", 0, True, 2026, 1)["annualTotal"], 20000)
check("전기차 차령 경감 없음", car("ev", 0, False, 1995, 1)["annual"], 100000)
check("영업용 교육세 없음", car("ice", 1998, True, 2026, 1)["annualTotal"], 37962)
check("영업용 차령 경감 없음", car("ice", 1998, True, 2015, 1)["annual"], 37962)

check("연납 1월 공제", ev(ct, "window.CAR_TAX_TOOL.prepayDiscount(399600,'jan')"), 18283.07, 0.5)
check("연납 3월 공제", ev(ct, "window.CAR_TAX_TOOL.prepayDiscount(399600,'mar')"), 15053.42, 0.5)
check("연납 6월 공제", ev(ct, "window.CAR_TAX_TOOL.prepayDiscount(399600,'jun')"), 9990, 0.5)
check("연납 9월 공제", ev(ct, "window.CAR_TAX_TOOL.prepayDiscount(399600,'sep')"), 4995, 0.5)
check("연납 1월 실효 4.58%", ev(ct, "window.CAR_TAX_TOOL.prepayFactor('jan')"), 0.0458, 0.0001)

# ---------- 상속세 ----------
it = context(inline_script(ROOT / "tools" / "inheritance-tax" / "index.html"),
             "{estate:'200000',debt:'0',gift:'0','gift-tax':'0',finance:'0',children:'2',minors:'0','minor-age':'10',elders:'0','spouse-got':'',house:'0'}")
EOK = 100000000
MAN = 10000


def inherit(**kw):
    base = dict(estate=20 * EOK, debt=0, gift=0, giftTaxPaid=0, finance=0, children=2, minors=0,
                minorAge=10, elders=0, hasSpouse=True, spouseGot=0, house=0, skipGeneration=False)
    base.update(kw)
    args = ",".join("%s:%s" % (k, "true" if v is True else "false" if v is False else v) for k, v in base.items())
    return ev(it, "window.INHERIT_TOOL.compute({%s})" % args)


r = inherit()
check("20억 배우자+자녀2 공제", round(r["totalDed"] / MAN), 135714)
check("20억 배우자+자녀2 과세표준", round(r["taxBase"] / MAN), 64286)
check("20억 배우자+자녀2 산출세액", round(r["gross"] / MAN), 13286)
check("20억 배우자+자녀2 납부세액", round(r["finalTax"] / MAN), 12887)
check("20억 배우자공제", round(r["spouseDed"] / MAN), 85714)

r = inherit(children=1)
check("20억 배우자+자녀1 공제", round(r["totalDed"] / MAN), 170000)
check("20억 배우자+자녀1 납부세액", round(r["finalTax"] / MAN), 4850)

r = inherit(hasSpouse=False)
check("20억 자녀2만 공제", round(r["totalDed"] / MAN), 50000)
check("20억 자녀2만 납부세액", round(r["finalTax"] / MAN), 42680)

r = inherit(estate=10 * EOK)
check("10억 배우자+자녀2 세금 0", r["finalTax"], 0)
check("10억 배우자 최소 5억", round(r["spouseDed"] / MAN), 50000)

r = inherit(children=0)
check("배우자 단독 일괄공제 미적용", r["spouseOnly"], True)
check("배우자 단독 20억 세금 0", r["finalTax"], 0)

check("세율 1억", ev(it, "window.INHERIT_TOOL.grossTax(%d)" % (1 * EOK)), 10000000)
check("세율 5억", ev(it, "window.INHERIT_TOOL.grossTax(%d)" % (5 * EOK)), 90000000)
check("세율 10억", ev(it, "window.INHERIT_TOOL.grossTax(%d)" % (10 * EOK)), 240000000)
check("세율 30억", ev(it, "window.INHERIT_TOOL.grossTax(%d)" % (30 * EOK)), 1040000000)
check("세율 50억", ev(it, "window.INHERIT_TOOL.grossTax(%d)" % (50 * EOK)), 2040000000)

check("금융재산 1,500만 전액", ev(it, "window.INHERIT_TOOL.financeDeduction(15000000)"), 15000000)
# 상증세법 제22조 (2027-01-01 수정): 2,000만 초과 시 max(20%, 2,000만), 상한 2억
check("금융재산 5,000만 → max(20%, 2,000만)=2,000만", ev(it, "window.INHERIT_TOOL.financeDeduction(50000000)"), 20000000)
check("금융재산 3억 → 20%=6,000만", ev(it, "window.INHERIT_TOOL.financeDeduction(300000000)"), 60000000)
check("금융재산 10억 → 상한 2억", ev(it, "window.INHERIT_TOOL.financeDeduction(1000000000)"), 200000000)
check("배우자 지분 자녀2", ev(it, "window.INHERIT_TOOL.spouseShare(2)"), 3 / 7, 1e-9)
check("배우자 지분 자녀1", ev(it, "window.INHERIT_TOOL.spouseShare(1)"), 0.6, 1e-9)

r = inherit(house=10 * EOK)
check("동거주택 6억 한도", round(r["houseDed"] / MAN), 60000)

r = inherit(skipGeneration=True, estate=30 * EOK, children=1)
check("세대생략 할증 30%", round(r["surcharge"] / MAN), 4500)
check("세대생략 납부세액", round(r["finalTax"] / MAN), 18915)

r = inherit(gift=5 * EOK, giftTaxPaid=1 * EOK)
check("사전증여 합산 과세표준", round(r["taxBase"] / MAN), 114286)
check("증여세액공제 1억", round(r["giftCredit"] / MAN), 10000)

r = inherit(minors=2, minorAge=10)
check("미성년자공제 2명×9년", round(r["minorDed"] / MAN), 18000)

# ---------- 영문 POD ----------
pod = context(inline_script(EN / "en" / "tools" / "pod-cost" / "index.html"),
              "{platform:'etsy',provider:'printful',price:'27.99',shipCharge:'4.99',baseCost:'11.92',shipCost:'4.95',orders:'100',taxRate:'7',extras:'0',adCost:'0',targetMargin:'35'}")


def order(ch, **kw):
    p = ev(pod, "window.POD_TOOL.readParams()")
    p.update(kw)
    args = ",".join(
        "%s:%s" % (k, "true" if v is True else "false" if v is False else (('"%s"' % v) if isinstance(v, str) else v))
        for k, v in p.items())
    ev(pod, "0")
    pod.eval("var __p = {%s};" % args)
    return ev(pod, "window.POD_TOOL.orderOf('%s', __p)" % ch)


r = order("etsy")
check("Etsy 수수료", round(r["fees"], 2), 3.65, 0.01)
check("Etsy 건당 이익", round(r["profit"], 2), 12.46, 0.01)
check("Etsy 마진", round(r["margin"] * 100, 1), 37.8, 0.1)
check("Etsy 월 이익", round(r["monthly"], 0), 1246, 1)

r = order("etsy", offsite=True)
check("Offsite Ads 15%", round(r["offsite"], 2), 4.95, 0.01)
check("Offsite 후 이익", round(r["profit"], 2), 7.51, 0.01)

r = order("etsy", currency=True)
check("통화변환 2.5%", round(r["currency"], 2), 0.82, 0.01)

r = order("shopify-basic")
check("Shopify Basic 이익", round(r["profit"], 2), 14.40, 0.02)
check("Shopify 플랜 배분 0.39", round(r["plan"], 2), 0.39, 0.001)

r = order("none")
check("수수료 없음 이익", round(r["profit"], 2), 16.11, 0.01)

r = order("etsy", adCost=10)
check("광고 10달러 후 이익", round(r["profit"], 2), 2.46, 0.01)

price = float(pod.eval("(function(){var p=window.POD_TOOL.readParams();p.platform='etsy';p.offsite=false;p.currency=false;return window.POD_TOOL.priceForMargin('etsy',p,0.35);})()"))
check("35% 마진 필요가", round(price, 2), 26.41, 0.05)

r = order("etsy", price=19.99)
check("19.99 판매 이익", round(r["profit"], 2), 5.23, 0.02)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, got, want in fails:
    print("FAIL -", name, "got", got, "want", want)
raise SystemExit(1 if fails else 0)
