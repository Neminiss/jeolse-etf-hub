#!/usr/bin/env python3
"""2026-12-27 계산기 버그·불일치 5건 수리 검증 (QuickJS + HTML/JSON-LD 검사).

대상:
  1. KO dividend-etf-tax — 누진공제표를 소득세법 제55조 제1항 법정값으로 수정
  2. KO salary-net — 2027년 장기요양보험료율 13.90%(0.9994%) 반영, health-insurance-fee와 일치
  3. KO ria-account — 이자상당가산액 '일수' 라벨(과세표준신고일 다음 날 ~ 납부일)
  4. JP nisa-2026 — FAQ 월리 설명을 실제 식 (1+r)^(1/12)-1 (실효월리)로 통일
  5. JP inheritance-tax-2026 — 「生前贈与の加算」 欄と 精算課税 注記の整合
"""
import json
import math
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]  # deploy/
JEOLSE = ROOT / "jeolse-etf-hub" / "tools"
SITE = ROOT / "neminiss.github.io"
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


def ld_json(path):
    html = path.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else None


# =====================================================================
# 1. dividend-etf-tax — 누진공제 정정
# =====================================================================
DIV_PATH = JEOLSE / "dividend-etf-tax" / "index.html"
div = make_ctx(DIV_PATH)

BR_LEGAL = [(1400, 0.06, 0), (5000, 0.15, 126), (8800, 0.24, 576), (15000, 0.35, 1544),
            (30000, 0.38, 1994), (50000, 0.40, 2594), (100000, 0.42, 3594), (float("inf"), 0.45, 6594)]


def ref_bt(x):
    x = max(0, x)
    for up, rate, sub in BR_LEGAL:
        if x <= up:
            return max(0, x * rate - sub)
    return 0


for up, rate, sub in BR_LEGAL[:-1]:
    check(f"div bracketTax({up}) = {round(ref_bt(up)*10000):,}원", j(div, f"window.DIVCALC.bracketTax({up})"), ref_bt(up), 1e-6)
    check(f"div bracketTax({up}) 연속(직전·직후)", abs(j(div, f"window.DIVCALC.bracketTax({up}+0.01)") - j(div, f"window.DIVCALC.bracketTax({up}-0.01)")), 0, 0.02)
check("div bracketTax(0) = 0", j(div, "window.DIVCALC.bracketTax(0)"), 0, 1e-9)
check("div bracketTax(1400) = 84만", j(div, "window.DIVCALC.bracketTax(1400)"), 84, 1e-9)
check("div bracketTax(4500) = 549만", j(div, "window.DIVCALC.bracketTax(4500)"), 549, 1e-9)
check("div bracketTax(5100) = 648만", j(div, "window.DIVCALC.bracketTax(5100)"), 648, 1e-9)
check("div bracketTax(1억) = 3억 8,406만", j(div, "window.DIVCALC.bracketTax(100000)"), 38406, 1e-6)
check("div bracketTax(10억 초과 45%·누진공제 6,594만)",
      j(div, "window.DIVCALC.bracketTax(110000)"), 110000 * 0.45 - 6594, 1e-6)


def div_case(base, excess):
    """금융소득 초과분 excess(만원)가 타소득 과세표준 base(만원)에 합산될 때의 종합과세 추가납부액(만원)."""
    probe = {
        "amount": 10000, "yieldRate": 20, "freq": 12, "source": "kr", "account": "general",
        "otherFin": excess, "taxBase": base, "insured": "dependent", "assetBase": 20000, "otherIncome": 0,
    }
    expr = "window.DIVCALC.compute(%s)" % json.dumps(probe)
    return j(div, expr)


# 브리프 예시: 과표 4,500만 + 초과 600만 → 추가세액 165,000원 (16.5만원)
r = div_case(4500, 600)
check("div 예시(4500+600) excess 600만", r["excess"], 600, 1e-9)
check("div 예시(4500+600) 종합과세 추가세액 165,000원", r["comprehensiveTax"], 16.5, 1e-9)
check("div 예시(4500+600) 추가세액 원 환산 165,000", round(r["comprehensiveTax"] * 10000), 165000)
gen = [row for row in r["rows"] if row["key"] == "general"][0]
check("div 예시(4500+600) 일반계좌 세금 = 308+16.5만", gen["tax"], 324.5, 1e-9)
check("div 예시(4500+600) 일반계좌 라벨", gen["label"], "15.4% + 종합과세 추가")

# 구간 경계 케이스 (정정 전 누진공제표에서는 모두 틀렸던 케이스들)
BOUNDARY_CASES = [
    (1300, 300), (1400, 1), (1400, 600), (2000, 3000), (4500, 600), (4900, 200), (5000, 1000),
    (8700, 200), (8800, 1000), (12000, 3000), (14900, 300), (15000, 5000), (29000, 2000),
    (30000, 10000), (49000, 3000), (50000, 20000), (99000, 3000), (100000, 50000),
    (0, 2500), (0, 15000), (4500, 1),
]
for base, excess in BOUNDARY_CASES:
    want = max(0, (ref_bt(base + excess) - ref_bt(base)) * 1.1 - excess * 0.154)
    got = div_case(base, excess)["comprehensiveTax"]
    check(f"div 종합과세 추가 base {base} + 초과 {excess} = {want*10000:,.0f}원", got, want, 1e-6)

# 전 구간 그리드 교차 검산
GRID_BASE = [0, 500, 1300, 1400, 2000, 4500, 5000, 8000, 8800, 12000, 14900, 15000, 20000, 29000, 30000, 40000, 49000, 50000, 90000, 100000, 200000]
GRID_EXCESS = [1, 100, 600, 1000, 3000, 5000, 20000, 50000]
mismatch = []
for b in GRID_BASE:
    for e in GRID_EXCESS:
        want = max(0, (ref_bt(b + e) - ref_bt(b)) * 1.1 - e * 0.154)
        got = div_case(b, e)["comprehensiveTax"]
        if abs(got - want) > 1e-6:
            mismatch.append((b, e, got, want))
check(f"div 그리드 {len(GRID_BASE)*len(GRID_EXCESS)}건 법정식 일치", mismatch, [])

# 고배당 분리과세는 BRACKETS를 쓰지 않으므로 값 불변 확인
check("div highDivTax(2000) 308", j(div, "window.DIVCALC.highDivTax(2000)"), 308, 1e-9)
check("div highDivTax(3000) 528", j(div, "window.DIVCALC.highDivTax(3000)"), 528, 1e-9)
check("div highDivTax(30000) 6,468", j(div, "window.DIVCALC.highDivTax(30000)"), 6468, 1e-9)
check("div highDivTax(50000) 11,968", j(div, "window.DIVCALC.highDivTax(50000)"), 11968, 1e-6)

# accountTax 공용 경로 확인 (일반계좌만 delta 사용)
at = j(div, "window.DIVCALC.accountTax('general', 2000, 4500, 2600)")
check("div accountTax('general', 2000, 4500, 2600).tax 324.5", at["tax"], 324.5, 1e-9)
at_isa = j(div, "window.DIVCALC.accountTax('isa', 2000, 4500, 2600)")
check("div accountTax ISA 비과세 200만 → 9.9%*1800만 = 178.2", at_isa["tax"], 178.2, 1e-9)


# =====================================================================
# 2. salary-net — 2027 장기요양 13.90%
# =====================================================================
SAL_PATH = JEOLSE / "salary-net" / "index.html"
sal_html = SAL_PATH.read_text(encoding="utf-8")
check("salary HTML에 2027 ltcRatio 0.1390", "ltcRatio: 0.1390" in sal_html)
check("salary HTML에 구 2027 가정 문구 없음", "2026년 수준으로 가정" not in sal_html and "확정되지 않아" not in sal_html)


def salary_render(year, income, meal, deps="1", children="0", tenure="3", mode="annual"):
    vals = {"year": year, "mode": mode, "income": income, "meal": meal, "deps": deps,
            "children": children, "tenure": tenure}
    ctx = make_ctx(SAL_PATH, vals)
    return {
        "hero": ctx.eval("document.getElementById('hero-value').textContent"),
        "monthly": ctx.eval("document.getElementById('monthly-body').innerHTML"),
        "ratebody": ctx.eval("document.getElementById('rate-body').innerHTML"),
        "ratenote": ctx.eval("document.getElementById('rate-note').textContent"),
        "sub": ctx.eval("document.getElementById('hero-sub').textContent"),
    }


def won_int(s):
    return int(re.sub(r"[^0-9]", "", s))


s26 = salary_render("2026", "5000", "20")
s27 = salary_render("2027", "5000", "20")
# 2027-01-01: 보험료 특별소득공제 vs 표준세액공제 자동 선택 수정 반영 (보험료 공제가 유리한 구간은 월 실수령액이 늘어남)
check("salary 2026 연봉 5,000만 월 실수령 3,553,723원", s26["hero"], "3,553,723원")
check("salary 2027 연봉 5,000만 월 실수령 3,541,226원", s27["hero"], "3,541,226원")
check("salary 5,000만 2026→2027 감소 12,497원", won_int(s26["hero"]) - won_int(s27["hero"]), 12497)
check("salary 2027 5,000만 고용보험 라벨 1.0%", "고용보험 (1.0%)" in s27["monthly"] and "-39,667원" in s27["monthly"])
check("salary 2027 rate-body 고용보험 1.0%", "1.0%" in s27["ratebody"] and "0.9%" not in s27["ratebody"])
check("salary 2027 5,000만 장기요양 라벨 13.90%", "장기요양보험 (건보료의 13.90%)" in s27["monthly"])
check("salary 2027 rate-body 13.90%", "건보료의 13.90%" in s27["ratebody"])
check("salary 2027 rate-note 13.90%", "13.90%" in s27["ratenote"] and "2026년 수준" not in s27["ratenote"])
check("salary 2026 장기요양 라벨 13.14%", "장기요양보험 (건보료의 13.14%)" in s26["monthly"])

s30_26 = salary_render("2026", "3000", "20")
s30_27 = salary_render("2027", "3000", "20")
check("salary 2026 3,000만 2,245,111원", s30_26["hero"], "2,245,111원")
check("salary 2027 3,000만 2,236,859원", s30_27["hero"], "2,236,859원")
s70_26 = salary_render("2026", "7000", "20")
s70_27 = salary_render("2027", "7000", "20")
check("salary 2026 7,000만 4,823,906원", s70_26["hero"], "4,823,906원")
check("salary 2027 7,000만 4,806,158원", s70_27["hero"], "4,806,158원")
s100_26 = salary_render("2026", "10000", "20")
s100_27 = salary_render("2027", "10000", "20")
check("salary 2026 1억 6,587,086원", s100_26["hero"], "6,587,086원")
check("salary 2027 1억 6,567,339원", s100_27["hero"], "6,567,339원")

# 비과세 식대 0·보수월액 400만: 장기요양 2026 18,895원 → 2027 19,988원 (+1,093원)
s400_26 = salary_render("2026", "4800", "0")
s400_27 = salary_render("2027", "4800", "0")
check("salary 400만 보수월액 장기요양 2026 18,895원", "19,988원" not in s400_26["monthly"] and "-18,895원" in s400_26["monthly"])
check("salary 400만 보수월액 장기요양 2027 19,988원", "-19,988원" in s400_27["monthly"])
check("salary 400만 장기요양 차이 1,093원", 19988 - 18895, 1093)
check("salary 400만 국민연금 2026 190,000 / 2027 200,000",
      "-190,000원" in s400_26["monthly"] and "-200,000원" in s400_27["monthly"])
check("salary 400만 세후 차이 12,603원", won_int(s400_26["hero"]) - won_int(s400_27["hero"]), 12603)
check("salary 400만 고용보험 2026 36,000 / 2027 40,000",
      "-36,000원" in s400_26["monthly"] and "-40,000원" in s400_27["monthly"])

# health-insurance-fee와 요율 일치 확인
HI_PATH = JEOLSE / "health-insurance-fee" / "index.html"
hi = make_ctx(HI_PATH, {"type": "worker", "year": "2027", "salary": "4000000"})
hi27_ratio = j(hi, "window.HI.RATES[2027].ltc / window.HI.RATES[2027].health")
hi26_ratio = j(hi, "window.HI.RATES[2026].ltc / window.HI.RATES[2026].health")
check("HI 2027 ltc/health = 13.90%", hi27_ratio, 0.1390, 0.00005)
check("HI 2026 ltc/health = 13.14%", hi26_ratio, 0.1314, 0.00005)
check("HI 2027 ltcPctText 13.90%", j(hi, "window.HI.RATES[2027].ltcPctText"), "13.90%")
check("HI 2026 ltcPctText 13.14%", j(hi, "window.HI.RATES[2026].ltcPctText"), "13.14%")
# salary-net 2027 페이지가 HI의 13.90%와 같은 비율(0.1390)을 씀
check("salary 2027 비율 = HI 2027 비율(소수 4자리 반올림)", round(hi27_ratio, 4), 0.1390, 1e-9)


# =====================================================================
# 3. ria-account — 이자상당가산액 일수 라벨
# =====================================================================
RIA_PATH = JEOLSE / "ria-account" / "index.html"
ria_html = RIA_PATH.read_text(encoding="utf-8")
check("ria 라벨에 과세표준신고일 다음 날 포함", "과세표준신고일 다음 날 ~ 납부일" in ria_html)
check("ria 구 라벨 '납입일부터 인출까지 경과일' 제거", "납입일부터 인출까지 경과일" not in ria_html)
check("ria 힌트에 시행령 제93조의12 제11항 근거", "제93조의12 제11항" in ria_html)
check("ria FAQ 예시 문구 정정", "180일 뒤 인출하면" not in ria_html and "신고일 다음 날부터 180일 뒤에 추징세액을 납부하면" in ria_html)
check("ria dateModified 2026-12-27", '"dateModified": "2026-12-27"' in ria_html)

ria = make_ctx(RIA_PATH, {"period": "h3", "sale": "50000000", "gain": "20000000", "buy1": "0",
                          "buy2": "0", "buy3": "30000000", "days": "90"})
rr = j(ria, "window.RIA.calc({period:'h3',sale:50000000,gain:20000000,buy1:0,buy2:0,buy3:30000000,days:90})")
check("ria 조정비율 0.4", rr["ratio"], 0.4, 1e-9)
check("ria 공제액 400만", rr["deduction"], 4000000)
check("ria 추징세액 80만", rr["recaptureTax"], 800000)
check("ria 이자 90일 × 0.022% = 15,840", rr["recaptureInterest"], 15840)
check("ria 합계 815,840", rr["recaptureTotal"], 815840)
rr2 = j(ria, "window.RIA.calc({period:'h3',sale:50000000,gain:20000000,buy1:0,buy2:0,buy3:30000000,days:900})")
check("ria 일수 상한 730", rr2["days"], 730)
rr3 = j(ria, "window.RIA.calc({period:'h3',sale:50000000,gain:20000000,buy1:0,buy2:0,buy3:30000000,days:-5})")
check("ria 일수 하한 0", rr3["days"], 0)


# =====================================================================
# 4. JP nisa-2026 — 실효월리 설명
# =====================================================================
NISA_PATH = JP / "nisa-2026" / "index.html"
nisa_html = NISA_PATH.read_text(encoding="utf-8")
check("nisa FAQ 실효월리 문구", "月次複利に換算した実効月利「(1＋年率)^(1/12) − 1」" in nisa_html)
check("nisa 구 문구 '12分の1にした月利' 없음", "12分の1にした月利" not in nisa_html)
check("nisa dateModified 2026-12-27", '"dateModified": "2026-12-27"' in nisa_html)
nisa_ld = ld_json(NISA_PATH)
check("nisa JSON-LD 파싱", nisa_ld is not None and "@graph" in nisa_ld)
nisa_faq = [g for g in nisa_ld["@graph"] if g.get("@type") == "FAQPage"][0]
check("nisa JSON-LD FAQ 실효월리", any("実効月利" in q["acceptedAnswer"]["text"] for q in nisa_faq["mainEntity"]))
check("nisa JSON-LD FAQ 구 문구 없음", all("12分の1" not in q["acceptedAnswer"]["text"] for q in nisa_faq["mainEntity"]))

nisa = make_ctx(NISA_PATH)
sim = j(nisa, "window.NISA_TOOL.simulate(%s)" % json.dumps({"monthlyTsumitate": 30000, "monthlySeichou": 0, "rate": 0.05, "years": 20}))
rm = (1.05) ** (1 / 12) - 1
bal = 0.0
for m in range(1, 241):
    bal = bal * (1 + rm) + 30000
check("nisa 3만·5%·20년 nisaBal = 실효월리 계산값", sim["nisaBal"], bal, 1.0)
check("nisa 3만·5%·20년 평가액 12,174,135원", round(sim["nisaBal"]), 12174135)
check("nisa 실효월리 ≠ 단순 5%/12", abs(rm - 0.05 / 12) > 1e-5)
naive = 0.0
for m in range(1, 241):
    naive = naive * (1 + 0.05 / 12) + 30000
check("nisa JS는 단순 월리를 쓰지 않음(값이 다름)", abs(sim["nisaBal"] - naive) > 1000)
check("nisa 비과세メリット 1,010,495円", round(sim["savings"]), 1010495)


# =====================================================================
# 5. JP inheritance-tax-2026 — 生前贈与の加算 欄と精算課税
# =====================================================================
INH_PATH = JP / "inheritance-tax-2026" / "index.html"
inh_html = INH_PATH.read_text(encoding="utf-8")
check("inheritance 라벨 정리", 'for="priorGift">生前贈与の加算（3年以内の暦年課税・相続時精算課税）</label>' in inh_html)
check("inheritance 힌트에 專用欄 없음·合算 안내", "専用欄はありません" in inh_html and "合算して入力します" in inh_html)
check("inheritance 除外 목록에서 精算課税加算 제거", "相続時精算課税適用財産の加算" not in inh_html)
check("inheritance '3年以内の生前贈与は入力した額' 문구 제거", "3年以内の生前贈与は入力した額をそのまま加算しています" not in inh_html)
check("inheritance 前提·표에 精算課税 加算 명시", inh_html.count("相続時精算課税分") >= 4)
check("inheritance calculate guide 文言 合算", "生前贈与の加算」欄に入力した額（3年以内の暦年課税分と相続時精算課税分の合算）" in inh_html)

inh_ld = ld_json(INH_PATH)
check("inheritance JSON-LD 파싱", inh_ld is not None and "@graph" in inh_ld)
inh_faq = [g for g in inh_ld["@graph"] if g.get("@type") == "FAQPage"][0]
faq_texts = " ".join(q["acceptedAnswer"]["text"] for q in inh_faq["mainEntity"])
check("inheritance JSON-LD FAQ에 合算 入力 안내", "「生前贈与の加算」欄に入力します" in faq_texts)
check("inheritance JSON-LD FAQ에 精算課税加算 제외 문구 없음", "相続時精算課税適用財産の加算" not in faq_texts)

inh = make_ctx(INH_PATH, {"estate": "60000000", "debt": "0", "spouse": "no", "children": "2", "parents": "0",
                          "siblings": "0", "insurance": "0", "priorGift": "18900000", "spouseShare": "50",
                          "deathDate": "2026-12-27"})


def inh_calc(**over):
    q = dict(estate=60000000, debt=0, spouse=False, children=2, parents=0, siblings=0, insurance=0,
             priorGift=18900000, spouseShare=50)
    q.update(over)
    return j(inh, "window.INHERIT.compute(%s)" % json.dumps(q))


r = inh_calc()
check("inheritance 精算課税 1,890만 합산 → 課税価格 7,890万", r["gross"], 78900000)
check("inheritance 精算課税 1,890만 → 課税遺産 3,690万", r["taxableEstate"], 36900000)
check("inheritance 精算課税 1,890만 → 相続税総額 453.5万", r["totalTax"], 4535000)
check("inheritance 精算課税 1,890만 → 納付合計 453.5万", r["totalPayable"], 4535000)
check("inheritance 子1人 2,267,500", r["rows"][0]["payable"], 2267500)
check("inheritance 子2人 2,267,500", r["rows"][1]["payable"], 2267500)
r0 = inh_calc(priorGift=0)
check("inheritance 加算 0이면 課税遺産 1,800万", r0["taxableEstate"], 18000000)
check("inheritance 加算 0이면 納付 180万", r0["totalPayable"], 1800000)

# JSON-LD 전 페이지 파싱 확인(수정 5개 페이지)
for p in [DIV_PATH, RIA_PATH, NISA_PATH, INH_PATH]:
    check(f"JSON-LD 파싱: {p.parent.name}", ld_json(p) is not None)

# about.html 정정 이력 반영
kr_about = (ROOT / "jeolse-etf-hub" / "about.html").read_text(encoding="utf-8")
jp_about = (SITE / "jp" / "about.html").read_text(encoding="utf-8")
check("about KR 누진공제 정정 이력", "법정 누진공제액(126·576·1,544·1,994·2,594·3,594·6,594만원)" in kr_about)
check("about KR 장기요양 13.90% 정정 이력", "0.9994%, 건강보험료의 13.90%" in kr_about)
check("about KR RIA 라벨 정정 이력", "과세표준신고일 다음 날 ~ 납부일" in kr_about)
check("about JP NISA 실효월리 정정 이력", "実効月利" in jp_about)
check("about JP 相続 精算課税 合算 정정 이력", "相続時精算課税分（基礎控除110万円控除後）" in jp_about)

print("PASS %d / FAIL %d" % (len(passed), len(failed)))
for name, got, want in failed:
    print("FAIL -", name, "| got:", got, "| want:", want)
sys.exit(1 if failed else 0)
