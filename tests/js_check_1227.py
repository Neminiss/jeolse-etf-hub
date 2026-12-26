#!/usr/bin/env python3
"""2026-12-27 발행 3종 JS 계산 로직 검증 (QuickJS).

대상:
  KO pension-saving-irp (연금저축·IRP 세액공제·연금소득세 vs 중도해지 16.5%)
  JP inheritance-tax-2026 (相続税 2026 — 基礎控除·配偶者の税額軽減·法定相続人別早見表)
  EN hdhp-vs-ppo (US HDHP vs PPO & HSA/FSA Total Healthcare Cost 2026–2027)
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
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) and not isinstance(want, bool) else got == want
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
# KO: pension-saving-irp
# =====================================================================
KO_VALS = {
    "year": "2026", "incomeType": "work", "income": "60000000", "youth": "no",
    "pension": "6000000", "irp": "3000000", "isa": "0", "isaUsed": "0", "taxDue": "3000000",
    "pensionAge": "55", "annualPension": "6000000", "years": "10", "ret": "4",
}
ko = make_ctx(JEOLSE / "pension-saving-irp" / "index.html", KO_VALS)


def ko_calc(**over):
    q = dict(year="2026", incomeType="work", income=60000000, youth=False, pension=6000000, irp=3000000,
             isa=0, isaUsed=0, taxDue=3000000, pensionAge="55", annualPension=6000000, years=10, ret=4)
    q.update(over)
    return j(ko, "window.PENSION.calc(%s)" % json.dumps(q))


r = ko_calc()
check("ko 기본 구간 13.2%", r["totalRate"], 0.132, 1e-9)
check("ko 기본 공제 대상 900만원", r["creditAmt"], 9000000)
check("ko 기본 소득세 공제 1,080,000", r["incomeCredit"], 1080000)
check("ko 기본 지방소득세 108,000", r["localCredit"], 108000)
check("ko 기본 환급 합계 1,188,000", r["totalCreditApplied"], 1188000)
check("ko 기본 한도 초과 0", r["overTotal"], 0)
check("ko 기본 적립금 108,054,964.11", r["balance"], 108054964.11, 0.01)
check("ko 기본 원금 9,000만원", r["principal"], 90000000)
check("ko 기본 중도해지 세금 17,829,069", r["penaltyTax"], 17829069.0, 0.5)
check("ko 기본 연금세 5.5% 5,943,023", r["pensionTax"], 5943023.0, 0.5)
check("ko 기본 해지-연금 세금 차이 11,886,046", r["penaltySaving"], 11886046.0, 0.5)
check("ko 기본 누적 환급 11,880,000", r["creditTotal"], 11880000)
check("ko 기본 해지 원금세-누적환급 2,970,000", r["penaltyVsCredit"], 2970000)
check("ko 기본 1,500만원 이하", r["splitOver"], False)

r = ko_calc(income=55000000)
check("ko 총급여 5,500만 → 16.5%", r["totalRate"], 0.165, 1e-9)
check("ko 총급여 5,500만 900만 → 1,485,000", r["totalCreditRaw"], 1485000)
r = ko_calc(income=55000001)
check("ko 총급여 5,500만+1 → 13.2%", r["totalCreditRaw"], 1188000)
r = ko_calc(incomeType="all", income=45000000)
check("ko 종합소득 4,500만 → 16.5%", r["totalCreditRaw"], 1485000)
r = ko_calc(incomeType="all", income=45000001)
check("ko 종합소득 4,500만+1 → 13.2%", r["totalCreditRaw"], 1188000)

r = ko_calc(pension=9000000, irp=0)
check("ko 연금저축만 900만 → 공제 600만", r["creditAmt"], 6000000)
check("ko 연금저축만 900만 → 환급 792,000", r["totalCreditRaw"], 792000)
check("ko 연금저축만 900만 → 초과 300만", r["overTotal"], 3000000)
r = ko_calc(pension=0, irp=9000000)
check("ko IRP만 900만 → 공제 900만", r["creditAmt"], 9000000)
check("ko IRP만 900만 → 환급 1,188,000", r["totalCreditRaw"], 1188000)
r = ko_calc(isa=30000000)
check("ko ISA 3,000만 → 추가 300만", r["isaExtraCap"], 3000000)
check("ko ISA 3,000만 → 공제 대상 1,200만", r["creditAmt"], 12000000)
check("ko ISA 3,000만 13.2% → 1,584,000", r["totalCreditRaw"], 1584000)
r = ko_calc(isa=30000000, income=50000000)
check("ko ISA 3,000만 16.5% → 1,980,000", r["totalCreditRaw"], 1980000)
r = ko_calc(isa=30000000, isaUsed=1000000)
check("ko ISA 직전 사용 100만 → 추가 200만", r["isaCreditAmt"], 2000000)
check("ko ISA 직전 사용 100만 → 공제 대상 1,100만", r["creditAmt"], 11000000)
r = ko_calc(isa=10000000)
check("ko ISA 1,000만 → 추가 100만", r["isaCreditAmt"], 1000000)
r = ko_calc(isa=30000000, isaUsed=3000000)
check("ko ISA 추가 한도 소진 → 0", r["isaCreditAmt"], 0)

r = ko_calc(year="2027", youth=True, pension=0, irp=9000000)
check("ko 2027 청년 IRP 900만 → 1,485,000", r["totalCreditRaw"], 1485000)
r = ko_calc(year="2027", youth=True)
check("ko 2027 청년 연금저축600+IRP300 → 1,287,000", r["totalCreditRaw"], 1287000)
check("ko 2027 청년 IRP 공제율 15%", r["irpRate"], 0.15, 1e-9)
r = ko_calc(year="2026", youth=True, pension=0, irp=9000000)
check("ko 2026 청년은 종전 12% → 1,188,000", r["totalCreditRaw"], 1188000)
r = ko_calc(year="2027", youth=False, pension=0, irp=9000000)
check("ko 2027 비청년 → 1,188,000", r["totalCreditRaw"], 1188000)

r = ko_calc(taxDue=500000)
check("ko 산출세액 50만 → 반영 550,000", r["totalCreditApplied"], 550000)
check("ko 산출세액 50만 → 공제 못 받음 638,000", r["creditLost"], 638000)
check("ko 산출세액 cap 플래그", r["capped"], True)

check("ko 연금세 70~79세 4.4%", ko_calc(pensionAge="44")["pensionRate"], 0.044, 1e-9)
check("ko 연금세 80세+ 3.3%", ko_calc(pensionAge="33")["pensionRate"], 0.033, 1e-9)
check("ko 연금세 종신형 3.3%", ko_calc(pensionAge="33life")["pensionRate"], 0.033, 1e-9)
check("ko 사적연금 1,500만원 이하", ko_calc(annualPension=15000000)["splitOver"], False)
check("ko 사적연금 1,500만원 초과", ko_calc(annualPension=15000001)["splitOver"], True)

# 2026-12-27 04:00 KST = 2026-12-26 19:00 UTC
t_1227 = 1798311600000
check("ko D-day 12/27 → 4", j(ko, "window.PENSION.daysToDeadline(%d)" % t_1227), 4)
t_1231 = 1798657200000  # 2026-12-31 04:00 KST
check("ko D-day 12/31 → 0", j(ko, "window.PENSION.daysToDeadline(%d)" % t_1231), 0)
t_0101 = 1798743600000  # 2027-01-01 04:00 KST
check("ko D-day 2027-01-01 → null", j(ko, "window.PENSION.daysToDeadline(%d)" % t_0101), None)

check("ko DOM 기본 hero 1,188,000원", ko.eval("document.getElementById('hero-value').textContent"), "1,188,000원")
check("ko DOM 기본 hero-sub", "900만원 × 13.2%" in ko.eval("document.getElementById('hero-sub').textContent"), True)
check("ko DOM 기본 detail에 지방소득세", "지방소득세 공제" in ko.eval("document.getElementById('detail-body').innerHTML"), True)
ko2 = make_ctx(JEOLSE / "pension-saving-irp" / "index.html", dict(KO_VALS, income="50000000"))
check("ko2 총급여 5,000만 hero 1,485,000원", ko2.eval("document.getElementById('hero-value').textContent"), "1,485,000원")
ko3 = make_ctx(JEOLSE / "pension-saving-irp" / "index.html", dict(KO_VALS, pension="9000000", irp="0"))
check("ko3 연금저축만 900만 hero 792,000원", ko3.eval("document.getElementById('hero-value').textContent"), "792,000원")
check("ko3 한도 초과 배지", "600만원 초과" in ko3.eval("document.getElementById('pension-badges').innerHTML"), True)
ko4 = make_ctx(JEOLSE / "pension-saving-irp" / "index.html", dict(KO_VALS, isa="30000000"))
check("ko4 ISA 3,000만 hero 1,584,000원", ko4.eval("document.getElementById('hero-value').textContent"), "1,584,000원")
check("ko4 ISA 배지", "ISA 전환 추가 한도 300만원" in ko4.eval("document.getElementById('pension-badges').innerHTML"), True)
ko5 = make_ctx(JEOLSE / "pension-saving-irp" / "index.html", dict(KO_VALS, year="2027", youth="yes", pension="0", irp="9000000"))
check("ko5 2027 청년 hero 1,485,000원", ko5.eval("document.getElementById('hero-value').textContent"), "1,485,000원")

# =====================================================================
# JP: inheritance-tax-2026
# =====================================================================
JP_VALS = {
    "estate": "100000000", "debt": "0", "spouse": "yes", "children": "2", "parents": "0", "siblings": "0",
    "insurance": "0", "priorGift": "0", "spouseShare": "50", "deathDate": "2026-12-27",
}
jp = make_ctx(SITE / "jp" / "tools" / "inheritance-tax-2026" / "index.html", JP_VALS)


def jp_calc(**over):
    q = dict(estate=100000000, debt=0, spouse=True, children=2, parents=0, siblings=0, insurance=0,
             priorGift=0, spouseShare=50)
    q.update(over)
    return j(jp, "window.INHERIT.compute(%s)" % json.dumps(q))


r = jp_calc()
check("jp 기본 基礎控除 4,800万", r["baseDeduction"], 48000000)
check("jp 기본 課税遺産 5,200万", r["taxableEstate"], 52000000)
check("jp 기본 相続税の総額 630万", r["totalTax"], 6300000)
check("jp 기본 配偶者軽減 315万", r["totalCredit"], 3150000)
check("jp 기본 納付 315万", r["totalPayable"], 3150000)
check("jp 기본 配偶者納付 0", r["rows"][0]["payable"], 0)
check("jp 기본 子1 1,575,000", r["rows"][1]["payable"], 1575000)
check("jp 기본 子2 1,575,000", r["rows"][2]["payable"], 1575000)

r = jp_calc(spouse=False, children=2)
check("jp 配偶者なし子2人 基礎控除 4,200万", r["baseDeduction"], 42000000)
check("jp 配偶者なし子2人 課税遺産 5,800万", r["taxableEstate"], 58000000)
check("jp 配偶者なし子2人 納付 770万", r["totalPayable"], 7700000)
r = jp_calc(estate=200000000, children=2)
check("jp 2億 配偶者+子2人 総額 2,700万", r["totalTax"], 27000000)
check("jp 2億 配偶者+子2人 納付 1,350万", r["totalPayable"], 13500000)
r = jp_calc(estate=200000000, spouse=False, children=2)
check("jp 2億 子2人だけ 納付 3,340万", r["totalPayable"], 33400000)
r = jp_calc(children=0)
check("jp 配偶者のみ 基礎控除 3,600万", r["baseDeduction"], 36000000)
check("jp 配偶者のみ 総額 1,220万", r["totalTax"], 12200000)
check("jp 配偶者のみ 納付 0", r["totalPayable"], 0)
r = jp_calc(children=1)
check("jp 配偶者+子1人 基礎控除 4,200万", r["baseDeduction"], 42000000)
check("jp 配偶者+子1人 総額 7,700,000", r["totalTax"], 7700000)
check("jp 配偶者+子1人 納付 3,850,000", r["totalPayable"], 3850000)
r = jp_calc(children=0, parents=2)
check("jp 配偶者+父母2人 基礎控除 4,800万", r["baseDeduction"], 48000000)
check("jp 配偶者+父母2人 総額 6,666,400", r["totalTax"], 6666400)
check("jp 配偶者+父母2人 納付 3,333,200", r["totalPayable"], 3333200)
check("jp 配偶者+父母2人 父母各 1,666,600", r["rows"][1]["payable"], 1666600)
r = jp_calc(children=0, siblings=2)
check("jp 配偶者+兄弟2人 総額 710万", r["totalTax"], 7100000)
check("jp 配偶者+兄弟2人 軽減 355万", r["totalCredit"], 3550000)
check("jp 配偶者+兄弟2人 2割加算 355,000", r["rows"][1]["add20"], 355000)
check("jp 配偶者+兄弟2人 納付 4,260,000", r["totalPayable"], 4260000)
r = jp_calc(spouse=False, children=0, siblings=1)
check("jp 兄弟1人だけ 納付 14,640,000", r["totalPayable"], 14640000)
r = jp_calc(estate=80000000)
check("jp 8,000万 配偶者+子2人 納付 1,750,000", r["totalPayable"], 1750000)
r = jp_calc(estate=50000000)
check("jp 5,000万 配偶者+子2人 納付 100,000", r["totalPayable"], 100000)
r = jp_calc()
check("jp 5,000万 이하 구성 0원", jp_calc(estate=48000000)["totalPayable"], 0)

r = jp_calc(insurance=20000000)
check("jp 保険金非課税枠 1,500万", r["insuranceExempt"], 15000000)
check("jp 保険金課税分 500万", r["insuranceTaxable"], 5000000)
check("jp 保険金 課税遺産 5,700万", r["taxableEstate"], 57000000)
check("jp 保険金 納付 3,525,000", r["totalPayable"], 3525000)
r = jp_calc(priorGift=10000000)
check("jp 生前贈与1,000万 課税遺産 6,200万", r["taxableEstate"], 62000000)
check("jp 生前贈与1,000万 納付 3,925,000", r["totalPayable"], 3925000)
r = jp_calc(debt=20000000)
check("jp 債務2,000万 課税価格 8,000万", r["gross"], 80000000)
check("jp 債務2,000万 納付 1,750,000", r["totalPayable"], 1750000)
r = jp_calc(spouseShare=30)
check("jp 配偶者取得30% 軽減 1,890,000", r["totalCredit"], 1890000)
check("jp 配偶者取得30% 納付 4,410,000", r["totalPayable"], 4410000)
r = jp_calc(spouseShare=80)
check("jp 配偶者取得80% 軽減 5,040,000", r["totalCredit"], 5040000)
check("jp 配偶者取得80% 納付 1,260,000", r["totalPayable"], 1260000)
r = jp_calc(children=3)
check("jp 配偶者+子3人 基礎控除 5,400万", r["baseDeduction"], 54000000)
check("jp 配偶者+子3人 総額 5,249,800", r["totalTax"], 5249800)

b = j(jp, "window.INHERIT.bracket(10000000)")
check("jp 速算表 1,000万 10%", b["rate"], 0.10, 1e-9)
b = j(jp, "window.INHERIT.bracket(10000001)")
check("jp 速算表 1,000万超 15%·控除50万", (b["rate"], b["deduction"]), (0.15, 500000))
b = j(jp, "window.INHERIT.bracket(600000000)")
check("jp 速算表 6億 50%·控除4,200万", (b["rate"], b["deduction"]), (0.50, 42000000))
b = j(jp, "window.INHERIT.bracket(600000001)")
check("jp 速算表 6億超 55%·控除7,200万", (b["rate"], b["deduction"]), (0.55, 72000000))

check("jp 申告期限 2026-12-27 → 2027年10月27日（水）", j(jp, "window.INHERIT.deadlineFrom('2026-12-27')")["text"], "2027年10月27日（水）")
check("jp 申告期限 2026-01-06 → 2026年11月6日（金）", j(jp, "window.INHERIT.deadlineFrom('2026-01-06')")["text"], "2026年11月6日（金）")
check("jp 申告期限 2026-01-31 → 2026年11月30日", j(jp, "window.INHERIT.deadlineFrom('2026-01-31')")["text"], "2026年11月30日（月）")

check("jp DOM 기본 totalTax ¥3,150,000", jp.eval("document.getElementById('totalTax').textContent"), "¥3,150,000")
check("jp DOM 기본 kpiBase ¥48,000,000", jp.eval("document.getElementById('kpiBase').textContent"), "¥48,000,000")
check("jp DOM 기본 kpiTaxableEstate ¥52,000,000", jp.eval("document.getElementById('kpiTaxableEstate').textContent"), "¥52,000,000")
check("jp DOM 기본 kpiTotalTax ¥6,300,000", jp.eval("document.getElementById('kpiTotalTax').textContent"), "¥6,300,000")
check("jp DOM 기본 kpiCredit ¥3,150,000", jp.eval("document.getElementById('kpiCredit').textContent"), "¥3,150,000")
check("jp DOM heirBody 자녀 1,575,000", "¥1,575,000" in jp.eval("document.getElementById('heirBody').innerHTML"), True)
check("jp DOM estateBody 8행+헤더", jp.eval("document.getElementById('estateBody').innerHTML").count("<tr") >= 8, True)
jp2 = make_ctx(SITE / "jp" / "tools" / "inheritance-tax-2026" / "index.html", dict(JP_VALS, spouse="no"))
check("jp2 配偶者なし totalTax ¥7,700,000", jp2.eval("document.getElementById('totalTax').textContent"), "¥7,700,000")
jp3 = make_ctx(SITE / "jp" / "tools" / "inheritance-tax-2026" / "index.html", dict(JP_VALS, estate="200000000", children="3"))
check("jp3 2億·子3人 totalTax ¥12,174,600", jp3.eval("document.getElementById('totalTax').textContent"), "¥12,174,600")

# =====================================================================
# EN: hdhp-vs-ppo
# =====================================================================
EN_VALS = {
    "year": "2027", "coverage": "self", "age": "40", "spend": "3000", "fedRate": "22", "stateRate": "5",
    "payroll": "yes", "hPremium": "1700", "hDeductible": "3000", "hCoins": "20", "hOop": "6000",
    "employerHsa": "500", "yourHsa": "4500", "pPremium": "2600", "pDeductible": "750", "pCoins": "10",
    "pOop": "4000", "fsaLimit": "max",
}
en = make_ctx(SITE / "en" / "tools" / "hdhp-vs-ppo" / "index.html", EN_VALS)


def en_plan(**over):
    q = dict(year=2027, coverage="self", age=40, spend=3000, fedRate=0.22, stateRate=0.05, payroll=True,
             hdhp=dict(premium=1700, deductible=3000, coinsurance=0.20, oopMax=6000),
             ppo=dict(premium=2600, deductible=750, coinsurance=0.10, oopMax=4000),
             employerHsa=500, yourHsa=4500, fsaLimit=None)
    q.update(over)
    return q


def en_at(spend, **over):
    q = en_plan(spend=spend, **over)
    return j(en, "window.HDHPPPO.compareAt(%d, %s)" % (spend, json.dumps(q)))


L = j(en, "window.HDHPPPO.yearLimits(2027, 'self', 40)")
check("en 2027 self HSA 4,500", L["hsaTotal"], 4500)
check("en 2027 self HDHP min deductible 1,750", L["minDeductible"], 1750)
check("en 2027 self HDHP OOP max 8,700", L["hdhpOopMax"], 8700)
check("en 2027 FSA 3,500", L["fsa"], 3500)
check("en 2027 FSA carryover 700", L["fsaCarry"], 700)
check("en 2027 ACA OOP max 12,000", L["acaOopMax"], 12000)
L = j(en, "window.HDHPPPO.yearLimits(2027, 'family', 55)")
check("en 2027 family HSA 9,000 + catch-up 1,000", L["hsaTotal"], 10000)
check("en 2027 family HDHP min deductible 3,500", L["minDeductible"], 3500)
check("en 2027 family HDHP OOP max 17,400", L["hdhpOopMax"], 17400)
check("en 2027 family ACA OOP max 24,000", L["acaOopMax"], 24000)
L = j(en, "window.HDHPPPO.yearLimits(2026, 'self', 40)")
check("en 2026 self HSA 4,400", L["hsaTotal"], 4400)
check("en 2026 self HDHP min deductible 1,700", L["minDeductible"], 1700)
check("en 2026 self HDHP OOP max 8,500", L["hdhpOopMax"], 8500)
check("en 2026 FSA 3,400", L["fsa"], 3400)
check("en 2026 FSA carryover 680", L["fsaCarry"], 680)
check("en 2026 ACA OOP max 10,600", L["acaOopMax"], 10600)
L = j(en, "window.HDHPPPO.yearLimits(2026, 'family', 40)")
check("en 2026 family HSA 8,750", L["hsaTotal"], 8750)
check("en 2026 family HDHP OOP max 17,000", L["hdhpOopMax"], 17000)
check("en 2026 family ACA OOP max 21,200", L["acaOopMax"], 21200)

pl = dict(deductible=3000, coinsurance=0.20, oopMax=6000)
check("en OOP 0", j(en, "window.HDHPPPO.oopCost(0, %s)" % json.dumps(pl)), 0)
check("en OOP 500", j(en, "window.HDHPPPO.oopCost(500, %s)" % json.dumps(pl)), 500)
check("en OOP 3,000 경계", j(en, "window.HDHPPPO.oopCost(3000, %s)" % json.dumps(pl)), 3000)
check("en OOP 5,000 = 3,000+20%×2,000", j(en, "window.HDHPPPO.oopCost(5000, %s)" % json.dumps(pl)), 3400)
check("en OOP 100,000 cap 6,000", j(en, "window.HDHPPPO.oopCost(100000, %s)" % json.dumps(pl)), 6000)
pl2 = dict(deductible=750, coinsurance=0.10, oopMax=4000)
check("en OOP PPO 3,000 = 975", j(en, "window.HDHPPPO.oopCost(3000, %s)" % json.dumps(pl2)), 975)
check("en OOP PPO 100,000 cap 4,000", j(en, "window.HDHPPPO.oopCost(100000, %s)" % json.dumps(pl2)), 4000)

r = en_at(3000)
check("en 기본 HDHP OOP 3,000", r["hOop"], 3000)
check("en 기본 your HSA 4,000 (한도-고용주)", r["yourHsa"], 4000)
check("en 기본 HSA 절세 1,386", r["hsaSaved"], 1386.0, 1e-6)
check("en 기본 HDHP net 2,814", r["hdhpNet"], 2814.0, 1e-6)
check("en 기본 HSA 잔액 1,500", r["hsaLeft"], 1500)
check("en 기본 PPO OOP 975", r["pOop"], 975)
check("en 기본 FSA 사용 975", r["fsaUsed"], 975)
check("en 기본 FSA 절세 337.84", r["fsaSaved"], 337.8375, 1e-6)
check("en 기본 PPO net 3,237.16", r["ppoNet"], 3237.1625, 1e-6)
check("en 기본 차이 423.16", r["diff"], 423.1625, 1e-6)
check("en 기본 HDHP 우세", r["cheaper"], "HDHP")
be = j(en, "window.HDHPPPO.breakEven(%s)" % json.dumps(en_plan()))
check("en 손익분기 존재", be["exists"], True)
check("en 손익분기 ≈ 6,142.68", be["spend"], 6142.68, 0.05)

r = en_at(0)
check("en 지출 0 HDHP net -186", r["hdhpNet"], -186.0, 1e-6)
check("en 지출 0 PPO net 2,600", r["ppoNet"], 2600.0, 1e-6)
check("en 지출 0 HDHP 우세", r["cheaper"], "HDHP")
r = en_at(7500)
check("en 7,500 HDHP OOP 3,900", r["hOop"], 3900)
check("en 7,500 HDHP net 3,714", r["hdhpNet"], 3714.0, 1e-6)
check("en 7,500 PPO OOP 1,425", r["pOop"], 1425)
check("en 7,500 PPO net 3,531.24", r["ppoNet"], 3531.2375, 1e-6)
check("en 7,500 PPO 우세", r["cheaper"], "PPO")
r = en_at(25000)
check("en 25,000 HDHP OOP cap 6,000", r["hOop"], 6000)
check("en 25,000 HDHP net 5,814", r["hdhpNet"], 5814.0, 1e-6)
check("en 25,000 PPO OOP 3,175", r["pOop"], 3175)
check("en 25,000 PPO net 4,674.86", r["ppoNet"], 4674.8625, 1e-6)
check("en 25,000 PPO 우세", r["cheaper"], "PPO")

r = en_at(3000, payroll=False)
check("en payroll 아님 절세 1,080", r["hsaSaved"], 1080.0, 1e-6)
check("en payroll 아님 HDHP net 3,120", r["hdhpNet"], 3120.0, 1e-6)
check("en payroll 아님 PPO net 3,311.75", r["ppoNet"], 3311.75, 1e-6)

r = en_at(3000, employerHsa=5000)
check("en 고용주 HSA 한도 초과 → 본인 0", r["yourHsa"], 0)
check("en 고용주 HSA 한도 초과 → 절세 0", r["hsaSaved"], 0)

r = en_at(3000, fsaLimit=0)
check("en FSA 0 → 사용 0", r["fsaUsed"], 0)
check("en FSA 0 → PPO net 3,575", r["ppoNet"], 3575.0, 1e-6)
r = en_at(3000, fsaLimit=500)
check("en FSA 500 → 사용 500", r["fsaUsed"], 500)
check("en FSA 500 → 절세 173.25", r["fsaSaved"], 173.25, 1e-6)
check("en FSA 500 → PPO net 3,401.75", r["ppoNet"], 3401.75, 1e-6)

r = en_at(3000, year=2026, coverage="family", age=55,
          hdhp=dict(premium=3200, deductible=3400, coinsurance=0.20, oopMax=17000),
          ppo=dict(premium=4800, deductible=1500, coinsurance=0.10, oopMax=8000), yourHsa=8750)
check("en 2026 family 55세 your HSA 8,750 (고용주 0 가정)", r["hsaLeft"], 0) if False else None
r = en_at(3000, year=2026, coverage="family", age=55,
          hdhp=dict(premium=3200, deductible=3400, coinsurance=0.20, oopMax=17000),
          ppo=dict(premium=4800, deductible=1500, coinsurance=0.10, oopMax=8000), yourHsa=8750, employerHsa=0)
check("en 2026 family 55세 limit 9,750 반영", r["yourHsa"], 8750)
check("en 2026 family 55세 HSA 절세", r["hsaSaved"], 8750 * 0.3465, 1e-6)

e = j(en, "window.HDHPPPO.hdhpEligibility(2027, 'self', 1750, 8700)")
check("en HDHP 2027 self 경계 통과", e["qualifies"], True)
e = j(en, "window.HDHPPPO.hdhpEligibility(2027, 'self', 1700, 8700)")
check("en HDHP 2027 self 공제 부족", e["dedOk"], False)
e = j(en, "window.HDHPPPO.hdhpEligibility(2027, 'self', 1750, 8800)")
check("en HDHP 2027 self OOP 초과", e["oopOk"], False)
e = j(en, "window.HDHPPPO.hdhpEligibility(2026, 'self', 1700, 8500)")
check("en HDHP 2026 self 경계 통과", e["qualifies"], True)
e = j(en, "window.HDHPPPO.hdhpEligibility(2027, 'family', 3500, 17400)")
check("en HDHP 2027 family 경계 통과", e["qualifies"], True)

be2 = j(en, "window.HDHPPPO.breakEven(%s)" % json.dumps(en_plan(employerHsa=3000)))
check("en 고용주 HSA 3,000 → 전 구간 HDHP 우세", be2["note"], "hdhpAlways")
be2b = j(en, "window.HDHPPPO.breakEven(%s)" % json.dumps(en_plan(employerHsa=2000)))
check("en 고용주 HSA 2,000 → 손익분기 ≈ 13,422.67", be2b["spend"], 13422.67, 0.05)
be3 = j(en, "window.HDHPPPO.breakEven(%s)" % json.dumps(en_plan(hdhp=dict(premium=5000, deductible=3000, coinsurance=0.20, oopMax=6000))))
check("en HDHP 프리미엄 5,000 → 전 구간 PPO 우세", be3["note"], "ppoAlways")

check("en DOM 기본 finalBalance", en.eval("document.getElementById('finalBalance').textContent"), "HDHP costs less — by $423 a year")
check("en DOM 기본 hdhpCost $2,814", en.eval("document.getElementById('hdhpCost').textContent"), "$2,814")
check("en DOM 기본 ppoCost $3,237", en.eval("document.getElementById('ppoCost').textContent"), "$3,237")
check("en DOM 기본 breakEven $6,143 spending", en.eval("document.getElementById('breakEven').textContent"), "$6,143 spending")
check("en DOM 기본 HDHP ✓", en.eval("document.getElementById('hdhpValue').textContent"), "HDHP ✓")
check("en DOM scenarioBody 10행", en.eval("document.getElementById('scenarioBody').innerHTML").count("<tr") == 10, True)
check("en DOM scenarioBody current 표시", "(current)" in en.eval("document.getElementById('scenarioBody').innerHTML"), True)
en2 = make_ctx(SITE / "en" / "tools" / "hdhp-vs-ppo" / "index.html", dict(EN_VALS, spend="10000"))
check("en2 지출 10,000 → PPO 우세", en2.eval("document.getElementById('finalBalance').textContent"), "PPO costs less — by $519 a year")
check("en2 verdict warn", "verdict warn" in en2.eval("document.getElementById('verdict').className"), True)
en3 = make_ctx(SITE / "en" / "tools" / "hdhp-vs-ppo" / "index.html", dict(EN_VALS, hDeductible="1000"))
check("en3 HDHP 조건 미달 → Not HSA-qualified", en3.eval("document.getElementById('hdhpValue').textContent"), "Not HSA-qualified")
check("en3 verdict bad", "verdict bad" in en3.eval("document.getElementById('verdict').className"), True)
en4 = make_ctx(SITE / "en" / "tools" / "hdhp-vs-ppo" / "index.html", dict(EN_VALS, pOop="13000"))
check("en4 PPO OOP ACA 초과 → warn", "verdict warn" in en4.eval("document.getElementById('verdict').className"), True)
en5 = make_ctx(SITE / "en" / "tools" / "hdhp-vs-ppo" / "index.html", dict(EN_VALS, year="2026", coverage="family", hDeductible="3400", hOop="17000", pOop="8000", yourHsa="8750"))
check("en5 2026 family hdhpValue HDHP ✓", en5.eval("document.getElementById('hdhpValue').textContent"), "HDHP ✓")

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
