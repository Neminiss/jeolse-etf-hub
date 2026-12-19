"""2026-12-19 발행분 계산 로직 검증 (QuickJS + 가짜 DOM).

퇴직금 24건, 전세보증금 반환 지연이자·소송비용 26건, 영문 드롭시핑 16건.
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


# ====================== 1. 퇴직금 ======================
sv = context(inline_script(ROOT / "tools" / "severance-pay" / "index.html"),
             "{'hire-date':'2021-01-01','last-date':'2026-12-18','weekly-hours':'40','monthly-wage':'3500000','bonus':'0','leave-pay':'0'}")

base = ("{hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, "
        "wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null}")
r = ev(sv, "window.SEVERANCE_TOOL.compute(%s)" % base)
check("sv 기본 재직일수", r["days"], 2178)
check("sv 기본 평균임금 기간", r["periodDays"], 91)
check("sv 기본 1일 평균임금", round(r["avgDaily"], 2), 115384.62, 0.01)
check("sv 기본 1일 통상임금(209h)", round(r["ordinaryDaily"], 2), 133971.29, 0.01)
check("sv 통상임금 하한 적용", r["useOrdinary"], True)
check("sv 기본 퇴직금", r["severance"], 23982698)
check("sv 세법 근속연수(5년11개월18일→6년)", r["years"], 6)
check("sv 기본 퇴직소득세", r["tax"]["tax"], 311580)
check("sv 기본 지방소득세", r["tax"]["local"], 31158)
check("sv 기본 실수령액", r["tax"]["net"], 23982698 - 311580 - 31158)
check("sv 지급기한(퇴직일+14일)", ev(sv, "new Date(window.SEVERANCE_TOOL.compute(%s).deadlineT).toISOString().slice(0,10)" % base), "2027-01-02")

# 퇴직소득세 5단계 (소득세법 제48조)
t = ev(sv, "window.SEVERANCE_TOOL.retirementTax(50000000, 10)")
check("sv 세금 5천만·10년", t["tax"], 680000)
check("sv 지방세 5천만·10년", t["local"], 68000)
check("sv 환산급여 5천만·10년", round(t["annual"], 0), 42000000, 1)
check("sv 환산급여공제 5천만·10년", round(t["convDed"], 0), 28400000, 1)
t = ev(sv, "window.SEVERANCE_TOOL.retirementTax(50000000, 5)")
check("sv 세금 5천만·5년", t["tax"], 2143750)
check("sv 지방세 5천만·5년", t["local"], 214375)
t = ev(sv, "window.SEVERANCE_TOOL.retirementTax(50000000, 20)")
check("sv 세금 5천만·20년 0원", t["total"], 0)
t = ev(sv, "window.SEVERANCE_TOOL.retirementTax(100000000, 20)")
check("sv 세금 1억·20년", t["tax"], 1120000)
check("sv 지방세 1억·20년", t["local"], 112000)

# 근속연수공제 표
check("sv 공제 3년", ev(sv, "window.SEVERANCE_TOOL.serviceDeduction(3)"), 3000000)
check("sv 공제 10년", ev(sv, "window.SEVERANCE_TOOL.serviceDeduction(10)"), 15000000)
check("sv 공제 15년", ev(sv, "window.SEVERANCE_TOOL.serviceDeduction(15)"), 27500000)
check("sv 공제 30년", ev(sv, "window.SEVERANCE_TOOL.serviceDeduction(30)"), 70000000)
check("sv 환산공제 700만", ev(sv, "window.SEVERANCE_TOOL.conversionDeduction(70000000)"), 45200000)
check("sv 환산공제 1억", ev(sv, "window.SEVERANCE_TOOL.conversionDeduction(100000000)"), 61700000)
check("sv 환산공제 3억", ev(sv, "window.SEVERANCE_TOOL.conversionDeduction(300000000)"), 151700000)
check("sv 환산공제 800만 이하", ev(sv, "window.SEVERANCE_TOOL.conversionDeduction(5000000)"), 5000000)

# 근속연수 올림
check("sv 근속 10년 정확", ev(sv, "window.SEVERANCE_TOOL.taxServiceYears(Date.UTC(2016,10,1), Date.UTC(2026,10,1))"), 10)
check("sv 근속 10년 1일 → 11년", ev(sv, "window.SEVERANCE_TOOL.taxServiceYears(Date.UTC(2016,10,1), Date.UTC(2026,10,2))"), 11)

# 1년 미만 / 주 15시간 미만
short = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2026,0,1), lastT: Date.UTC(2026,11,30), weeklyHours:40, monthlyWage:3000000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 364일 → 0원", short["severance"], 0)
check("sv 364일 자격 없음", short["eligible"], False)
exact = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2026,0,1), lastT: Date.UTC(2026,11,31), weeklyHours:40, monthlyWage:3000000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 365일 자격 있음", exact["eligible"], True)
check("sv 365일 퇴직금 > 0", exact["severance"] > 0, True)
h14 = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2020,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:14, monthlyWage:3000000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 주 14시간 → 0원", h14["severance"], 0)
h15 = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2020,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:15, monthlyWage:3000000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 주 15시간 자격 있음", h15["eligible"], True)
check("sv 주 15시간 월 소정시간 78h", h15["monthlyHours"], 78)

# 상여금 3/12 → 평균임금이 통상임금을 넘으면 평균임금 적용
bon = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2016,0,1), lastT: Date.UTC(2025,11,31), weeklyHours:40, monthlyWage:4000000, wage3m:0, bonus:12000000, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 10년 재직일수", bon["days"], 3653)
check("sv 기간일수 92일", bon["periodDays"], 92)
check("sv 3개월 총액(상여 12M×3/12)", bon["wageTotal"], 15000000)
check("sv 평균임금 163,043.48", round(bon["avgDaily"], 2), 163043.48, 0.01)
check("sv 상여 크면 평균임금 적용", bon["useOrdinary"], False)
check("sv 적용임금 163,043.48", round(bon["appliedDaily"], 2), 163043.48, 0.01)
check("sv 10년 퇴직금", bon["severance"], round(163043.48 * 30 * 3653 / 365, 0), 2)

# 연차수당 3/12 + 통상임금에 상여 포함
lve = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, wage3m:0, bonus:0, leavePay:1200000, includeBonusInOrdinary:false, paidT:null})")
check("sv 연차수당 3/12 가산", round(lve["wageTotal"], 0), 10500000 + 300000, 1)
ordb = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, wage3m:0, bonus:2400000, leavePay:0, includeBonusInOrdinary:true, paidT:null})")
check("sv 정기상여 통상임금 포함 시 1일 통상임금", round(ordb["ordinaryDaily"], 2), round(3700000 / 209 * 8, 2), 0.01)

# 직접 입력한 3개월 임금 총액
w3 = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, wage3m:12000000, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 3개월 총액 직접 입력", round(w3["avgDaily"], 2), round(12000000 / 91, 2), 0.01)

# 지연이자 연 20%
check("sv 지급기한 당일 → 지연 0", ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT: Date.UTC(2027,0,2)})")["lateDays"], 0)
late = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2021,0,1), lastT: Date.UTC(2026,11,18), weeklyHours:40, monthlyWage:3500000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT: Date.UTC(2027,1,1)})")
check("sv 지연일수 30일", late["lateDays"], 30)
check("sv 지연이자(연 20%)", late["lateInterest"], math.floor(23982698 * 0.20 * 30 / 365))

# 잘못된 날짜
inv = ev(sv, "window.SEVERANCE_TOOL.compute({hireT: Date.UTC(2026,5,1), lastT: Date.UTC(2026,0,1), weeklyHours:40, monthlyWage:3500000, wage3m:0, bonus:0, leavePay:0, includeBonusInOrdinary:false, paidT:null})")
check("sv 마지막 근무일 < 입사일 무효", inv["valid"], False)

# 렌더링
run(sv, "document.getElementById('ord-bonus').checked = false; window.SEVERANCE_TOOL.render()")
check("sv 렌더 hero", ev(sv, "document.getElementById('hero-value').textContent"), "23,982,698원")

# ====================== 2. 전세보증금 반환 ======================
ld = context(inline_script(ROOT / "tools" / "lease-deposit-return" / "index.html"),
             "{'deposit':'20000','handover-date':'2026-08-31','service-date':'2026-10-20','judgment-date':'','calc-date':'2026-12-19','agreed-rate':'','lawyer-fee':'500','parties':'2','delivery-unit':'5640'}")

# 인지대 (민사소송 등 인지법 제2조)
check("ld 소장 인지 2억", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(200000000)"), 855000)
check("ld 소장 인지 3천만", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(30000000)"), 140000)
check("ld 소장 인지 500만", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(5000000)"), 25000)
check("ld 소장 인지 1천만", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(10000000)"), 50000)
check("ld 소장 인지 1억", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(100000000)"), 455000)
check("ld 소장 인지 5천만", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(50000000)"), 230000)
check("ld 소장 인지 10억", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(1000000000)"), 4055000)
check("ld 소장 인지 최소 1,000원", ev(ld, "window.DEPOSIT_TOOL.suitStampPaper(100000)"), 1000)
check("ld 전자소송 10분의 9", ev(ld, "window.DEPOSIT_TOOL.electronicStamp(855000)"), 769500)
check("ld 전자소송 5,000→4,500", ev(ld, "window.DEPOSIT_TOOL.electronicStamp(50000)"), 45000)
check("ld 지급명령 10분의 1", ev(ld, "window.DEPOSIT_TOOL.paymentOrderStamp(855000)"), 85500)
check("ld 지급명령 3천만→14,000", ev(ld, "window.DEPOSIT_TOOL.paymentOrderStamp(140000)"), 14000)
check("ld 지급명령 전자 76,900", ev(ld, "window.DEPOSIT_TOOL.electronicStamp(85500)"), 76900)

# 변호사보수 산입 한도 (규칙 별표)
check("ld 변호사 한도 2억", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(200000000)"), 10400000)
check("ld 변호사 한도 1억", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(100000000)"), 7400000)
check("ld 변호사 한도 5천만", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(50000000)"), 4400000)
check("ld 변호사 한도 3천만", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(30000000)"), 2800000)
check("ld 변호사 한도 1천만", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(10000000)"), 1000000)
check("ld 변호사 한도 300만", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(3000000)"), 300000)
check("ld 변호사 한도 10억", ev(ld, "window.DEPOSIT_TOOL.attorneyLimit(1000000000)"), 15900000)

# 지연손해금 예시 (2억, 2025-03-31 인도, 6-15 송달, 12-31 기준 → 15,167,122원)
ex = ev(ld, "window.DEPOSIT_TOOL.computeInterest({deposit:200000000, handoverT:Date.UTC(2025,2,31), serviceT:Date.UTC(2025,5,15), judgmentT:null, calcT:Date.UTC(2025,11,31), agreedRate:0})")
check("ld 예시 합계", ex["total"], 15167122)
check("ld 예시 5% 구간 일수", ex["segs"][0]["days"], 76)
check("ld 예시 5% 구간 금액", ex["segs"][0]["amount"], 2082191)
check("ld 예시 12% 구간 일수", ex["segs"][1]["days"], 199)
check("ld 예시 12% 구간 금액", ex["segs"][1]["amount"], 13084931)

# 기본값 (2026-08-31 인도, 2026-10-20 송달, 2026-12-19 기준)
d = ev(ld, "window.DEPOSIT_TOOL.compute({deposit:200000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:0, lawyerFee:5000000, parties:2, deliveryUnit:5640, esuit:true})")
check("ld 기본 지연손해금", d["interest"]["total"], 5315068)
check("ld 기본 5% 50일", d["interest"]["segs"][0]["days"], 50)
check("ld 기본 12% 60일", d["interest"]["segs"][1]["days"], 60)
check("ld 소장 전자 인지", d["eStamp"], 769500)
check("ld 소장 전자 송달료(피고 1명×15회)", d["suitDeliveryE"], 84600)
check("ld 소장 종이 송달료(2명×15회)", d["suitDeliveryPaper"], 169200)
check("ld 지급명령 전자 인지", d["poE"], 76900)
check("ld 지급명령 송달료(2명×6회)", d["poDelivery"], 67680)
check("ld 변호사 산입 min(실제, 한도)", d["attIncluded"], 5000000)

# 일부 승소 (선고일 2026-12-01)
pt = ev(ld, "window.DEPOSIT_TOOL.computeInterest({deposit:200000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:Date.UTC(2026,11,1), calcT:Date.UTC(2026,11,19), agreedRate:0})")
check("ld 일부승소 구간 수", len(pt["segs"]), 3)
check("ld 일부승소 선고일까지 5%", pt["segs"][1]["rate"], 0.05)
check("ld 일부승소 선고 후 12%", pt["segs"][2]["rate"], 0.12)
check("ld 일부승소 합계", pt["total"], 3704108)

# 약정이율 8%
ag = ev(ld, "window.DEPOSIT_TOOL.computeInterest({deposit:200000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:8})")
check("ld 약정이율 8% 구간", ag["segs"][0]["rate"], 0.08)
check("ld 약정이율 합계", ag["total"], math.floor(200000000 * 0.08 * 50 / 365) + 3945205)

# 인도 전 → 0원
ns = ev(ld, "window.DEPOSIT_TOOL.computeInterest({deposit:200000000, handoverT:Date.UTC(2026,11,19), serviceT:null, judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:0})")
check("ld 인도 전 지연손해금 0", ns["total"], 0)
check("ld 인도 전 notStarted", ns["notStarted"], True)

# 소액사건 (3,000만원)
sc = ev(ld, "window.DEPOSIT_TOOL.compute({deposit:30000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:0, lawyerFee:10000000, parties:2, deliveryUnit:5640, esuit:true})")
check("ld 소액사건 판정", sc["small"], True)
check("ld 소액 송달료 10회분(전자)", sc["suitDeliveryE"], 56400)
check("ld 소액 지급명령 인지 전자", sc["poE"], 12600)
check("ld 변호사 산입 한도 적용(3천만→280만)", sc["attIncluded"], 2800000)
big = ev(ld, "window.DEPOSIT_TOOL.compute({deposit:51000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:0, lawyerFee:0, parties:2, deliveryUnit:5640, esuit:true})")
check("ld 5,100만원은 소액 아님", big["small"], False)

# 종이 접수
paper = ev(ld, "window.DEPOSIT_TOOL.compute({deposit:200000000, handoverT:Date.UTC(2026,7,31), serviceT:Date.UTC(2026,9,20), judgmentT:null, calcT:Date.UTC(2026,11,19), agreedRate:0, lawyerFee:5000000, parties:2, deliveryUnit:5640, esuit:false})")
check("ld 종이 소장 합계", paper["suitTotalPaper"], 855000 + 169200)
check("ld 전자 소장 합계", paper["eStamp"] + paper["suitDeliveryE"], 769500 + 84600)

# 렌더링
run(ld, "document.getElementById('esuit').checked = true; window.DEPOSIT_TOOL.render()")
check("ld 렌더 hero", ev(ld, "document.getElementById('hero-value').textContent"), "5,315,068원")
check("ld 렌더 비용표 행 수", ev(ld, "(document.getElementById('cost-body').innerHTML.match(/<tr/g)||[]).length"), 4)

# ====================== 3. 영문 드롭시핑 ======================
ds = context(inline_script(EN / "en" / "tools" / "dropshipping-profit" / "index.html"),
             "{'price':'49.99','shipCharge':'0','supplierCost':'14.00','supplierShip':'6.00','channel':'shopify-basic','orders':'100','apps':'30','cpa':'12','returnRate':'4','targetMargin':'20'}")

P = ("{price:49.99, shipCharge:0, supplierCost:14, supplierShip:6, orders:100, apps:30, cpa:12, "
     "returnRate:0.04, targetMargin:0.20, otherGateway:false}")
o = ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', %s)" % P)
check("ds 기본 beforeAds", round(o["beforeAds"], 4), 25.5507, 0.001)
check("ds 기본 순이익", round(o["profit"], 4), 13.5507, 0.001)
check("ds 기본 마진", round(o["margin"], 4), 0.2711, 0.001)
check("ds 기본 수수료+플랜", round(o["fees"], 4), 2.4397, 0.001)
check("ds 기본 손익분기 ROAS", round(o["beRoas"], 3), 1.957, 0.001)
check("ds 기본 월 이익", round(o["monthly"], 1), 1355.1, 0.1)

s = ev(ds, "window.DROPSHIP_TOOL.orderOf('stripe', %s)" % P)
check("ds Stripe 카드 수수료", round(s["pctFee"], 4), 1.4497, 0.001)
check("ds Stripe 플랜(앱 30/100)", round(s["plan"], 4), 0.30, 0.001)
check("ds Stripe 순이익", round(s["profit"], 4), 13.9407, 0.001)

pp = ev(ds, "window.DROPSHIP_TOOL.orderOf('paypal', %s)" % P)
check("ds PayPal 수수료율 3.49%+49¢", round(pp["pctFee"], 4), round(49.99 * 0.0349, 4), 0.001)
check("ds PayPal 순이익", round(pp["profit"], 4), round(49.99 - 1.9996 - 49.99 * 0.0349 - 0.49 - 0.30 - 20 - 12, 4), 0.001)

n = ev(ds, "window.DROPSHIP_TOOL.orderOf('none', %s)" % P)
check("ds 무수수료 순이익", round(n["profit"], 4), round(49.99 - 1.9996 - 0.30 - 20 - 12, 4), 0.001)

g = ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-grow', %s)" % P)
check("ds Grow 카드 2.7%", round(g["pctFee"], 4), round(49.99 * 0.027, 4), 0.001)
check("ds Grow 플랜(105+30)/100", round(g["plan"], 4), 1.35, 0.001)

og = ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', {price:49.99, shipCharge:0, supplierCost:14, supplierShip:6, orders:100, apps:30, cpa:12, returnRate:0.04, targetMargin:0.20, otherGateway:true})")
check("ds 타사 게이트웨이 2% 페널티", round(og["tpFee"], 4), round(49.99 * 0.02, 4), 0.001)
check("ds 타사 게이트웨이 순이익", round(og["profit"], 4), round(o["profit"] - 49.99 * 0.02, 4), 0.001)

check("ds 목표마진 20% 가격", round(ev(ds, "window.DROPSHIP_TOOL.priceForMargin('shopify-basic', %s, 0.20)" % P), 2), 28.71, 0.01)
check("ds 손익분기 가격", round(ev(ds, "window.DROPSHIP_TOOL.priceForMargin('shopify-basic', %s, 0)" % P), 2), 22.55, 0.01)
check("ds CPA 0이면 이익=beforeAds", round(ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', {price:49.99, shipCharge:0, supplierCost:14, supplierShip:6, orders:100, apps:30, cpa:0, returnRate:0.04, targetMargin:0.20, otherGateway:false})")["profit"], 4), round(o["beforeAds"], 4), 0.001)
check("ds 반품 0% 이익", round(ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', {price:49.99, shipCharge:0, supplierCost:14, supplierShip:6, orders:100, apps:30, cpa:12, returnRate:0, targetMargin:0.20, otherGateway:false})")["profit"], 4), round(49.99 - 1.44971 - 0.30 - 0.69 - 20 - 12, 4), 0.001)
check("ds 배송비 별도도 같은 매출", round(ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', {price:40, shipCharge:9.99, supplierCost:14, supplierShip:6, orders:100, apps:30, cpa:12, returnRate:0.04, targetMargin:0.20, otherGateway:false})")["profit"], 4), round(o["profit"], 4), 0.001)
check("ds 주문 0건이면 플랜 전액 부담", ev(ds, "window.DROPSHIP_TOOL.orderOf('shopify-basic', {price:49.99, shipCharge:0, supplierCost:14, supplierShip:6, orders:0, apps:30, cpa:12, returnRate:0.04, targetMargin:0.20, otherGateway:false})")["plan"], 69)

# 렌더링
run(ds, "window.DROPSHIP_TOOL.render()")
check("ds 렌더 채널 비교 6행", ev(ds, "(document.getElementById('cmpBody').innerHTML.match(/<tr/g)||[]).length"), 6)
check("ds 렌더 가격표 5행", ev(ds, "(document.getElementById('priceBody').innerHTML.match(/<tr/g)||[]).length"), 5)
check("ds 렌더 CPA표 6행", ev(ds, "(document.getElementById('cpaBody').innerHTML.match(/<tr/g)||[]).length"), 6)

print("PASS %d / FAIL %d" % (len(passes), len(fails)))
for name, got, want in fails:
    print("FAIL -", name, "got", got, "want", want)
raise SystemExit(1 if fails else 0)
