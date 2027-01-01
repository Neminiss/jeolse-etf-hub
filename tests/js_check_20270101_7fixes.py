#!/usr/bin/env python3
"""2027-01-01 계산기 7종 버그 수정 회귀 테스트 (QuickJS + HTML 검사).

MCPize 수정 보고(2027-01-01)에서 확인된 법령 오류를 work/mcp-server-mvp(9bd996a)
법령 로직에 맞춰 수정한 뒤, 수정 전→후 값과 법정 기대값을 함께 고정한다.

  1. KO inheritance-tax — 금융재산공제(max(20%, 2,000만)·상한 2억), 과세최저한(과세표준 기준),
     제24조 공제 종합한도(사전증여), 자녀별 미성년 공제
  2. KO freelancer-tax — 노란우산 한도 600/500/400/200만, 기준경비율 상한 3.4배, 무기장가산세 최저한 0.07%
  3. KO salary-net — 자녀세액공제 3명 이상 +40만(2027), 보험료 특별소득공제 vs 표준세액공제 자동 선택
  4. KO severance-pay — 1년 자격 역년 판정(윤년 365일 버그)
  5. KO housing-capital-gains — 조정대상지역 취득 2년 거주 요건, 양도일 연도 모드, 단기+다주택 중과 비교
  6. KO gift-tax — 혼인·출산 공제는 직계존속 증여만
  7. JP take-home-pay-2026 — 基礎控除 2,350만 초과 체감, 住民税 基礎控除 체감, 調整控除 산식
"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[1]  # jeolse-etf-hub
JEOLSE = ROOT / "tools"
SITE = ROOT.parent / "neminiss.github.io"
JP = SITE / "jp" / "tools"

DOM_VALUES = r"""
var __values = %s;
var __store = {};
function __el(id) {
  if (!__store[id]) {
    __store[id] = {
      id: id,
      get value() { return __values[id] !== undefined ? String(__values[id]) : ''; },
      set value(v) { __values[id] = v; },
      checked: true,
      textContent: '', innerHTML: '', style: {}, className: '',
      addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return null; },
      classList: { add: function(){}, remove: function(){}, toggle: function(){}, contains: function(){ return false; } }
    };
  }
  return __store[id];
}
var document = {
  getElementById: function (id) { return __el(id); },
  documentElement: __el('__root'),
  addEventListener: function(){},
  querySelectorAll: function(){ return []; }
};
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


def check(name, got, want=True, tol=0.01):
    if isinstance(want, (int, float)) and not isinstance(want, bool) and isinstance(got, (int, float)) and not isinstance(got, bool):
        ok = abs(got - want) <= tol
    else:
        ok = got == want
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


def ms(y, m, d):
    return (date(y, m, d).toordinal() - date(1970, 1, 1).toordinal()) * 86400000


def won_int(s):
    return int(re.sub(r"[^0-9]", "", s))


# =====================================================================
# 1. inheritance-tax
# =====================================================================
INH = JEOLSE / "inheritance-tax" / "index.html"
inh = make_ctx(INH)
inh_html = INH.read_text(encoding="utf-8")


def inh_calc(**p):
    base = dict(estate=2_000_000_000, debt=0, gift=0, giftTaxPaid=0, finance=0, children=2,
                minors=0, minorAge=10, elders=0, hasSpouse=True, spouseGot=0, house=0,
                skipGeneration=False, priorGiftDeduction=0, minorAges=None)
    base.update(p)
    return j(inh, "window.INHERIT_TOOL.compute(%s)" % json.dumps(base))


# 금융재산공제 (상증세법 제22조): ≤2,000만 전액, 초과 시 max(20%, 2,000만), 상한 2억
check("inh 금융 1,500만 전액", j(inh, "window.INHERIT_TOOL.financeDeduction(15000000)"), 15000000)
check("inh 금융 2,000만 전액", j(inh, "window.INHERIT_TOOL.financeDeduction(20000000)"), 20000000)
check("inh 금융 5,000만 → max(20%, 2,000만)=2,000만 (전 1,000만)", j(inh, "window.INHERIT_TOOL.financeDeduction(50000000)"), 20000000)
check("inh 금융 1억 → 20%=2,000만", j(inh, "window.INHERIT_TOOL.financeDeduction(100000000)"), 20000000)
check("inh 금융 3억 → 20%=6,000만 (전 2,000만)", j(inh, "window.INHERIT_TOOL.financeDeduction(300000000)"), 60000000)
check("inh 금융 10억 → 상한 2억 (전 2,000만)", j(inh, "window.INHERIT_TOOL.financeDeduction(1000000000)"), 200000000)
check("inh 금융 100억 → 상한 2억", j(inh, "window.INHERIT_TOOL.financeDeduction(10000000000)"), 200000000)

r = inh_calc(estate=3_000_000_000, finance=1_000_000_000)
check("inh 30억·금융10억 공제 2억 (전 2,000만)", r["finDed"], 200000000)
check("inh 30억·금융10억 납부세액 238,342,850 (전 308,182,850)", r["finalTax"], 238342850)
r = inh_calc()
check("inh 20억 배우자+자녀2 납부세액 불변", round(r["finalTax"]), 128871420)

# 과세최저한: 산출세액이 아니라 과세표준 50만원 미만 기준 (상증세법 제25조 제2항)
r = inh_calc(estate=503_000_000, children=0, hasSpouse=False)
check("inh 과세표준 300만 → 과세 (전 0원)", r["taxBase"], 3000000)
check("inh 과세표준 300만 산출세액 300,000", r["gross"], 300000)
check("inh 과세표준 300만 납부세액 291,000 (전 0원)", r["finalTax"], 291000)
r = inh_calc(estate=500_400_000, children=0, hasSpouse=False)
check("inh 과세표준 40만 < 50만 → 과세최저한 0", r["taxBase"], 400000)
check("inh 과세표준 40만 납부세액 0", r["finalTax"], 0)
check("inh 과세최저한 플래그", r["belowTaxMinimum"], True)

# 제24조 공제 종합한도: 과세가액 − (가산 사전증여 − 그 증여재산공제)
r = inh_calc(estate=2_000_000_000, gift=1_500_000_000, priorGiftDeduction=50_000_000,
             finance=1_000_000_000, house=600_000_000)
check("inh 제24조 한도 20.5억", r["deductionCap"], 2050000000)
check("inh 제24조 총공제 20.5억", r["totalDed"], 2050000000)
check("inh 제24조 과세표준 14.5억", r["taxBase"], 1450000000)
check("inh 제24조 납부세액 407,400,000", r["finalTax"], 407400000)
r = inh_calc(estate=2_000_000_000)
check("inh 20억(사전증여 없음)은 종합한도 미적용", r["deductionLimited"], False)

# 미성년 공제: 자녀별 나이 vs 가장 어린 나이 단순 계산
r = inh_calc(estate=2_000_000_000, minors=2, minorAge=5, minorAges=[5, 15])
check("inh 미성년 나이별 [5,15] 공제 1.8억 (전 2.8억)", r["minorDed"], 180000000)
check("inh 미성년 나이별 방식", r["minorBasis"], "per_child_ages")
check("inh 미성년 나이별 납부세액 128,871,420", r["finalTax"], 128871420)
r = inh_calc(estate=2_000_000_000, minors=2, minorAge=5)
check("inh 미성년 단순(가장 어린 나이) 공제 2.8억", r["minorDed"], 280000000)

check("inh HTML 금융재산 표 최대 2억", "최대 2억원" in inh_html and "최대 2,000만원" not in inh_html)
check("inh HTML 사전증여 공제 입력", 'id="prior-gift-ded"' in inh_html)
check("inh HTML 자녀별 나이 입력", 'id="minor-ages"' in inh_html)
check("inh HTML 과세최저한 과세표준 기준 문구", "과세표준이 50만원 미만이면 과세최저한" in inh_html)


# =====================================================================
# 2. freelancer-tax
# =====================================================================
FT = JEOLSE / "freelancer-tax" / "index.html"
ft = make_ctx(FT)
ft_html = FT.read_text(encoding="utf-8")


def fr_calc(**inp):
    base = dict(income=30_000_000, job="940909", prevIncome=0, isNew=True, expense=0, family=1,
                yellow=0, hasWage=False, bookkeeping=False, doubleEntry=False)
    base.update(inp)
    return j(ft, "window.FT_TOOL.compute(%s)" % json.dumps(base))


# 노란우산공제 한도 (조특법 제86조의3): 600/500/400/200만
check("ft 노란우산 4천만 600만", j(ft, "window.FT_TOOL.yellowCap(40000000)"), 6000000)
check("ft 노란우산 4천만+1 500만", j(ft, "window.FT_TOOL.yellowCap(40000001)"), 5000000)
check("ft 노란우산 6천만 500만", j(ft, "window.FT_TOOL.yellowCap(60000000)"), 5000000)
check("ft 노란우산 6천만+1 400만", j(ft, "window.FT_TOOL.yellowCap(60000001)"), 4000000)
check("ft 노란우산 1억 400만", j(ft, "window.FT_TOOL.yellowCap(100000000)"), 4000000)
check("ft 노란우산 1억+1 200만", j(ft, "window.FT_TOOL.yellowCap(100000001)"), 2000000)

r = fr_calc(income=60_000_000, job="940909", isNew=True, yellow=6_000_000)
check("ft 6천만 단순경비 소득금액 24,420,000", round(r["a"]["bizIncome"]), 24420000)
check("ft 6천만 노란우산 600만 전액 공제 (전 500만)", r["a"]["deduction"], 7500000)
check("ft 6천만 경비율신고 총부담 1,328,800 (전 1,493,800)", round(r["a"]["total"]), 1328800)

# 기준경비율 상한: 간편장부 2.8배, 복식부기의무자(직전 7,500만 이상) 3.4배
r = fr_calc(income=90_000_000, job="940918", prevIncome=80_000_000, isNew=False, doubleEntry=True)
check("ft 9천만 퀵서비스·직전 8천만 복식 → 상한 3.4배", r["capMultiplier"], 3.4)
check("ft 9천만 기준경비율 19.8% 그대로 17,820,000 (전 2.8배상한 26,608,000)", round(r["expectedExpense"]), 17820000)
check("ft 9천만 산출세액 11,203,200", r["a"]["gross"], 11203200)
check("ft 9천만 무기장가산세 2,240,640", r["a"]["penalty"], 2240640)
check("ft 9천만 총부담 14,711,224 (전 11,927,186)", round(r["a"]["total"]), 14711224)
r = fr_calc(income=45_000_000, job="940918", prevIncome=40_000_000, isNew=False)
check("ft 4.5천만 간편장부 → 상한 2.8배 유지", r["capMultiplier"], 2.8)
check("ft 4.5천만 2.8배 상한 적용 17,896,000", round(r["expectedExpense"]), 17896000)
check("ft 4.5천만 총부담 2,761,660", round(r["a"]["total"]), 2761660)

# 무기장가산세 최저한: 수입금액의 0.07%
r = fr_calc(income=1_000_000, job="940909", prevIncome=50_000_000, isNew=False)
check("ft 100만 무기장가산세 최저한 700 (전 0)", r["a"]["penalty"], 700)
check("ft 100만 결정세액 700", r["a"]["decided"], 700)
check("ft 100만 지방세 70", r["a"]["local"], 70)
check("ft 100만 총부담 770 (전 0)", r["a"]["total"], 770)
check("ft HTML 노란우산 한도 안내", "600만" in ft_html and "400만" in ft_html and "0.07%" in ft_html)


# =====================================================================
# 3. salary-net
# =====================================================================
SAL = JEOLSE / "salary-net" / "index.html"


def salary_render(year, income, meal, deps="1", children="0"):
    vals = {"year": year, "mode": "annual", "income": income, "meal": meal,
            "deps": deps, "children": children, "tenure": "3"}
    c = make_ctx(SAL, vals)
    return {
        "hero": c.eval("document.getElementById('hero-value').textContent"),
        "monthly": c.eval("document.getElementById('monthly-body').innerHTML"),
        "annual": c.eval("document.getElementById('annual-body').innerHTML"),
        "badges": c.eval("document.getElementById('salary-badges').innerHTML"),
    }


s26 = salary_render("2026", "5000", "20")
s27 = salary_render("2027", "5000", "20")
check("sal 2026 5,000만 3,553,723원 (전 3,533,128원)", s26["hero"], "3,553,723원")
check("sal 2027 5,000만 3,541,226원 (전 3,523,764원)", s27["hero"], "3,541,226원")
check("sal 2027 고용보험 1.0% 월 부담 39,667원", "고용보험 (1.0%)" in s27["monthly"] and "39,667원" in s27["monthly"], True)
check("sal 보험료 특별소득공제 채택 2026", "보험료 특별소득공제 적용" in s26["badges"], True)
check("sal 연간 명세 보험료 특별소득공제 행", "보험료 특별소득공제 (건강·장기요양·고용)" in s26["annual"], True)
check("sal 보험료 공제로 표준세액공제 행 없음", "표준세액공제" not in s26["annual"], True)

s30 = salary_render("2026", "3000", "20")
check("sal 2026 3,000만 2,245,111원 (표준세액공제 유리)", s30["hero"], "2,245,111원")
check("sal 3,000만은 표준세액공제 13만원 채택", "표준세액공제 13만원 적용" in s30["badges"], True)

s60_27 = salary_render("2027", "6000", "20", children="3")
s60_26 = salary_render("2026", "6000", "20", children="3")
check("sal 2027 6,000만 자녀3 → 4,260,775원", s60_27["hero"], "4,260,775원")
check("sal 2027 자녀세액공제 95만 (55만+40만)", "자녀세액공제 95만원" in s60_27["badges"], True)
check("sal 2026 6,000만 자녀3 → 4,266,731원", s60_26["hero"], "4,266,731원")
check("sal 2026 자녀세액공제 85만 (55만+30만)", "자녀세액공제 85만원" in s60_26["badges"], True)

check("sal 2027 1억 6,567,339원 (전 6,477,995원)", salary_render("2027", "10000", "20")["hero"], "6,567,339원")
check("sal 2027 3,000만 2,236,859원 (고용보험 1.0% 반영)", salary_render("2027", "3000", "20")["hero"], "2,236,859원")
check("sal 2027 7,000만 4,806,158원 (고용보험 1.0% 반영)", salary_render("2027", "7000", "20")["hero"], "4,806,158원")
check("sal 2026 7,000만 4,823,906원 (전 4,789,651원)", salary_render("2026", "7000", "20")["hero"], "4,823,906원")


# =====================================================================
# 4. severance-pay
# =====================================================================
SV = JEOLSE / "severance-pay" / "index.html"
sv = make_ctx(SV)


def sv_calc(hire, last, **kw):
    p = dict(hireT=ms(*hire), lastT=ms(*last), weeklyHours=40, monthlyWage=4_000_000,
             wage3m=0, bonus=0, leavePay=0, includeBonusInOrdinary=False, paidT=None)
    p.update(kw)
    return j(sv, "window.SEVERANCE_TOOL.compute(%s)" % json.dumps(p))


r = sv_calc((2024, 1, 1), (2024, 12, 30))
check("sev 2024-01-01~2024-12-30 윤년 365일 → 1년 미만", r["eligible"], False)
check("sev 윤년 365일 퇴직금 0원 (전 4,593,302원)", r["severance"], 0)
check("sev 윤년 365일 재직일수는 365", r["days"], 365)
r = sv_calc((2024, 1, 1), (2024, 12, 31))
check("sev 2024-01-01~2024-12-31 역년 1년 → 대상", r["eligible"], True)
check("sev 윤년 꽉 채움 퇴직금 4,605,886원", r["severance"], 4605886)
r = sv_calc((2023, 1, 1), (2023, 12, 31))
check("sev 평년 365일 2023-01-01~12-31 대상", r["eligible"], True)
check("sev 평년 365일 퇴직금 4,593,302원", r["severance"], 4593302)
r = sv_calc((2025, 10, 1), (2026, 9, 30))
check("sev 2025-10-01~2026-09-30 대상", r["eligible"], True)
r = sv_calc((2025, 10, 1), (2026, 9, 29))
check("sev 2025-10-01~2026-09-29 1일 부족 → 0원", r["severance"], 0)
r = sv_calc((2021, 1, 1), (2026, 12, 31))
check("sev 6년 퇴직금 27,572,393원 불변", r["severance"], 27572393)
check("sev 6년 퇴직소득세 합계 437,503원 불변", r["tax"]["total"], 437503)
r = sv_calc((2026, 1, 1), (2026, 12, 30))
check("sev 2026년 입사 364일 → 0원", r["severance"], 0)
r = sv_calc((2026, 1, 1), (2026, 12, 31))
check("sev 2026년 입사 365일(12-31까지) → 대상", r["eligible"], True)


# =====================================================================
# 5. housing-capital-gains
# =====================================================================
HCG = JEOLSE / "housing-capital-gains" / "index.html"
hcg = make_ctx(HCG)
hcg_html = HCG.read_text(encoding="utf-8")


def hc_calc(**kw):
    p = dict(sale=1_500_000_000, acq=800_000_000, cost=20_000_000,
             acqT=ms(2017, 1, 15), saleT=ms(2027, 1, 15), resideMonths=0, houses="1",
             adjusted=False, mode="2027", relief="none", acqAdjusted=False)
    p.update(kw)
    return j(hcg, "window.HCG.compute(%s, %s)" % (json.dumps(p), json.dumps(p.get("mode"))))


r = hc_calc(sale=1_200_000_000, acq=600_000_000, cost=20_000_000,
            acqT=ms(2019, 3, 1), saleT=ms(2027, 3, 1), resideMonths=0, acqAdjusted=True)
check("hcg 취득 당시 조정대상지역·거주 0 → 비과세 배제 (전 비과세)", r["isExempt"], False)
check("hcg 거주요건 적용 플래그", r["residenceRequired"], True)
check("hcg 거주요건 미충족 사유", r["exemptionReason"], "residence_under_2_years")
check("hcg 거주 0 비과세 배제 시 총세액 184,734,000 (전 0원)", r["total"], 184734000)
r = hc_calc(sale=1_200_000_000, acq=600_000_000, cost=20_000_000,
            acqT=ms(2019, 3, 1), saleT=ms(2027, 3, 1), resideMonths=24, acqAdjusted=True)
check("hcg 거주 2년 충족 → 비과세", r["isExempt"], True)
check("hcg 거주 2년 충족 세액 0", r["total"], 0)
r = hc_calc(sale=1_200_000_000, acq=600_000_000, cost=20_000_000,
            acqT=ms(2017, 1, 15), saleT=ms(2027, 1, 15), resideMonths=0, acqAdjusted=True)
check("hcg 2017-08-03 전 취득 → 거주요건 없음", r["residenceRequired"], False)
check("hcg 2017-08-03 전 취득 비과세 유지", r["isExempt"], True)

# 단기 + 다주택 중과 비교: 그 연도의 가산율(2027 +5/+10%p, 2028 +10/+15%p, 2029 +20/+30%p)로 비교
r = hc_calc(sale=1_500_000_000, acq=1_200_000_000, cost=0, acqT=ms(2025, 7, 1), saleT=ms(2026, 12, 31),
            resideMonths=0, houses="3", adjusted=True, mode="2027")
check("hcg 3주택 단기 2027 → 중과 비교 10%p(전 30%p)", r["surchargeExtra"], 0)
check("hcg 3주택 단기 2027 단기세율 60% 178,500,000 (전 182,360,000)", r["tax"], 178500000)
check("hcg 3주택 단기 2027 총세액 196,350,000 (전 200,596,000)", r["total"], 196350000)
r = hc_calc(sale=1_500_000_000, acq=1_200_000_000, cost=0, acqT=ms(2025, 7, 1), saleT=ms(2029, 12, 31),
            resideMonths=0, houses="3", adjusted=True, mode="2029")
check("hcg 3주택 단기 2029 → 중과 30%p 적용", r["surchargeExtra"], 0.30)
check("hcg 3주택 단기 2029 총세액 200,596,000 불변", r["total"], 200596000)

# 연도 모드는 양도일에서 유도
check("hcg deriveMode 2026-05-05", hcg.eval("window.HCG.deriveModeFromSale(%d)" % ms(2026, 5, 5)), "2026")
check("hcg deriveMode 2028-05-05", hcg.eval("window.HCG.deriveModeFromSale(%d)" % ms(2028, 5, 5)), "2028")
check("hcg deriveMode 2031-01-01 → 2029", hcg.eval("window.HCG.deriveModeFromSale(%d)" % ms(2031, 1, 1)), "2029")
hc28 = make_ctx(HCG, {"sale": "150000", "acq": "90000", "cost": "1000", "acq-date": "2018-01-02",
                      "sale-date": "2028-06-30", "reside": "3", "houses": "2", "adjusted": "yes",
                      "acq-adjusted": "yes", "mode": "2027", "relief": "none"})
check("hcg readForm 양도일 2028 → 모드 2028 자동", hc28.eval("window.HCG.readForm().mode"), "2028")
check("hcg readForm 취득 당시 조정대상지역", j(hc28, "window.HCG.readForm().acqAdjusted"), True)
check("hcg 모드 select 도 2028로 동기화", hc28.eval("document.getElementById('mode').value"), "2028")
check("hcg HTML 취득 당시 조정대상지역 입력", 'id="acq-adjusted"' in hcg_html)
check("hcg HTML 양도 시기 자동 표기", "양도일에서 자동" in hcg_html)


# =====================================================================
# 6. gift-tax
# =====================================================================
GIFT = JEOLSE / "gift-tax" / "index.html"
gift = make_ctx(GIFT)
gift_html = GIFT.read_text(encoding="utf-8")


def gift_calc(**inp):
    base = dict(relation="ancestor", minor=False, generation=False, gift=500_000_000, debt=0,
                marriageUsed=0, priorGift=0, priorDeduction=0, priorTaxBase=0, priorTax=0, file=True)
    base.update(inp)
    return j(gift, "window.GIFT_TOOL.compute(%s)" % json.dumps(base))


r = gift_calc(relation="none", gift=100_000_000, marriageUsed=100_000_000)
check("gift 친족 아님 혼인공제 미적용 (전 1억 공제)", r["marriage"], 0)
check("gift 친족 아님 과세표준 1억 (전 0)", r["base"], 100000000)
check("gift 친족 아님 납부세액 9,700,000 (전 0)", r["payable"], 9700000)
check("gift 친족 아님 marriageEligible=false", r["marriageEligible"], False)
r = gift_calc(relation="spouse", gift=700_000_000, marriageUsed=100_000_000)
check("gift 배우자 혼인공제 미적용", r["marriage"], 0)
check("gift 배우자 7억 납부세액 9,700,000 (전 0)", r["payable"], 9700000)
r = gift_calc(relation="descendant", gift=200_000_000, marriageUsed=100_000_000)
check("gift 직계비속 혼인공제 미적용", r["marriage"], 0)
check("gift 직계비속 납부세액 19,400,000 (전 4,850,000)", r["payable"], 19400000)
r = gift_calc(relation="relative", gift=200_000_000, marriageUsed=100_000_000)
check("gift 기타친족 혼인공제 미적용", r["marriage"], 0)
check("gift 기타친족 납부세액 27,160,000 (전 8,730,000)", r["payable"], 27160000)
r = gift_calc(relation="ancestor", gift=500_000_000, marriageUsed=100_000_000)
check("gift 직계존속 혼인공제 1억 유지", r["marriage"], 100000000)
check("gift 직계존속 납부세액 58,200,000 불변", r["payable"], 58200000)
check("gift 직계존속 marriageEligible=true", r["marriageEligible"], True)
check("gift HTML 직계존속 한정 안내", "직계존속(부모·조부모)의 증여만" in gift_html)


# =====================================================================
# 7. JP take-home-pay-2026
# =====================================================================
JP_PATH = JP / "take-home-pay-2026" / "index.html"
jp = make_ctx(JP_PATH, {"annual": "5000000", "bonusPct": "0", "ageBracket": "lt40", "pref": "12",
                        "spouse": "0", "other": "0", "depGeneral": "0", "depSpecific": "0"})
jp_html = JP_PATH.read_text(encoding="utf-8")

# 基礎控除 2,350만엔 초과 체감 (令和8年分)
check("jp 基礎控除 2,350万 → 62万", j(jp, "window.TEDORI.basicDeductionIncome(23500000)"), 620000)
check("jp 基礎控除 2,350万+1 → 48万 (전 62만)", j(jp, "window.TEDORI.basicDeductionIncome(23500001)"), 480000)
check("jp 基礎控除 2,400万 → 48万", j(jp, "window.TEDORI.basicDeductionIncome(24000000)"), 480000)
check("jp 基礎控除 2,400万+1 → 32万 (전 62만)", j(jp, "window.TEDORI.basicDeductionIncome(24000001)"), 320000)
check("jp 基礎控除 2,450万 → 32万", j(jp, "window.TEDORI.basicDeductionIncome(24500000)"), 320000)
check("jp 基礎控除 2,450万+1 → 16万 (전 62만)", j(jp, "window.TEDORI.basicDeductionIncome(24500001)"), 160000)
check("jp 基礎控除 2,500万 → 16万", j(jp, "window.TEDORI.basicDeductionIncome(25000000)"), 160000)
check("jp 基礎控除 2,500万+1 → 0円 (전 62만)", j(jp, "window.TEDORI.basicDeductionIncome(25000001)"), 0)
check("jp 基礎控除 489万 → 104万 불변", j(jp, "window.TEDORI.basicDeductionIncome(4890000)"), 1040000)

# 住民税 基礎控除 2,400만엔 초과 체감
check("jp 住民税基礎控除 2,400万 → 43万", j(jp, "window.TEDORI.residentBasicDeduction(24000000)"), 430000)
check("jp 住民税基礎控除 2,400万+1 → 29万 (전 43만)", j(jp, "window.TEDORI.residentBasicDeduction(24000001)"), 290000)
check("jp 住民税基礎控除 2,450万+1 → 15万 (전 43만)", j(jp, "window.TEDORI.residentBasicDeduction(24500001)"), 150000)
check("jp 住民税基礎控除 2,500万+1 → 0円 (전 43만)", j(jp, "window.TEDORI.residentBasicDeduction(25000001)"), 0)


def jp_calc(**kw):
    o = dict(annual=5_000_000, bonusPct=0, ageBracket="lt40", pref=12, spouse=0,
             depGeneral=0, depSpecific=0, other=0)
    o.update(kw)
    return j(jp, "window.TEDORI.calc(%s)" % json.dumps(o))


r = jp_calc(annual=30_000_000)
check("jp 3,000万 基礎控除 0円 (전 62만)", r["basicDeduction"], 0)
check("jp 3,000万 住民税基礎控除 0円 (전 43만)", r["residentBasic"], 0)
check("jp 3,000万 手取り 17,753,790円 (전 18,049,998円)", r["takeHome"], 17753790)
r = jp_calc(annual=26_200_000)
check("jp 2,620万 基礎控除 32万", r["basicDeduction"], 320000)
check("jp 2,620万 住民税基礎控除 29万", r["residentBasic"], 290000)
check("jp 2,620万 手取り 16,054,739円 (전 16,191,259円)", r["takeHome"], 16054739)
r = jp_calc(annual=27_200_000)
check("jp 2,720万 基礎控除 0円", r["basicDeduction"], 0)
check("jp 2,720万 手取り 16,384,193円 (전 16,680,401円)", r["takeHome"], 16384193)

# 調整控除: 地方税法の式 (課税所得200万円超は逓減, 下限2,500円, 所得割額が上限)
r = jp_calc(annual=10_000_000, depSpecific=2)
check("jp 調整控除 逓減後 2,500円 (전 20,500円)", r["adjust"], 2500)
check("jp 1,000万 特定扶養2人 手取り 7,621,433円 (전 7,639,433円)", r["takeHome"], 7621433)
r = jp_calc(annual=5_000_000, depSpecific=5)
check("jp 調整控除 素額 7,842円 (5,000万·特定5人)", r["adjust"], 7842)
check("jp 5,000万·特定5人 手取り 4,264,052円", r["takeHome"], 4264052)
r = jp_calc(annual=4_000_000, depGeneral=3)
check("jp 調整控除 10,000円 (400万·一般3人)", r["adjust"], 10000)
check("jp 400万·一般3人 手取り 3,347,276円", r["takeHome"], 3347276)
r = jp_calc(annual=8_000_000, spouse=380000, depGeneral=1)
check("jp 調整控除 2,500円 (800万·배우자·일반1)", r["adjust"], 2500)
check("jp 800万·배우자·일반1 手取り 6,177,212円", r["takeHome"], 6177212)
r = jp_calc(annual=5_000_000)
check("jp 500万 手取り 3,942,024円 불변", r["takeHome"], 3942024)

# 標準報酬月額の下限: 健康保険 58,000円 / 厚生年金 88,000円
s = j(jp, "window.TEDORI.socialInsurance({annual:1000000,bonusPct:0,ageBracket:'lt40',pref:12})")
check("jp 低所得 厚生年金標準報酬月額 88,000円 (전 80,000円)", s["pensionStdMonthly"], 88000)
check("jp 低所得 健康保険標準報酬月額 80,000円", s["stdMonthly"], 80000)
r = jp_calc(annual=1_000_000)
check("jp 100万 手取り 844,992円 (전 853,776円)", r["takeHome"], 844992)

check("jp HTML 基礎控除 체감 안내", "2,350万円超は48万" in jp_html and "2,400万円超は29万" in jp_html)


print("PASS %d / FAIL %d" % (len(passed), len(failed)))
for name, got, want in failed:
    print("FAIL -", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
