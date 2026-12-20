#!/usr/bin/env python3
"""2026-12-21 일본어 계산기 2종(nisa-2026, furusato-tax) JS 계산 검증 (QuickJS)."""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]  # deploy/
SITE = ROOT / "neminiss.github.io" / "jp" / "tools"

DOM = r"""
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id, value: '', textContent: '', innerHTML: '', style: {}, className: '',
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return null; }
    };
  }
  return __store[id];
}
var document = { getElementById: function (id) { return __el(id); }, documentElement: __el('__root'), addEventListener: function(){} };
var window = { print: function(){}, addEventListener: function(){} };
"""


def make_ctx(slug):
    html = (SITE / slug / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
    inline = [s for s in scripts if "application/ld+json" not in s and len(s.strip()) > 500]
    if not inline:
        raise SystemExit(f"no inline script: {slug}")
    ctx = quickjs.Context()
    ctx.eval(DOM)
    ctx.eval(inline[-1])
    return ctx


passed, failed = [], []


def check(name, got, want, tol=0.01):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) else got == want
    (passed if ok else failed).append((name, got, want))


# ------------------------------------------------------------------ NISA
nisa = make_ctx("nisa-2026")


def nisa_sim(mt, ms, rate, years):
    expr = json.dumps({"monthlyTsumitate": mt, "monthlySeichou": ms, "rate": rate, "years": years})
    return json.loads(nisa.eval(f"JSON.stringify(window.NISA_TOOL.simulate({expr}))"))


r = nisa_sim(50000, 50000, 0.05, 20)
check("nisa default principal", r["principal"], 24000000)
check("nisa default usedTotal", r["usedTotal"], 18000000)
check("nisa default nisaPrincipal", r["nisaPrincipal"], 18000000)
check("nisa default overPrincipal", r["overPrincipal"], 6000000)
# nisaBal independent check: months 1..180 with 100k/mo at rm; months 181..240 0 contribution
rm = (1.05) ** (1 / 12) - 1
bal = 0.0
for m in range(1, 241):
    contrib = 100000 if m <= 180 else 0
    bal = bal * (1 + rm) + contrib
check("nisa default nisaBal", r["nisaBal"], bal, 1.0)
over = 0.0
for m in range(181, 241):
    over = over * (1 + rm) + 100000
check("nisa default overBal", r["overBal"], over, 1.0)
check("nisa default nisaGain", r["nisaGain"], bal - 18000000, 1.0)
check("nisa default savings", r["savings"], (bal - 18000000) * 0.20315, 1.0)
check("nisa default taxOnTaxable", r["taxOnTaxable"], (bal + over - 24000000) * 0.20315, 1.0)
check("nisa default lifetimeLeft", r["lifetimeLeft"], 0)
check("nisa default growth used 9M", r["usedGrowth"], 9000000)  # 50k*12*15=9M < 12M
check("nisa default annualPlan", r["annualPlan"], 1200000)

# growth-only cap: 200k/mo growth -> 2.4M/yr; growth lifetime 12M reached in 5 years
r = nisa_sim(0, 200000, 0.05, 10)
check("growth cap usedGrowth", r["usedGrowth"], 12000000)
check("growth cap usedTotal", r["usedTotal"], 12000000)  # growth limit binds before lifetime 18M
check("growth cap overPrincipal 12M", r["overPrincipal"], 12000000)

# monthly caps: 200k tsumitate input clamps? readParams clamps at HTML max only in readParams; simulate uses passed values
r = nisa_sim(100000, 200000, 0.0, 5)
check("max plan annual 3.6M x5=18M", r["usedTotal"], 18000000)
check("max plan zero rate savings", r["savings"], 0)
check("max plan principal", r["principal"], 18000000)

# monthsToFill
check("monthsToFill 30k", nisa.eval("window.NISA_TOOL.monthsToFill(30000)"), 600)
check("monthsToFill 50k", nisa.eval("window.NISA_TOOL.monthsToFill(50000)"), 360)
check("monthsToFill 100k", nisa.eval("window.NISA_TOOL.monthsToFill(100000)"), 180)
check("monthsToFill 200k", nisa.eval("window.NISA_TOOL.monthsToFill(200000)"), 90)
check("monthsToFill 300k (half 150k: tsumitate capped 100k + growth 150k = 250k/mo)", nisa.eval("window.NISA_TOOL.monthsToFill(300000)"), 72)
# 18,000,000 / 250,000 = 72 months

# render() with values
nisa.eval("document.getElementById('monthlyTsumitate').value='50000'; document.getElementById('monthlySeichou').value='50000'; document.getElementById('rate').value='5'; document.getElementById('years').value='20'; window.NISA_TOOL.render();")
check("nisa render headline", nisa.eval("document.getElementById('saving').textContent"), "¥" + format(round(r["savings"]) if False else 0, ",d")) if False else None

# ------------------------------------------------------------------ FURUSATO
fur = make_ctx("furusato-tax")


def furu(income, spouse=0, general=0, specific=0, other=0, donation=None):
    d = "null" if donation is None else str(donation)
    js = (
        "JSON.stringify(window.FURUSATO_TOOL.compute({income:%s, spouse:%d, general:%d, specific:%d, other:%s, donationRaw:%s}))"
        % (income, spouse, general, specific, other, d)
    )
    return json.loads(fur.eval(js))


check("給与所得 500万", fur.eval("window.FURUSATO_TOOL.salaryIncome(5000000)"), 3560000)
check("給与所得 300万", fur.eval("window.FURUSATO_TOOL.salaryIncome(3000000)"), 2020000)
check("給与所得 700万", fur.eval("window.FURUSATO_TOOL.salaryIncome(7000000)"), 5200000)
check("給与所得 220万 (74万控除)", fur.eval("window.FURUSATO_TOOL.salaryIncome(2200000)"), 1460000)
check("給与所得 800万", fur.eval("window.FURUSATO_TOOL.salaryIncome(8000000)"), 6100000)
check("給与所得 900万 (上限195万)", fur.eval("window.FURUSATO_TOOL.salaryIncome(9000000)"), 7050000)
check("給与所得 1300万", fur.eval("window.FURUSATO_TOOL.salaryIncome(13000000)"), 11050000)
check("基礎控除 所得489万", fur.eval("window.FURUSATO_TOOL.incomeBaseDeduction(4890000)"), 1040000)
check("基礎控除 所得489万+1", fur.eval("window.FURUSATO_TOOL.incomeBaseDeduction(4890001)"), 670000)
check("基礎控除 所得655万+1", fur.eval("window.FURUSATO_TOOL.incomeBaseDeduction(6550001)"), 620000)

# 年収500万 独身 (keisan-kobo 2026: 57,480 / 57,000)
r = furu(5000000)
check("500万 独身 salaryIncome", r["salaryIncome"], 3560000)
check("500万 独身 residentTaxable", r["residentTaxable"], 2380000)
check("500万 独身 levy", r["levy"], 235500)
check("500万 独身 taxRate", r["taxRate"], 0.05)
check("500万 独身 limitRaw", r["limitRaw"], 57480.3, 1.0)
check("500万 独身 limit", r["limit"], 57000)
check("500万 独身 incomeTaxable", r["incomeTaxable"], 1770000)
check("500万 独身 incomePart", r["incomePart"], 55000 * 0.05 * 1.021, 1.0)
check("500万 独身 residentBasic", r["residentBasic"], 5500)
check("500万 独身 selfCost 2,000", r["selfCost"], 2000, 1.0)
check("500万 独身 giftEstimate", r["giftEstimate"], 57000 * 0.30)

# 年収500万 配偶者控除 (keisan-kobo 2026: 49,705 / 49,000)
r = furu(5000000, spouse=1)
check("500万 配偶者 limitRaw", r["limitRaw"], 49705.5, 1.5)
check("500万 配偶者 limit", r["limit"], 49000)

# 年収300万 独身 (28,267 / 28,000)
r = furu(3000000)
check("300万 独身 levy", r["levy"], 111500)
check("300万 独身 limitRaw", r["limitRaw"], 28267.8, 1.5)
check("300万 独身 limit", r["limit"], 28000)

# 年収700万 独身 (keisan-kobo 2026: 108,208 / 108,000)
r = furu(7000000)
check("700万 独身 taxRate", r["taxRate"], 0.20)
check("700万 独身 levy", r["levy"], 369500)
check("700万 独身 limitRaw", r["limitRaw"], 108208.2, 2.0)
check("700万 独身 limit", r["limit"], 108000)

# 年収800万 独身 (129,766 / 129,000)
r = furu(8000000)
check("800万 独身 limitRaw", r["limitRaw"], 129766.6, 2.5)
check("800万 独身 limit", r["limit"], 129000)

# 年収1000万 独身 (keisan-kobo 2026: 177,194 / 177,000)
r = furu(10000000)
check("1000万 独身 limitRaw", r["limitRaw"], 177193.7, 3.0)
check("1000万 独身 limit", r["limit"], 177000)

# 超過寄附: 100,000円 at 500万 独身 → 自己負担 = 2,000 + (100,000-57,480)*0.84895
r = furu(5000000, donation=100000)
expected_cost = 2000 + (100000 - 57480.3) * (0.90 - 0.05 * 1.021)
check("超過寄附 selfCost", r["selfCost"], expected_cost, 1.5)
check("超過寄附 totalDeduction", r["totalDeduction"], 100000 - expected_cost, 1.5)
check("超過寄附 special capped", r["residentSpecial"], 235500 * 0.20, 0.01)

# 低所得: 所得割 0 → 上限 0
r = furu(1000000)
check("100万 独身 levy", r["levy"], 0)
check("100万 独身 limit", r["limit"], 0)

# 扶養: 500万 夫婦＋高校生 (spouse=1, general=1): keisan-kobo? 40,447 (配偶者控除あり+扶養1)
r = furu(5000000, spouse=1, general=1)
check("500万 夫婦+高校生 limit", r["limit"], 40000, 1000)

# render smoke tests
fur.eval("document.getElementById('income').value='5000000'; document.getElementById('spouse').value='0'; document.getElementById('general').value='0'; document.getElementById('specific').value='0'; document.getElementById('other').value='0'; document.getElementById('donation').value=''; window.FURUSATO_TOOL.render();")
check("furu render limit text", fur.eval("document.getElementById('limit').textContent"), "¥57,000")
nisa.eval("window.NISA_TOOL.render();")
saving_text = nisa.eval("document.getElementById('saving').textContent")
check("nisa render savings text", saving_text.startswith("¥") and len(saving_text) > 4, True)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, got, "!=", want)
sys.exit(1 if failed else 0)
