#!/usr/bin/env python3
"""2026-12-25 발행 3종 JS 계산 로직 검증 (QuickJS).

대상:
  KO health-insurance-fee (2026·2027 건강보험료·장기요양보험료·피부양자)
  EN social-security-2027 (US Social Security 2027 COLA·PIA bend points·62/67/70)
  JP housing-loan-deduction-2026 (住宅ローン控除 2026)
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
# KO: health-insurance-fee
# =====================================================================
KO_VALS = {
    "type": "worker", "year": "2027", "salary": "3500000", "extra": "0", "extraType": "biz",
    "biz": "0", "fin": "0", "work": "0", "pension": "12000000", "property": "0",
    "deposit": "0", "monthlyRent": "0", "loanDeduct": "0", "avgSalary": "3000000", "compareRegion": "0",
    "depRelation": "spouse", "depIncome": "12000000", "depBiz": "0", "depBizStatus": "none", "depProperty": "300000000",
}
ko = make_ctx(JEOLSE / "health-insurance-fee" / "index.html", KO_VALS)

# 재산등급 (60등급)
g = j(ko, "window.HI.gradeFor(0)")
check("ko grade 0", g["grade"], 0)
check("ko grade 0 score", g["score"], 0)
g = j(ko, "window.HI.gradeFor(15000000)")
check("ko grade 1,500만 → 4등급", g["grade"], 4)
check("ko grade 1,500만 → 97점", g["score"], 97)
g = j(ko, "window.HI.gradeFor(4500000)")
check("ko grade 450만 경계 1등급", g["grade"], 1)
check("ko grade 450만 22점", g["score"], 22)
g = j(ko, "window.HI.gradeFor(100000000)")
check("ko grade 1억(공제 전 아님) = 10,000만 → 18등급", g["grade"], 18)
check("ko grade 1억 439점", g["score"], 439)
g = j(ko, "window.HI.gradeFor(1000000000)")
check("ko grade 10억 → 39등급", g["grade"], 39)
check("ko grade 10억 1,041점", g["score"], 1041)
g = j(ko, "window.HI.gradeFor(10000000000)")
check("ko grade 100억 → 60등급", g["grade"], 60)
check("ko grade 100억 2,341점", g["score"], 2341)

# 직장가입자
w = j(ko, "window.HI.worker(3000000,2026,0,'biz')")
check("ko 직장 300만 2026 건강보험료 본인 107,850", w["empHealth"], 107850)
check("ko 직장 300만 2026 장기요양 14,170", w["empLtc"], 14170)
check("ko 직장 300만 2026 월 합계 122,020", w["monthly"], 122020)
check("ko 직장 300만 2026 연간 1,464,240", w["annual"], 1464240)
check("ko 직장 300만 2026 실효율 4.067%", w["effectiveRate"], 0.0406733333333333, 1e-9)
w = j(ko, "window.HI.worker(3000000,2027,0,'biz')")
check("ko 직장 300만 2027 건강보험료 본인 107,850", w["empHealth"], 107850)
check("ko 직장 300만 2027 장기요양 14,990", w["empLtc"], 14990)
check("ko 직장 300만 2027 월 합계 122,840", w["monthly"], 122840)
w = j(ko, "window.HI.worker(2000000,2026,0,'biz')")
check("ko 직장 200만 2026 71,900+9,440=81,340", w["monthly"], 81340)
check("ko 직장 200만 2026 건강보험료 71,900", w["empHealth"], 71900)
w = j(ko, "window.HI.worker(5000000,2027,0,'biz')")
check("ko 직장 500만 2027 월 204,730", w["monthly"], 204730)
check("ko 직장 500만 2027 장기요양 24,980", w["empLtc"], 24980)
w = j(ko, "window.HI.worker(100000,2026,0,'biz')")
check("ko 직장 하한 적용", w["capped"], "min")
check("ko 직장 하한 본인 10,080", w["empHealth"], 10080)
w = j(ko, "window.HI.worker(200000000,2027,0,'biz')")
check("ko 직장 상한 적용", w["capped"], "max")
check("ko 직장 상한 본인 4,591,740", w["empHealth"], 4591740)
check("ko 직장 상한 장기요양 638,240", w["empLtc"], 638240)

# 보수 외 소득월액보험료
e = j(ko, "window.HI.extraMonthly(30000000,'biz',2026)")
check("ko 보수외 3,000만 사업 2026 건강 59,910", e["health"], 59910)
check("ko 보수외 3,000만 사업 2026 장기요양 7,870", e["ltc"], 7870)
check("ko 보수외 3,000만 사업 2026 합계 67,780", e["total"], 67780)
e = j(ko, "window.HI.extraMonthly(30000000,'earn',2026)")
check("ko 보수외 3,000만 근로·연금 50% → 합계 33,880", e["total"], 33880)
e = j(ko, "window.HI.extraMonthly(20000000,'biz',2026)")
check("ko 보수외 2,000만 이하 0원", e["total"], 0)
e = j(ko, "window.HI.extraMonthly(9000000,'fin',2026)")
check("ko 보수외 이자·배당 1,000만 이하 제외", e["extraIncome"], 0)
e = j(ko, "window.HI.extraMonthly(800000000,'biz',2026)")
check("ko 보수외 8억 건강보험료 상한 4,591,740", e["health"], 4591740)

# 지역가입자
r = j(ko, "window.HI.regional({year:2027,pension:24000000})")
check("ko 지역 연금 2,400만 2027 평가 1,200만", r["assessedIncome"], 12000000)
check("ko 지역 연금 2,400만 2027 소득보험료 71,900", r["incomePremium"], 71900)
check("ko 지역 연금 2,400만 2027 장기요양 9,990", r["ltc"], 9990)
check("ko 지역 연금 2,400만 2027 월 81,890", r["monthly"], 81890)
r = j(ko, "window.HI.regional({year:2026,pension:24000000})")
check("ko 지역 연금 2,400만 2026 장기요양 9,440", r["ltc"], 9440)
check("ko 지역 연금 2,400만 2026 월 81,340", r["monthly"], 81340)
r = j(ko, "window.HI.regional({year:2026,pension:5000000})")
check("ko 지역 저소득 소득보험료 하한 20,160", r["incomePremium"], 20160)
check("ko 지역 저소득 lowIncome", r["lowIncome"], True)
check("ko 지역 저소득 월 22,800", r["monthly"], 22800)
r = j(ko, "window.HI.regional({year:2026,fin:9000000})")
check("ko 지역 이자·배당 900만 합산 제외", r["finCounted"], 0)
check("ko 지역 이자·배당 900만 최저보험료 20,160", r["health"], 20160)
r = j(ko, "window.HI.regional({year:2026,fin:12000000})")
check("ko 지역 이자·배당 1,200만은 전액 합산", r["finCounted"], 12000000)
check("ko 지역 이자·배당 1,200만 소득월액 100만", r["monthlyIncome"], 1000000)
r = j(ko, "window.HI.regional({year:2026,work:20000000,pension:10000000})")
check("ko 지역 근로·연금 50% 반영", r["assessedIncome"], 15000000)
r = j(ko, "window.HI.regional({year:2026,property:300000000})")
check("ko 지역 재산 3억 → 공제 후 2억", r["propAmount"], 200000000)
check("ko 지역 재산 3억 등급 24", r["grade"]["grade"], 24)
check("ko 지역 재산 3억 점수 586", r["grade"]["score"], 586)
check("ko 지역 재산 3억 재산보험료 123,939", r["propPremium"], 586 * 211.5, 1e-6)
check("ko 지역 재산 3억 건강보험료 144,090", r["health"], 144090)
r = j(ko, "window.HI.regional({year:2027,deposit:400000000})")
check("ko 지역 전세 4억 평가 1.2억", r["rentVal"], 120000000)
check("ko 지역 전세 4억 공제 후 2,000만(2,000만원)", r["propAmount"], 20000000)
check("ko 지역 전세 4억 등급 5", r["grade"]["grade"], 5)
check("ko 지역 전세 4억 점수 122", r["grade"]["score"], 122)
r = j(ko, "window.HI.regional({year:2026,property:300000000,deposit:400000000})")
check("ko 지역 유주택은 전월세 평가 제외", r["rentVal"], 0)
r = j(ko, "window.HI.regional({year:2026,property:300000000,loanDeduct:50000000})")
check("ko 지역 대출 공제 5,000만 → 재산 1.5억", r["propAmount"], 150000000)
check("ko 지역 대출 공제 등급 22", r["grade"]["grade"], 22)
check("ko 지역 대출 공제 점수 535", r["grade"]["score"], 535)
r = j(ko, "window.HI.regional({year:2026,biz:1000000000})")
check("ko 지역 상한 4,591,740", r["health"], 4591740)
check("ko 지역 상한 capped max", r["capped"], "max")

# 임의계속가입
v = j(ko, "window.HI.voluntary(3000000,2026,0,'biz')")
check("ko 임의계속 300만 2026 경감 전 215,700", v["fullHealth"], 215700)
check("ko 임의계속 300만 2026 50% 경감 107,850", v["health"], 107850)
check("ko 임의계속 300만 2026 월 122,020", v["monthly"], 122020)
check("ko 임의계속 300만 2026 36개월 4,392,720", v["month36"], 4392720)
v = j(ko, "window.HI.voluntary(3000000,2027,0,'biz')")
check("ko 임의계속 300만 2027 월 122,840", v["monthly"], 122840)
check("ko 임의계속 300만 2027 36개월 4,422,240", v["month36"], 4422240)

# 피부양자 판정
d = j(ko, "window.HI.dependent({income:12000000,biz:0,property:300000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 소득 1,200만·재산 3억 인정", d["eligible"], True)
d = j(ko, "window.HI.dependent({income:20000000,biz:0,property:540000000,relation:'parent',bizStatus:'none'})")
check("ko 피부양자 경계 2,000만·5.4억 인정", d["eligible"], True)
d = j(ko, "window.HI.dependent({income:25000000,biz:0,property:300000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 소득 2,500만 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:15000000,biz:0,property:600000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 재산 6억·소득 1,500만 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:9000000,biz:0,property:600000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 재산 6억·소득 900만 인정", d["eligible"], True)
d = j(ko, "window.HI.dependent({income:12000000,biz:0,property:950000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 재산 9.5억 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:9000000,biz:6000000,property:300000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 사업소득 600만(사업자등록 없음) 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:9000000,biz:5000000,property:300000000,relation:'spouse',bizStatus:'none'})")
check("ko 피부양자 사업소득 500만 이하 인정", d["eligible"], True)
d = j(ko, "window.HI.dependent({income:9000000,biz:1000000,property:300000000,relation:'spouse',bizStatus:'reg'})")
check("ko 피부양자 사업자등록 있으면 사업소득 100만도 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:9000000,biz:1000000,property:300000000,relation:'spouse',bizStatus:'disabled'})")
check("ko 피부양자 장애인 사업소득 500만 이하 인정", d["eligible"], True)
d = j(ko, "window.HI.dependent({income:9000000,biz:0,property:200000000,relation:'sibling',bizStatus:'none'})")
check("ko 피부양자 형제자매 재산 2억 탈락", d["eligible"], False)
d = j(ko, "window.HI.dependent({income:9000000,biz:0,property:180000000,relation:'sibling',bizStatus:'none'})")
check("ko 피부양자 형제자매 재산 1.8억 이하 인정", d["eligible"], True)

# render 동작 (DOM 스텁, 기본값: 2027 직장 350만)
check("ko hero-value 143,305원", ko.eval("document.getElementById('hero-value').textContent"), "143,305원")
check("ko hero-sub 연 1,719,660원", "연 1,719,660원" in ko.eval("document.getElementById('hero-sub').textContent"), True)
check("ko detail 11행", ko.eval("document.getElementById('detail-body').innerHTML").count("<tr"), 11)
check("ko badges 3개 이상", ko.eval("document.getElementById('hi-badges').innerHTML").count("badge "), 3)
check("ko salary-body 8행", ko.eval("document.getElementById('salary-body').innerHTML").count("<tr"), 8)
check("ko regional-body 7행", ko.eval("document.getElementById('regional-body').innerHTML").count("<tr"), 7)
check("ko example-body 4행", ko.eval("document.getElementById('example-body').innerHTML").count("<tr"), 4)

# =====================================================================
# EN: social-security-2027
# =====================================================================
EN_VALS = {
    "birthYear": "1965", "aime": "6000", "claimAge": "67", "benefitYear": "2027", "spousePia": "0",
    "filing": "single", "otherIncome": "30000", "planAge": "90", "earnings": "0", "earnYear": "before",
}
en = make_ctx(SITE / "en" / "tools" / "social-security-2027" / "index.html", EN_VALS)

check("en FRA 1954 792", j(en, "window.SSA.fraMonthsForBirthYear(1954)"), 792)
check("en FRA 1955 794", j(en, "window.SSA.fraMonthsForBirthYear(1955)"), 794)
check("en FRA 1956 796", j(en, "window.SSA.fraMonthsForBirthYear(1956)"), 796)
check("en FRA 1957 798", j(en, "window.SSA.fraMonthsForBirthYear(1957)"), 798)
check("en FRA 1958 800", j(en, "window.SSA.fraMonthsForBirthYear(1958)"), 800)
check("en FRA 1959 802", j(en, "window.SSA.fraMonthsForBirthYear(1959)"), 802)
check("en FRA 1960 804", j(en, "window.SSA.fraMonthsForBirthYear(1960)"), 804)
check("en FRA 1965 804", j(en, "window.SSA.fraMonthsForBirthYear(1965)"), 804)

bp = j(en, "window.SSA.bendPointsForEligibilityYear(2026)")
check("en bend 2026 first 1,286", bp["first"], 1286)
check("en bend 2026 second 7,749", bp["second"], 7749)
check("en bend 2026 not clamped", bp["clamped"], False)
bp = j(en, "window.SSA.bendPointsForEligibilityYear(2027)")
check("en bend 2027 first 1,340", bp["first"], 1340)
check("en bend 2027 second 8,077", bp["second"], 8077)
bp = j(en, "window.SSA.bendPointsForEligibilityYear(2024)")
check("en bend before 2026 clamped", bp["clamped"], True)

check("en PIA 6,000 2027 2,697.20", j(en, "window.SSA.pia(6000,2027)"), 2697.2)
check("en PIA 6,000 2026 2,665.80", j(en, "window.SSA.pia(6000,2026)"), 2665.8)
check("en PIA 1,000 2027 900", j(en, "window.SSA.pia(1000,2027)"), 900)
check("en PIA 10,000 2027 3,650.20", j(en, "window.SSA.pia(10000,2027)"), 3650.2)
check("en PIA 0 0", j(en, "window.SSA.pia(0,2027)"), 0)

check("en claimFactor 62 FRA67 0.70", j(en, "window.SSA.claimFactor(62,804)"), 0.7, 1e-9)
check("en claimFactor 63 FRA67 0.75", j(en, "window.SSA.claimFactor(63,804)"), 0.75, 1e-9)
check("en claimFactor 64 FRA67 0.80", j(en, "window.SSA.claimFactor(64,804)"), 0.8, 1e-9)
check("en claimFactor 65 FRA67 0.866667", j(en, "window.SSA.claimFactor(65,804)"), 0.8666667, 1e-6)
check("en claimFactor 66 FRA67 0.933333", j(en, "window.SSA.claimFactor(66,804)"), 0.9333333, 1e-6)
check("en claimFactor 67 FRA67 1.0", j(en, "window.SSA.claimFactor(67,804)"), 1.0, 1e-9)
check("en claimFactor 68 FRA67 1.08", j(en, "window.SSA.claimFactor(68,804)"), 1.08, 1e-9)
check("en claimFactor 70 FRA67 1.24", j(en, "window.SSA.claimFactor(70,804)"), 1.24, 1e-9)
check("en claimFactor 71 FRA67 capped 1.24", j(en, "window.SSA.claimFactor(71,804)"), 1.24, 1e-9)
check("en claimFactor 62 FRA66 0.75", j(en, "window.SSA.claimFactor(62,792)"), 0.75, 1e-9)
check("en claimFactor 70 FRA66 1.32", j(en, "window.SSA.claimFactor(70,792)"), 1.32, 1e-9)

check("en spousalFactor 62/67 0.65", j(en, "window.SSA.spousalFactor(62,804)"), 0.65, 1e-9)
check("en spousalFactor 64/67 0.75", j(en, "window.SSA.spousalFactor(64,804)"), 0.75, 1e-9)
check("en spousalFactor 67/67 1.0", j(en, "window.SSA.spousalFactor(67,804)"), 1.0, 1e-9)
sp = j(en, "window.SSA.spousalTotal(1000,3000,62,804)")
check("en spousal own 700", sp["own"], 700, 1e-6)
check("en spousal excess 325", sp["excess"], 325, 1e-6)
check("en spousal total 1,025", sp["total"], 1025, 1e-6)
sp = j(en, "window.SSA.spousalTotal(2000,3000,67,804)")
check("en spousal own PIA higher → excess 0", sp["excess"], 0, 1e-9)
check("en spousal own PIA higher → total 2,000", sp["total"], 2000, 1e-6)

check("en taxable 24k SS + 30k other single = 11,300", j(en, "window.SSA.taxableBenefits(24000,30000,'single')"), 11300, 1e-6)
check("en taxable 24k SS + 0 other single = 0", j(en, "window.SSA.taxableBenefits(24000,0,'single')"), 0, 1e-6)
check("en taxable 24k SS + 60k other single capped 20,400", j(en, "window.SSA.taxableBenefits(24000,60000,'single')"), 20400, 1e-6)
check("en taxable 24k SS + 30k other mfj = 5,000", j(en, "window.SSA.taxableBenefits(24000,30000,'mfj')"), 5000, 1e-6)
check("en taxable 24k SS + 60k other mfj capped 20,400", j(en, "window.SSA.taxableBenefits(24000,60000,'mfj')"), 20400, 1e-6)

check("en earnings test 2027 under FRA 40k → 7,220", j(en, "window.SSA.earningsWithheld(24000,40000,2027,false)"), 7220, 1e-6)
check("en earnings test 2027 FRA year 80k → 4,026.67", j(en, "window.SSA.earningsWithheld(24000,80000,2027,true)"), 4026.6667, 1e-3)
check("en earnings test 2027 20k below limit → 0", j(en, "window.SSA.earningsWithheld(24000,20000,2027,false)"), 0, 1e-9)
check("en earnings test 2026 under FRA 40k → 7,760", j(en, "window.SSA.earningsWithheld(24000,40000,2026,false)"), 7760, 1e-6)

check("en break-even 62 vs 67 ≈ 78.67", j(en, "window.SSA.breakEven(62,67,2000,804)"), 78.6666667, 1e-4)
check("en break-even 67 vs 70 = 82.5", j(en, "window.SSA.breakEven(67,70,2000,804)"), 82.5, 1e-6)
check("en break-even 62 vs 70 ≈ 80.37", j(en, "window.SSA.breakEven(62,70,2000,804)"), 80.37037037, 1e-4)
check("en break-even 62 vs 67 FRA66 ≈ 78.36", j(en, "window.SSA.breakEven(62,67,2000,792)"), 78.36363636, 1e-4)

check("en monthly benefit 2,697.20 @67 2027 = 2,794", j(en, "window.SSA.monthlyBenefit(2697.2,67,804,2027)")["monthly"], 2794)
check("en monthly benefit 2,697.20 @70 2027 = 3,464", j(en, "window.SSA.monthlyBenefit(2697.2,70,804,2027)")["monthly"], 3464)
check("en monthly benefit 2,697.20 @62 2027 = 1,956", j(en, "window.SSA.monthlyBenefit(2697.2,62,804,2027)")["monthly"], 1956)
check("en monthly benefit 2,697.20 @67 2026 (no COLA) = 2,697", j(en, "window.SSA.monthlyBenefit(2697.2,67,804,2026)")["monthly"], 2697)

c = j(en, "window.SSA.calc({birthYear:1965,aime:6000,claimAge:67,benefitYear:2027,spousePia:0,filing:'single',otherIncome:30000,planAge:90,earnings:0,inFRAYear:false})")
check("en calc default PIA 2,697.2", c["pia"], 2697.2)
check("en calc default monthly 2,794", c["monthly"], 2794)
check("en calc default annual 33,528", c["annual"], 33528)
check("en calc default lifetime to 90 771,144", c["lifetimePlan"], 771144)
check("en calc default taxable 15,349.4", c["taxable"], 15349.4, 1e-6)
check("en calc default breakEven67 null", c["breakEven67"], None)

c = j(en, "window.SSA.calc({birthYear:1965,aime:6000,claimAge:62,benefitYear:2027,spousePia:0,filing:'single',otherIncome:30000,planAge:90,earnings:40000,inFRAYear:false})")
check("en calc 62 monthly 1,956", c["monthly"], 1956)
check("en calc 62 lifetime to 90 657,216", c["lifetimePlan"], 657216)
check("en calc 62 break-even vs 67 78.667", c["breakEven67"], 78.6666667, 1e-4)
check("en calc 62 earnings withheld 7,220", c["withheld"], 7220)
check("en calc 62 net annual 16,252", c["netAnnual"], 16252)

c = j(en, "window.SSA.calc({birthYear:1965,aime:6000,claimAge:62,benefitYear:2027,spousePia:3000,filing:'single',otherIncome:0,planAge:90,earnings:0,inFRAYear:false})")
check("en calc 62 spousal excess (1500-2697.2<0) → 0", c["excessMonthly"], 0)
c = j(en, "window.SSA.calc({birthYear:1965,aime:1000,claimAge:67,benefitYear:2027,spousePia:3000,filing:'mfj',otherIncome:0,planAge:90,earnings:0,inFRAYear:false})")
# PIA(1000)=900 → monthly 932; spouse max 1500 → excess 600 × cola 1.036 = 621.6 → 621
check("en calc low earner spousal excess 621", c["excessMonthly"], 621)
check("en calc low earner monthly with spouse 1,553", c["monthlyWithSpouse"], 1553)

c = j(en, "window.SSA.calc({birthYear:1958,aime:6000,claimAge:62,benefitYear:2027,spousePia:0,filing:'single',otherIncome:0,planAge:90,earnings:0,inFRAYear:false})")
check("en calc FRA 66y8m factor 62 = 71.667%", c["factor"], 0.7166667, 1e-5)

# render 동작 (기본값: 1965년생, AIME 6,000, 67세, 2027 COLA)
check("en finalBalance $2,794", en.eval("document.getElementById('finalBalance').textContent"), "$2,794")
check("en finalSub age 67", "at age 67" in en.eval("document.getElementById('finalSub').textContent"), True)
check("en piaValue $2,697.20", en.eval("document.getElementById('piaValue').textContent"), "$2,697.20")
check("en piaNote 2027 bend points", "2027 bend points $1,340 / $8,077" in en.eval("document.getElementById('piaNote').textContent"), True)
check("en claimFactor 100.0%", en.eval("document.getElementById('claimFactor').textContent"), "100.0%")
check("en taxableValue $15,349", en.eval("document.getElementById('taxableValue').textContent"), "$15,349")
check("en claimBody 9행", en.eval("document.getElementById('claimBody').innerHTML").count("<tr"), 9)
check("en breakEvenBody 3행", en.eval("document.getElementById('breakEvenBody').innerHTML").count("<tr"), 3)
check("en taxBody 9행", en.eval("document.getElementById('taxBody').innerHTML").count("<tr"), 9)
check("en verdict good", "verdict good" in en.eval("document.getElementById('verdict').className"), True)
check("en verdict 2,794 문구", "$2,794" in en.eval("document.getElementById('verdict').innerHTML"), True)

EN2 = dict(EN_VALS); EN2.update({"claimAge": "62", "earnings": "40000", "spousePia": "3000"})
en2 = make_ctx(SITE / "en" / "tools" / "social-security-2027" / "index.html", EN2)
check("en2 finalBalance $1,956", en2.eval("document.getElementById('finalBalance').textContent"), "$1,956")
check("en2 breakEvenKpi age 78.7", en2.eval("document.getElementById('breakEvenKpi').textContent"), "age 78.7")
check("en2 verdict warn", "verdict warn" in en2.eval("document.getElementById('verdict').className"), True)
check("en2 verdict withheld 7,220", "$7,220" in en2.eval("document.getElementById('verdict').innerHTML"), True)

# =====================================================================
# JP: housing-loan-deduction-2026
# =====================================================================
JP_VALS = {
    "year": "2026", "houseType": "new", "energy": "tokutei", "child": "no", "area": "over50", "oldPermit": "no",
    "loan": "40000000", "price": "50000000", "rate": "1.0", "term": "35", "totalIncome": "6000000",
    "incomeTax": "150000", "taxableIncome": "3000000",
}
jp = make_ctx(SITE / "jp" / "tools" / "housing-loan-deduction-2026" / "index.html", JP_VALS)


def jp_limit(**over):
    q = dict(year="2026", houseType="new", energy="tokutei", child=False, area="over50", oldPermit=False,
             totalIncome=6000000)
    q.update(over)
    return j(jp, "window.JUKO.limitFor(%s)" % json.dumps(q))


def jp_calc(**over):
    q = dict(year="2026", houseType="new", energy="tokutei", child=False, area="over50", oldPermit=False,
             loan=40000000, price=50000000, rate=1.0, term=35, totalIncome=6000000, incomeTax=150000, taxableIncome=3000000)
    q.update(over)
    return j(jp, "window.JUKO.calc(%s)" % json.dumps(q))


lim = jp_limit()
check("jp 2026 신축 認定 한도 4,500만", lim["limit"], 45000000)
check("jp 2026 신축 認定 기간 13년", lim["period"], 13)
lim = jp_limit(child=True)
check("jp 2026 신축 認定 자녀 5,000만", lim["limit"], 50000000)
lim = jp_limit(energy="zeh", child=True)
check("jp 2026 신축 ZEH 자녀 4,500만", lim["limit"], 45000000)
lim = jp_limit(energy="standard", child=True)
check("jp 2026 신축 省エネ 기준 자녀 3,000만", lim["limit"], 30000000)
lim = jp_limit(year="2027", energy="standard", child=True)
check("jp 2027 신축 省エネ 기준 자녀 3,000만", lim["limit"], 30000000)
lim = jp_limit(energy="other")
check("jp 신축 그외 대상외", lim["limit"], 0)
lim = jp_limit(year="late", energy="standard")
check("jp 2028+ 신축 省エネ 기준 원칙 대상외", lim["limit"], 0)
lim = jp_limit(year="late", energy="standard", oldPermit=True)
check("jp 2028+ 신축 省エネ 기준 건축확인 예외 2,000만", lim["limit"], 20000000)
check("jp 2028+ 예외 기간 10년", lim["period"], 10)
lim = jp_limit(year="late", energy="tokutei", child=True)
check("jp 2028+ 신축 認定 자녀 5,000만", lim["limit"], 50000000)
lim = jp_limit(houseType="used", energy="tokutei", child=True)
check("jp 기존 認定 자녀 4,500만", lim["limit"], 45000000)
check("jp 기존 認定 기간 13년", lim["period"], 13)
lim = jp_limit(houseType="used", energy="zeh")
check("jp 기존 ZEH 일반 3,500만", lim["limit"], 35000000)
lim = jp_limit(houseType="used", energy="standard", child=True)
check("jp 기존 省エネ 기준 자녀 3,000만", lim["limit"], 30000000)
lim = jp_limit(houseType="used", energy="other")
check("jp 기존 그외 2,000만", lim["limit"], 20000000)
check("jp 기존 그외 기간 10년", lim["period"], 10)
lim = jp_limit(totalIncome=25000000)
check("jp 합계소득 2,500만 대상외", lim["limit"], 0)
lim = jp_limit(area="small", totalIncome=12000000)
check("jp 40㎡대 합계소득 1,200만 대상외", lim["limit"], 0)
lim = jp_limit(area="small", child=True)
check("jp 40㎡대 자녀 상승분 없음 4,500만", lim["limit"], 45000000)

mp = j(jp, "window.JUKO.monthlyPayment(40000000,1.0,35)")
check("jp 4,000만 1% 35년 월 상환 112,914", mp, 112914.28, 0.01)
check("jp balanceAfter 12개월 39,040,639.51", j(jp, "window.JUKO.balanceAfter(40000000,1.0,35,12)"), 39040639.51, 0.01)
check("jp balanceAfter 420개월 0", j(jp, "window.JUKO.balanceAfter(40000000,1.0,35,420)"), 0, 1e-6)
check("jp monthlyPayment 금리 0 → 40,000,000/420", j(jp, "window.JUKO.monthlyPayment(40000000,0,35)"), 40000000 / 420, 1e-6)

r = jp_calc()
check("jp 기본 한도 4,500만", r["limit"], 45000000)
check("jp 기본 기간 13년", r["period"], 13)
check("jp 기본 rows 13", len(r["rows"]), 13)
check("jp 기본 1년차 잔액 39,040,639.51", r["rows"][0]["balance"], 39040639.51, 0.01)
check("jp 기본 1년차 공제 273,200", r["rows"][0]["deduction"], 273200)
check("jp 기본 1년차 소득세 150,000", r["rows"][0]["incomeTax"], 150000)
check("jp 기본 1년차 주민세 97,500", r["rows"][0]["resident"], 97500)
check("jp 기본 1년차 미소진 25,700", r["rows"][0]["unused"], 25700)
check("jp 기본 합계 공제 3,003,100", r["totalDed"], 3003100)
check("jp 기본 합계 소득세 1,950,000", r["totalIncome"], 1950000)
check("jp 기본 합계 주민세 991,100", r["totalResident"], 991100)
check("jp 기본 합계 미소진 62,000", r["totalUnused"], 62000)
check("jp 기본 연간 상한 315,000", r["annualCap"], 315000)

r = jp_calc(child=True, loan=50000000, price=60000000)
check("jp 자녀 5,000만 한도", r["limit"], 50000000)
check("jp 자녀 연간 상한 350,000", r["annualCap"], 350000)
check("jp 자녀 1년차 공제 341,600", r["firstYear"], 341600)
check("jp 자녀 13년 합계 3,754,000", r["totalDed"], 3754000)

r = jp_calc(child=True, loan=60000000, price=80000000)
check("jp 6,000만 대출 → 한도 5,000만 공제 350,000", r["rows"][0]["deduction"], 350000)
check("jp 6,000만 공제대상 5,000만", r["rows"][0]["base"], 50000000)

r = jp_calc(energy="standard", child=True)
check("jp 省エネ 기준 자녀 한도 3,000만", r["limit"], 30000000)
check("jp 省エネ 기준 자녀 1년차 210,000", r["firstYear"], 210000)
check("jp 省エネ 기준 자녀 합계 2,684,000", r["totalDed"], 2684000)

r = jp_calc(houseType="used", energy="other")
check("jp 기존 그외 한도 2,000만", r["limit"], 20000000)
check("jp 기존 그외 10년", r["period"], 10)
check("jp 기존 그외 1년차 140,000", r["firstYear"], 140000)
check("jp 기존 그외 합계 1,400,000", r["totalDed"], 1400000)

r = jp_calc(year="late", energy="standard")
check("jp 2028+ 省エネ 기준 eligible False", r["eligible"], False)
check("jp 2028+ 省エネ 기준 공제 0", r["totalDed"], 0)
r = jp_calc(year="late", energy="standard", oldPermit=True)
check("jp 2028+ 예외 eligible True", r["eligible"], True)
check("jp 2028+ 예외 1년차 140,000", r["firstYear"], 140000)
check("jp 2028+ 예외 기간 10", r["period"], 10)

r = jp_calc(price=20000000)
check("jp 취득대가 2,000만 상한 → 1년차 140,000", r["firstYear"], 140000)
r = jp_calc(incomeTax=0, taxableIncome=0)
check("jp 소득세 0·과세 0 → 1년차 공제 0·미소진 전액", r["rows"][0]["deduction"] - r["rows"][0]["unused"], 0)
r = jp_calc(incomeTax=1000000, taxableIncome=10000000)
check("jp 소득세 충분 → 주민세 0", r["rows"][0]["resident"], 0)
check("jp 소득세 충분 → 미소진 0", r["rows"][0]["unused"], 0)

# render 동작 (기본값: 2026 新築 認定・子育てなし 4,000만 35년 1.0%)
check("jp firstDeduction ¥273,200", jp.eval("document.getElementById('firstDeduction').textContent"), "¥273,200")
check("jp firstSub 39,040,640", "¥39,040,640" in jp.eval("document.getElementById('firstSub').textContent"), True)
check("jp limitValue ¥45,000,000", jp.eval("document.getElementById('limitValue').textContent"), "¥45,000,000")
check("jp annualCap ¥315,000", jp.eval("document.getElementById('annualCap').textContent"), "¥315,000")
check("jp capNote 年間最大 31.5万円", "年間最大 31.5万円" in jp.eval("document.getElementById('capNote').textContent"), True)
check("jp totalDeduction ¥3,003,100", jp.eval("document.getElementById('totalDeduction').textContent"), "¥3,003,100")
check("jp residentValue ¥97,500", jp.eval("document.getElementById('residentValue').textContent"), "¥97,500")
check("jp yearBody 13행", jp.eval("document.getElementById('yearBody').innerHTML").count("<tr"), 13)
check("jp loanBody 5행", jp.eval("document.getElementById('loanBody').innerHTML").count("<tr"), 5)
check("jp verdict good", "verdict good" in jp.eval("document.getElementById('verdict').className"), True)
check("jp verdict 273,200 문구", "¥273,200" in jp.eval("document.getElementById('verdict').innerHTML"), True)

JP2 = dict(JP_VALS); JP2.update({"child": "yes", "loan": "50000000", "price": "60000000"})
jp2 = make_ctx(SITE / "jp" / "tools" / "housing-loan-deduction-2026" / "index.html", JP2)
check("jp2 firstDeduction ¥341,600", jp2.eval("document.getElementById('firstDeduction').textContent"), "¥341,600")
check("jp2 limitValue ¥50,000,000", jp2.eval("document.getElementById('limitValue').textContent"), "¥50,000,000")
check("jp2 annualCap ¥350,000", jp2.eval("document.getElementById('annualCap').textContent"), "¥350,000")

JP3 = dict(JP_VALS); JP3.update({"year": "late", "energy": "standard"})
jp3 = make_ctx(SITE / "jp" / "tools" / "housing-loan-deduction-2026" / "index.html", JP3)
check("jp3 대상외 firstDeduction ¥0", jp3.eval("document.getElementById('firstDeduction').textContent"), "¥0")
check("jp3 대상외 verdict bad", "verdict bad" in jp3.eval("document.getElementById('verdict').className"), True)

print(f"PASS {len(passed)} / FAIL {len(failed)}")
for name, got, want in failed:
    print("FAIL", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
