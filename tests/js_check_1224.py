#!/usr/bin/env python3
"""2026-12-24 발행 3종 JS 계산 로직 검증 (QuickJS).

대상:
  KO comprehensive-real-estate-tax (2026·2027 종합부동산세)
  EN roth-ira (US Roth IRA Growth & Income Limit 2026–2027)
  JP take-home-pay-2026 (手取り計算 2026 令和8年分)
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
# KO: comprehensive-real-estate-tax
# =====================================================================
KO_VALS = {
    "price": "200000", "houses": "1", "year": "2026", "resident": "yes", "title": "single",
    "resident-house": "0", "age": "0.3", "hold": "0.4", "res": "0.4", "fmv": "70", "prior": "0",
}
ko = make_ctx(JEOLSE / "comprehensive-real-estate-tax" / "index.html", KO_VALS)

# 재산세 (본세 + 도시지역분 + 지방교육세)
p = j(ko, "window.CRET.propertyTax(2000000000,true)")
check("ko pt 20억 1주택 fmv 45%", p["fmv"], 0.45)
check("ko pt 20억 1주택 과표 9억", p["base"], 900000000)
check("ko pt 20억 1주택 본세 297만", p["main"], 2970000)
check("ko pt 20억 1주택 도시지역분 126만", p["urban"], 1260000)
check("ko pt 20억 1주택 지방교육세 59.4만", p["edu"], 594000)
check("ko pt 20억 1주택 합계 482.4만", p["total"], 4824000)
p = j(ko, "window.CRET.propertyTax(2000000000,false)")
check("ko pt 20억 다주택 fmv 60%", p["fmv"], 0.6)
check("ko pt 20억 다주택 합계 668.4만", p["total"], 6684000)
p = j(ko, "window.CRET.propertyTax(1000000000,true)")
check("ko pt 10억 1주택 합계 203.4만", p["total"], 2034000)
p = j(ko, "window.CRET.propertyTax(300000000,true)")
check("ko pt 3억 1주택 fmv 43%", p["fmv"], 0.43)
check("ko pt 3억 1주택 과표 1.29억", p["base"], 129000000)

# 2026 세율표 선택
b = j(ko, "window.CRET.pickBracket(480000000,2026,1)")
check("ko 2026 2주택이하 4.8억 0.7%", b["rate"], 0.007)
check("ko 2026 2주택이하 4.8억 누진 60만", b["ded"], 600000)
b = j(ko, "window.CRET.pickBracket(1260000000,2026,3)")
check("ko 2026 3주택 12.6억 2.0%", b["rate"], 0.02)
check("ko 2026 3주택 12.6억 누진 1,440만", b["ded"], 14400000)
b = j(ko, "window.CRET.pickBracket(420000000,2027,1)")
check("ko 2027 2주택이하 4.2억 0.7%", b["rate"], 0.007)
b = j(ko, "window.CRET.pickBracket(945000000,2027,1)")
check("ko 2027 2주택이하 9.45억 1.3%", b["rate"], 0.013)
check("ko 2027 2주택이하 9.45억 누진 420만", b["ded"], 4200000)
b = j(ko, "window.CRET.pickBracket(2000000000,2027,1)")
check("ko 2027 2주택이하 20억 1.5%", b["rate"], 0.015)
check("ko 2027 2주택이하 20억 누진 660만", b["ded"], 6600000)
b = j(ko, "window.CRET.pickBracket(2000000000,2027,3)")
check("ko 2028표 20억 2.0%", b["rate"], 0.02)
check("ko 2028표 20억 누진 1,260만", b["ded"], 12600000)
b = j(ko, "window.CRET.pickBracket(10000000000,2026,1)")
check("ko 2026 94억 초과 2.7%", b["rate"], 0.027)
check("ko 2026 94억 초과 누진 1억180만", b["ded"], 101800000)
b = j(ko, "window.CRET.pickBracket(10000000000,2027,1)")
check("ko 2027 94억 초과 3.5%", b["rate"], 0.035)
check("ko 2027 94억 초과 누진 1억2,930만", b["ded"], 129300000)
b = j(ko, "window.CRET.pickBracket(10000000000,2027,3)")
check("ko 2028 94억 초과 5.0%", b["rate"], 0.05)
check("ko 2028 94억 초과 누진 1억8,160만", b["ded"], 181600000)


def ko_tax(**over):
    q = dict(price=2000000000, houses=1, year=2026, resident=True, couple=False, residentRatio=0.0,
             ageRate=0.3, holdRate=0.4, holdRate2027=0.2, resRate=0.4, fmv2027=0.7, priorTotal=0)
    q.update(over)
    return j(ko, "window.CRET.calcHousehold(%s)" % json.dumps(q))


# 기본값: 2026, 1세대 1주택 거주 20억, 65~69세(30%) + 보유 10~15년(40%)
r = ko_tax()
check("ko 기본 과세표준 4.8억", r["base"], 480000000)
check("ko 기본 산출세액 276만", r["taxRaw"], 2760000)
check("ko 기본 재산세 중복분 1,157,760", r["propOffset"], 1157760)
check("ko 기본 재산세 공제 후 1,602,240", r["afterProp"], 1602240)
check("ko 기본 공제율 70%", r["creditRate"], 0.7)
check("ko 기본 세액공제 1,121,568", r["credit"], 1121568)
check("ko 기본 종부세 480,672", r["finalJong"], 480672)
check("ko 기본 농특세 96,134", r["farm"], 96134)
check("ko 기본 합계 576,806", r["total"], 576806)
check("ko 기본 재산세 482.4만", r["prop"]["total"], 4824000)
check("ko 기본 총보유세 5,400,806", r["grandTotal"], 5400806)

# 납세의무 기준
r = ko_tax(price=1200000000)
check("ko 2026 1주택 12억 이하 납세의무 없음", r["liable"], False)
check("ko 2026 1주택 12억 합계 0", r["total"], 0)
r = ko_tax(price=1300000000, ageRate=0, holdRate=0, resRate=0)
check("ko 2026 1주택 13억 과표 6,000만", r["base"], 60000000)
check("ko 2026 1주택 13억 산출 30만", r["taxRaw"], 300000)
check("ko 2026 1주택 13억 재산세공제 132,507", r["propOffset"], 132507)
check("ko 2026 1주택 13억 종부세 167,493", r["finalJong"], 167493)
check("ko 2026 1주택 13억 합계 200,991", r["total"], 200991)

# 3주택 이상 (2026) 30억
r = ko_tax(price=3000000000, houses=3)
check("ko 2026 3주택 30억 공제 9억", r["deduct"], 900000000)
check("ko 2026 3주택 30억 과표 12.6억", r["base"], 1260000000)
check("ko 2026 3주택 30억 산출 1,080만", r["taxRaw"], 10800000)
check("ko 2026 3주택 30억 재산세공제 4,369,680", r["propOffset"], 4369680)
check("ko 2026 3주택 30억 세액공제 0", r["credit"], 0)
check("ko 2026 3주택 30억 종부세 6,430,320", r["finalJong"], 6430320)
check("ko 2026 3주택 30억 농특세 1,286,064", r["farm"], 1286064)
check("ko 2026 3주택 30억 합계 7,716,384", r["total"], 7716384)

# 2027 개정: 1세대 1주택 거주 20억
r = ko_tax(year=2027)
check("ko 2027 거주 1주택 공제 14억", r["deduct"], 1400000000)
check("ko 2027 거주 1주택 과표 4.2억(fmv 70%)", r["base"], 420000000)
check("ko 2027 거주 1주택 산출 234만", r["taxRaw"], 2340000)
check("ko 2027 거주 1주택 재산세공제 1,013,040", r["propOffset"], 1013040)
check("ko 2027 거주 1주택 공제율 70%(거주40 vs 보유경과20)", r["creditRate"], 0.7)
check("ko 2027 거주 1주택 세액공제 928,872", r["credit"], 928872)
check("ko 2027 거주 1주택 종부세 398,088", r["finalJong"], 398088)
check("ko 2027 거주 1주택 농특세 79,617", r["farm"], 79617)
check("ko 2027 거주 1주택 합계 477,705", r["total"], 477705)

# fmv 2027 가정 80%
r = ko_tax(year=2027, fmv2027=0.8)
check("ko 2027 fmv 80% 과표 4.8억", r["base"], 480000000)
check("ko 2027 fmv 80% 산출 276만", r["taxRaw"], 2760000)

# 2027 비거주: 기준 14억, 공제 12억
r = ko_tax(year=2027, resident=False, price=1300000000, ageRate=0, holdRate=0, resRate=0.4)
check("ko 2027 비거주 13억 납세의무 없음(기준 14억)", r["liable"], False)
check("ko 2027 비거주 13억 합계 0", r["total"], 0)
r = ko_tax(year=2027, resident=False, price=1500000000, ageRate=0.3, holdRate=0.4, resRate=0.5)
check("ko 2027 비거주 15억 공제 12억", r["deduct"], 1200000000)
check("ko 2027 비거주 15억 과표 2.1억", r["base"], 210000000)
check("ko 2027 비거주 15억 산출 105만", r["taxRaw"], 1050000)
check("ko 2027 비거주 15억 공제율 50%(거주공제 0·보유경과 20+연령 30)", r["creditRate"], 0.5)
check("ko 2027 비거주 15억 세액공제 284,970", r["credit"], 284970)
check("ko 2027 비거주 15억 합계 341,964", r["total"], 341964)

# 부부 공동명의 (2027 거주: 각 9억)
r = ko_tax(year=2027, couple=True)
check("ko 2027 공동명의 거주 공제 합산 18억", r["deduct"], 1800000000)
check("ko 2027 공동명의 거주 과표 합산 1.4억", r["base"], 140000000)
check("ko 2027 공동명의 거주 종부세 124,572", r["finalJong"], 124572)
check("ko 2027 공동명의 거주 합계 149,486", r["total"], 149486)
r = ko_tax(year=2027, couple=True, resident=False, ageRate=0.3, holdRate=0.4, resRate=0.0)
check("ko 2027 공동명의 비거주 공제 합산 12억", r["deduct"], 1200000000)
check("ko 2027 공동명의 비거주 과표 합산 5.6억", r["base"], 560000000)
check("ko 2027 공동명의 비거주 공제율 50%", r["creditRate"], 0.5)
check("ko 2027 공동명의 비거주 합계 996,576", r["total"], 996576)
r = ko_tax(couple=True)
check("ko 2026 공동명의 공제 합산 18억", r["deduct"], 1800000000)
check("ko 2026 공동명의 합계 128,131", r["total"], 128131)

# 다주택 2027 공제: 4억 + 5억 × 거주주택 비율
r = ko_tax(year=2027, houses=2, residentRatio=0.5)
check("ko 2027 2주택 공제 6.5억", r["deduct"], 650000000)
check("ko 2027 2주택 과표 9.45억", r["base"], 945000000)
check("ko 2027 2주택 산출 808.5만", r["taxRaw"], 8085000)
check("ko 2027 2주택 세액공제 0", r["credit"], 0)
check("ko 2027 2주택 종부세 4,926,810", r["finalJong"], 4926810)
check("ko 2027 2주택 합계 5,912,172", r["total"], 5912172)
r = ko_tax(year=2027, houses=2, residentRatio=0.0)
check("ko 2027 2주택 비거주 공제 4억", r["deduct"], 400000000)
r = ko_tax(year=2027, houses=3, price=3000000000, residentRatio=0.5)
check("ko 2027 3주택 30억 과표 16.45억", r["base"], 1645000000)
check("ko 2027 3주택 30억 산출 2,030만", r["taxRaw"], 20300000)
check("ko 2027 3주택 30억 재산세공제 5,704,860", r["propOffset"], 5704860)

# 세액공제 한도: 2027년 800만원, 2026년 한도 없음
r = ko_tax(price=5000000000, ageRate=0.4, holdRate=0.5, resRate=0.5)
check("ko 2026 50억 공제율 80%(90%→80% 상한)", r["creditRate"], 0.8)
check("ko 2026 50억 세액공제 한도 없음 14,098,828", r["credit"], 14098828)
check("ko 2026 50억 종부세 3,524,708", r["finalJong"], 3524708)
r = ko_tax(year=2027, price=5000000000, ageRate=0.4, holdRate=0.5, resRate=0.5)
check("ko 2027 50억 공제금액 800만 상한", r["credit"], 8000000)
check("ko 2027 50억 종부세 16,650,224", r["finalJong"], 16650224)

# 세부담 상한 150%
r = ko_tax(priorTotal=3000000)
check("ko 상한 prior 300만 → 초과세액 804,672", r["capApplied"], 804672)
check("ko 상한 prior 300만 → 종부세 0", r["finalJong"], 0)
check("ko 상한 prior 300만 → 합계 0", r["total"], 0)
r = ko_tax(priorTotal=3400000)
check("ko 상한 prior 340만 → 초과세액 204,672", r["capApplied"], 204672)
check("ko 상한 prior 340만 → 종부세 276,000", r["finalJong"], 276000)
check("ko 상한 prior 340만 → 합계 331,200", r["total"], 331200)
r = ko_tax(priorTotal=100000000)
check("ko 상한 prior 1억 → 상한 미적용", r["capApplied"], 0)
check("ko 상한 prior 1억 → 종부세 480,672", r["finalJong"], 480672)

# render 동작 (DOM 스텁)
check("ko hero-value 58만원", ko.eval("document.getElementById('hero-value').textContent"), "58만원")
check("ko detail-body 생성", ko.eval("document.getElementById('detail-body').innerHTML").count("<tr") >= 15, True)
check("ko title-body 2행", ko.eval("document.getElementById('title-body').innerHTML").count("<tr") == 2, True)
check("ko year-body 10행", ko.eval("document.getElementById('year-body').innerHTML").count("<tr") == 10, True)
check("ko price-body 6행", ko.eval("document.getElementById('price-body').innerHTML").count("<tr") == 6, True)
# readForm 값 반영
ko2 = make_ctx(JEOLSE / "comprehensive-real-estate-tax" / "index.html",
               dict(KO_VALS, year="2027", title="couple", age="0.4", hold="0.5", res="0.5", prior="3400"))
f = j(ko2, "window.CRET.readForm()")
check("ko readForm year 2027", f["year"], 2027)
check("ko readForm couple", f["couple"], True)
check("ko readForm holdRate2027 0.25", f["holdRate2027"], 0.25)
check("ko readForm priorTotal", f["priorTotal"], 34000000)
check("ko readForm fmv2027", f["fmv2027"], 0.7)


# =====================================================================
# EN: roth-ira
# =====================================================================
EN_VALS = {
    "taxYear": "2027", "filing": "single", "magi": "120000", "earned": "120000", "age": "35",
    "retireAge": "65", "balance": "30000", "contribution": "7500", "ret": "7.0", "covered": "no",
    "curTax": "24", "retTax": "22", "ltcg": "15",
}
en = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", EN_VALS)

# Roth IRA 한도·소득 구간
r = j(en, "window.ROTH.rothLimit(2026,'single',153000,35,200000)")
check("en 2026 single 153,000 full 7,500", r["allowed"], 7500)
check("en 2026 single 153,000 base", r["base"], 7500)
r = j(en, "window.ROTH.rothLimit(2026,'single',152000,35,200000)")
check("en 2026 single 152,000 full", r["allowed"], 7500)
r = j(en, "window.ROTH.rothLimit(2026,'single',160500,35,200000)")
check("en 2026 single 중간 3,750", r["allowed"], 3750)
check("en 2026 single 중간 reduced 3,750", r["reducedByIncome"], 3750)
r = j(en, "window.ROTH.rothLimit(2026,'single',168000,35,200000)")
check("en 2026 single 168,000 → 0", r["allowed"], 0)
r = j(en, "window.ROTH.rothLimit(2026,'single',160500,50,200000)")
check("en 2026 single 50세 base 8,600", r["base"], 8600)
check("en 2026 single 50세 중간 4,300", r["allowed"], 4300)
r = j(en, "window.ROTH.rothLimit(2026,'hoh',160500,35,200000)")
check("en 2026 hoh single과 동일 3,750", r["allowed"], 3750)
r = j(en, "window.ROTH.rothLimit(2026,'mfj',247000,35,200000)")
check("en 2026 mfj 247,000 중간 3,750", r["allowed"], 3750)
r = j(en, "window.ROTH.rothLimit(2026,'mfj',252000,35,200000)")
check("en 2026 mfj 252,000 → 0", r["allowed"], 0)
r = j(en, "window.ROTH.rothLimit(2027,'single',158000,35,200000)")
check("en 2027 single 158,000 full", r["allowed"], 7500)
r = j(en, "window.ROTH.rothLimit(2027,'single',158001,35,200000)")
check("en 2027 single 158,001 → 7,499", r["allowed"], 7499)
r = j(en, "window.ROTH.rothLimit(2027,'single',165500,35,200000)")
check("en 2027 single 165,500 → 3,750", r["allowed"], 3750)
r = j(en, "window.ROTH.rothLimit(2027,'single',170000,35,200000)")
check("en 2027 single 170,000 → 1,500", r["allowed"], 1500)
r = j(en, "window.ROTH.rothLimit(2027,'single',173000,35,200000)")
check("en 2027 single 173,000 → 0", r["allowed"], 0)
r = j(en, "window.ROTH.rothLimit(2027,'mfj',255000,35,200000)")
check("en 2027 mfj 255,000 → 3,750", r["allowed"], 3750)
r = j(en, "window.ROTH.rothLimit(2027,'mfj',250000,35,200000)")
check("en 2027 mfj 250,000 full", r["allowed"], 7500)
r = j(en, "window.ROTH.rothLimit(2027,'mfs',5000,35,200000)")
check("en 2027 mfs 5,000 → 3,750", r["allowed"], 3750)
r = j(en, "window.ROTH.rothLimit(2027,'mfs',10000,35,200000)")
check("en 2027 mfs 10,000 → 0", r["allowed"], 0)
r = j(en, "window.ROTH.rothLimit(2027,'single',120000,35,5000)")
check("en earned income 상한 5,000", r["allowed"], 5000)
check("en earned income 제한 플래그", r["limitedByEarned"], True)
r = j(en, "window.ROTH.rothLimit(2027,'single',120000,35,0)")
check("en earned 0 → 0", r["allowed"], 0)
r = j(en, "window.ROTH.rothLimit(2027,'single',120000,50,200000)")
check("en 2027 50세 8,600", r["allowed"], 8600)

# Traditional IRA 공제 구간
t = j(en, "window.ROTH.tradDeductible(2026,'single',85000,35,'yes')")
check("en trad 2026 single 85,000 → 4,500", t["deductible"], 4500)
t = j(en, "window.ROTH.tradDeductible(2026,'single',80000,35,'yes')")
check("en trad 2026 single 80,000 full", t["deductible"], 7500)
t = j(en, "window.ROTH.tradDeductible(2026,'single',95000,35,'yes')")
check("en trad 2026 single 95,000 → 0", t["deductible"], 0)
t = j(en, "window.ROTH.tradDeductible(2027,'single',88000,35,'yes')")
check("en trad 2027 single 88,000 → 3,750", t["deductible"], 3750)
t = j(en, "window.ROTH.tradDeductible(2027,'mfj',140000,35,'yes')")
check("en trad 2027 mfj 140,000 → 4,875", t["deductible"], 4875)
t = j(en, "window.ROTH.tradDeductible(2027,'mfj',255000,35,'spouse')")
check("en trad 2027 mfj spouse 255,000 → 3,750", t["deductible"], 3750)
t = j(en, "window.ROTH.tradDeductible(2026,'mfj',250000,50,'spouse')")
check("en trad 2026 mfj spouse 250,000 50세 → 1,720", t["deductible"], 1720)
t = j(en, "window.ROTH.tradDeductible(2027,'single',200000,35,'no')")
check("en trad 미가입 full 7,500", t["deductible"], 7500)

# 성장 함수
g = j(en, "window.ROTH.grow(1000,100,0.10,1)")
check("en grow 1년", g["balance"], 1200)
g = j(en, "window.ROTH.grow(1000,100,0.10,2)")
check("en grow 2년", g["balance"], 1420, 0.01)

# 기본 투영: 2027, single, MAGI 120,000, 35→65, 잔액 30,000, 7,500/년, 7%
r = j(en, "window.ROTH.project(window.ROTH.readForm())")
check("en 기본 allowed 7,500", r["limit"]["allowed"], 7500)
check("en 기본 annual 7,500", r["annual"], 7500)
check("en 기본 years 30", r["years"], 30)
check("en 기본 로스 잔액 $936,824", r["roth"]["balance"], 936823.55, 0.05)
check("en 기본 로스 원금 $255,000", r["roth"]["basis"], 255000)
check("en 기본 로스 성장 $681,824", r["roth"]["growth"], 681823.55, 0.05)
check("en 기본 로스 세후=잔액", r["roth"]["afterTax"], r["roth"]["balance"])
check("en 기본 Traditional 공제 가능", r["trad"]["kind"], "deductible")
check("en 기본 Traditional 세전 납입(30년) 296,053", r["trad"]["contributedPreTax"], 296052.63, 0.05)
check("en 기본 Traditional 잔액 $1,232,663", r["trad"]["balance"], 1232662.56, 0.05)
check("en 기본 Traditional 세금 $271,186", r["trad"]["taxAtRet"], 271185.76, 0.05)
check("en 기본 Traditional 세후 $961,477", r["trad"]["afterTax"], 961476.80, 0.05)
check("en 기본 과세계좌 잔액 = 로스 잔액", r["taxable"]["balance"], r["roth"]["balance"])
check("en 기본 과세계좌 세금 $102,274", r["taxable"]["taxAtRet"], 102273.53, 0.05)
check("en 기본 과세계좌 세후 $834,550", r["taxable"]["afterTax"], 834550.02, 0.05)
check("en 기본 로스 우위 $102,274", r["advantage"], 102273.53, 0.05)
check("en 기본 30행", len(r["roth"]["rows"]), 30)
check("en 기본 첫해 성장 $2,100", r["roth"]["rows"][0]["growth"], 2100, 0.01)
check("en 기본 첫해 잔액 $39,600", r["roth"]["rows"][0]["balance"], 39600, 0.01)

# 단계적 감소: MAGI 165,500 → 3,750/년
en2 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, magi="165500"))
r = j(en2, "window.ROTH.project(window.ROTH.readForm())")
check("en 감소 allowed 3,750", r["limit"]["allowed"], 3750)
check("en 감소 annual 3,750", r["annual"], 3750)
check("en 감소 로스 잔액", r["roth"]["balance"], 228367.62 + 3750 * ((1.07 ** 30 - 1) / 0.07), 0.05)

# 소득 초과: 180,000 → 0
en3 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, magi="180000"))
r = j(en3, "window.ROTH.project(window.ROTH.readForm())")
check("en 초과 allowed 0", r["limit"]["allowed"], 0)
check("en 초과 annual 0", r["annual"], 0)
check("en 초과 로스 잔액 = 기존 잔액 성장", r["roth"]["balance"], 30000 * (1.07 ** 30), 0.01)

# 희망 납입액이 한도 초과
en4 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, contribution="10000"))
r = j(en4, "window.ROTH.project(window.ROTH.readForm())")
check("en 희망 10,000 → 7,500 상한", r["annual"], 7500)
check("en desiredCapped", r["desiredCapped"], True)

# 50세 이상 catch-up 2026
en5 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, taxYear="2026", age="55", contribution="8600"))
r = j(en5, "window.ROTH.project(window.ROTH.readForm())")
check("en 2026 55세 base 8,600", r["limit"]["base"], 8600)
check("en 2026 55세 annual 8,600", r["annual"], 8600)
check("en 2026 55세 years 10", r["years"], 10)

# 직장연금 가입 + MAGI 100,000(2026 single) → Traditional 비공제
en6 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, taxYear="2026", covered="yes", magi="100000"))
r = j(en6, "window.ROTH.project(window.ROTH.readForm())")
check("en 비공제 Traditional kind", r["trad"]["kind"], "non-deductible")
check("en 비공제 Traditional 세후 < 로스", r["trad"]["afterTax"] < r["roth"]["afterTax"], True)
check("en 비공제 Traditional 잔액 = 로스 잔액", r["trad"]["balance"], r["roth"]["balance"])

# 과세계좌 세율 0% 면 세금 0
en7 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, ltcg="0"))
r = j(en7, "window.ROTH.project(window.ROTH.readForm())")
check("en LTCG 0% → 과세계좌 세금 0", r["taxable"]["taxAtRet"], 0)
check("en LTCG 0% → 로스 우위 0", r["advantage"], 0, 0.01)

# 은퇴나이 ≤ 나이 → 0년
en8 = make_ctx(SITE / "en" / "tools" / "roth-ira" / "index.html", dict(EN_VALS, retireAge="35"))
r = j(en8, "window.ROTH.project(window.ROTH.readForm())")
check("en years 0", r["years"], 0)
check("en years 0 로스 잔액 = 기존 잔액", r["roth"]["balance"], 30000)

# render DOM
check("en finalBalance $936,824", en.eval("document.getElementById('finalBalance').textContent"), "$936,824")
check("en allowed $7,500", en.eval("document.getElementById('allowed').textContent"), "$7,500")
check("en yearBody 30행", en.eval("document.getElementById('yearBody').innerHTML").count("<tr>") == 30, True)
check("en compareBody 3행", en.eval("document.getElementById('compareBody').innerHTML").count("<tr") == 3, True)
check("en phaseBody 7행", en.eval("document.getElementById('phaseBody').innerHTML").count("<tr>") == 7, True)
check("en verdict good 클래스", "verdict good" in en.eval("document.getElementById('verdict').className"), True)
check("en 소득초과 verdict bad", "verdict bad" in en3.eval("document.getElementById('verdict').className"), True)
check("en 감소 verdict warn", "verdict warn" in en2.eval("document.getElementById('verdict').className"), True)


# =====================================================================
# JP: take-home-pay-2026
# =====================================================================
JP_VALS = {
    "annual": "5000000", "bonusPct": "0", "ageBracket": "lt40", "pref": "12",
    "spouse": "0", "other": "0", "depGeneral": "0", "depSpecific": "0",
}
jp = make_ctx(SITE / "jp" / "tools" / "take-home-pay-2026" / "index.html", JP_VALS)

# 給与所得控除 (令和8年分)
check("jp 給与所得控除 200万 = 74万", jp.eval("window.TEDORI.salaryDeduction(2000000)"), 740000)
check("jp 給与所得控除 100万 = 74万", jp.eval("window.TEDORI.salaryDeduction(1000000)"), 740000)
check("jp 給与所得控除 300万 = 98万", jp.eval("window.TEDORI.salaryDeduction(3000000)"), 980000)
check("jp 給与所得控除 500万 = 144万", jp.eval("window.TEDORI.salaryDeduction(5000000)"), 1440000)
check("jp 給与所得控除 600万 = 164万", jp.eval("window.TEDORI.salaryDeduction(6000000)"), 1640000)
check("jp 給与所得控除 700万 = 180万", jp.eval("window.TEDORI.salaryDeduction(7000000)"), 1800000)
check("jp 給与所得控除 800万 = 190万", jp.eval("window.TEDORI.salaryDeduction(8000000)"), 1900000)
check("jp 給与所得控除 900万 = 195万", jp.eval("window.TEDORI.salaryDeduction(9000000)"), 1950000)
check("jp 給与所得 500万 = 356万", jp.eval("window.TEDORI.salaryIncome(5000000)"), 3560000)
check("jp 給与所得 220万 = 146万", jp.eval("window.TEDORI.salaryIncome(2200000)"), 1460000)

# 基礎控除
check("jp 基礎控除 356万 → 104万", jp.eval("window.TEDORI.basicDeductionIncome(3560000)"), 1040000)
check("jp 基礎控除 489万 → 104万", jp.eval("window.TEDORI.basicDeductionIncome(4890000)"), 1040000)
check("jp 基礎控除 500万 → 67万", jp.eval("window.TEDORI.basicDeductionIncome(5000000)"), 670000)
check("jp 基礎控除 655万 → 67万", jp.eval("window.TEDORI.basicDeductionIncome(6550000)"), 670000)
check("jp 基礎控除 800万 → 62万", jp.eval("window.TEDORI.basicDeductionIncome(8000000)"), 620000)

# 所得税速算表
b = j(jp, "window.TEDORI.pickIncomeBracket(1796852)")
check("jp 税率 179.7만 5%", b["rate"], 0.05)
b = j(jp, "window.TEDORI.pickIncomeBracket(2438600)")
check("jp 税率 243.9만 10%", b["rate"], 0.10)
check("jp 税率 10% 控除 97,500", b["ded"], 97500)
b = j(jp, "window.TEDORI.pickIncomeBracket(3507376)")
check("jp 税率 350.7만 20%", b["rate"], 0.20)
check("jp 税率 20% 控除 427,500", b["ded"], 427500)


def jp_calc(**over):
    q = dict(annual=5000000, bonusPct=0, ageBracket="lt40", pref=12, spouse=0, depGeneral=0, depSpecific=0, other=0)
    q.update(over)
    return j(jp, "window.TEDORI.calc(%s)" % json.dumps(q))


# 社会保険料
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'lt40',pref:12})")
check("jp 500万 東京 健康保険 242,310", s["kenko"], 242310)
check("jp 500万 東京 支援金 5,658", s["shien"], 5658)
check("jp 500万 東京 介護 0", s["kaigo"], 0)
check("jp 500万 東京 厚生年金 450,180", s["nenkin"], 450180)
check("jp 500万 東京 雇用保険 25,000", s["koyo"], 25000)
check("jp 500万 東京 社会保険料計 723,148", s["total"], 723148)
check("jp 500万 標準報酬月額 41万", s["stdMonthly"], 410000)
check("jp 500万 東京 料率 9.85", s["prefRate"], 9.85)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'40to64',pref:12})")
check("jp 500万 40〜64 介護 39,852", s["kaigo"], 39852)
check("jp 500万 40〜64 計 763,000", s["total"], 763000)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'lt40',pref:14})")
check("jp 500万 新潟 健康保険 226,566", s["kenko"], 226566)
check("jp 500万 新潟 計 707,404", s["total"], 707404)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'lt40',pref:40})")
check("jp 500万 佐賀 健康保険 259,530", s["kenko"], 259530)
check("jp 500万 佐賀 計 740,368", s["total"], 740368)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'lt40',pref:125})")
check("jp pref 범위 밖 → 沖縄으로 보정", s["prefName"], "沖縄県")
s = j(jp, "window.TEDORI.socialInsurance({annual:10000000,bonusPct:0,ageBracket:'lt40',pref:12})")
check("jp 1000万 厚生年金 상한 713,700", s["nenkin"], 713700)
check("jp 1000万 健康保険 490,530", s["kenko"], 490530)
check("jp 1000万 支援金 11,454", s["shien"], 11454)
check("jp 1000万 社会保険料計 1,265,684", s["total"], 1265684)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:20,ageBracket:'lt40',pref:12})")
check("jp 500万 賞与20% 賞与額 100万", s["bonus"], 1000000)
check("jp 500万 賞与20% 健康保険 244,280", s["kenko"], 244280)
check("jp 500万 賞与20% 厚生年金 453,840", s["nenkin"], 453840)
check("jp 500万 賞与20% 計 728,824", s["total"], 728824)
s = j(jp, "window.TEDORI.socialInsurance({annual:5000000,bonusPct:0,ageBracket:'ge65',pref:12})")
check("jp 65세以上 介護 0", s["kaigo"], 0)

# 手取り 500万 東京 40歳未満 独身
r = jp_calc()
check("jp 500万 給与所得控除 144万", r["salaryDeduction"], 1440000)
check("jp 500万 給与所得 356万", r["salaryIncome"], 3560000)
check("jp 500万 社会保険料 723,148", r["social"]["total"], 723148)
check("jp 500万 課税所得 1,796,852", r["taxableIncome"], 1796852)
check("jp 500万 所得税 89,842", r["incomeTaxBase"], 89842)
check("jp 500万 復興特別所得税 1,886", r["fukko"], 1886)
check("jp 500万 所得税計 91,728", r["incomeTaxTotal"], 91728)
check("jp 500万 住民税課税所得 2,406,852", r["taxableResident"], 2406852)
check("jp 500万 調整控除 2,500", r["adjust"], 2500)
check("jp 500万 所得割 238,100", r["shotokuWari"], 238100)
check("jp 500万 住民税計 243,100", r["residentTotal"], 243100)
check("jp 500万 手取り 3,942,024", r["takeHome"], 3942024)
check("jp 500万 手取り率 78.8%", r["netRate"], 0.7884, 0.001)

# 年収別
check("jp 300万 手取り 2,414,369", jp_calc(annual=3000000)["takeHome"], 2414369)
check("jp 400万 手取り 3,182,679", jp_calc(annual=4000000)["takeHome"], 3182679)
check("jp 600万 手取り 4,661,867", jp_calc(annual=6000000)["takeHome"], 4661867)
check("jp 700万 手取り 5,320,448", jp_calc(annual=7000000)["takeHome"], 5320448)
check("jp 800万 手取り 5,956,020", jp_calc(annual=8000000)["takeHome"], 5956020)
check("jp 1000万 手取り 7,274,141", jp_calc(annual=10000000)["takeHome"], 7274141)
check("jp 1200万 手取り 8,553,523", jp_calc(annual=12000000)["takeHome"], 8553523)
r = jp_calc(annual=3000000)
check("jp 300万 住民税課税所得 1,149,300", r["taxableResident"], 1149300)
check("jp 300万 所得割 112,400", r["shotokuWari"], 112400)
r = jp_calc(annual=6000000)
check("jp 600万 所得税計 149,433", r["incomeTaxTotal"], 149433)
check("jp 600万 住民税 307,300", r["residentTotal"], 307300)

# 40〜64세 + 配偶者 + 扶養1人
r = jp_calc(ageBracket="40to64", spouse=380000, depGeneral=1)
check("jp 40〜64 介護保険 39,852", r["social"]["kaigo"], 39852)
check("jp 40〜64 社会保険料 763,000", r["social"]["total"], 763000)
check("jp 40〜64+가족 課税所得 997,000", r["taxableIncome"], 997000)
check("jp 40〜64+가족 所得税計 50,896", r["incomeTaxTotal"], 50896)
check("jp 40〜64+가족 調整控除 7,500", r["adjust"], 7500)
check("jp 40〜64+가족 住民税 168,200", r["residentTotal"], 168200)
check("jp 40〜64+가족 手取り 4,017,904", r["takeHome"], 4017904)
r = jp_calc(ageBracket="40to64")
check("jp 500万 40〜64 独身 手取り 3,908,106", r["takeHome"], 3908106)

# 賞与20%・その他控除・特定扶養
r = jp_calc(bonusPct=20)
check("jp 500万 賞与20% 社会保険料 728,824", r["social"]["total"], 728824)
check("jp 500万 賞与20% 手取り 3,937,138", r["takeHome"], 3937138)
r = jp_calc(other=500000)
check("jp その他控除 50万 課税所得 1,296,852", r["taxableIncome"], 1296852)
check("jp その他控除 50万 所得税 64,842＋復興1,361", r["incomeTaxTotal"], 66203)
check("jp その他控除 50万 住民税 193,100", r["residentTotal"], 193100)
check("jp その他控除 50万 手取り 4,017,549", r["takeHome"], 4017549)
r = jp_calc(depSpecific=1)
check("jp 特定扶養1人 人的控除差 23万", r["humanDiff"], 230000)
check("jp 特定扶養1人 調整控除 11,500", r["adjust"], 11500)
r = jp_calc(spouse=480000)
check("jp 配偶者70歳以上 人的控除差 10万", r["humanDiff"], 100000)

# render DOM
check("jp takeHome ¥3,942,024", jp.eval("document.getElementById('takeHome').textContent"), "¥3,942,024")
check("jp social ¥723,148", jp.eval("document.getElementById('social').textContent"), "¥723,148")
check("jp incomeTax ¥91,728", jp.eval("document.getElementById('incomeTax').textContent"), "¥91,728")
check("jp residentTax ¥243,100", jp.eval("document.getElementById('residentTax').textContent"), "¥243,100")
check("jp netRate 78.8%", jp.eval("document.getElementById('netRate').textContent"), "78.8%")
check("jp breakdownBody 20행 이상", jp.eval("document.getElementById('breakdownBody').innerHTML").count("<tr") >= 20, True)
check("jp incomeBody 10행 (300만~1200만)", jp.eval("document.getElementById('incomeBody').innerHTML").count("<tr") == 10, True)
check("jp pref select 47개", jp.eval("document.getElementById('pref').innerHTML").split("<option").__len__() - 1, 47)
check("jp verdict good", "verdict good" in jp.eval("document.getElementById('verdict').className"), True)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
