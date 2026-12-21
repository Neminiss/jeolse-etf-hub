#!/usr/bin/env python3
"""2026-12-22 발행 3종 JS 계산 로직 검증 (QuickJS).

대상: KO housing-capital-gains(양도소득세), EN mortgage-payment(미국 모기지), JP ideco-2026(iDeCo).
"""
import datetime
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


def ts(y, m, d):
    return datetime.datetime(y, m, d, tzinfo=datetime.timezone.utc).timestamp() * 1000


# ------------------------------------------------------------------ KO: housing-capital-gains
ko = make_ctx(
    JEOLSE / "housing-capital-gains" / "index.html",
    {
        "sale": "200000", "acq": "80000", "cost": "3000",
        "acq-date": "2015-01-15", "sale-date": "2027-01-15",
        "reside": "12", "houses": "1", "adjusted": "no", "mode": "2027", "relief": "none",
    },
)


def ko_compute(**over):
    base = {
        "sale": 1500000000, "acq": 800000000, "cost": 20000000,
        "acqT": ts(2017, 1, 15), "saleT": ts(2027, 1, 15),
        "resideMonths": 0, "houses": "1", "adjusted": False, "mode": "2027", "relief": "none",
    }
    base.update(over)
    return json.loads(ko.eval("JSON.stringify(window.HCG.compute(%s, %s))" % (json.dumps(base), json.dumps(base["mode"]))))


# default page state: 20억/8억/3천만, 12년 보유·거주, 1주택, 2027
r = json.loads(ko.eval("JSON.stringify(window.HCG.compute(window.HCG.readForm(), '2027'))"))
check("ko default gain", r["gain"], 1170000000)
check("ko default taxableGain (12억 초과분 40%)", r["taxableGain"], 468000000)
check("ko default lt rate", r["lt"]["rate"], 0.8)
check("ko default ltAmount", r["ltAmount"], 374400000)
check("ko default incomeAmount", r["incomeAmount"], 93600000)
check("ko default deduction 2500만", r["deduction"], 25000000)
check("ko default base", r["base"], 68600000)
check("ko default tax", r["tax"], 10704000)
check("ko default local", r["local"], 1070400)
check("ko default total", r["total"], 11774400)

r26 = json.loads(ko.eval("JSON.stringify(window.HCG.compute(window.HCG.readForm(), '2026'))"))
check("ko 2026 deduction 250만", r26["deduction"], 2500000)
check("ko 2026 base", r26["base"], 91100000)
check("ko 2026 tax", r26["tax"], 16445000)
check("ko 2026 total", r26["total"], 18089500)

r28 = json.loads(ko.eval("JSON.stringify(window.HCG.compute(window.HCG.readForm(), '2028'))"))
check("ko 2028 lt hold 20%", r28["lt"]["hold"], 0.2)
check("ko 2028 lt reside 60%", r28["lt"]["reside"], 0.6)
check("ko 2028 rate 80%", r28["lt"]["rate"], 0.8)
check("ko 2028 total equals 2027 (12년 거주)", r28["total"], 11774400)

r29 = json.loads(ko.eval("JSON.stringify(window.HCG.compute(window.HCG.readForm(), '2029'))"))
check("ko 2029 lt hold 0", r29["lt"]["hold"], 0)
check("ko 2029 lt rate 80%", r29["lt"]["rate"], 0.8)

# 1세대 1주택 비과세 (12억 이하)
ex = ko_compute(sale=1200000000, acq=600000000, cost=20000000, resideMonths=120)
check("ko exempt flag", ex["isExempt"], True)
check("ko exempt total 0", ex["total"], 0)
check("ko 12억 초과 경계", ko_compute(sale=1200000001, acq=600000000, cost=20000000, resideMonths=120)["isExempt"], False)

# 2주택 조정대상지역 중과: gain 6.8억, 6년 보유, 거주 0
two27 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="2", adjusted=True, mode="2027")
check("ko 2주택 2027 surcharge 5%p", two27["surchargeExtra"], 0.05)
check("ko 2주택 2027 lt 0 (배제)", two27["ltAmount"], 0)
check("ko 2주택 2027 base", two27["base"], 677500000)
check("ko 2주택 2027 tax", two27["tax"], 282485000)
check("ko 2주택 2027 local", two27["local"], 28248500)
check("ko 2주택 2027 total", two27["total"], 310733500)
two26 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="2", adjusted=True, mode="2026")
check("ko 2주택 2026.5.10~ 양도·2027 신고도 +5%p", two26["surchargeExtra"], 0.05)
check("ko 2주택 2026 total == 2027", two26["total"], 310733500)
two28 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="2", adjusted=True, mode="2028")
check("ko 2주택 2028 surcharge 10%p", two28["surchargeExtra"], 0.10)
check("ko 2주택 2028 tax", two28["tax"], 316360000)
check("ko 2주택 2028 total", two28["total"], 347996000)
two29 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="2", adjusted=True, mode="2029")
check("ko 2주택 2029 surcharge 20%p", two29["surchargeExtra"], 0.20)
check("ko 2주택 2029 tax", two29["tax"], 384110000)
check("ko 2주택 2029 total", two29["total"], 422521000)
three27 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="3", adjusted=True, mode="2027")
check("ko 3주택 2027 surcharge 10%p", three27["surchargeExtra"], 0.10)
check("ko 3주택 2027 tax", three27["tax"], 316360000)

# 비조정대상지역 다주택은 중과 없음 + 표1 20% (10년 보유)
non_adj = ko_compute(sale=2000000000, acq=1000000000, cost=0, resideMonths=0, houses="2", adjusted=False, mode="2027")
check("ko 비조정 2주택 lt 20%", non_adj["lt"]["rate"], 0.20)
check("ko 비조정 2주택 surcharge 0", non_adj["surchargeExtra"], 0)
check("ko 비조정 2주택 ltAmount", non_adj["ltAmount"], 200000000)

# 2028 개편: 비1세대 = 보유 1%·거주 2% 중 큰 것 (10년 보유, 거주 0 → 10%)
non_adj28 = ko_compute(sale=2000000000, acq=1000000000, cost=0, resideMonths=0, houses="2", adjusted=False, mode="2028")
check("ko 2028 비1세대 lt 10%", non_adj28["lt"]["rate"], 0.10)
# 2029 1세대1주택 거주 2년 → 16%
one29 = ko_compute(sale=2000000000, acq=1000000000, cost=0, resideMonths=24, houses="1", adjusted=False, mode="2029")
check("ko 2029 거주 2년 lt 16%", one29["lt"]["rate"], 0.16)
# 2028 1세대1주택 거주 2년·보유 10년 → 20% + 12% = 32%
one28 = ko_compute(sale=2000000000, acq=1000000000, cost=0, resideMonths=24, houses="1", adjusted=False, mode="2028")
check("ko 2028 거주 2년 lt 32%", one28["lt"]["rate"], 0.32)

# 거주 2년 미만 1주택 고가주택 → 표1 20% (10년 보유)
lowres = ko_compute(sale=2000000000, acq=1000000000, cost=0, resideMonths=12, houses="1", adjusted=False, mode="2027")
check("ko 거주 1년 표1 20%", lowres["lt"]["rate"], 0.20)
check("ko 거주 1년 ltAmount", lowres["ltAmount"], 80000000)
check("ko 거주 1년 base", lowres["base"], 317500000)
check("ko 거주 1년 tax", lowres["tax"], 101060000)
check("ko 거주 1년 total", lowres["total"], 111166000)

# 단기 1년 미만 70%
short = ko_compute(sale=1500000000, acq=1200000000, cost=20000000, acqT=ts(2026, 5, 1), saleT=ts(2026, 12, 31), resideMonths=0, mode="2027")
check("ko 단기 보유개월", short["holdMonths"], 7)
check("ko 단기 lt 0", short["ltAmount"], 0)
check("ko 단기 base", short["base"], 277500000)
check("ko 단기 70% tax", short["tax"], 194250000)
check("ko 단기 total", short["total"], 213675000)
short2 = ko_compute(sale=1500000000, acq=1200000000, cost=20000000, acqT=ts(2025, 12, 31), saleT=ts(2026, 12, 31), resideMonths=0, mode="2027")
check("ko 1~2년 60% tax", short2["tax"], 166500000)

# 중과 2년 미만: 단기 60% vs 중과(20%p) 중 큰 쪽
deep = ko_compute(sale=1500000000, acq=1200000000, cost=0, acqT=ts(2025, 7, 1), saleT=ts(2026, 12, 31), resideMonths=0, houses="2", adjusted=True, mode="2027")
check("ko 중과 2년 미만 hold", deep["holdMonths"], 17)
check("ko 중과 2년 미만 base", deep["base"], 297500000)
check("ko 중과 2년 미만 tax = max(60%, +20%p)", deep["tax"], 178500000)

# 감면 (60세 이상 지방이주 2027 50%, 5억 한도)
rel = json.loads(ko.eval("JSON.stringify(window.HCG.compute((function(){var p=window.HCG.readForm(); p.relief='senior'; return p;})(), '2027'))"))
check("ko 감면 50% 2027", rel["reliefAmount"], 5352000)
check("ko 감면 후 tax", rel["taxAfter"], 5352000)
check("ko 감면 후 total", rel["total"], 5887200)
rel26 = ko_compute(sale=1500000000, acq=800000000, cost=20000000, resideMonths=0, houses="1", adjusted=False, mode="2026", relief="senior")
check("ko 감면 2026 없음", rel26["reliefAmount"], 0)

# 2028 공제 한도 20억
big = ko_compute(sale=100000000000, acq=1000000000, cost=0, resideMonths=120, houses="1", adjusted=False, mode="2028")
check("ko 2028 한도 20억", big["ltAmount"], 2000000000)
check("ko 2028 한도 적용 플래그", big["ltLimited"], True)

# 기본세율 함수
check("ko baseTax 1,020만", ko.eval("window.HCG.baseTax(10200000)"), 612000)
check("ko baseTax 3억", ko.eval("window.HCG.baseTax(300000000)"), 94060000)
check("ko baseTax 6.775억", ko.eval("window.HCG.baseTax(677500000)"), 248610000)
check("ko monthsBetween", ko.eval("window.HCG.monthsBetween(%d, %d)" % (ts(2015, 1, 15), ts(2027, 1, 15))), 144)

# JS 무결성: render 실행 후 주요 텍스트
check("ko hero", ko.eval("document.getElementById('hero-value').textContent"), "11,774,400원")

# ------------------------------------------------------------------ EN: mortgage-payment
en = make_ctx(
    SITE / "en" / "tools" / "mortgage-payment" / "index.html",
    {
        "price": "450000", "down": "45000", "rate": "7.15", "term": "30", "taxRate": "1.10",
        "insurance": "2000", "hoa": "0", "pmiRate": "0.50", "extra": "0", "limitYear": "2027",
    },
)


def en_compute(**over):
    base = {
        "price": 450000, "down": 45000, "rate": 7.15, "term": 30, "taxRate": 1.10,
        "insurance": 2000, "hoa": 0, "pmiRate": 0.50, "extra": 0, "limitYear": "2027",
    }
    base.update(over)
    return json.loads(en.eval("JSON.stringify(window.MORTGAGE.compute(%s))" % json.dumps(base)))


e = en_compute()
check("en loan", e["loan"], 405000)
check("en ltv", e["ltv"], 0.9)
check("en pi", e["pi"], 2735.40, 0.01)
check("en tax monthly", e["taxM"], 412.50, 0.01)
check("en insurance monthly", e["insM"], 166.67, 0.01)
check("en pmi monthly", e["pmiM"], 168.75, 0.01)
check("en monthly now", e["monthlyNow"], 3483.31, 0.01)
check("en pmi months", e["pmiMonths"], 117)
check("en pmi total", e["pmiTotal"], 19743.75, 0.01)
check("en months", e["months"], 360)
check("en total interest", e["totalInterest"], 579743.05, 0.5)
check("en total paid", e["totalPaid"], 984743.05, 0.5)
check("en conform 2027", e["conform"], True)
check("en no extra monthsSaved 0", e["monthsSaved"], 0)

e_extra = en_compute(extra=100)
check("en extra 100 months", e_extra["months"], 321)
check("en extra 100 months saved", e_extra["monthsSaved"], 39)
check("en extra 100 interest saved", e_extra["interestSaved"], 75849.26, 0.5)
check("en extra 100 pmi months", e_extra["pmiMonths"], 96)

e_15 = en_compute(rate=6.55, term=15)
check("en 15yr 6.55 PI", e_15["pi"], 3539.13, 0.01)
check("en 15yr 6.55 interest", e_15["totalInterest"], 232042.78, 0.5)
check("en 15yr 6.55 months", e_15["months"], 180)
check("en 15yr 6.55 pmi months", e_15["pmiMonths"], 37)

e_20down = en_compute(down=90000)
check("en 20% down loan", e_20down["loan"], 360000)
check("en 20% down no PMI", e_20down["hasPmi"], False)
check("en 20% down PI", e_20down["pi"], 2431.46, 0.01)
check("en 20% down monthly", e_20down["monthlyNow"], 3010.63, 0.01)

e_jumbo = en_compute(price=1200000, down=240000)  # loan 960,000
check("en jumbo not conform 2027", e_jumbo["conform"], False)
check("en jumbo high-cost possible 2027", e_jumbo["highCost"], True)
e_jumbo2 = en_compute(price=1200000, down=240000, limitYear="2026")
check("en 2026 base 832,750 → 960k over baseline", e_jumbo2["conform"], False)
check("en 2026 ceiling 1,249,125 → high-cost possible", e_jumbo2["highCost"], True)
e_big = en_compute(price=1600000, down=250000)  # loan 1,350,000
check("en above ceiling jumbo 2027", e_big["highCost"], False)
e_850 = en_compute(price=1000000, down=150000)  # loan 850,000
check("en 850k conform 2027 (855,400)", e_850["conform"], True)
e_850b = en_compute(price=1000000, down=150000, limitYear="2026")
check("en 850k over 2026 baseline (832,750)", e_850b["conform"], False)
check("en 850k within 2026 ceiling", e_850b["highCost"], True)
e_zero = en_compute(rate=0)
check("en 0% rate PI = loan/360", e_zero["pi"], 1125, 0.01)
check("en 100k at 7.15% 30yr", en.eval("window.MORTGAGE.monthlyPI(100000, 7.15, 30)"), 675.40, 0.01)
check("en 30yr P&I at 405k 7.15%", en.eval("window.MORTGAGE.monthlyPI(405000, 7.15, 30)"), 2735.40, 0.01)
check("en headline text", en.eval("document.getElementById('monthly').textContent"), "$3,483.31")

# amortization yearly rows sum
rows = e["yearly"]
check("en amort years", len(rows), 30)
check("en amort ending balance 0", round(rows[-1]["balance"], 2), 0)
check("en amort principal sum", sum(x["principal"] for x in rows), 405000, 0.5)

# ------------------------------------------------------------------ JP: ideco-2026
jp = make_ctx(
    SITE / "jp" / "tools" / "ideco-2026" / "index.html",
    {
        "category": "2none", "otherPension": "20000", "contribution": "62000", "salary": "9000000",
        "taxable": "3000000", "growth": "3.0", "years": "30", "otherDeduction": "0",
    },
)


def jp_compute(**over):
    base = {
        "category": "2none", "otherPension": 20000, "contribution": 62000, "salary": 9000000,
        "taxable": 3000000, "growth": 3.0, "years": 30, "otherDeduction": 0,
    }
    base.update(over)
    return json.loads(jp.eval("JSON.stringify(window.IDECO_TOOL.compute(%s))" % json.dumps(base)))


j = jp_compute()
check("jp cap 62,000", j["cap"], 62000)
check("jp annual 744,000", j["annual"], 744000)
check("jp taxable base", j["taxableBase"], 5080000)
check("jp rate before 20%", j["sv"]["rateBefore"], 0.20)
check("jp income before", j["sv"]["incomeBefore"], 588500)
check("jp income after", j["sv"]["incomeAfter"], 439700)
check("jp income saving", j["sv"]["incomeSaving"], 151924)
check("jp resident saving", j["sv"]["residentSaving"], 74400)
check("jp saving total", j["saving"], 226324)
check("jp effective 30.42%", j["effective"], 0.3042, 0.001)
check("jp net cost", j["netCost"], 517676)
check("jp fv gain 30y 3%", j["fv"]["gain"], 13809686.85, 1)
check("jp fv gain tax-free 20.315%", j["fv"]["gainTax"], 2805437.88, 1)

j5 = jp_compute(salary=5000000)
check("jp 500만 salaryIncome", j5["salaryIncome"], 3560000)
check("jp 500만 social", j5["social"], 750000)
check("jp 500만 baseDed 104만", j5["baseDed"], 1040000)
check("jp 500만 taxableBase", j5["taxableBase"], 1770000)
check("jp 500만 rate 5%", j5["sv"]["rateBefore"], 0.05)
check("jp 500만 saving", j5["saving"], 112381)

j70 = jp_compute(salary=7000000)
check("jp 700만 saving (20%→10% 경계)", j70["saving"], 168740)

j2 = jp_compute(category="2pension", otherPension=20000)
check("jp 2pension cap 42,000", j2["cap"], 42000)
check("jp 2pension monthly capped", j2["monthly"], 42000)
check("jp 2pension over flag", j2["over"], True)

j3 = jp_compute(category="3", contribution=23000, taxable=0)
check("jp 3rd cap 23,000", j3["cap"], 23000)
check("jp 3rd saving 0", j3["saving"], 0)
j3b = jp_compute(category="3", contribution=23000, taxable=2000000)
check("jp 3rd with taxable enters saving", j3b["saving"] > 0, True)

j1 = jp_compute(category="1", contribution=75000, taxable=5000000)
check("jp 1st cap 75,000", j1["cap"], 75000)
check("jp 1st annual", j1["annual"], 900000)
check("jp 1st saving", j1["saving"], 273780)
j4 = jp_compute(category="4", contribution=75000, taxable=5000000)
check("jp 4th cap 75,000", j4["cap"], 75000)
j5c = jp_compute(category="5", contribution=62000, salary=9000000)
check("jp 5th cap 62,000", j5c["cap"], 62000)

jover = jp_compute(contribution=70000)
check("jp over cap monthly 62,000", jover["monthly"], 62000)
check("jp over flag", jover["over"], True)

j5pct = jp_compute(growth=5.0)
check("jp fv 5% value", j5pct["fv"]["value"], 51600035.39, 2)
check("jp fv 5% gain", j5pct["fv"]["gain"], 29280035.39, 2)
check("jp fv 5% gainTax", j5pct["fv"]["gainTax"], 5948239.19, 2)

check("jp salaryIncome 2.2M", jp.eval("window.IDECO_TOOL.salaryIncome(2200000)"), 1460000)
check("jp salaryIncome 6.6M", jp.eval("window.IDECO_TOOL.salaryIncome(6600000)"), 4840000)
check("jp salaryIncome 9M", jp.eval("window.IDECO_TOOL.salaryIncome(9000000)"), 7050000)
check("jp baseDed 4.89M → 104만", jp.eval("window.IDECO_TOOL.incomeBaseDeduction(4890000)"), 1040000)
check("jp baseDed 5.08M → 67만", jp.eval("window.IDECO_TOOL.incomeBaseDeduction(5080000)"), 670000)
check("jp baseDed 6.55M → 67만", jp.eval("window.IDECO_TOOL.incomeBaseDeduction(6550000)"), 670000)
check("jp baseDed 6.5501M → 62만", jp.eval("window.IDECO_TOOL.incomeBaseDeduction(6550001)"), 620000)
check("jp taxSaving text", jp.eval("document.getElementById('taxSaving').textContent"), "¥226,324")

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
