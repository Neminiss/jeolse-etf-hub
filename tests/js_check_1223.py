#!/usr/bin/env python3
"""2026-12-23 발행 3종 JS 계산 로직 검증 (QuickJS).

대상: KO rent-vs-buy(매수 vs 전세·월세), EN 401k-retirement(미국 401k), JP medical-deduction-2026(일본 의료비공제).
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
# KO: rent-vs-buy
# =====================================================================
KO_VALS = {
    "price": "70000", "cash": "25000", "term": "30", "houses": "1", "adjusted": "no", "small": "no",
    "rate": "5.00", "hold-tax": "0.20", "admin-buy": "18",
    "jeonse": "45000", "j-ratio": "80", "j-rate": "4.50", "admin-j": "12",
    "w-deposit": "5000", "rent": "130", "admin-w": "12", "salary": "5000",
    "growth": "3.0", "ret": "3.5", "years": "5",
}
ko = make_ctx(JEOLSE / "rent-vs-buy" / "index.html", KO_VALS)

# 취득세 표준세율 구간
a = j(ko, "window.RVB.acquisitionTax(600000000,1,false,false)")
check("ko acq 6억 rate", a["rate"], 0.01)
check("ko acq 6억 total", a["total"], 6000000 + 600000 + 1200000)
a = j(ko, "window.RVB.acquisitionTax(700000000,1,false,false)")
check("ko acq 7억 rate", a["rate"], (700000000 * 2 / 300000000 - 3) / 100)
check("ko acq 7억 acq", a["acq"], 11666667)
check("ko acq 7억 total", a["total"], 11666667 + 1166667 + 1400000)
a = j(ko, "window.RVB.acquisitionTax(900000000,1,false,false)")
check("ko acq 9억 rate", a["rate"], 0.03)
check("ko acq 9억 total", a["total"], 27000000 + 2700000 + 1800000)
a = j(ko, "window.RVB.acquisitionTax(700000000,2,true,false)")
check("ko acq 조정 2주택 rate", a["rate"], 0.08)
check("ko acq 조정 2주택 total", a["total"], 56000000 + 2800000 + 4200000)
a = j(ko, "window.RVB.acquisitionTax(700000000,3,false,false)")
check("ko acq 3주택 rate", a["rate"], 0.12)
check("ko acq 3주택 total", a["total"], 84000000 + 2800000 + 7000000)
a = j(ko, "window.RVB.acquisitionTax(700000000,1,false,true)")
check("ko acq 85㎡ 이하 farm 0", a["farmTax"], 0)
a = j(ko, "window.RVB.acquisitionTax(500000000,2,true,false)")
check("ko acq 5억 조정 2주택 총액", a["total"], 40000000 + 2000000 + 3000000)
a = j(ko, "window.RVB.acquisitionTax(700000000,2,false,false)")
check("ko acq 비조정 2주택은 표준세율", a["rate"], (700000000 * 2 / 300000000 - 3) / 100)

# 중개수수료
b = j(ko, "window.RVB.brokerFee(700000000)")
check("ko broker 7억 rate", b["rate"], 0.004)
check("ko broker 7억 total", b["total"], 3080000)
b = j(ko, "window.RVB.brokerFee(500000000)")
check("ko broker 5억 total", b["total"], 2200000)
b = j(ko, "window.RVB.brokerFee(1000000000)")
check("ko broker 10억 total", b["total"], 5500000)
b = j(ko, "window.RVB.brokerFee(40000000)")
check("ko broker 4천만 base 0.6%", b["base"], 240000)
check("ko broker 4천만 total", b["total"], 264000)
b = j(ko, "window.RVB.brokerFee(1600000000)")
check("ko broker 16억 total", b["total"], 12320000)
b = j(ko, "window.RVB.brokerFee(120000000)")
check("ko broker 1.2억 rate", b["rate"], 0.005)
check("ko broker 1.2억 total", b["total"], 660000)
b = j(ko, "window.RVB.brokerFee(0)")
check("ko broker 0", b["total"], 0)

# 원리금균등
check("ko pmt 4억 5% 30y", ko.eval("window.RVB.monthlyPI(400000000,5.0,30)"), 2147286.492, 0.01)
check("ko pmt 1.2억 4.5% 30y", ko.eval("window.RVB.monthlyPI(120000000,4.5,30)"), 608022.372, 0.01)
check("ko pmt 0", ko.eval("window.RVB.monthlyPI(0,5.0,30)"), 0)
check("ko pmt 0%", ko.eval("window.RVB.monthlyPI(120000000,0,30)"), 120000000 / 360, 0.01)

# 월세 세액공제
c = j(ko, "window.RVB.rentCredit(5000,1300000)")
check("ko 월세공제 17%", c["rate"], 0.17)
check("ko 월세공제 한도", c["base"], 10000000)
check("ko 월세공제 연간", c["annual"], 1870000, 0.01)
c = j(ko, "window.RVB.rentCredit(6000,1300000)")
check("ko 월세공제 15%", c["rate"], 0.15)
check("ko 월세공제 15% 연간", c["annual"], 1650000, 0.01)
c = j(ko, "window.RVB.rentCredit(9000,1300000)")
check("ko 월세공제 소득초과", c["annual"], 0)
c = j(ko, "window.RVB.rentCredit(5500,600000)")
check("ko 월세공제 720만×17%×1.1", c["annual"], 1346400, 0.01)
c = j(ko, "window.RVB.rentCredit(5501,600000)")
check("ko 월세공제 5,500만 초과는 15%", c["rate"], 0.15)

# 기본 시리즈
s = j(ko, "(function(){var p=window.RVB.readForm(); var s=window.RVB.series(p,30); var b=s.buy[4], j2=s.jeonse[4], w=s.wolse[4]; return JSON.stringify({upfront:s.upfront, downCash:s.downCash, loan:s.loan, pay:s.monthlyPay, interest5:b.cumInterest, principal5:b.cumPrincipal, hold5:b.cumHold, admin5:b.cumAdmin, houseVal:b.houseVal, sellFee:b.sellFee, bal:b.bal, buy5:Math.round(b.net), jeonse5:Math.round(j2.net), wolse5:Math.round(w.net), jint:s.jMonthlyInterest, jself:s.jSelf, credit:s.credit.annual, buy10:Math.round(s.buy[9].net), jeonse10:Math.round(s.jeonse[9].net), wolse10:Math.round(s.wolse[9].net)});})()")
check("ko default upfront", s["upfront"], 17313334)
check("ko default downCash", s["downCash"], 232686666)
check("ko default loan", s["loan"], 467313334)
check("ko default pay", s["pay"], 2508639.024, 0.01)
check("ko default 5y interest", s["interest5"], 112332916.92, 1)
check("ko default 5y principal", s["principal5"], 38185424.52, 1)
check("ko default 5y 보유세", s["hold5"], 7000000, 1)
check("ko default 5y 관리비", s["admin5"], 10800000, 1)
check("ko default house 5y", s["houseVal"], 811491852.01, 1)
check("ko default sellFee", s["sellFee"], 3570564, 1)
check("ko default bal", s["bal"], 429127909.48, 1)
check("ko default buy5", s["buy5"], 195140920, 2)
check("ko default jeonse5", s["jeonse5"], 184315667, 2)
check("ko default wolse5", s["wolse5"], 205428488, 2)
check("ko default jeonse monthly interest", s["jint"], 1350000, 0.01)
check("ko default jeonse self", s["jself"], 90000000)
check("ko default buy10", s["buy10"], 153073036, 2)
check("ko default wolse10", s["wolse10"], 152346366, 2)
check("ko default break-even", ko.eval("window.RVB.breakEvenYear(window.RVB.readForm(),30)"), 10)
check("ko default winner", j(ko, "window.RVB.winnerOf(195140920,184315667,205428488)")["name"], "wolse")
check("ko hero value", ko.eval("document.getElementById('hero-value').textContent"), "월세가 1,029만원 유리")
check("ko ortho: 0% 성장 시 손익분기 없음", ko.eval("(function(){var p=window.RVB.readForm(); p.growth=0; return window.RVB.breakEvenYear(p,30);})()"), 0)
check("ko ortho: 5% 성장·2% 수익률 손익분기", ko.eval("(function(){var p=window.RVB.readForm(); p.growth=5; p.ret=2; return window.RVB.breakEvenYear(p,30);})()"), 2)

# 조건 변경
ko2 = make_ctx(JEOLSE / "rent-vs-buy" / "index.html", dict(KO_VALS, houses="2", adjusted="yes"))
check("ko 조정 2주택 upfront", ko2.eval("window.RVB.readForm() && (function(){var s=window.RVB.series(window.RVB.readForm(),1); return s.upfront;})()"), 63000000 + 3080000)
ko3 = make_ctx(JEOLSE / "rent-vs-buy" / "index.html", dict(KO_VALS, small="yes"))
check("ko 85㎡ 이하 upfront", ko3.eval("(function(){var s=window.RVB.series(window.RVB.readForm(),1); return s.upfront;})()"), 12833334 + 3080000)
ko4 = make_ctx(JEOLSE / "rent-vs-buy" / "index.html", dict(KO_VALS, salary="9000"))
check("ko 총급여 9,000만 공제 0", ko4.eval("(function(){var s=window.RVB.series(window.RVB.readForm(),1); return s.credit.annual;})()"), 0)
# 자기자본이 취득비용보다 작을 때
ko5 = make_ctx(JEOLSE / "rent-vs-buy" / "index.html", dict(KO_VALS, cash="1000"))
check("ko 자기자본 부족 시 loan = price", ko5.eval("(function(){var s=window.RVB.series(window.RVB.readForm(),1); return s.loan;})()"), 700000000)

# =====================================================================
# EN: 401k-retirement
# =====================================================================
EN_VALS = {
    "age": "35", "retireAge": "65", "salary": "80000", "salaryGrowth": "2.5", "balance": "50000",
    "contribPct": "10", "matchPct": "50", "matchLimit": "6", "ret": "7.0", "fee": "0.50",
    "limitYear": "2027", "curTax": "24", "retTax": "22",
}
en = make_ctx(SITE / "en" / "tools" / "401k-retirement" / "index.html", EN_VALS)

check("en limit 2026 deferral", en.eval("window.K401.LIMITS['2026'].deferral"), 24500)
check("en limit 2026 catch-up", en.eval("window.K401.LIMITS['2026'].catchUp"), 8000)
check("en limit 2026 super", en.eval("window.K401.LIMITS['2026'].superCatchUp"), 11250)
check("en limit 2026 additions", en.eval("window.K401.LIMITS['2026'].additions"), 72000)
check("en limit 2026 comp", en.eval("window.K401.LIMITS['2026'].compensation"), 360000)
check("en limit 2027 deferral", en.eval("window.K401.LIMITS['2027'].deferral"), 25500)
check("en limit 2027 catch-up", en.eval("window.K401.LIMITS['2027'].catchUp"), 8500)
check("en limit 2027 super", en.eval("window.K401.LIMITS['2027'].superCatchUp"), 11750)
check("en limit 2027 additions", en.eval("window.K401.LIMITS['2027'].additions"), 75000)
check("en limit 2027 comp", en.eval("window.K401.LIMITS['2027'].compensation"), 375000)

# catch-up by age (2027 limits)
for age, want in [(35, 0), (49, 0), (50, 8500), (59, 8500), (60, 11750), (63, 11750), (64, 8500), (70, 8500)]:
    check(f"en catchUp 2027 age {age}", en.eval(f"window.K401.catchUpFor({age}, window.K401.LIMITS['2027'])"), want)
for age, want in [(50, 8000), (60, 11250), (63, 11250), (64, 8000)]:
    check(f"en catchUp 2026 age {age}", en.eval(f"window.K401.catchUpFor({age}, window.K401.LIMITS['2026'])"), want)

# yearContrib
yc = j(en, "(function(){var p=window.K401.readParams(); return JSON.stringify(window.K401.yearContrib(36, 80000, p, window.K401.LIMITS['2027']));})()")
check("en yc deferral 8,000", yc["deferral"], 8000)
check("en yc match 2,400", yc["match"], 2400)
check("en yc total 10,400", yc["total"], 10400)
# high earner hitting deferral + catch-up
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=10; return JSON.stringify(window.K401.yearContrib(55, 300000, p, window.K401.LIMITS['2027']));})()")
check("en yc 55세 300k wanted 30k → deferral 30,000", yc["deferral"], 30000)
check("en yc 55세 300k base 25,500", yc["deferralBase"], 25500)
check("en yc 55세 300k catchUp 4,500", yc["catchUp"], 4500)
check("en yc 55세 300k match 9,000", yc["match"], 9000)
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=10; return JSON.stringify(window.K401.yearContrib(55, 400000, p, window.K401.LIMITS['2027']));})()")
check("en yc 55세 400k deferral 34,000", yc["deferral"], 34000)
check("en yc 55세 400k base 25,500", yc["deferralBase"], 25500)
check("en yc 55세 400k catchUp 8,500", yc["catchUp"], 8500)
check("en yc 55세 400k match 11,250 (375k×6%×50%)", yc["match"], 11250, 0.01)
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=10; return JSON.stringify(window.K401.yearContrib(61, 400000, p, window.K401.LIMITS['2027']));})()")
check("en yc 61세 super catch-up", yc["catchUp"], 11750)
check("en yc 61세 deferral 37,250", yc["deferral"], 37250)
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=10; return JSON.stringify(window.K401.yearContrib(50, 400000, p, window.K401.LIMITS['2026']));})()")
check("en yc 2026 50세 deferral 32,500", yc["deferral"], 32500)
check("en yc 2026 50세 catchUp 8,000", yc["catchUp"], 8000)
# 415(c) annual additions cap: deferral 25,500 + match capped at 49,500
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=20; p.matchPct=200; p.matchLimit=25; return JSON.stringify(window.K401.yearContrib(40, 500000, p, window.K401.LIMITS['2027']));})()")
check("en yc 415c base 25,500", yc["deferralBase"], 25500)
check("en yc 415c matchRaw 51,000", yc["matchRaw"], 51000, 0.01)
check("en yc 415c match capped 49,500", yc["match"], 49500, 0.01)
check("en yc 415c capped flag", yc["matchCapped"], True)
# compensation limit caps the match base at 375,000 (2027)
yc = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=10; p.matchPct=100; p.matchLimit=5; return JSON.stringify(window.K401.yearContrib(40, 500000, p, window.K401.LIMITS['2027']));})()")
check("en yc comp limit: deferral 25,500", yc["deferral"], 25500)
check("en yc comp limit: match on 375,000×5% = 18,750", yc["match"], 18750, 0.01)

# default projection
r = j(en, "(function(){var p=window.K401.readParams(); var r=window.K401.compute(p); return JSON.stringify({final:Math.round(r.finalBalance), your:Math.round(r.yourTotal), match:Math.round(r.matchTotal), growth:Math.round(r.growthTotal), fees:Math.round(r.feesLost), noFee:Math.round(r.balanceNoFee), y1:r.yearly[0], last:r.yearly[29], years:r.years, emp:Math.round(r.employeePortion), employer:Math.round(r.employerPortion), trad:Math.round(r.traditionalTotalAfterTax), roth:Math.round(r.rothTotalAfterTax), tax:Math.round(r.firstYearTaxSaving), missed:Math.round(r.firstYearMissedMatch), captures:r.capturesFullMatch, rothBetter:r.rothBetter});})()")
check("en default final", r["final"], 1599097, 2)
check("en default your", r["your"], 351222, 2)
check("en default match", r["match"], 105366, 2)
check("en default growth", r["growth"], 1092508, 3)
check("en default fees", r["fees"], 173712, 2)
check("en default noFee", r["noFee"], 1772808, 3)
check("en default years", r["years"], 30)
check("en default year1 deferral", round(r["y1"]["deferral"], 2), 8000)
check("en default year1 match", round(r["y1"]["match"], 2), 2400)
check("en default last age", r["last"]["age"], 65)
check("en default captures full match", r["captures"], True)
check("en default missed", r["missed"], 0)
check("en default first-year tax saving", r["tax"], 1920)
check("en default traditional > roth (22% < 24%)", r["trad"] > r["roth"], True)
check("en default rothBetter", r["rothBetter"], False)
# identity: start + your + match + growth = final
check("en identity", r["final"], 50000 + r["your"] + r["match"] + r["growth"], 3)
# no fee => fees 0
check("en fee 0 → feesLost 0", en.eval("(function(){var p=window.K401.readParams(); var q=window.K401.project(p,{fee:0}); return Math.round(q.feesLost);})()"), 0, 0.01)
# fee drag: higher fee lower balance
check("en fee 1.0 < fee 0.5 final", en.eval("(function(){var p=window.K401.readParams(); return window.K401.project(p,{fee:1.0}).finalBalance < window.K401.project(p,{fee:0.5}).finalBalance;})()"), True)
check("en ret 9% > ret 5% final", en.eval("(function(){var p=window.K401.readParams(); return window.K401.project(p,{ret:9}).finalBalance > window.K401.project(p,{ret:5}).finalBalance;})()"), True)

# missed match case: 3% deferral
r3 = j(en, "(function(){var p=window.K401.readParams(); p.contribPct=3; var r=window.K401.compute(p); return JSON.stringify({match:r.firstYear.match, missed:r.firstYearMissedMatch, captures:r.capturesFullMatch});})()")
check("en 3% deferral match 1,200", r3["match"], 1200, 0.01)
check("en 3% deferral missed 1,200", r3["missed"], 1200, 0.01)
check("en 3% deferral captures", r3["captures"], False)

# Traditional vs Roth flip when retirement rate higher
en2 = make_ctx(SITE / "en" / "tools" / "401k-retirement" / "index.html", dict(EN_VALS, curTax="20", retTax="30"))
check("en rothBetter when retTax > curTax", en2.eval("window.K401.compute(window.K401.readParams()).rothBetter"), True)

# 2026 limit year (high earner so the deferral limit binds)
en3 = make_ctx(SITE / "en" / "tools" / "401k-retirement" / "index.html", dict(EN_VALS, limitYear="2026", salary="300000", contribPct="10"))
en3b = make_ctx(SITE / "en" / "tools" / "401k-retirement" / "index.html", dict(EN_VALS, limitYear="2027", salary="300000", contribPct="10"))
check("en 2026 limit applied", en3.eval("window.K401.readParams().limitYear"), "2026")
check("en 2026 high earner y1 deferral 24,500", en3.eval("window.K401.compute(window.K401.readParams()).yearly[0].deferral"), 24500, 0.01)
check("en 2027 high earner y1 deferral 25,500", en3b.eval("window.K401.compute(window.K401.readParams()).yearly[0].deferral"), 25500, 0.01)
check("en 2026 vs 2027 final differs", en3.eval("Math.round(window.K401.compute(window.K401.readParams()).finalBalance)") != en3b.eval("Math.round(window.K401.compute(window.K401.readParams()).finalBalance)"), True)

# age 50+ high earner: catch-up appears at year end age 50
en4 = make_ctx(SITE / "en" / "tools" / "401k-retirement" / "index.html",
               dict(EN_VALS, age="47", retireAge="51", salary="400000", contribPct="15", matchPct="0"))
r4 = j(en4, "(function(){var r=window.K401.compute(window.K401.readParams()); return JSON.stringify({y1:r.yearly[0], y2:r.yearly[1], y3:r.yearly[2], cu:r.catchUpTotal});})()")
check("en 47세 y1(age48) no catch-up", r4["y1"]["catchUp"], 0, 0.01)
check("en 48세 y2(age49) no catch-up", r4["y2"]["catchUp"], 0, 0.01)
check("en 49세 y3(age50) catchUp 8,500", r4["y3"]["catchUp"], 8500, 0.01)
check("en 50세 y3 deferral 34,000", r4["y3"]["deferral"], 34000, 0.01)
check("en 50세 catchUpTotal > 0", r4["cu"] > 8000, True)

# salary growth compounds: year 2 salary = 80,000 × 1.025
check("en year2 salary", en.eval("window.K401.compute(window.K401.readParams()).yearly[1].salary"), 82000, 0.01)

# =====================================================================
# JP: medical-deduction-2026
# =====================================================================
JP_VALS = {"salary": "6000000", "medical": "150000", "comp": "0", "other": "0", "otc": "0", "checkup": "yes"}
jp = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", JP_VALS)

check("jp salaryIncome 600만", jp.eval("window.MEDICAL.salaryIncome(6000000)"), 4360000)
check("jp salaryIncome 300만", jp.eval("window.MEDICAL.salaryIncome(3000000)"), 2020000)
check("jp salaryIncome 200만", jp.eval("window.MEDICAL.salaryIncome(2000000)"), 1260000)
check("jp salaryIncome 160만", jp.eval("window.MEDICAL.salaryIncome(1600000)"), 860000)
check("jp salaryIncome 800만", jp.eval("window.MEDICAL.salaryIncome(8000000)"), 6100000)
check("jp salaryIncome 1200만", jp.eval("window.MEDICAL.salaryIncome(12000000)"), 10050000)
check("jp baseDeduction 436만", jp.eval("window.MEDICAL.incomeBaseDeduction(4360000)"), 1040000)
check("jp baseDeduction 655만", jp.eval("window.MEDICAL.incomeBaseDeduction(6550000)"), 670000)
check("jp baseDeduction 2350만", jp.eval("window.MEDICAL.incomeBaseDeduction(23500000)"), 620000)
check("jp incomeTax 242만", jp.eval("window.MEDICAL.incomeTax(2420000)"), 144500)
check("jp incomeTax 177만", jp.eval("window.MEDICAL.incomeTax(1770000)"), 88500)
check("jp incomeTax 195만 경계", jp.eval("window.MEDICAL.incomeTax(1950000)"), 97500)
check("jp incomeTax 0", jp.eval("window.MEDICAL.incomeTax(0)"), 0)
check("jp incomeTax 763만 (23% 구간)", jp.eval("window.MEDICAL.incomeTax(7630000)"), 1118900)

def jp_compute(ctx):
    return j(ctx, "(function(){var r=window.MEDICAL.compute(window.MEDICAL.readParams()); return JSON.stringify(r);})()")

r = jp_compute(jp)
check("jp default income", r["income"], 4360000)
check("jp default taxableBefore", r["taxableBefore"], 2420000)
check("jp default taxableAfter", r["taxableAfter"], 2370000)
check("jp default threshold", r["threshold"], 100000)
check("jp default deduction", r["deduction"], 50000)
check("jp default incomeSaving", r["incomeSaving"], 5105)
check("jp default residentSaving", r["residentSaving"], 5000)
check("jp default total", r["totalSaving"], 10105)
check("jp default rate", r["rateNow"], 0.10)
check("jp default selfAvailable", r["selfAvailable"], False)
check("jp refund text", jp.eval("document.getElementById('refund').textContent"), "¥10,105")

# 年収300万・医療費15万
jp2 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, salary="3000000"))
r = jp_compute(jp2)
check("jp 300만 deduction", r["deduction"], 50000)
check("jp 300만 incomeSaving", r["incomeSaving"], 2552)
check("jp 300만 residentSaving", r["residentSaving"], 5000)
check("jp 300만 total", r["totalSaving"], 7552)
check("jp 300만 10만 의료비 공제 0", jp2.eval("(function(){var p=window.MEDICAL.readParams(); p.medical=100000; return window.MEDICAL.compute(p).deduction;})()"), 0)

# 総所得200万円未満は5%
jp3 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, salary="2000000", medical="120000"))
r = jp_compute(jp3)
check("jp 200만 threshold = 総所得126만×5%", r["threshold"], 63000)
check("jp 200만 deduction 57,000", r["deduction"], 57000)
check("jp 200만 taxable 0 → incomeSaving 0", r["incomeSaving"], 0)
check("jp 200만 residentSaving 5,700", r["residentSaving"], 5700)
check("jp 200만 total 5,700", r["totalSaving"], 5700)

# 上限200万円
jp4 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, medical="3000000"))
r = jp_compute(jp4)
check("jp 상한 rawDeduction 290만", r["rawDeduction"], 2900000)
check("jp 상한 deduction 200만", r["deduction"], 2000000)
check("jp 상한 capped", r["capped"], True)

# 보전
jp5 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, medical="200000", comp="50000"))
check("jp 보전 후 공제 50,000", jp_compute(jp5)["deduction"], 50000)
jp6 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, medical="200000", comp="180000"))
check("jp 보전으로 10만 이하 → 0", jp_compute(jp6)["deduction"], 0)

# セルフメディケーション税制
jp7 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, otc="50000"))
r = jp_compute(jp7)
check("jp self 메디 12,000 초과 공제 38,000", r["selfDeduction"], 38000)
check("jp self 메디 incomeSaving", r["selfIncomeSaving"], 3879)
check("jp self 메디 residentSaving", r["selfResidentSaving"], 3800)
check("jp self 메디 total 7,679", r["selfSaving"], 7679)
check("jp self 메디 의료비공제가 우세", r["selfBetter"], False)
jp8 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, otc="100000"))
r = jp_compute(jp8)
check("jp self 메디 상한 88,000", r["selfDeduction"], 88000)
check("jp self 메디 100k total 17,784", r["selfSaving"], 17784)
check("jp self 메디 100k 가 우세", r["selfBetter"], True)
jp9 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, otc="50000", checkup="no"))
r = jp_compute(jp9)
check("jp self 메디 검진 없음 → 불가", r["selfAvailable"], False)
check("jp self 메디 검진 없음 → 0", r["selfSaving"], 0)
jp10 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, otc="12000"))
check("jp self 메디 12,000 정확히 → 0", jp_compute(jp10)["selfDeduction"], 0)

# 年収1200万・医療費30万
jp11 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, salary="12000000", medical="300000"))
r = jp_compute(jp11)
check("jp 1200만 taxableBefore 763만", r["taxableBefore"], 7630000)
check("jp 1200만 deduction 200,000", r["deduction"], 200000)
check("jp 1200만 incomeSaving 46,966", r["incomeSaving"], 46966)
check("jp 1200만 residentSaving 20,000", r["residentSaving"], 20000)
check("jp 1200만 total 66,966", r["totalSaving"], 66966)

# その他控除
jp12 = make_ctx(SITE / "jp" / "tools" / "medical-deduction-2026" / "index.html", dict(JP_VALS, other="500000"))
r = jp_compute(jp12)
check("jp 기타공제 후 taxable 192만", r["taxableBefore"], 1920000)
check("jp 기타공제 후 rate 5%", r["rateNow"], 0.05)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
