#!/usr/bin/env python3
"""2026-12-26 발행 3종 JS 계산 로직 검증 (QuickJS).

대상:
  KO ria-account (RIA 국내시장복귀계좌 양도세 절세·해외주식 22% 비교)
  JP gift-tax-2026 (贈与税 2026 暦年課税 vs 相続時精算課税)
  EN hsa-2026 (US HSA Contribution & Triple Tax Advantage 2026–2027)
"""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]  # deploy/
JEOLSE = ROOT / "jeolse-etf-hub" / "tools"
SITE = ROOT / "neminiss.github.io"

DOM_VALUES = r"""
var __values = %s;
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id,
      get value() { return __values[id] !== undefined ? String(__values[id]) : ''; },
      set value(v) { __values[id] = v; },
      checked: false,
      textContent: '', innerHTML: '', style: {}, className: '',
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return null; }
    };
  }
  return __store[id];
}
var document = { getElementById: function (id) { return __el(id); }, documentElement: __el('__root'), addEventListener: function(){} };
var window = { print: function(){}, addEventListener: function(){} };
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
"""


def load_js(path):
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
    inline = [s for s in scripts if "application/ld+json" not in s and len(s.strip()) > 500]
    if not inline:
        raise SystemExit(f"no inline script: {path}")
    return inline[-1]


def make_ctx(path, values=None):
    ctx = quickjs.Context()
    ctx.eval(DOM_VALUES % json.dumps(values or {}))
    ctx.eval(load_js(path))
    return ctx


passed, failed = [], []


def check(name, got, want, tol=0.01):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passed if ok else failed).append((name, got, want))


def j(ctx, expr):
    s = expr.strip()
    if not s.startswith("JSON.stringify"):
        s = "JSON.stringify(" + s + ")"
    got = ctx.eval(s)
    res = json.loads(got) if isinstance(got, str) else got
    if isinstance(res, str):
        try:
            res = json.loads(res)
        except ValueError:
            pass
    return res


# =====================================================================
# KO: ria-account
# =====================================================================
KO_VALS = {"period": "h3", "sale": "50000000", "gain": "15000000", "buy1": "0", "buy2": "0", "buy3": "0", "days": "180"}
ko = make_ctx(JEOLSE / "ria-account" / "index.html", KO_VALS)


def ko_calc(**over):
    q = dict(period="h3", sale=50000000, gain=15000000, buy1=0, buy2=0, buy3=0, days=180)
    q.update(over)
    return j(ko, "window.RIA.calc(%s)" % json.dumps(q))


check("ko PERIODS h1 rate", j(ko, "window.RIA.PERIODS.h1.rate"), 1.0, 1e-9)
check("ko PERIODS h2 rate", j(ko, "window.RIA.PERIODS.h2.rate"), 0.8, 1e-9)
check("ko PERIODS h3 rate", j(ko, "window.RIA.PERIODS.h3.rate"), 0.5, 1e-9)
check("ko PERIODS h1 weight", j(ko, "window.RIA.PERIODS.h1.weight"), 1.0, 1e-9)
check("ko PERIODS h2 weight", j(ko, "window.RIA.PERIODS.h2.weight"), 0.8, 1e-9)
check("ko PERIODS h3 weight", j(ko, "window.RIA.PERIODS.h3.weight"), 0.5, 1e-9)
check("ko LIMIT 5,000만", j(ko, "window.RIA.LIMIT"), 50000000)
check("ko BASE_DEDUCT 250만", j(ko, "window.RIA.BASE_DEDUCT"), 2500000)
check("ko RECAPTURE_RATE 0.20", j(ko, "window.RIA.RECAPTURE_RATE"), 0.20, 1e-9)
check("ko DAILY_RATE 0.00022", j(ko, "window.RIA.DAILY_RATE"), 0.00022, 1e-12)

t = j(ko, "window.RIA.taxOf(12500000)")
check("ko taxOf 1,250만 income 250만", t["income"], 2500000)
check("ko taxOf 1,250만 local 25만", t["local"], 250000)
check("ko taxOf 1,250만 total 275만", t["total"], 2750000)
t = j(ko, "window.RIA.taxOf(0)")
check("ko taxOf 0", t["total"], 0)
t = j(ko, "window.RIA.taxOf(2499999)")
check("ko taxOf 2,499,999 income floor", t["income"], 499999)
check("ko taxOf 2,499,999 local floor", t["local"], 49999)
check("ko taxOf 2,499,999 total", t["total"], 549998)

r = ko_calc()
check("ko 기본 공제율 50%", r["rate"], 0.5, 1e-9)
check("ko 기본 복귀가중치 50%", r["weight"], 0.5, 1e-9)
check("ko 기본 C 2,500만", r["C"], 25000000)
check("ko 기본 조정비율 1", r["ratio"], 1.0, 1e-9)
check("ko 기본 공제액 750만", r["deduction"], 7500000)
check("ko 기본 기본공제 한도 1,250만", r["cap"], 12500000)
check("ko 기본 cappedByBase False", r["cappedByBase"], False)
check("ko 기본 과세표준 500만", r["ria"]["taxable"], 5000000)
check("ko 기본 양도세 110만", r["ria"]["total"], 1100000)
check("ko 기본 일반 과세표준 1,250만", r["general"]["taxable"], 12500000)
check("ko 기본 일반 세액 275만", r["general"]["total"], 2750000)
check("ko 기본 절세액 165만", r["savings"], 1650000)
check("ko 기본 추징세액 150만", r["recaptureTax"], 1500000)
check("ko 기본 이자 59,400", r["recaptureInterest"], 59400)
check("ko 기본 추징 합계 1,559,400", r["recaptureTotal"], 1559400)

r = ko_calc(period="h1")
check("ko h1 공제액 기본공제 한도 1,250만 캡", r["deduction"], 12500000)
check("ko h1 cappedByBase True", r["cappedByBase"], True)
check("ko h1 과세표준 0", r["ria"]["taxable"], 0)
check("ko h1 납부세액 0", r["ria"]["total"], 0)
check("ko h1 절세액 275만", r["savings"], 2750000)

r = ko_calc(period="h2")
check("ko h2 공제액 1,200만", r["deduction"], 12000000)
check("ko h2 과세표준 50만", r["ria"]["taxable"], 500000)
check("ko h2 납부세액 11만", r["ria"]["total"], 110000)
check("ko h2 절세액 264만", r["savings"], 2640000)

r = ko_calc(buy1=10000000)
check("ko 순매수 1~5월 1,000만 조정비율 0.6", r["ratio"], 0.6, 1e-9)
check("ko 순매수 1~5월 공제액 450만", r["deduction"], 4500000)
check("ko 순매수 1~5월 과세표준 800만", r["ria"]["taxable"], 8000000)
check("ko 순매수 1~5월 납부세액 176만", r["ria"]["total"], 1760000)
check("ko 순매수 1~5월 절세액 99만", r["savings"], 990000)

r = ko_calc(buy2=10000000)
check("ko 순매수 6~7월 가중 800만", r["net"], 8000000)
check("ko 순매수 6~7월 조정비율 0.68", r["ratio"], 0.68, 1e-9)
check("ko 순매수 6~7월 공제액 510만", r["deduction"], 5100000)

r = ko_calc(period="h1", buy3=10000000)
check("ko h1 순매수 8~12월 가중 500만", r["net"], 5000000)
check("ko h1 순매수 조정비율 0.9", r["ratio"], 0.9, 1e-9)
check("ko h1 순매수 공제액 캡 1,250만", r["deduction"], 12500000)

r = ko_calc(buy1=30000000)
check("ko 순매수 C 이상 조정비율 0", r["ratio"], 0.0, 1e-9)
check("ko 순매수 C 이상 공제액 0", r["deduction"], 0)
check("ko 순매수 C 이상 납부세액 일반과 동일", r["ria"]["total"], 2750000)
check("ko 순매수 C 이상 절세액 0", r["savings"], 0)

r = ko_calc(buy1=-25000000)
check("ko 순매도(음수) 조정비율 1 상한", r["ratio"], 1.0, 1e-9)

r = ko_calc(sale=80000000, gain=24000000)
check("ko 한도 초과 overLimit", r["overLimit"], True)
check("ko 한도 초과 한도액 5,000만", r["eligibleSale"], 50000000)
check("ko 한도 초과 비율 0.625", r["scale"], 0.625, 1e-9)
check("ko 한도 초과 공제기준 1,500만", r["eligibleGain"], 15000000)
check("ko 한도 초과 공제액 750만", r["deduction"], 7500000)
check("ko 한도 초과 과세표준 1,400만", r["ria"]["taxable"], 14000000)
check("ko 한도 초과 납부세액 308만", r["ria"]["total"], 3080000)
check("ko 한도 초과 일반 세액 473만", r["general"]["total"], 4730000)
check("ko 한도 초과 절세액 165만", r["savings"], 1650000)

r = ko_calc(gain=0)
check("ko 양도차익 0 공제액 0", r["deduction"], 0)
check("ko 양도차익 0 세액 0", r["ria"]["total"], 0)

r = ko_calc(days=365)
check("ko 추징 365일 이자 120,450", r["recaptureInterest"], 120450)
check("ko 추징 365일 합계 1,620,450", r["recaptureTotal"], 1620450)

# render 동작 (기본값: h3·5,000만 매도·1,500만 차익·순매수 0·180일)
check("ko hero-value 1,100,000원", ko.eval("document.getElementById('hero-value').textContent"), "1,100,000원")
check("ko hero-sub RIA 미적용 2,750,000원", "RIA 미적용 2,750,000원" in ko.eval("document.getElementById('hero-sub').textContent"), True)
check("ko hero-sub 절세 1,650,000원", "절세 1,650,000원" in ko.eval("document.getElementById('hero-sub').textContent"), True)
check("ko badges 5개", ko.eval("document.getElementById('ria-badges').innerHTML").count('class="badge '), 5)
check("ko detail 19행", ko.eval("document.getElementById('detail-body').innerHTML").count("<tr"), 19)
check("ko period-body 5행", ko.eval("document.getElementById('period-body').innerHTML").count("<tr"), 5)
check("ko gain-body 5행", ko.eval("document.getElementById('gain-body').innerHTML").count("<tr"), 5)

KO2 = dict(KO_VALS)
KO2.update({"period": "h2", "buy1": "10000000"})
ko2 = make_ctx(JEOLSE / "ria-account" / "index.html", KO2)
# C = 5,000만 × 80% = 4,000만 → 조정비율 1 − 1,000만/4,000만 = 75%
# 공제액 = 1,500만 × 80% × 75% = 900만 → 과세표준 350만 → 70만 + 7만 = 77만
check("ko2 hero-value 770,000원", ko2.eval("document.getElementById('hero-value').textContent"), "770,000원")
check("ko2 조정비율 배지 75.0%", "조정비율 75.0%" in ko2.eval("document.getElementById('ria-badges').innerHTML"), True)

KO3 = dict(KO_VALS)
KO3.update({"sale": "80000000", "gain": "24000000"})
ko3 = make_ctx(JEOLSE / "ria-account" / "index.html", KO3)
check("ko3 한도 초과 배지", "납입한도 5,000만원 초과" in ko3.eval("document.getElementById('ria-badges').innerHTML"), True)
check("ko3 hero-value 3,080,000원", ko3.eval("document.getElementById('hero-value').textContent"), "3,080,000원")

# =====================================================================
# JP: gift-tax-2026
# =====================================================================
JP_VALS = {"gift": "10000000", "relation": "lineal", "ageAdult": "yes", "donor60": "yes", "usedSpecial": "0"}
jp = make_ctx(SITE / "jp" / "tools" / "gift-tax-2026" / "index.html", JP_VALS)


def jp_calc(**over):
    q = dict(gift=10000000, relation="lineal", ageAdult=True, donor60=True, usedSpecial=0)
    q.update(over)
    return j(jp, "window.GIFT.calc(%s)" % json.dumps(q))


check("jp BASE 110만", j(jp, "window.GIFT.BASE"), 1100000)
check("jp SPECIAL 2,500만", j(jp, "window.GIFT.SPECIAL"), 25000000)
check("jp RATE20 0.20", j(jp, "window.GIFT.RATE20"), 0.20, 1e-9)

b = j(jp, "window.GIFT.bracket(window.GIFT.TOKUREI, 8900000)")
check("jp 特例 890만 → 30%", b["rate"], 0.30, 1e-9)
check("jp 特例 890만 → 控除 90만", b["deduction"], 900000)
b = j(jp, "window.GIFT.bracket(window.GIFT.TOKUREI, 45000001)")
check("jp 特例 4,500만 초과 → 55%", b["rate"], 0.55, 1e-9)
check("jp 特例 4,500만 초과 → 控除 640만", b["deduction"], 6400000)
b = j(jp, "window.GIFT.bracket(window.GIFT.IPPAN, 8900000)")
check("jp 一般 890만 → 40%", b["rate"], 0.40, 1e-9)
check("jp 一般 890만 → 控除 125만", b["deduction"], 1250000)
b = j(jp, "window.GIFT.bracket(window.GIFT.IPPAN, 3000001)")
check("jp 一般 300만 초과 → 20%", b["rate"], 0.20, 1e-9)
check("jp 一般 300만 초과 → 控除 25만", b["deduction"], 250000)
b = j(jp, "window.GIFT.bracket(window.GIFT.IPPAN, 30000000)")
check("jp 一般 3,000만 → 50%", b["rate"], 0.50, 1e-9)
check("jp 一般 3,000만 → 控除 250만", b["deduction"], 2500000)
b = j(jp, "window.GIFT.bracket(window.GIFT.IPPAN, 30000001)")
check("jp 一般 3,000만 초과 → 55%", b["rate"], 0.55, 1e-9)
check("jp 一般 3,000만 초과 → 控除 400만", b["deduction"], 4000000)

k = j(jp, "window.GIFT.kei(10000000, true)")
check("jp 暦年 1,000만 特例 課税価格 890만", k["taxable"], 8900000)
check("jp 暦年 1,000만 特例 税率 30%", k["rate"], 0.30, 1e-9)
check("jp 暦年 1,000만 特例 贈与税 177만", k["tax"], 1770000)
k = j(jp, "window.GIFT.kei(10000000, false)")
check("jp 暦年 1,000만 一般 贈与税 231만", k["tax"], 2310000)
k = j(jp, "window.GIFT.kei(5000000, true)")
check("jp 暦年 500만 特例 48.5만", k["tax"], 485000)
k = j(jp, "window.GIFT.kei(5000000, false)")
check("jp 暦年 500만 一般 53만", k["tax"], 530000)
k = j(jp, "window.GIFT.kei(4600000, true)")
check("jp 暦年 460만 特例 42.5만", k["tax"], 425000)
k = j(jp, "window.GIFT.kei(4600000, false)")
check("jp 暦年 460만 一般 45만", k["tax"], 450000)
k = j(jp, "window.GIFT.kei(2000000, true)")
check("jp 暦年 200만 特例 9만", k["tax"], 90000)
k = j(jp, "window.GIFT.kei(1100000, true)")
check("jp 暦年 110만 課税価格 0", k["taxable"], 0)
check("jp 暦年 110만 贈与税 0", k["tax"], 0)
check("jp 暦年 110만 申告不要", k["required"], False)
k = j(jp, "window.GIFT.kei(1100001, true)")
check("jp 暦年 1,100,001엔 1,000엔 미만 절사 → 0", k["tax"], 0)

s = j(jp, "window.GIFT.sozoku(10000000, 0)")
check("jp 相続時精算 1,000만 贈与税 0", s["tax"], 0)
check("jp 相続時精算 1,000만 特別控除残 2,500만", s["remaining"], 25000000)
check("jp 相続時精算 1,000만 加算額 890만", s["addToEstate"], 8900000)
check("jp 相続時精算 1,000만 申告要 (110만 초과)", s["required"], True)
s = j(jp, "window.GIFT.sozoku(35000000, 0)")
check("jp 相続時精算 3,500만 課税価格 3,390만", s["taxable"], 33900000)
check("jp 相続時精算 3,500만 特別控除後 890만", s["afterSpecial"], 8900000)
check("jp 相続時精算 3,500만 贈与税 178만", s["tax"], 1780000)
s = j(jp, "window.GIFT.sozoku(30000000, 0)")
check("jp 相続時精算 3,000만 贈与税 78만", s["tax"], 780000)
s = j(jp, "window.GIFT.sozoku(10000000, 20000000)")
check("jp 相続時精算 사용 2,000만 → 잔액 500만", s["remaining"], 5000000)
check("jp 相続時精算 사용 2,000만 → 390만 과세 78만", s["tax"], 780000)
s = j(jp, "window.GIFT.sozoku(10000000, 25000000)")
check("jp 相続時精算 사용 2,500만 → 잔액 0", s["remaining"], 0)
check("jp 相続時精算 사용 2,500만 → 890만 과세 178만", s["tax"], 1780000)
s = j(jp, "window.GIFT.sozoku(1100000, 0)")
check("jp 相続時精算 110만 贈与税 0", s["tax"], 0)
check("jp 相続時精算 110만 加算額 0", s["addToEstate"], 0)
check("jp 相続時精算 110만 申告不要", s["required"], False)

r = jp_calc()
check("jp 기본 暦年課税 177만", r["kei"]["tax"], 1770000)
check("jp 기본 특례 여부", r["isTokurei"], True)
check("jp 기본 eligible True", r["eligible"], True)
check("jp 기본 相続時精算 0", r["sozoku"]["tax"], 0)
check("jp 기본 差額 177만", r["diff"], 1770000)

r = jp_calc(relation="other")
check("jp lineal 아님 → 一般税率", r["isTokurei"], False)
check("jp lineal 아님 → 暦年 231만", r["kei"]["tax"], 2310000)
check("jp lineal 아님 → 相続時精算 대상외", r["eligible"], False)
check("jp lineal 아님 → sozoku None", r["sozoku"], None)

r = jp_calc(ageAdult=False)
check("jp 18세 미만 → 一般税率", r["isTokurei"], False)
check("jp 18세 미만 → 相続時精算 대상외", r["eligible"], False)

r = jp_calc(donor60=False)
check("jp 60세 미만 → 特例税率 유지", r["isTokurei"], True)
check("jp 60세 미만 → 相続時精算 대상외", r["eligible"], False)
check("jp 60세 미만 → 暦年 177만", r["kei"]["tax"], 1770000)

r = jp_calc(gift=2000000)
check("jp 200만 暦年 9만", r["kei"]["tax"], 90000)
check("jp 200만 相続時精算 0", r["sozoku"]["tax"], 0)

r = jp_calc(gift=35000000)
check("jp 3,500만 暦年 特例 1,280만", r["kei"]["tax"], 12800000)
check("jp 3,500만 相続時精算 178만", r["sozoku"]["tax"], 1780000)
check("jp 3,500만 差額 1,102만", r["diff"], 11020000)

r = jp_calc(gift=30000000, usedSpecial=25000000)
check("jp 3,000만·한도 소진 暦年 1,035.5만", r["kei"]["tax"], 10355000)
check("jp 3,000만·한도 소진 相続時精算 578만", r["sozoku"]["tax"], 5780000)

# render 동작 (기본값: 1,000만·直系尊属·18세 이상·60세 이상·사용 0)
check("jp keiTax ¥1,770,000", jp.eval("document.getElementById('keiTax').textContent"), "¥1,770,000")
check("jp keiSub 相続時精算 ¥0", "相続時精算課税なら ¥0" in jp.eval("document.getElementById('keiSub').textContent"), True)
check("jp keiSub 加算額 ¥8,900,000", "相続財産への加算額 ¥8,900,000" in jp.eval("document.getElementById('keiSub').textContent"), True)
check("jp kpiTaxable ¥8,900,000", jp.eval("document.getElementById('kpiTaxable').textContent"), "¥8,900,000")
check("jp kpiRate 30%（特例税率）", jp.eval("document.getElementById('kpiRate').textContent"), "30%（特例税率）")
check("jp kpiSozoku ¥0", jp.eval("document.getElementById('kpiSozoku').textContent"), "¥0")
check("jp kpiAdd ¥8,900,000", jp.eval("document.getElementById('kpiAdd').textContent"), "¥8,900,000")
check("jp giftBody 10행", jp.eval("document.getElementById('giftBody').innerHTML").count("<tr"), 10)
check("jp verdict good", "verdict good" in jp.eval("document.getElementById('verdict').className"), True)
check("jp verdict 177만 문구", "¥1,770,000" in jp.eval("document.getElementById('verdict').innerHTML"), True)

JP2 = dict(JP_VALS)
JP2.update({"gift": "2000000", "relation": "other"})
jp2 = make_ctx(SITE / "jp" / "tools" / "gift-tax-2026" / "index.html", JP2)
check("jp2 200만 一般 keiTax ¥90,000", jp2.eval("document.getElementById('keiTax').textContent"), "¥90,000")
check("jp2 相続時精算 대상외 verdict bad", "verdict bad" in jp2.eval("document.getElementById('verdict').className"), True)
check("jp2 kpiSozoku 対象外", jp2.eval("document.getElementById('kpiSozoku').textContent"), "対象外")

JP3 = dict(JP_VALS)
JP3.update({"gift": "35000000"})
jp3 = make_ctx(SITE / "jp" / "tools" / "gift-tax-2026" / "index.html", JP3)
check("jp3 3,500만 keiTax ¥12,800,000", jp3.eval("document.getElementById('keiTax').textContent"), "¥12,800,000")
check("jp3 kpiSozoku ¥1,780,000", jp3.eval("document.getElementById('kpiSozoku').textContent"), "¥1,780,000")

JP4 = dict(JP_VALS)
JP4.update({"donor60": "no"})
jp4 = make_ctx(SITE / "jp" / "tools" / "gift-tax-2026" / "index.html", JP4)
check("jp4 60세 미만 keiTax ¥1,770,000", jp4.eval("document.getElementById('keiTax').textContent"), "¥1,770,000")
check("jp4 60세 미만 verdict bad", "verdict bad" in jp4.eval("document.getElementById('verdict').className"), True)

# =====================================================================
# EN: hsa-2026
# =====================================================================
EN_VALS = {
    "year": "2027", "coverage": "self", "age": "40", "contribution": "4500", "employer": "0", "fica": "yes",
    "fedRate": "22", "stateRate": "5", "deductible": "1750", "oopMax": "8700", "balance": "5000",
    "returnRate": "7", "retireAge": "65", "retireRate": "22", "ltcgRate": "15",
}
en = make_ctx(SITE / "en" / "tools" / "hsa-2026" / "index.html", EN_VALS)


def hsa_limit(year, coverage, age):
    return j(en, "window.HSA.limitFor(%d, '%s', %d)" % (year, coverage, age))


L = hsa_limit(2026, "self", 40)
check("en 2026 self limit 4,400", L["base"], 4400)
check("en 2026 self catch-up 0", L["catchUp"], 0)
check("en 2026 self total 4,400", L["total"], 4400)
check("en 2026 self min deductible 1,700", L["minDeductible"], 1700)
check("en 2026 self oop max 8,500", L["oopMax"], 8500)
L = hsa_limit(2026, "family", 60)
check("en 2026 family 8,750", L["base"], 8750)
check("en 2026 family 60세 catch-up 1,000", L["catchUp"], 1000)
check("en 2026 family total 9,750", L["total"], 9750)
check("en 2026 family min deductible 3,400", L["minDeductible"], 3400)
check("en 2026 family oop max 17,000", L["oopMax"], 17000)
L = hsa_limit(2027, "self", 40)
check("en 2027 self 4,500", L["base"], 4500)
check("en 2027 self total 4,500", L["total"], 4500)
check("en 2027 self min deductible 1,750", L["minDeductible"], 1750)
check("en 2027 self oop max 8,700", L["oopMax"], 8700)
L = hsa_limit(2027, "family", 55)
check("en 2027 family 9,000", L["base"], 9000)
check("en 2027 family 55세 catch-up 1,000", L["catchUp"], 1000)
check("en 2027 family total 10,000", L["total"], 10000)
check("en 2027 family min deductible 3,500", L["minDeductible"], 3500)
check("en 2027 family oop max 17,400", L["oopMax"], 17400)
L = hsa_limit(2026, "self", 54)
check("en 2026 self 54세 catch-up 0", L["catchUp"], 0)
L = hsa_limit(2026, "self", 55)
check("en 2026 self 55세 catch-up 1,000", L["total"], 5400)

h = j(en, "window.HSA.hdhpCheck(2027, 'self', 1750, 8700)")
check("en HDHP 2027 self 경계 qualifies", h["qualifies"], True)
h = j(en, "window.HSA.hdhpCheck(2027, 'self', 1700, 8700)")
check("en HDHP 2027 self deductible 부족", h["dedOk"], False)
h = j(en, "window.HSA.hdhpCheck(2027, 'self', 1750, 8800)")
check("en HDHP 2027 self oop 초과", h["oopOk"], False)
h = j(en, "window.HSA.hdhpCheck(2026, 'self', 1700, 8500)")
check("en HDHP 2026 self 경계 qualifies", h["qualifies"], True)
h = j(en, "window.HSA.hdhpCheck(2027, 'family', 3500, 17400)")
check("en HDHP 2027 family 경계 qualifies", h["qualifies"], True)

ts = j(en, "window.HSA.taxSavings(4500, 0.22, 0.05, true)")
check("en 세액절감 fed 990", ts["fed"], 990, 1e-6)
check("en 세액절감 state 225", ts["state"], 225, 1e-6)
check("en 세액절감 fica 344.25", ts["fica"], 344.25, 1e-6)
check("en 세액절감 total 1,559.25", ts["total"], 1559.25, 1e-6)
check("en 세액절감 rate 34.65%", ts["rate"], 0.3465, 1e-9)
ts = j(en, "window.HSA.taxSavings(3000, 0.22, 0.05, false)")
check("en 세액절감 fica 없음 total 810", ts["total"], 810, 1e-6)
check("en 세액절감 fica 없음 rate 27%", ts["rate"], 0.27, 1e-9)

check("en fv(5000,4500,7%,25) 311,757.83", j(en, "window.HSA.fv(5000, 4500, 0.07, 25)"), 311757.83, 0.01)
check("en fv(0,4500,7%,25) 284,620.67", j(en, "window.HSA.fv(0, 4500, 0.07, 25)"), 284620.67, 0.01)


def en_calc(**over):
    q = dict(year=2027, coverage="self", age=40, contribution=4500, employer=0, fica=True, fedRate=0.22,
             stateRate=0.05, deductible=1750, oopMax=8700, balance=5000, returnRate=0.07, retireAge=65,
             retireRate=0.22, ltcgRate=0.15)
    q.update(over)
    return j(en, "window.HSA.calc(%s)" % json.dumps(q))


r = en_calc()
check("en 기본 limit 4,500", r["limit"]["total"], 4500)
check("en 기본 allowed 4,500", r["allowed"], 4500)
check("en 기본 annual 4,500", r["annual"], 4500)
check("en 기본 savings 1,559.25", r["savings"]["total"], 1559.25, 1e-6)
check("en 기본 excess 0", r["excess"], 0)
check("en 기본 room 4,500", r["room"], 4500)
check("en 기본 hdhp qualifies", r["hdhp"]["qualifies"], True)
p = r["projection"]
check("en 기본 years 25", p["years"], 25)
check("en 기본 hsa 311,757.83", p["hsa"], 311757.83, 0.01)
check("en 기본 taxable 160,211.29", p["taxable"], 160211.29, 0.01)
check("en 기본 trad 284,620.67", p["trad"], 284620.67, 0.01)
check("en 기본 hsaNonMedical 243,171.11", p["hsaNonMedical"], 243171.11, 0.01)
check("en 기본 advantage 151,546.54", p["advantage"], 151546.54, 0.01)
check("en 기본 rows 25", len(p["rows"]), 25)
check("en 기본 rows[0] age 41 hsa 9,850", p["rows"][0]["hsa"], 9850, 1e-6)
check("en 기본 rows[-1] age 65", p["rows"][-1]["age"], 65)

r = en_calc(employer=1500, contribution=4500)
check("en employer 1,500 → room 3,000", r["room"], 3000)
check("en employer 1,500 → excess 1,500", r["excess"], 1500)
check("en employer 1,500 → excise 90", r["exciseTax"], 90, 1e-6)
check("en employer 1,500 → allowed 3,000", r["allowed"], 3000)
check("en employer 1,500 → annual 4,500", r["annual"], 4500)
check("en employer 1,500 → savings 1,039.50", r["savings"]["total"], 1039.5, 1e-6)

r = en_calc(year=2026, coverage="self", age=55, contribution=5400)
check("en 2026 self 55세 limit 5,400", r["limit"]["total"], 5400)
check("en 2026 self 55세 allowed 5,400", r["allowed"], 5400)
check("en 2026 self 55세 excess 0", r["excess"], 0)

r = en_calc(coverage="family", age=60, contribution=10000, deductible=3500, oopMax=17400)
check("en 2027 family 60세 limit 10,000", r["limit"]["total"], 10000)
check("en 2027 family 60세 allowed 10,000", r["allowed"], 10000)
check("en 2027 family 60세 hdhp qualifies", r["hdhp"]["qualifies"], True)
check("en 2027 family 60세 savings 3,465", r["savings"]["total"], 3465, 1e-6)

r = en_calc(contribution=2000)
check("en 2,000 납입 allowed 2,000", r["allowed"], 2000)
check("en 2,000 납입 savings 693", r["savings"]["total"], 693, 1e-6)
check("en 2,000 납입 annual 2,000", r["annual"], 2000)

r = en_calc(deductible=1000)
check("en deductible 1,000 → HDHP fail", r["hdhp"]["qualifies"], False)
check("en deductible 1,000 → dedOk False", r["hdhp"]["dedOk"], False)

r = en_calc(fica=False)
check("en fica 없음 savings 1,215", r["savings"]["total"], 1215, 1e-6)

r = en_calc(age=65)
check("en 65세 years 0", r["projection"]["years"], 0)
check("en 65세 hsa = balance 5,000", r["projection"]["hsa"], 5000, 1e-6)

# render 동작 (기본값: 2027·self·40세·4,500·0/0/7.65%·22/5%·HDHP 1,750/8,700·잔액 5,000·7%·65세·22/15%)
check("en finalBalance $311,758", en.eval("document.getElementById('finalBalance').textContent"), "$311,758")
check("en finalSub taxable $160,211", "taxable brokerage from the same pay: $160,211" in en.eval("document.getElementById('finalSub').textContent"), True)
check("en finalSub advantage +$151,547", "+$151,547" in en.eval("document.getElementById('finalSub').textContent"), True)
check("en limitValue $4,500", en.eval("document.getElementById('limitValue').textContent"), "$4,500")
check("en limitNote Rev. Proc. 2026-24", "Rev. Proc. 2026-24" in en.eval("document.getElementById('limitNote').textContent"), True)
check("en savingsValue $1,559", en.eval("document.getElementById('savingsValue').textContent"), "$1,559")
check("en savingsNote 34.65%", "34.65% subsidy" in en.eval("document.getElementById('savingsNote').textContent"), True)
check("en hdhpValue HDHP ✓", en.eval("document.getElementById('hdhpValue').textContent"), "HDHP ✓")
check("en roomValue $0", en.eval("document.getElementById('roomValue').textContent"), "$0")
check("en growthBody 25행", en.eval("document.getElementById('growthBody').innerHTML").count("<tr"), 25)
check("en scenarioBody 6행", en.eval("document.getElementById('scenarioBody').innerHTML").count("<tr"), 6)
check("en scenario family 행 No + $569,241", "No" in en.eval("document.getElementById('scenarioBody').innerHTML") and "$569,241" in en.eval("document.getElementById('scenarioBody').innerHTML"), True)
check("en verdict good", "verdict good" in en.eval("document.getElementById('verdict').className"), True)
check("en verdict $1,559 문구", "$1,559" in en.eval("document.getElementById('verdict').innerHTML"), True)

EN2 = dict(EN_VALS)
EN2.update({"year": "2026", "coverage": "family", "age": "56", "contribution": "10000", "employer": "500",
            "deductible": "3500", "oopMax": "17000"})
en2 = make_ctx(SITE / "en" / "tools" / "hsa-2026" / "index.html", EN2)
check("en2 2026 family 56세 limitValue $9,750", en2.eval("document.getElementById('limitValue').textContent"), "$9,750")
check("en2 limitNote Rev. Proc. 2025-19", "Rev. Proc. 2025-19" in en2.eval("document.getElementById('limitNote').textContent"), True)
check("en2 roomValue -$750", en2.eval("document.getElementById('roomValue').textContent"), "-$750")
check("en2 roomNote 6% excise $45", "$45 a year" in en2.eval("document.getElementById('roomNote').textContent"), True)
check("en2 hdhpValue HDHP ✓", en2.eval("document.getElementById('hdhpValue').textContent"), "HDHP ✓")
check("en2 verdict warn", "verdict warn" in en2.eval("document.getElementById('verdict').className"), True)

EN2B = dict(EN_VALS)
EN2B.update({"year": "2026", "coverage": "family", "deductible": "3500", "oopMax": "17400"})
en2b = make_ctx(SITE / "en" / "tools" / "hsa-2026" / "index.html", EN2B)
check("en2b 2026 family OOP 17,400 → Not HDHP", en2b.eval("document.getElementById('hdhpValue').textContent"), "Not HDHP")
check("en2b verdict bad", "verdict bad" in en2b.eval("document.getElementById('verdict').className"), True)

EN3 = dict(EN_VALS)
EN3.update({"deductible": "1000"})
en3 = make_ctx(SITE / "en" / "tools" / "hsa-2026" / "index.html", EN3)
check("en3 hdhpValue Not HDHP", en3.eval("document.getElementById('hdhpValue').textContent"), "Not HDHP")
check("en3 verdict bad", "verdict bad" in en3.eval("document.getElementById('verdict').className"), True)

EN4 = dict(EN_VALS)
EN4.update({"year": "2026", "age": "56", "contribution": "5400"})
en4 = make_ctx(SITE / "en" / "tools" / "hsa-2026" / "index.html", EN4)
check("en4 2026 56세 limitValue $5,400", en4.eval("document.getElementById('limitValue').textContent"), "$5,400")
check("en4 limitNote catch-up", "+ $1,000 catch-up (55+)" in en4.eval("document.getElementById('limitNote').textContent"), True)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
