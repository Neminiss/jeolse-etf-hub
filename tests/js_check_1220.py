"""2026-12-20 발행분 계산 로직 검증 (QuickJS + 가짜 DOM).

실업급여(구직급여) 26건, 주택용 전기요금 24건, 영문 Paycheck 24건.
"""
import json
import math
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
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) and isinstance(got, (int, float)) and not isinstance(got, bool) else got == want
    (passes if ok else fails).append((name, got, want))


def ev(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


def run(ctx, stmt):
    ctx.eval(stmt + "; 1")


def bracket_tax(taxable, brackets):
    tax, lower = 0.0, 0.0
    for cap, rate in brackets:
        if taxable > lower:
            tax += (min(taxable, cap) - lower) * rate
        lower = cap
        if taxable <= cap:
            break
    return tax


# ====================== 1. 실업급여 (구직급여) ======================
ub = context(inline_script(ROOT / "tools" / "unemployment-benefit" / "index.html"),
             "{'leave-date':'2026-12-31','age':'45','insured-years':'3','insured-months':'0','daily-hours':'8',"
             "'monthly-wage':'3500000','wage-3m':'','upper-override':''}")

BASE = ("{leaveT: Date.UTC(2026,11,31), age:45, disabled:false, insuredYears:3, insuredMonths:0, dailyHours:8, "
        "monthlyWage:3500000, wage3m:0, upperOverride:null}")
r = ev(ub, "window.UNEMPLOYMENT_TOOL.compute(%s)" % BASE)
check("ub 기본 산정기간 92일", r["periodDays"], 92)
check("ub 기본 기초일액", round(r["baseDaily"], 2), round(10500000 / 92, 2), 0.01)
check("ub 기본 상한 적용", r["applied"], "상한")
check("ub 기본 1일 구직급여 68,100", r["daily"], 68100)
check("ub 기본 하한 66,048", r["lowerDaily"], 66048)
check("ub 기본 소정급여일수 180", r["days"], 180)
check("ub 기본 총액 12,258,000", r["total"], 12258000)
check("ub 수급 시작 2027-01-01", ev(ub, "new Date(window.UNEMPLOYMENT_TOOL.compute(%s).startT).toISOString().slice(0,10)" % BASE), "2027-01-01")
check("ub 수급 종료 2027-12-31", ev(ub, "new Date(window.UNEMPLOYMENT_TOOL.compute(%s).endT).toISOString().slice(0,10)" % BASE), "2027-12-31")


def ub_case(**kw):
    base = {"leaveT": "Date.UTC(2026,11,31)", "age": 45, "disabled": False, "insuredYears": 3, "insuredMonths": 0,
            "dailyHours": 8, "monthlyWage": 3500000, "wage3m": 0, "upperOverride": None}
    base.update(kw)
    def lit(k, v):
        if k == "leaveT":
            return "Date.UTC(%d,%d,%d)" % tuple(v) if isinstance(v, tuple) else v
        if isinstance(v, bool):
            return str(v).lower()
        if v is None:
            return "null"
        return str(v)
    args = ", ".join("%s: %s" % (k, lit(k, v)) for k, v in base.items())
    return ev(ub, "window.UNEMPLOYMENT_TOOL.compute({%s})" % args)


# 하한 적용: 월 300만원 → 60% 58,695원 < 66,048원
r = ub_case(monthlyWage=3000000)
check("ub 300만 하한 적용", r["applied"], "하한")
check("ub 300만 1일 66,048", r["daily"], 66048)
check("ub 300만 총액", r["total"], 66048 * 180)
check("ub 300만 60% 계산값 floor", r["rawDaily"], math.floor(9000000 / 92 * 0.6 + 1e-7))

# 경계 구간: 월 345만원 → 112,500 × 60% = 67,500원
r = ub_case(monthlyWage=3450000)
check("ub 345만 60% 적용", r["applied"], "60%")
check("ub 345만 1일 67,500", r["daily"], 67500)

# 실제 첫 고시 예시: 2025-12-31 이직 → 상한 66,000원
r = ub_case(leaveT=(2025, 11, 31))
check("ub 2025 이직 상한 66,000", r["daily"], 66000)
check("ub 2025 이직 하한 64,192", r["lowerDaily"], 64192)

# 2027년 이직: 하한 68,480원, 상한 미고시
r = ub_case(leaveT=(2027, 0, 15), monthlyWage=3000000)
check("ub 2027 하한 68,480", r["lowerDaily"], 68480)
check("ub 2027 하한 적용", r["daily"], 68480)
check("ub 2027 상한 없음", r["upper"], None)
r = ub_case(leaveT=(2027, 0, 15), monthlyWage=5000000)
check("ub 2027 상한 없이 60%", r["daily"], math.floor(15000000 / 92 * 0.6 + 1e-7))

# 소정급여일수
check("ub 50세 이상 10년 → 270", ub_case(age=55, insuredYears=10)["days"], 270)
check("ub 장애인 30세 3년 → 210", ub_case(age=30, disabled=True)["days"], 210)
check("ub 50세 정확히 → 180", ub_case(age=50, insuredYears=1, insuredMonths=2)["days"], 180)
check("ub 49세 1년2개월 → 150", ub_case(age=49, insuredYears=1, insuredMonths=2)["days"], 150)
check("ub 1년 미만 → 120", ub_case(age=29, insuredYears=0, insuredMonths=11)["days"], 120)

# 단시간: 4시간 하한 33,024원
r = ub_case(dailyHours=4, monthlyWage=1000000)
check("ub 4시간 하한 33,024", r["lowerDaily"], 33024)
check("ub 4시간 하한 적용", r["daily"], 33024)

# 상한액 직접 입력, 3개월 총액 직접 입력, 6개월 미만 경고
check("ub 상한액 65,000 직접 입력", ub_case(upperOverride=65000)["daily"], 65000)
check("ub 3개월 총액 직접 입력", ub_case(wage3m=12000000)["daily"], 68100)
check("ub 5개월 가입 → 180일 미달 가능", ub_case(insuredYears=0, insuredMonths=5)["enoughInsured"], False)
check("ub 6개월 가입 → 충족", ub_case(insuredYears=0, insuredMonths=6)["enoughInsured"], True)

# 렌더링
run(ub, "window.UNEMPLOYMENT_TOOL.render()")
check("ub 렌더 hero", ev(ub, "document.getElementById('hero-value').textContent"), "12,258,000원")
check("ub 렌더 월급별 표 10행", ev(ub, "(document.getElementById('scale-body').innerHTML.match(/<tr/g)||[]).length"), 10)
check("ub 렌더 시간별 표 5행", ev(ub, "(document.getElementById('hours-body').innerHTML.match(/<tr/g)||[]).length"), 5)
check("ub 렌더 상세표 14행 이상", ev(ub, "(document.getElementById('detail-body').innerHTML.match(/<tr/g)||[]).length") >= 14, True)

# ====================== 2. 주택용 전기요금 ======================
eb = context(inline_script(ROOT / "tools" / "electricity-bill" / "index.html"),
             "{'usage':'350','month':'12','voltage':'low','fuel-rate':'5.0','climate-rate':'9.0'}")


def eb_case(usage, season="winter", voltage="low", fuel=5.0, climate=9.0):
    return ev(eb, "window.ELECTRICITY_TOOL.calcBill(%s, %s, %s, %s, %s)" % (usage, json.dumps(season), json.dumps(voltage), fuel, climate))


# 한전 요금표·공개 계산기와 같은 기준값
check("eb 350kWh 겨울 저압", eb_case(350)["bill"], 70640)
check("eb 350kWh 전력량요금", eb_case(350)["energy"], 56190)
check("eb 350kWh 전기요금계", eb_case(350)["elecBase"], 62690)
check("eb 350kWh 부가세", eb_case(350)["vat"], 6269)
check("eb 350kWh 전력기금 10원절사", eb_case(350)["fund"], 1690)
check("eb 100kWh", eb_case(100)["bill"], 16120)
check("eb 200kWh", eb_case(200)["bill"], 31220)
check("eb 201kWh 경계", eb_case(201)["bill"], 32260)
check("eb 300kWh", eb_case(300)["bill"], 57760)
check("eb 400kWh", eb_case(400)["bill"], 83530)
check("eb 401kWh 3구간 점프", eb_case(401)["bill"], 90310)
check("eb 500kWh", eb_case(500)["bill"], 126160)
check("eb 600kWh", eb_case(600)["bill"], 162370)
check("eb 1000kWh 겨울(슈퍼유저 미적용)", eb_case(1000)["bill"], 307220)

# 슈퍼유저: 겨울 1,200kWh 476,310원 / 봄·가을 같은 1,200kWh 379,630원
r = eb_case(1200, "winter")
check("eb 1200kWh 겨울 슈퍼유저", r["bill"], 476310)
check("eb 1200kWh 슈퍼유저 kWh", r["tSuper"], 200)
check("eb 1200kWh 봄가을", eb_case(1200, "other")["bill"], 379630)
check("eb 1001kWh 겨울 슈퍼유저 1kWh", eb_case(1001, "winter")["bill"] - eb_case(1000, "winter")["bill"], 840)

# 여름 구간 완화
check("eb 350kWh 여름", eb_case(350, "summer")["bill"], 59980)
check("eb 450kWh 여름", eb_case(450, "summer")["bill"], 85740)
check("eb 451kWh 여름 3구간", eb_case(451, "summer")["bill"], 92530)
check("eb 300kWh 여름 1구간", eb_case(300, "summer")["bill"], 46320)

# 고압
r = eb_case(350, "winter", "high")
check("eb 고압 350kWh 기본요금 1,260", r["base"], 1260)
check("eb 고압 350kWh 전력량 47,100", r["energy"], 47100)
check("eb 고압 350kWh 청구액", r["bill"], 60010)
r = eb_case(1200, "winter", "high")
check("eb 고압 1200kWh 슈퍼유저 단가 601.3", r["rSuper"], 601.3)
check("eb 고압 1200kWh 전력량", r["energy"], 321440)

# 연료비조정 0원, 사용량 0
check("eb 연료비 0원 350kWh", eb_case(350, "winter", "low", 0.0)["bill"], 68670)
check("eb 사용량 0", eb_case(0)["bill"], 0)
check("eb 계절 판정 7월", ev(eb, "window.ELECTRICITY_TOOL.seasonOfMonth(7)"), "summer")
check("eb 계절 판정 12월", ev(eb, "window.ELECTRICITY_TOOL.seasonOfMonth(12)"), "winter")
check("eb 계절 판정 11월", ev(eb, "window.ELECTRICITY_TOOL.seasonOfMonth(11)"), "other")

# 렌더링
run(eb, "window.ELECTRICITY_TOOL.render()")
check("eb 렌더 hero", ev(eb, "document.getElementById('hero-value').textContent"), "70,640원")
check("eb 렌더 사용량별 표 14행", ev(eb, "(document.getElementById('usage-body').innerHTML.match(/<tr/g)||[]).length"), 14)
check("eb 렌더 계절 비교 3행", ev(eb, "(document.getElementById('season-body').innerHTML.match(/<tr/g)||[]).length"), 3)
check("eb 렌더 경계표 3행", ev(eb, "(document.getElementById('boundary-body').innerHTML.match(/<tr/g)||[]).length"), 3)
check("eb 렌더 절감표 6행", ev(eb, "(document.getElementById('cut-body').innerHTML.match(/<tr/g)||[]).length"), 6)

# ====================== 3. 영문 Paycheck ======================
pc = context(inline_script(EN / "en" / "tools" / "paycheck-net" / "index.html"),
             "{'year':'2026','filing':'single','payType':'salary','salary':'75000','hourlyRate':'36','hoursWeek':'40',"
             "'weeksYear':'52','freq':'26','spouseWages':'0','k401':'6','otherPretax':'0','stateSel':'0','stateRate':'0',"
             "'children':'0','dependents':'0'}")

B26_SINGLE = [(12400, .10), (50400, .12), (105700, .22), (201775, .24), (256225, .32), (640600, .35), (float("inf"), .37)]
B26_MFJ = [(24800, .10), (100800, .12), (211400, .22), (403550, .24), (512450, .32), (768700, .35), (float("inf"), .37)]
B27_SINGLE = [(12800, .10), (52025, .12), (109125, .22), (208325, .24), (264550, .32), (661375, .35), (float("inf"), .37)]


def pc_case(**kw):
    base = {"year": 2026, "grossPay": 75000, "filing": "single", "spouseWages": 0, "k401Pct": 0,
            "otherPretax": 0, "stateRate": 0, "children": 0, "dependents": 0}
    base.update(kw)
    args = ", ".join("%s: %s" % (k, json.dumps(v)) for k, v in base.items())
    return ev(pc, "window.PAYCHECK_TOOL.compute({%s})" % args)


r = pc_case(k401Pct=6)
check("pc 기본 401k", r["pretax401"], 4500)
check("pc 기본 SS 4,650", round(r["ss"], 2), 4650)
check("pc 기본 Medicare 1,087.50", round(r["medicare"], 2), 1087.50)
check("pc 기본 과세표준 54,400", r["taxable"], 54400)
check("pc 기본 연방세", round(r["fedTax"], 2), round(bracket_tax(54400, B26_SINGLE), 2), 0.01)
check("pc 기본 연방세 6,680", round(r["fedTax"], 2), 6680, 0.01)
check("pc 기본 순수령", round(r["net"], 2), 58082.50, 0.01)
check("pc 기본 고용주 비용", round(r["employerCost"], 2), 80737.50, 0.01)
check("pc 기본 한계세율 22%", r["marginal"], 0.22)
check("pc 기본 수령률", round(r["takeHomeRate"], 4), round(58082.5 / 75000, 4), 0.0001)

r = pc_case(year=2027, k401Pct=6)
check("pc 2027 표준공제 16,600", r["std"], 16600)
check("pc 2027 과세표준 53,900", r["taxable"], 53900)
check("pc 2027 연방세", round(r["fedTax"], 2), round(bracket_tax(53900, B27_SINGLE), 2), 0.01)
check("pc 2027 순수령", round(r["net"], 2), round(75000 - 4500 - bracket_tax(53900, B27_SINGLE) - 4650 - 1087.5, 2), 0.01)

r = pc_case(year=2026, grossPay=150000, filing="mfj", spouseWages=50000, children=2, stateRate=0.05)
check("pc 부부합산 표준공제 32,200", r["std"], 32200)
check("pc 부부합산 과세표준 167,800", r["taxable"], 167800)
check("pc 부부합산 세액공제 전 세금", round(r["taxBeforeCredits"], 2), round(bracket_tax(167800, B26_MFJ), 2), 0.01)
check("pc 자녀 2명 CTC 4,400", round(r["credits"], 2), 4400)
check("pc 부부합산 연방세", round(r["fedTax"], 2), round(bracket_tax(167800, B26_MFJ) - 4400, 2), 0.01)
check("pc 부부합산 추가메디케어 0", r["addlMedicare"], 0)
check("pc 부부합산 주세 7,500", round(r["stateTax"], 2), 7500)
check("pc 부부합산 순수령", round(r["net"], 2), round(150000 - (bracket_tax(167800, B26_MFJ) - 4400) - 9300 - 2175 - 7500, 2), 0.01)

# CTC 감액: joint 450,000 + 1 child → over 50,000 → -2,500 → 0
r = pc_case(year=2026, grossPay=450000, filing="mfj", children=1)
check("pc CTC 감액 후 0", round(r["credits"], 2), 0)
# 단독 250,000 → 추가 메디케어 0.9% × 50,000 = 450, SS 상한 184,500
r = pc_case(year=2026, grossPay=250000)
check("pc 25만 SS 상한 184,500", round(r["ss"], 2), round(184500 * 0.062, 2), 0.01)
check("pc 25만 추가 메디케어 450", round(r["addlMedicare"], 2), 450, 0.01)
check("pc 25만 연방세", round(r["fedTax"], 2), round(bracket_tax(250000 - 16100, B26_SINGLE), 2), 0.01)
# 2027 상한 192,300
r = pc_case(year=2027, grossPay=200000)
check("pc 2027 SS 상한 192,300", round(r["ss"], 2), round(192300 * 0.062, 2), 0.01)
# 401(k) 상한
check("pc 2026 401k 상한 24,500", pc_case(year=2026, grossPay=300000, k401Pct=10)["pretax401"], 24500)
check("pc 2027 401k 상한 25,500", pc_case(year=2027, grossPay=300000, k401Pct=10)["pretax401"], 25500)
# 기타 세전(섹션125/HSA)은 FICA도 줄인다
r = pc_case(grossPay=75000, k401Pct=6, otherPretax=5000)
check("pc 기타 세전 FICA 급여 70,000", r["ficaWages"], 70000)
check("pc 기타 세전 SS 4,340", round(r["ss"], 2), 4340, 0.01)
check("pc 기타 세전 과세표준 49,400", r["taxable"], 49400)
# HoH + 자녀 1명
r = pc_case(grossPay=60000, filing="hoh", children=1)
check("pc HoH 표준공제 24,150", r["std"], 24150)
check("pc HoH 과세표준 35,850", r["taxable"], 35850)
check("pc HoH 연방세", round(r["fedTax"], 2), round(3948 - 2200, 2), 0.01)
# MFS 추가메디케어 기준 125,000
r = pc_case(grossPay=300000, filing="mfs")
check("pc MFS 추가 메디케어", round(r["addlMedicare"], 2), round(0.009 * (300000 - 125000), 2), 0.01)
# 주세 3.07%
check("pc PA 3.07%", round(pc_case(grossPay=75000, stateRate=0.0307)["stateTax"], 2), round(75000 * 0.0307, 2), 0.01)
# 시간급 환산 & 렌더
check("pc 시간급 36×40×52 = 74,880", ev(pc, "window.PAYCHECK_TOOL.readParams()['grossPay']"), 75000)
run(pc, "document.getElementById('payType').value='hourly'; window.PAYCHECK_TOOL.render()")
check("pc 시간급 전환 74,880", ev(pc, "(function(){var p=window.PAYCHECK_TOOL.readParams(); return p.grossPay;})()"), 74880)
run(pc, "document.getElementById('payType').value='salary'; window.PAYCHECK_TOOL.render()")
check("pc 렌더 순수령/체크", ev(pc, "document.getElementById('netPerCheck').textContent"), "$2,233.94")
check("pc 렌더 빈도표 5행", ev(pc, "(document.getElementById('freqBody').innerHTML.match(/<tr/g)||[]).length"), 5)
check("pc 렌더 급여비교 8행", ev(pc, "(document.getElementById('salaryBody').innerHTML.match(/<tr/g)||[]).length"), 8)
check("pc 렌더 주세비교 6행", ev(pc, "(document.getElementById('stateBody').innerHTML.match(/<tr/g)||[]).length"), 6)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, got, want in fails:
    print("FAIL -", name, "got", got, "want", want)
raise SystemExit(1 if fails else 0)
